import psutil
import socket
import time
import os
import datetime
import subprocess

serverName = 'localhost'
serverPort = 12002

while True:

    if os.path.exists('session.txt'):
        with open('session.txt', 'r') as f:
            user_id = f.read().strip()

    else:
        print("Esperando login...")
        time.sleep(10)
        continue

    boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())
    uptime_segundos = (datetime.datetime.now() - boot_time).total_seconds()

    dias    = int(uptime_segundos // 86400)
    horas   = int((uptime_segundos % 86400) // 3600)
    minutos = int((uptime_segundos % 3600) // 60)

    uptime = f"{dias}d{horas}h{minutos}m"

    dados = (
        f"USER_ID: {user_id}\n"
        f"CPU: {psutil.cpu_percent(interval=1)}\n"
        f"RAM: {psutil.virtual_memory().percent}\n"
        f"DISK: {psutil.disk_usage('/').percent}\n"
        f"UPTIME: {uptime}\n"
        f"PROCESSOS: {len(psutil.pids())}"
    )

    try: ##Handle exception pro caso do servidor estar processando um request HTTP
        inicio = time.time()
        clientSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        clientSocket.connect((serverName, serverPort))
        clientSocket.send(f"ENVIO DE DADOS:\n{dados}".encode())
        print(f"Dados enviados: {datetime.datetime.now()}")
        resposta = clientSocket.recv(1024)
        fim = time.time()

        rtt = (fim - inicio) * 1000  # converte para ms
        print(f"RTT: {rtt:.2f} ms\n")
    except ConnectionRefusedError: ##Servidor nao entrou no accept ainda
        print("Servidor ocupado.")
        clientSocket.close()

    time.sleep(10)
