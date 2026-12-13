import socket
import threading
import json
import time
import random
import string
import argparse
from datetime import datetime
from comun.protocolo import enviar_tcp, recibir_tcp

def generar_placa_ec() -> str:
    letras = ''.join(random.choices(string.ascii_uppercase, k=3))
    numeros = ''.join(random.choices(string.digits, k=4))
    return f"{letras}-{numeros}"

def hilo_latidos(host: str, port_udp: int, garita_id: str, intervalo: float):
    sock_udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    while True:
        msg = {"tipo": "LATIDO", "garita": garita_id, "ts": datetime.now().isoformat()}
        try:
            sock_udp.sendto(json.dumps(msg).encode('utf-8'), (host, port_udp))
        except OSError as e:
            print(f"[UDP-LATIDO] Error de envío: {e}")
        time.sleep(intervalo)

def conectar_con_reintentos(host: str, port_tcp: int, max_intentos: int = 3) -> socket.socket:
    espera = 1
    for intento in range(1, max_intentos + 1):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.connect((host, port_tcp))
            print(f"[TCP] Conectado al servidor {host}:{port_tcp}")
            return sock
        except OSError as e:
            print(f"[TCP] Intento {intento}/{max_intentos} fallido ({e}). Reintentando en {espera}s...")
            time.sleep(espera)
            espera *= 2
    raise ConnectionError("No se pudo establecer conexión TCP con el servidor central.")

def main():
    parser = argparse.ArgumentParser(description="Simulador de Garita ParkUPS")
    parser.add_argument("--host", required=True)
    parser.add_argument("--port-tcp", type=int, default=5000)
    parser.add_argument("--port-udp", type=int, default=5002)
    parser.add_argument("--garita", required=True, help="Ej: G-A1")
    parser.add_argument("--zona", required=True, choices=["A", "B", "C"])
    parser.add_argument("--tasa", type=float, default=12.0, help="Eventos por minuto")
    parser.add_argument("--intervalo-latido", type=float, default=2.0)
    args = parser.parse_args()

    threading.Thread(
        target=hilo_latidos,
        args=(args.host, args.port_udp, args.garita, args.intervalo_latido),
        daemon=True
    ).start()

    vehiculos_activos = []
    intervalo_eventos = 60.0 / args.tasa
    sock = conectar_con_reintentos(args.host, args.port_tcp)

    while True:
        try:
            if not vehiculos_activos or random.random() < 0.65:
                mov = "ENTRADA"
                placa = generar_placa_ec()
            else:
                mov = "SALIDA"
                placa = random.choice(vehiculos_activos)

            evento = {
                "tipo": "EVENTO",
                "garita": args.garita,
                "zona": args.zona,
                "mov": mov,
                "placa": placa,
                "ts": datetime.now().isoformat(timespec='seconds')
            }

            enviar_tcp(sock, evento)
            resp = recibir_tcp(sock)
            if resp is None:
                raise ConnectionResetError("Servidor cerró la conexión.")

            print(f"[{args.garita}] {mov} {placa} -> {resp}")
            if resp.get("tipo") == "ACK":
                if mov == "ENTRADA":
                    vehiculos_activos.append(placa)
                else:
                    vehiculos_activos.remove(placa)

            time.sleep(intervalo_eventos)

        except (OSError, ConnectionError) as e:
            print(f"[ERROR TCP] Conexión perdida: {e}")
            sock.close()
            try:
                sock = conectar_con_reintentos(args.host, args.port_tcp)
            except ConnectionError as ce:
                print(f"[FATAL] {ce}")
                break

if __name__ == "__main__":
    main()