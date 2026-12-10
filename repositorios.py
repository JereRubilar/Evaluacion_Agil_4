import sqlite3
from datetime import date
import uuid

from conexion import obtener_conexion, encriptar_password
from modelos import Doctor, CitaMedica, Pago

HORAS = ["09:00", "10:00", "11:00", "12:00", "14:00", "15:00", "16:00", "17:00"]
VALOR_CONSULTA = 5000


class UsuarioRepositorio:

    @staticmethod
    def crear_paciente(nombre, apellido, email, telefono, password,
                       direccion="", fecha_nacimiento="", prevision="FONASA", rut=None):
        con = obtener_conexion()
        rut_limpio = rut.strip().upper() if rut else None
        try:
            cur = con.execute(
                """
                INSERT INTO usuarios (rut, nombre, apellido, email, telefono, password, rol, fecha_registro)
                VALUES (?, ?, ?, ?, ?, ?, 'paciente', ?)
                """,
                (
                    rut_limpio,
                    nombre.strip(),
                    apellido.strip(),
                    email.strip().lower(),
                    telefono.strip(),
                    encriptar_password(password),
                    date.today().isoformat(),
                ),
            )
            con.execute(
                """
                INSERT INTO pacientes (id_usuario, direccion, fecha_nacimiento, historial_medico, prevision)
                VALUES (?, ?, ?, '', ?)
                """,
                (cur.lastrowid, direccion.strip(), fecha_nacimiento.strip(), prevision.strip()),
            )
            con.commit()
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None
        finally:
            con.close()

    @staticmethod
    def obtener_por_email(email):
        con = obtener_conexion()
        fila = con.execute("SELECT * FROM usuarios WHERE email = ?", (email.strip().lower(),)).fetchone()
        con.close()
        return fila

    @staticmethod
    def obtener_paciente_por_rut(rut):
        con = obtener_conexion()
        fila = con.execute(
            """
            SELECT u.id, u.rut, u.nombre, u.apellido, u.email, u.telefono,
                   p.direccion, p.fecha_nacimiento, p.prevision
            FROM usuarios u
            JOIN pacientes p ON p.id_usuario = u.id
            WHERE u.rol = 'paciente' AND UPPER(u.rut) = ?
            """,
            (rut.strip().upper(),),
        ).fetchone()
        con.close()
        return dict(fila) if fila else None


class DoctorRepositorio:

    @staticmethod
    def listar():
        con = obtener_conexion()
        filas = con.execute(
            """
            SELECT u.*, d.especialidad
            FROM usuarios u
            JOIN doctores d ON d.id_usuario = u.id
            ORDER BY u.apellido, u.nombre
            """
        ).fetchall()
        con.close()
        return [
            Doctor(
                f["id"], f["nombre"], f["apellido"], f["email"], f["telefono"],
                f["fecha_registro"], f["especialidad"], rut=f["rut"]
            )
            for f in filas
        ]


