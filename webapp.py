from datetime import datetime
import os

from conexion import obtener_conexion
from modelos import *


def crear_app():
    pass #primero terminar los modelos y repositorios

if __name__ == "__main__":
    app = crear_app()
    modo_debug = os.getenv("FLASK_DEBUG", "false").strip().lower() in ("1", "true", "yes")
    app.run(host="127.0.0.1", port=5000, debug=modo_debug)