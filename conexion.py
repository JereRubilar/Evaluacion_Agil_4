import sqlite3
from werkzeug.security import generate_password_hash

DB_NAME = "BBDD_Cesfam.db"


def encriptar_password(password: str) -> str:
    return generate_password_hash(password)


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
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rut TEXT UNIQUE,
            nombre TEXT NOT NULL,
            apellido TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            telefono TEXT,
            password TEXT NOT NULL,
            rol TEXT NOT NULL CHECK (rol IN ('paciente', 'doctor', 'recepcionista')),
            fecha_registro TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS pacientes (
            id_usuario INTEGER PRIMARY KEY REFERENCES usuarios(id) ON DELETE CASCADE,
            direccion TEXT,
            fecha_nacimiento TEXT,
            historial_medico TEXT DEFAULT '',
            prevision TEXT DEFAULT 'FONASA'
        );

        CREATE TABLE IF NOT EXISTS doctores (
            id_usuario INTEGER PRIMARY KEY REFERENCES usuarios(id) ON DELETE CASCADE,
            especialidad TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS citas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo_ticket TEXT UNIQUE,
            fecha TEXT NOT NULL,
            hora TEXT NOT NULL,
            motivo TEXT DEFAULT '',
            motivo_cancelacion TEXT DEFAULT '',
            estado TEXT NOT NULL DEFAULT 'pendiente',
            recordatorio_enviado INTEGER NOT NULL DEFAULT 0,
            id_paciente INTEGER NOT NULL REFERENCES pacientes(id_usuario) ON DELETE CASCADE,
            id_doctor INTEGER NOT NULL REFERENCES doctores(id_usuario) ON DELETE CASCADE,
            UNIQUE (id_doctor, fecha, hora)
        );

        CREATE TABLE IF NOT EXISTS pagos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            monto INTEGER NOT NULL,
            fecha TEXT,
            metodo TEXT,
            estado TEXT NOT NULL DEFAULT 'pendiente',
            id_cita INTEGER NOT NULL REFERENCES citas(id) ON DELETE CASCADE
        );
        """
    )

    if cursor.execute("SELECT COUNT(*) FROM usuarios WHERE rol='doctor'").fetchone()[0] == 0:
        for idx, (nombre, apellido, email, esp) in enumerate(
            [
                ("Camila", "Rojas", "crojas@cesfam.cl", "Medicina General"),
                ("Andrés", "Soto", "asoto@cesfam.cl", "Pediatría"),
                ("Valentina", "Muñoz", "vmunoz@cesfam.cl", "Ginecología"),
            ],
            start=1,
        ):
            cursor.execute(
                """
                INSERT INTO usuarios (rut, nombre, apellido, email, telefono, password, rol, fecha_registro)
                VALUES (?, ?, ?, ?, ?, ?, 'doctor', date('now'))
                """,
                (
                    f"15.000.00{idx}-K",
                    nombre,
                    apellido,
                    email,
                    "+56900000000",
                    encriptar_password("doctor123"),
                ),
            )
            cursor.execute("INSERT INTO doctores (id_usuario, especialidad) VALUES (?, ?)", (cursor.lastrowid, esp))

    if cursor.execute("SELECT COUNT(*) FROM usuarios WHERE rol='recepcionista'").fetchone()[0] == 0:
        cursor.execute(
            """
            INSERT INTO usuarios (rut, nombre, apellido, email, telefono, password, rol, fecha_registro)
            VALUES (?, ?, ?, ?, ?, ?, 'recepcionista', date('now'))
            """,
            (
                "14.222.333-8",
                "Paulina",
                "Vega",
                "recepcion@cesfam.cl",
                "+56911110000",
                encriptar_password("recepcion123"),
            ),
        )

    conexion.commit()
    conexion.close()