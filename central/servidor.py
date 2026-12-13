import socket
import threading
import json
import time
import random
import argparse
from datetime import datetime
from comun.protocolo import enviar_tcp, recibir_tcp

class ServidorParkUPS:
    def __init__(self, host, port_garitas, port_admin, port_udp, perdida=0.0, timeout_latido=6.0):
        self.host = host
        self.port_garitas = port_garitas
        self.port_admin = port_admin
        self.port_udp = port_udp
        self.perdida = perdida
        self.timeout_latido = timeout_latido

        self.lock = threading.Lock()
        self.zonas = {
            "A": {"capacidad": 10, "ocupados": 0, "bloqueada": False},
            "B": {"capacidad": 15, "ocupados": 0, "bloqueada": False},
            "C": {"capacidad": 8,  "ocupados": 0, "bloqueada": False},
        }
        self.placas_dentro = {}  # placa -> zona
        self.historial = []
        self.garitas = {}        # id_garita -> {"ultimo_latido": float, "estado": "ACTIVA"|"INACTIVA"}
        self.paneles = set()     # {(ip, port), ...}
        self.seq_estado = 0

        self.udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp_sock.bind((self.host, self.port_udp))

    def _construir_estado(self) -> dict:
        self.seq_estado += 1
        libres = {z: d["capacidad"] - d["ocupados"] for z, d in self.zonas.items()}
        estado_garitas = {g: info["estado"] for g, info in self.garitas.items()}
        return {
            "tipo": "ESTADO",
            "seq": self.seq_estado,
            "zonas": libres,
            "garitas": estado_garitas
        }

    def notificar_paneles(self):
        """Envía ESTADO por UDP a todos los paneles suscritos (con simulación de pérdida)."""
        if not self.paneles:
            return
        msg = self._construir_estado()
        raw = json.dumps(msg).encode('utf-8')
        for addr in list(self.paneles):
            if random.random() < self.perdida:
                print(f"[UDP-DROP] Paquete seq={msg['seq']} descartado hacia {addr}")
                continue
            try:
                self.udp_sock.sendto(raw, addr)
            except OSError:
                pass

    def manejar_garita(self, conn: socket.socket, addr):
        print(f"[TCP-GARITA] Conectada desde {addr}")
        try:
            while True:
                msg = recibir_tcp(conn)
                if msg is None:
                    break
                if msg.get("tipo") != "EVENTO":
                    enviar_tcp(conn, {"tipo": "ERROR", "motivo": "TIPO_INVALIDO"})
                    continue

                zona = msg.get("zona")
                mov = msg.get("mov")
                placa = msg.get("placa")
                garita = msg.get("garita")

                with self.lock:
                    if zona not in self.zonas:
                        resp = {"tipo": "NACK", "motivo": "ZONA_INEXISTENTE"}
                    else:
                        z_data = self.zonas[zona]
                        if mov == "ENTRADA":
                            if z_data["bloqueada"]:
                                resp = {"tipo": "NACK", "motivo": "ZONA_BLOQUEADA", "zona": zona}
                            elif z_data["ocupados"] >= z_data["capacidad"]:
                                resp = {"tipo": "NACK", "motivo": "ZONA_LLENA", "zona": zona, "libres": 0}
                            elif placa in self.placas_dentro:
                                resp = {"tipo": "NACK", "motivo": "VEHICULO_YA_DENTRO", "placa": placa}
                            else:
                                z_data["ocupados"] += 1
                                self.placas_dentro[placa] = zona
                                libres = z_data["capacidad"] - z_data["ocupados"]
                                self.historial.append({**msg, "resultado": "ACK"})
                                resp = {"tipo": "ACK", "zona": zona, "libres": libres}
                                self.notificar_paneles()
                        elif mov == "SALIDA":
                            if self.placas_dentro.get(placa) != zona:
                                resp = {"tipo": "NACK", "motivo": "SALIDA_SIN_ENTRADA_PREVIA", "placa": placa}
                            else:
                                z_data["ocupados"] -= 1
                                del self.placas_dentro[placa]
                                libres = z_data["capacidad"] - z_data["ocupados"]
                                self.historial.append({**msg, "resultado": "ACK"})
                                resp = {"tipo": "ACK", "zona": zona, "libres": libres}
                                self.notificar_paneles()
                        else:
                            resp = {"tipo": "ERROR", "motivo": "MOVIMIENTO_INVALIDO"}

                enviar_tcp(conn, resp)
        except (ConnectionResetError, BrokenPipeError):
            pass
        finally:
            print(f"[TCP-GARITA] Desconectada {addr}")
            conn.close()

    def manejar_admin(self, conn: socket.socket, addr):
        print(f"[TCP-ADMIN] Conectado desde {addr}")
        try:
            while True:
                msg = recibir_tcp(conn)
                if msg is None:
                    break
                cmd = msg.get("cmd")
                zona = msg.get("zona")

                with self.lock:
                    if cmd == "CONSULTAR":
                        if zona and zona in self.zonas:
                            d = self.zonas[zona]
                            resp = {"tipo": "ACK", "datos": {zona: {**d, "libres": d["capacidad"] - d["ocupados"]}}}
                        elif not zona:
                            datos = {z: {**d, "libres": d["capacidad"] - d["ocupados"]} for z, d in self.zonas.items()}
                            resp = {"tipo": "ACK", "datos": datos}
                        else:
                            resp = {"tipo": "NACK", "motivo": "ZONA_INEXISTENTE"}

                    elif cmd == "CAPACIDAD":
                        nueva_cap = int(msg.get("valor", -1))
                        if zona not in self.zonas:
                            resp = {"tipo": "NACK", "motivo": "ZONA_INEXISTENTE"}
                        elif nueva_cap < self.zonas[zona]["ocupados"]:
                            resp = {"tipo": "NACK", "motivo": "CAPACIDAD_MENOR_A_OCUPADOS"}
                        else:
                            self.zonas[zona]["capacidad"] = nueva_cap
                            resp = {"tipo": "ACK", "zona": zona, "capacidad": nueva_cap}
                            self.notificar_paneles()

                    elif cmd in ("BLOQUEAR", "DESBLOQUEAR"):
                        if zona not in self.zonas:
                            resp = {"tipo": "NACK", "motivo": "ZONA_INEXISTENTE"}
                        else:
                            self.zonas[zona]["bloqueada"] = (cmd == "BLOQUEAR")
                            resp = {"tipo": "ACK", "zona": zona, "bloqueada": self.zonas[zona]["bloqueada"]}
                            self.notificar_paneles()

                    elif cmd == "HISTORIAL":
                        n = int(msg.get("n", 10))
                        resp = {"tipo": "ACK", "historial": self.historial[-n:]}
                    else:
                        resp = {"tipo": "ERROR", "motivo": "COMANDO_DESCONOCIDO"}

                enviar_tcp(conn, resp)
        except (ConnectionResetError, BrokenPipeError):
            pass
        finally:
            conn.close()

    def escuchar_udp(self):
        print(f"[UDP] Escuchando latidos y paneles en {self.host}:{self.port_udp}")
        while True:
            try:
                data, addr = self.udp_sock.recvfrom(4096)
                msg = json.loads(data.decode('utf-8'))
                tipo = msg.get("tipo")

                with self.lock:
                    if tipo == "LATIDO":
                        gid = msg.get("garita")
                        previo = self.garitas.get(gid, {}).get("estado")
                        self.garitas[gid] = {"ultimo_latido": time.time(), "estado": "ACTIVA"}
                        if previo != "ACTIVA":
                            print(f"[LATIDO] Garita {gid} ahora ACTIVA")
                            self.notificar_paneles()

                    elif tipo == "SUSCRIBIR":
                        self.paneles.add(addr)
                        print(f"[UDP-PANEL] Nuevo panel suscrito: {addr}")
                        self.notificar_paneles()
            except Exception as e:
                print(f"[UDP-ERR] {e}")

    def monitorear_latidos(self):
        while True:
            time.sleep(1.0)
            ahora = time.time()
            cambio = False
            with self.lock:
                for gid, info in self.garitas.items():
                    if info["estado"] == "ACTIVA" and (ahora - info["ultimo_latido"]) > self.timeout_latido:
                        info["estado"] = "INACTIVA"
                        print(f"[ALERTA] Garita {gid} marcada como INACTIVA")
                        cambio = True
                if cambio:
                    self.notificar_paneles()

    def _aceptar_tcp(self, port, handler):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, port))
        srv.listen()
        while True:
            conn, addr = srv.accept()
            threading.Thread(target=handler, args=(conn, addr), daemon=True).start()

    def iniciar(self):
        threading.Thread(target=self.escuchar_udp, daemon=True).start()
        threading.Thread(target=self.monitorear_latidos, daemon=True).start()
        threading.Thread(target=self._aceptar_tcp, args=(self.port_garitas, self.manejar_garita), daemon=True).start()
        print(f"[CENTRAL] Iniciado. TCP Garitas:{self.port_garitas} | TCP Admin:{self.port_admin} | Pérdida UDP:{self.perdida}")
        self._aceptar_tcp(self.port_admin, self.manejar_admin)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Servidor Central ParkUPS")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port-garitas", type=int, default=5000)
    parser.add_argument("--port-admin", type=int, default=5001)
    parser.add_argument("--port-udp", type=int, default=5002)
    parser.add_argument("--perdida", type=float, default=0.0, help="Probabilidad de pérdida UDP (0.0 a 1.0)")
    parser.add_argument("--timeout-latido", type=float, default=6.0)
    args = parser.parse_args()

    ServidorParkUPS(args.host, args.port_garitas, args.port_admin, args.port_udp, args.perdida, args.timeout_latido).iniciar()