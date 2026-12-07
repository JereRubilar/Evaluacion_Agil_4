import hashlib
import sqlite3
from datetime import datetime

DB_NAME = "BBDD_Cesfam.db"


def encriptar_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def obtener_conexion() -> sqlite3.Connection:
    conexion = sqlite3.connect(DB_NAME)
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON;")
    return conexion


def inicializar_base_datos() -> None:
    conexion = obtener_conexion()
    cursor = conexion.cursor()

    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS usuario (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rut TEXT NOT NULL UNIQUE,
            nombre TEXT NOT NULL,
            apellido TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            telefono TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            rol TEXT NOT NULL CHECK (rol IN ('paciente', 'profesional', 'recepcionista')),
            fecha_registro TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS paciente (
            usuario_id INTEGER PRIMARY KEY,
            direccion TEXT NOT NULL,
            fecha_nacimiento TEXT NOT NULL,
            historial_medico TEXT DEFAULT '',
            prevision TEXT NOT NULL DEFAULT 'FONASA',
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS doctor (
            usuario_id INTEGER PRIMARY KEY,
            especialidad TEXT NOT NULL,
            box_consulta TEXT DEFAULT '',
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS disponibilidad_medica (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            profesional_id INTEGER NOT NULL,
            fecha TEXT NOT NULL,
            hora_inicio TEXT NOT NULL,
            hora_fin TEXT NOT NULL,
            disponible INTEGER NOT NULL DEFAULT 1 CHECK (disponible IN (0, 1)),
            FOREIGN KEY (profesional_id) REFERENCES doctor(usuario_id) ON DELETE CASCADE,
            UNIQUE (profesional_id, fecha, hora_inicio)
        );

        CREATE TABLE IF NOT EXISTS citas_medicas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo_ticket TEXT NOT NULL UNIQUE,
            paciente_id INTEGER NOT NULL,
            profesional_id INTEGER NOT NULL,
            disponibilidad_id INTEGER,
            fecha TEXT NOT NULL,
            hora TEXT NOT NULL,
            canal TEXT NOT NULL DEFAULT 'online' CHECK (canal IN ('online', 'presencial', 'telefonica')),
            motivo TEXT DEFAULT '',
            motivo_cancelacion TEXT DEFAULT '',
            estado TEXT NOT NULL DEFAULT 'agendada'
                CHECK (estado IN ('agendada', 'atendida', 'no_asistio', 'cancelada')),
            recordatorio_enviado INTEGER NOT NULL DEFAULT 0 CHECK (recordatorio_enviado IN (0, 1)),
            fecha_creacion TEXT NOT NULL,
            FOREIGN KEY (paciente_id) REFERENCES pacientes(usuario_id) ON DELETE CASCADE,
            FOREIGN KEY (profesional_id) REFERENCES doctor(usuario_id) ON DELETE CASCADE,
            FOREIGN KEY (disponibilidad_id) REFERENCES disponibilidad_medica(id) ON DELETE SET NULL
        );

        CREATE INDEX IF NOT EXISTS idx_disp_prof_fecha ON disponibilidad_medica(profesional_id, fecha, disponible);
        CREATE INDEX IF NOT EXISTS idx_citas_paciente ON citas_medicas(paciente_id, fecha, hora);
        CREATE INDEX IF NOT EXISTS idx_citas_profesional ON citas_medicas(profesional_id, fecha, hora);
        """
    )

    conexion.commit()
    conexion.close()