class CitaRepositorio:
    _SELECT = (
        "SELECT c.*, p.nombre||' '||p.apellido AS paciente, d.nombre||' '||d.apellido AS doctor, "
        "dr.especialidad FROM citas c "
        "JOIN usuarios p ON p.id = c.id_paciente "
        "JOIN usuarios d ON d.id = c.id_doctor "
        "JOIN doctores dr ON dr.id_usuario = c.id_doctor "
    )

    @classmethod
    def _armar(cls, filas):
        con = obtener_conexion()
        citas = []
        for f in filas:
            cita = CitaMedica(
                f["id"], f["fecha"], f["hora"], f["estado"],
                id_paciente=f["id_paciente"], id_doctor=f["id_doctor"],
                paciente=f["paciente"], doctor=f["doctor"], especialidad=f["especialidad"],
                codigo_ticket=f["codigo_ticket"], motivo=f["motivo"] or "",
                motivo_cancelacion=f["motivo_cancelacion"] or "",
                recordatorio_enviado=f["recordatorio_enviado"],
            )
            p = con.execute("SELECT * FROM pagos WHERE id_cita = ?", (f["id"],)).fetchone()
            if p:
                cita.pago = Pago(p["id"], p["monto"], p["fecha"], p["metodo"], p["estado"], p["id_cita"])
            citas.append(cita)
        con.close()
        return citas

    @classmethod
    def crear(cls, id_paciente, id_doctor, fecha, hora, motivo=""):
        """Devuelve el id de la cita, o None si el horario ya está ocupado."""
        con = obtener_conexion()
        ticket = f"CES-{uuid.uuid4().hex[:7].upper()}"
        try:
            cur = con.execute(
                """
                INSERT INTO citas (codigo_ticket, fecha, hora, motivo, id_paciente, id_doctor)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (ticket, fecha, hora, motivo.strip(), id_paciente, id_doctor),
            )
            con.execute(
                "INSERT INTO pagos (monto, estado, id_cita) VALUES (?, 'pendiente', ?)",
                (VALOR_CONSULTA, cur.lastrowid),
            )
            con.commit()
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None
        finally:
            con.close()

    @classmethod
    def listar_por_paciente(cls, id_paciente):
        con = obtener_conexion()
        filas = con.execute(
            cls._SELECT + "WHERE c.id_paciente = ? ORDER BY c.fecha, c.hora",
            (id_paciente,),
        ).fetchall()
        con.close()
        return cls._armar(filas)

    @classmethod
    def listar_por_doctor(cls, id_doctor):
        con = obtener_conexion()
        filas = con.execute(
            cls._SELECT + "WHERE c.id_doctor = ? ORDER BY c.fecha, c.hora",
            (id_doctor,),
        ).fetchall()
        con.close()
        return cls._armar(filas)

    @classmethod
    def listar_todas(cls):
        con = obtener_conexion()
        filas = con.execute(cls._SELECT + "ORDER BY c.fecha, c.hora").fetchall()
        con.close()
        return cls._armar(filas)

    @classmethod
    def obtener(cls, id_cita):
        con = obtener_conexion()
        fila = con.execute(cls._SELECT + "WHERE c.id = ?", (id_cita,)).fetchone()
        con.close()
        return cls._armar([fila])[0] if fila else None

    @staticmethod
    def cambiar_estado(id_cita, estado, motivo_cancelacion=None):
        con = obtener_conexion()
        if motivo_cancelacion is not None:
            con.execute(
                "UPDATE citas SET estado = ?, motivo_cancelacion = ? WHERE id = ?",
                (estado, motivo_cancelacion.strip(), id_cita),
            )
        else:
            con.execute("UPDATE citas SET estado = ? WHERE id = ?", (estado, id_cita))
        con.commit()
        con.close()

    @staticmethod
    def reasignar(id_cita, nuevo_id_doctor, nueva_fecha, nueva_hora):
        """Reasigna doctor/fecha/hora si el nuevo bloque está libre; devuelve True o False."""
        con = obtener_conexion()
        try:
            con.execute(
                "UPDATE citas SET id_doctor = ?, fecha = ?, hora = ? WHERE id = ?",
                (nuevo_id_doctor, nueva_fecha, nueva_hora, id_cita),
            )
            con.commit()
            return True
        except sqlite3.IntegrityError:
            return False
        finally:
            con.close()

    @staticmethod
    def marcar_recordatorios_fecha(fecha_objetivo):
        con = obtener_conexion()
        cur = con.execute(
            """
            UPDATE citas
            SET recordatorio_enviado = 1
            WHERE fecha = ?
              AND estado != 'cancelada'
              AND recordatorio_enviado = 0
            """,
            (fecha_objetivo,),
        )
        con.commit()
        actualizadas = cur.rowcount
        con.close()
        return actualizadas


class PagoRepositorio:

    @staticmethod
    def pagar(id_cita, metodo):
        con = obtener_conexion()
        con.execute(
            "UPDATE pagos SET estado='pagado', metodo=?, fecha=? WHERE id_cita=?",
            (metodo, date.today().isoformat(), id_cita),
        )
        con.commit()
        con.close()