# ParkUPS — Entregable 2 (Sockets TCP/UDP y Protocolo JSON)

Prototipo de sistema distribuido para gestión y monitoreo de zonas de parqueo en Python, desarrollado con sockets **TCP** (eventos de entrada/salida, respuestas `ACK`/`NACK` y comandos administrativos) y **UDP** (latidos de garitas y difusión de estados hacia paneles) mediante intercambio de mensajes en formato **JSON**.

## Integrantes
* Adrián López
* Dylan Cajas

## Estructura del repositorio
* `central/` — Servidor central (`central.servidor`): administra zonas y garitas, atiende solicitudes por TCP, controla latidos y difunde estados por UDP.
* `garita/` — Simulador de garita (`garita.simulador`): envía eventos `ENTRADA`/`SALIDA`, emite latidos periódicos y reintenta la conexión TCP ante fallos del servidor central.
* `panel/` — Cliente panel (`panel.cliente_panel`): se suscribe vía UDP para recibir actualizaciones de estado y controla el número de secuencia (`seq`).
* `administrador/` — Cliente administrador (`administrador.cliente_admin`): conecta por TCP para consultar estado, ajustar capacidad, bloquear/desbloquear zonas y consultar historial.
* `evidencias/` — Capturas de pruebas y diagramas de secuencia exportados.
* `SD_E2_López_Cajas.pdf` — Informe técnico del Entregable 2.

## Requisitos previos
* Python 3.10 o superior (utiliza librería estándar de Python: `socket`, `json`, `threading`, `argparse`, `time`, etc.).
* (Opcional) Wireshark para captura y filtrado de tráfico TCP/UDP en loopback (`127.0.0.1`) o red local.

## Ejecución de los componentes (indicando `host` y puertos)

Abre una terminal en la carpeta raíz del proyecto y ejecuta cada componente indicando explícitamente `host` y los puertos correspondientes:

###1. Servidor Central
```bash
python -m central.servidor --host 0.0.0.0 --port-garitas 5000 --port-admin 5001 --port-udp 6000 --perdida 0.0

###2. Garitas
python -m garita.simulador --host 127.0.0.1 --port-tcp 5000 --port-udp 6000 --garita G1 --zona A --tasa 15
python -m garita.simulador --host 127.0.0.1 --port-tcp 5000 --port-udp 6000 --garita G2 --zona B --tasa 15
python -m garita.simulador --host 127.0.0.1 --port-tcp 5000 --port-udp 6000 --garita G3

3. Paneles (UDP)
Bash
python -m panel.cliente_panel --host 127.0.0.1 --port-udp 6000

4. Cliente Administrador (TCP)
Bash
python -m administrador.cliente_admin --host 127.0.0.1 --port-admin 5001

Flujo recomendado para pruebas y demostración
Levanta primero el Servidor Central (--host, --port-garitas, --port-admin, --port-udp, --perdida).

Inicia los Paneles (--host, --port-udp) y las Garitas (--host, --port-tcp, --port-udp).

Conecta el Cliente Administrador (--host, --port-admin) para consultar el estado, modificar capacidades, bloquear/desbloquear zonas o revisar el historial.

Para inspección de red en Wireshark (interfaz Loopback en Windows/localhost), aplica el filtro:
tcp.port == 5000 || tcp.port == 5001 || udp.port == 6000

Entregables incluidos
Código fuente del sistema ParkUPS y README.md en el repositorio con historial de commits de ambos integrantes.

Informe técnico en PDF: SD_E2_Apellido1_Apellido2.pdf.

Video demostrativo (máximo 6 minutos) con la ejecución de las pruebas correspondientes.
