import sqlite3
import hashlib

DB_NAME = "BBDD_Cesfam.db"

def encriptar_password(password):
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def obtener_conexion():
    conexion = sqlite3.connect(DB_NAME)
    conexion.execute("PRAGMA foreign_keys = ON;")
    return conexion

def inicializar_base_datos():
    conexion = obtener_conexion()
    cursor = conexion.cursor()

    # CRUD de la BBDD va aqui

    conexion.commit()
    conexion.close()