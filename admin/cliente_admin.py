import socket
import argparse
from comun.protocolo import enviar_tcp, recibir_tcp

def main():
    parser = argparse.ArgumentParser(description="Cliente de Administración ParkUPS")
    parser.add_argument("--host", required=True)
    parser.add_argument("--port-admin", type=int, default=5001)
    args = parser.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((args.host, args.port_admin))
    print(f"Conectado a administración {args.host}:{args.port_admin}")
    print("Comandos: CONSULTAR [zona] | CAPACIDAD <zona> <n> | BLOQUEAR <zona> | DESBLOQUEAR <zona> | HISTORIAL <n> | SALIR")

    while True:
        linea = input("\nadmin> ").strip()
        if not linea:
            continue
        partes = linea.split()
        cmd = partes[0].upper()

        if cmd == "SALIR":
            break
        elif cmd == "CONSULTAR":
            payload = {"tipo": "ADMIN", "cmd": "CONSULTAR", "zona": partes[1].upper() if len(partes) > 1 else None}
        elif cmd == "CAPACIDAD" and len(partes) == 3:
            payload = {"tipo": "ADMIN", "cmd": "CAPACIDAD", "zona": partes[1].upper(), "valor": int(partes[2])}
        elif cmd in ("BLOQUEAR", "DESBLOQUEAR") and len(partes) == 2:
            payload = {"tipo": "ADMIN", "cmd": "BLOQUEAR" if cmd == "BLOQUEAR" else "DESBLOQUEAR", "zona": partes[1].upper()}
        elif cmd == "HISTORIAL":
            payload = {"tipo": "ADMIN", "cmd": "HISTORIAL", "n": int(partes[1]) if len(partes) > 1 else 5}
        else:
            print("Sintaxis incorrecta.")
            continue

        enviar_tcp(sock, payload)
        resp = recibir_tcp(sock)
        print("Respuesta:", resp)

    sock.close()

if __name__ == "__main__":
    main()