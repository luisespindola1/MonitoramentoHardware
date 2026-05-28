import socket
import os
import datetime
import json

from functions import get_db_connection, get_cookie, converter

serverPort = 12002

serverSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM) ## criando socket TCP pro servidor
serverSocket.bind(("", serverPort)) ##bind na porta do servidor
serverSocket.listen(1)
                   
print("Servidor criado!")

while True:
    connectionSocket, addr = serverSocket.accept() ##aceitar conexao a algum cliente TCP, **accept ja cria outro socket depois**

    request = connectionSocket.recv(2048).decode()

    request_dividido = request.split("\n") ## PRIMEIRA LINHA DO REQUEST (e.g. GET /index.html HTTP/1.1)
    method, path, version = request_dividido[0].split()
    print(f"method: {method}, path: {path}")

    ##------- RECEBIMENTO DE DADOS -------
    if version == "DADOS:": ##Request veio de scriptcoleta.py
        valor = [] ##Lista de valores a serem adicionados no banco de dados
        for spec in request_dividido:
            if spec == request_dividido[0]:
                continue
            nome, dado = spec.split()
            valor.append(dado)

        con = get_db_connection()
        cur = con.cursor()

        cur.execute("INSERT INTO historico_specs (user_id, data, cpu, ram, disk, uptime, processos) VALUES (%s, %s, %s, %s, %s, %s, %s)", (valor[0], datetime.datetime.now(), valor[1], valor[2], valor[3], valor[4], valor[5]))
        con.commit()
        con.close()
        connectionSocket.send("OK".encode()) ##confirmacao para script 
        connectionSocket.close()
        continue

    ##------- REQUEST HTTP -------
    if path == "/":
        path = "/index.html"
    elif not "." in path: 
        path = path + ".html" ## /registrar --> /registrar.html

    path_arquivo = "./templates" + path ##path para a pasta templates

    ##PROTOCOLO HTTP (montando resposta [status + body])

    if method == 'GET':
        ## ------- GET DASHBOARD -------        
        if path == "/dashboard.html":
            user_id = get_cookie(request, "session_id")        
            if user_id == None: ##Usuario não esta logado
                resposta = ( ##302 FOUND (REDIRECT)
                    "HTTP/1.1 302 Found\r\n"
                    "Location: /login.html\r\n"
                    "Connection: close\r\n"
                    "\r\n"
                )
                connectionSocket.send(resposta.encode())
                connectionSocket.close()
                continue  # pula o send() do final do loop
            if os.path.exists("./templates/dashboard.html"):
                with open("./templates/dashboard.html", "r", encoding="utf-8") as file:
                    body = file.read()

                    con = get_db_connection()
                    cur = con.cursor()

                    cur.execute("SELECT nome FROM usuarios WHERE id = %s", (user_id,))
                    nome = cur.fetchone()
                    body = body.replace("<!--Nome-->", f"{ nome['nome'] }")

                    cur.execute("SELECT cpu, disk, ram, processos, data FROM historico_specs WHERE user_id = %s ORDER BY data DESC LIMIT 5", (user_id,))
                    dados = cur.fetchall() ## RealDictCursor: objeto python de vida util curta
                    dados = list(reversed(dados))  # inverte para ordem cronológica
                    dados_json = json.dumps([dict(row) for row in dados], default=converter) ##[{"cpu": 20.3, "disk": 12.3, ...}, {"cpu": 15, "disk": 12.3, ...}] --> lista de objetos json
                    body = body.replace("<!--Dados-->", f"{ dados_json }") 

                    cur.execute("SELECT uptime FROM historico_specs WHERE user_id = %s ORDER BY data LIMIT 1", (user_id,))
                    uptime = cur.fetchone()
                    body = body.replace("<!--uptime-->", f"{ uptime['uptime'] }")

                    body = body.replace("<!--valorCpu-->", str(dados[-1]['cpu'])) ##Amostra mais recente
                    body = body.replace("<!--valorRam-->", str(dados[-1]['ram']))
                    body = body.replace("<!--valorDisk-->", str(dados[-1]['disk']))
                    body = body.replace("<!--valorProcessos-->", str(dados[-1]['processos']))

                    con.close() 

                status = "200 OK"
            else:
                status = "404 Not Found"
                body = "<html><body><h1>404</h1></body></html>"
               
        ##------- DEMAIS GETS -------
        elif os.path.exists(path_arquivo):
            with open(path_arquivo, "r", encoding="utf-8") as file:
                body = file.read()
            status = "200 OK"
        else:
            status = "404 Not Found"
            body = "<html><body><h1>404</h1></body></html>"

    else: ##POST method
        ## ------- POST REGISTRAR -------
        if path == "/registrar.html":
            ##logica de usuario novo e senha nova (if)

            body_request = request.split("\r\n\r\n")[1] ## body_request = "username=joao09&senha=1234&nome=Joao"
            
            params = {}
            for trio in body_request.split("&"):
                chave, valor = trio.split("=")
                params[chave] = valor ## params = {"username": "joao", "senha": "1234", "nome": "Joao"}

            print(f"body_request: '{body_request}'")
            print(f"params: {params}\n")
            
            nome = params.get("nome")
            username = params.get("username")
            senha = params.get("senha")

            con = get_db_connection()
            cur = con.cursor()

            cur.execute("SELECT * FROM usuarios WHERE username = %s", (username,))

            if cur.fetchone(): ##Username ja existente no banco
                with open("./templates/registrar.html", "r", encoding="utf-8") as file:
                    body = file.read()
                    body = body.replace("<!--ERRO-->", "<p style='color:red'>Usuário já cadastrado!</p>")
                status = "409 Conflict"
            else: 
                cur.execute("INSERT INTO usuarios (nome, username, senha) VALUES (%s, %s, %s)", (nome, username, senha))
                con.commit()
                cur.execute("SELECT id FROM usuarios WHERE nome = %s", (nome,))
                user_id = cur.fetchone()
                cur.execute("INSERT INTO historico_specs (user_id, data, cpu, ram, disk, uptime, processos) VALUES (%s, %s, %s, %s, %s, %s, %s)", (user_id['id'], datetime.datetime.now(), 0.0, 0.0, 0.0, "0", 0))
                con.commit()

                resposta = ( ##302 FOUND (REDIRECT)
                    "HTTP/1.1 302 Found\r\n"
                    "Location: /login.html\r\n"
                    "Connection: close\r\n"
                    "\r\n"
                )
                connectionSocket.send(resposta.encode())
                connectionSocket.close()
                continue  # pula o send() do final do loop

            cur.close()
            con.close()

        ## ------- POST LOGIN -------
        if path == "/login.html":
            body_request = request.split("\r\n\r\n")[1] ## body_request = "username=joao09&senha=1234"
            
            params = {}
            for dupla in body_request.split("&"):
                chave, valor = dupla.split("=")
                params[chave] = valor ## params = {"username": "joao", "senha": "1234"}

            print(f"body_request: '{body_request}'")
            print(f"params: {params}\n")

            con = get_db_connection()
            cur = con.cursor()

            cur.execute("SELECT id FROM usuarios WHERE username = %s", (params.get("username"),))
            user_id = cur.fetchone()

            if user_id == None:
                with open("./templates/login.html", "r", encoding="utf-8") as file: ##registro valido
                    body = file.read()
                    body = body.replace("<!--ERRO-->", "<p style='color:red'>Usuário não existente!</p>")
                status = "409 Conflict"
            else:
                cur.execute("SELECT * FROM usuarios WHERE id = %s AND senha = %s", (user_id["id"], params.get("senha")))
  
                if cur.fetchone(): ##senha correta
                    with open('session.txt', 'w') as f:
                        f.write(str(user_id["id"]))

                    resposta = ( ##302 FOUND (REDIRECT)
                        "HTTP/1.1 302 Found\r\n"
                        "Location: /dashboard.html\r\n"
                        f"Set-Cookie: session_id={user_id['id']}; Path=/\r\n" ##Cookie de sessao do usuario
                        "Connection: close\r\n"
                        "\r\n"
                    )
                    connectionSocket.send(resposta.encode())
                    connectionSocket.close()
                    continue  # pula o send() do final do loop
                else:
                    with open("./templates/login.html", "r", encoding="utf-8") as file: ##registro valido
                        body = file.read()
                        body = body.replace("<!--ERRO-->", "<p style='color:red'>Senha Errada!</p>")
                    status = "409 Conflict"        

    resposta = (
        f"HTTP/1.1 {status}\r\n"
        f"Content-Type: text/html; charset=utf-8\r\n"
        f"Content-Length: {len(body.encode())}\r\n" ##tamanho em bytes do body
        f"Connection: close\r\n"
        f"\r\n"
        f"{body}"
    )

    connectionSocket.send(resposta.encode())

    connectionSocket.close()