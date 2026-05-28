import psycopg2
import psycopg2.extras
import os
from dotenv import load_dotenv
from datetime import datetime

load_dotenv() ##carregar arquivo env

def get_db_connection():
    con = psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )
    con.cursor_factory = psycopg2.extras.RealDictCursor
    return con

def get_cookie(request, chave): ##para checar se o usuario está logado
    for linha in request.split("\r\n"):
        if linha.startswith("Cookie:"):
            cookies = linha.split(": ")[1]
            for cookie in cookies.split("; "):
                if "=" in cookie:
                    k, v = cookie.split("=", 1)
                    if k.strip() == chave:
                        return v
    return None

def converter(obj): ##converter datetime em texto
    if isinstance(obj, datetime):
        return obj.strftime('%Y-%m-%d %H:%M:%S')
    raise TypeError(f"Tipo {type(obj)} não serializável")