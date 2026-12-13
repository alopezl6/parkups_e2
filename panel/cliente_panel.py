import socket
import json
import argparse
import os

def main():
    parser = argparse.ArgumentParser(description="Panel de Ocupación UDP ParkUPS")
    parser.add_argument("--host", required=True)
    parser.add_argument("--port-udp", type=int, default=5002)
    args = parser.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.sendto(json.dumps({"tipo": "SUSCRIBIR"}).encode('utf-8'), (args.host, args.port_udp))

    ultimo_seq = 0
    perdidos = 0
    descartados = 0

    print(f"Suscrito a {args.host}:{args.port_udp}. Esperando actualizaciones...")

    while True:
        data, _ = sock.recvfrom(4096)
        msg = json.loads(data.decode('utf-8'))
        if msg.get("tipo") != "ESTADO":
            continue

        seq = msg.get("seq", 0)
        if seq <= ultimo_seq:
            descartados += 1
            continue

        if ultimo_seq > 0 and seq > ultimo_seq + 1:
            perdidos += (seq - ultimo_seq - 1)

        ultimo_seq = seq
        os.system('cls' if os.name == 'nt' else 'clear')
        print("==========================================")
        print("      PANEL DE OCUPACIÓN - PARKUPS        ")
        print("==========================================")
        print(f"Seq actual: {seq} | Perdidos: {perdidos} | Atrasados descartados: {descartados}\n")
        print("ESPACIOS LIBRES POR ZONA:")
        for z, libres in msg.get("zonas", {}).items():
            print(f"  - Zona {z}: {libres} espacios libres")

        print("\nESTADO DE GARITAS:")
        for g, est in msg.get("garitas", {}).items():
            print(f"  - {g}: {est}")
        print("==========================================")

if __name__ == "__main__":
    main()