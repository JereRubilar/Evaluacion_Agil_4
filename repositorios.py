from datetime import datetime
import uuid

from conexion import encriptar_password, obtener_conexion
from modelos import *


class UsuarioRepositorio:
    def existe_por_rut_o_email(self, rut: str, email: str) -> bool:
        with obtener_conexion() as conexion:
            fila = conexion.execute(
                """
                SELECT id FROM usuario
                WHERE LOWER(rut) = LOWER(?) OR LOWER(email) = LOWER(?)
                """,
                (rut.strip(), email.strip()),
            ).fetchone()
            return fila is not None

    def autenticar(self, email: str, password: str) -> dict | None:
        pw_hash = encriptar_password(password)
        with obtener_conexion() as conexion:
            fila = conexion.execute(
                """
                SELECT id, rut, nombre, apellido, email, telefono, rol, fecha_registro
                FROM usuario
                WHERE LOWER(email) = LOWER(?) AND password_hash = ?
                """,
                (email.strip(), pw_hash),
            ).fetchone()
            return dict(fila) if fila else None

    def crear_recepcionista(
        self,
        rut: str,
        nombre: str,
        apellido: str,
        email: str,
        telefono: str,
        password: str,
        fecha_registro: str | None = None,
    ) -> int:
        if self.existe_por_rut_o_email(rut, email):
            raise ValueError("Ya existe un usuario registrado con ese RUT o correo.")

        fecha_reg = fecha_registro or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        pw_hash = encriptar_password(password)

        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cursor.execute(
                """
                INSERT INTO usuario (rut, nombre, apellido, email, telefono, password_hash, rol, fecha_registro)
                VALUES (?, ?, ?, ?, ?, ?, 'recepcionista', ?)
                """,
                (rut.strip(), nombre.strip(), apellido.strip(), email.strip(), telefono.strip(), pw_hash, fecha_reg),
            )
            return cursor.lastrowid

    def obtener_por_id(self, usuario_id: int) -> dict | None:
        with obtener_conexion() as conexion:
            fila = conexion.execute(
                """
                SELECT id, rut, nombre, apellido, email, telefono, rol, fecha_registro
                FROM usuario
                WHERE id = ?
                """,
                (usuario_id,),
            ).fetchone()
            return dict(fila) if fila else None

    def eliminar(self, usuario_id: int) -> bool:
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cursor.execute("DELETE FROM usuario WHERE id = ?", (usuario_id,))
            return cursor.rowcount > 0


class PacienteRepositorio:
    def __init__(self):
        self._usuario_repo = UsuarioRepositorio()

    def crear(
        self,
        rut: str,
        nombre: str,
        apellido: str,
        email: str,
        telefono: str,
        password: str,
        direccion: str,
        fecha_nacimiento: str,
        historial_medico: str = "",
        prevision: str = "FONASA",
        fecha_registro: str | None = None,
    ) -> Paciente:
        if self._usuario_repo.existe_por_rut_o_email(rut, email):
            raise ValueError("Ya existe un usuario registrado con ese RUT o correo.")

        fecha_reg = fecha_registro or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        pw_hash = encriptar_password(password)

        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cursor.execute(
                """
                INSERT INTO usuario (rut, nombre, apellido, email, telefono, password_hash, rol, fecha_registro)
                VALUES (?, ?, ?, ?, ?, ?, 'paciente', ?)
                """,
                (rut.strip(), nombre.strip(), apellido.strip(), email.strip(), telefono.strip(), pw_hash, fecha_reg),
            )
            usuario_id = cursor.lastrowid
            cursor.execute(
                """
                INSERT INTO paciente (usuario_id, direccion, fecha_nacimiento, historial_medico, prevision)
                VALUES (?, ?, ?, ?, ?)
                """,
                (usuario_id, direccion.strip(), fecha_nacimiento.strip(), historial_medico.strip(), prevision.strip()),
            )

        return Paciente(
            usuario_id,
            nombre.strip(),
            apellido.strip(),
            email.strip(),
            telefono.strip(),
            fecha_reg,
            direccion.strip(),
            fecha_nacimiento.strip(),
            historial_medico.strip(),
            prevision.strip(),
        )

    def obtener_por_id(self, paciente_id: int) -> Paciente | None:
        with obtener_conexion() as conexion:
            fila = conexion.execute(
                """
                SELECT u.id, u.nombre, u.apellido, u.email, u.telefono, u.fecha_registro,
                       p.direccion, p.fecha_nacimiento, p.historial_medico, p.prevision
                FROM usuario u
                JOIN paciente p ON u.id = p.usuario_id
                WHERE u.id = ?
                """,
                (paciente_id,),
            ).fetchone()
            if not fila:
                return None
            return Paciente(
                fila["id"],
                fila["nombre"],
                fila["apellido"],
                fila["email"],
                fila["telefono"],
                fila["fecha_registro"],
                fila["direccion"],
                fila["fecha_nacimiento"],
                fila["historial_medico"],
                fila["prevision"],
            )

    def obtener_por_rut(self, rut: str) -> dict | None:
        with obtener_conexion() as conexion:
            fila = conexion.execute(
                """
                SELECT u.id, u.rut, u.nombre, u.apellido, u.email, u.telefono, u.fecha_registro,
                       p.direccion, p.fecha_nacimiento, p.historial_medico, p.prevision
                FROM usuario u
                JOIN paciente p ON u.id = p.usuario_id
                WHERE LOWER(u.rut) = LOWER(?)
                """,
                (rut.strip(),),
            ).fetchone()
            return dict(fila) if fila else None

    def listar(self) -> list[dict]:
        with obtener_conexion() as conexion:
            filas = conexion.execute(
                """
                SELECT u.id, u.rut, u.nombre, u.apellido, u.email, u.telefono, u.fecha_registro,
                       p.direccion, p.fecha_nacimiento, p.historial_medico, p.prevision
                FROM usuario u
                JOIN paciente p ON u.id = p.usuario_id
                ORDER BY u.apellido, u.nombre
                """
            ).fetchall()
            return [dict(f) for f in filas]

    def actualizar_datos_clinicos(
        self,
        paciente_id: int,
        direccion: str,
        prevision: str,
        historial_medico: str,
    ) -> bool:
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cursor.execute(
                """
                UPDATE paciente
                SET direccion = ?, prevision = ?, historial_medico = ?
                WHERE usuario_id = ?
                """,
                (direccion.strip(), prevision.strip(), historial_medico.strip(), paciente_id),
            )
            return cursor.rowcount > 0

    def actualizar_contacto(self, paciente_id: int, telefono: str, email: str) -> bool:
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cursor.execute(
                """
                UPDATE usuario
                SET telefono = ?, email = ?
                WHERE id = ?
                """,
                (telefono.strip(), email.strip(), paciente_id),
            )
            return cursor.rowcount > 0

    def eliminar(self, paciente_id: int) -> bool:
        return self._usuario_repo.eliminar(paciente_id)


class DoctorRepositorio:
    def __init__(self):
        self._usuario_repo = UsuarioRepositorio()

    def crear(
        self,
        rut: str,
        nombre: str,
        apellido: str,
        email: str,
        telefono: str,
        password: str,
        especialidad: str,
        box_consulta: str = "",
        fecha_registro: str | None = None,
    ) -> Doctor:
        if self._usuario_repo.existe_por_rut_o_email(rut, email):
            raise ValueError("Ya existe un usuario registrado con ese RUT o correo.")

        fecha_reg = fecha_registro or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        pw_hash = encriptar_password(password)

        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cursor.execute(
                """
                INSERT INTO usuario (rut, nombre, apellido, email, telefono, password_hash, rol, fecha_registro)
                VALUES (?, ?, ?, ?, ?, ?, 'doctor', ?)
                """,
                (rut.strip(), nombre.strip(), apellido.strip(), email.strip(), telefono.strip(), pw_hash, fecha_reg),
            )
            usuario_id = cursor.lastrowid
            cursor.execute(
                """
                INSERT INTO doctor (usuario_id, especialidad, box_consulta)
                VALUES (?, ?, ?)
                """,
                (usuario_id, especialidad.strip(), box_consulta.strip()),
            )

        return Doctor(
            usuario_id,
            nombre.strip(),
            apellido.strip(),
            email.strip(),
            telefono.strip(),
            fecha_reg,
            especialidad.strip(),
        )

    def obtener_por_id(self, doctor_id: int) -> Doctor | None:
        with obtener_conexion() as conexion:
            fila = conexion.execute(
                """
                SELECT u.id, u.nombre, u.apellido, u.email, u.telefono, u.fecha_registro,
                       d.especialidad
                FROM usuario u
                JOIN doctor d ON u.id = d.usuario_id
                WHERE u.id = ?
                """,
                (doctor_id,),
            ).fetchone()
            if not fila:
                return None
            return Doctor(
                fila["id"],
                fila["nombre"],
                fila["apellido"],
                fila["email"],
                fila["telefono"],
                fila["fecha_registro"],
                fila["especialidad"],
            )

    def listar(self, especialidad: str | None = None) -> list[dict]:
        with obtener_conexion() as conexion:
            if especialidad:
                filas = conexion.execute(
                    """
                    SELECT u.id, u.rut, u.nombre, u.apellido, u.email, u.telefono,
                           d.especialidad, d.box_consulta
                    FROM usuario u
                    JOIN doctor d ON u.id = d.usuario_id
                    WHERE LOWER(d.especialidad) = LOWER(?)
                    ORDER BY u.apellido, u.nombre
                    """,
                    (especialidad.strip(),),
                ).fetchall()
            else:
                filas = conexion.execute(
                    """
                    SELECT u.id, u.rut, u.nombre, u.apellido, u.email, u.telefono,
                           d.especialidad, d.box_consulta
                    FROM usuario u
                    JOIN doctor d ON u.id = d.usuario_id
                    ORDER BY u.apellido, u.nombre
                    """
                ).fetchall()
            return [dict(f) for f in filas]

    def crear_bloque_disponibilidad(
        self,
        doctor_id: int,
        fecha: str,
        hora_inicio: str,
        hora_fin: str,
    ) -> int:
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cruce = cursor.execute(
                """
                SELECT id FROM disponibilidad_medica
                WHERE doctor_id = ?
                  AND fecha = ?
                  AND NOT (hora_fin <= ? OR hora_inicio >= ?)
                """,
                (doctor_id, fecha.strip(), hora_inicio.strip(), hora_fin.strip()),
            ).fetchone()
            if cruce:
                raise ValueError("El bloque horario se cruza con otro horario ya registrado.")

            cursor.execute(
                """
                INSERT INTO disponibilidad_medica (doctor_id, fecha, hora_inicio, hora_fin, disponible)
                VALUES (?, ?, ?, ?, 1)
                """,
                (doctor_id, fecha.strip(), hora_inicio.strip(), hora_fin.strip()),
            )
            return cursor.lastrowid

    def listar_disponibilidad(
        self,
        doctor_id: int | None = None,
        fecha: str | None = None,
        especialidad: str | None = None,
        solo_disponibles: bool = True,
    ) -> list[dict]:
        with obtener_conexion() as conexion:
            filas = conexion.execute(
                """
                SELECT dm.id, dm.doctor_id, dm.fecha, dm.hora_inicio, dm.hora_fin, dm.disponible,
                       u.nombre || ' ' || u.apellido AS nombre_doctor,
                       d.especialidad, d.box_consulta
                FROM disponibilidad_medica dm
                JOIN usuario u ON dm.doctor_id = u.id
                JOIN doctor d ON dm.doctor_id = d.usuario_id
                ORDER BY dm.fecha ASC, dm.hora_inicio ASC
                """
            ).fetchall()

        resultado = [dict(f) for f in filas]
        if solo_disponibles:
            resultado = [r for r in resultado if r["disponible"] == 1]
        if doctor_id is not None:
            resultado = [r for r in resultado if r["doctor_id"] == doctor_id]
        if fecha:
            resultado = [r for r in resultado if r["fecha"] == fecha.strip()]
        if especialidad:
            esp_lower = especialidad.strip().lower()
            resultado = [r for r in resultado if r["especialidad"].lower() == esp_lower]
        return resultado

    def eliminar(self, doctor_id: int) -> bool:
        return self._usuario_repo.eliminar(doctor_id)


class CitaMedicaRepositorio:
    def agendar_desde_bloque(
        self,
        paciente_id: int,
        disponibilidad_id: int,
        canal: str = "online",
        motivo: str = "",
    ) -> dict:
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            bloque = cursor.execute(
                """
                SELECT id, doctor_id, fecha, hora_inicio, disponible
                FROM disponibilidad_medica
                WHERE id = ?
                """,
                (disponibilidad_id,),
            ).fetchone()
            if not bloque:
                raise ValueError("El bloque horario no existe.")
            if bloque["disponible"] != 1:
                raise ValueError("El bloque horario ya no está disponible.")

            codigo_ticket = f"CES-{uuid.uuid4().hex[:8].upper()}"
            fecha_creacion = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            cursor.execute(
                """
                INSERT INTO cita_medica (
                    codigo_ticket, paciente_id, doctor_id, disponibilidad_id,
                    fecha, hora, canal, motivo, estado, fecha_creacion
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'agendada', ?)
                """,
                (
                    codigo_ticket,
                    paciente_id,
                    bloque["doctor_id"],
                    bloque["id"],
                    bloque["fecha"],
                    bloque["hora_inicio"],
                    canal,
                    motivo.strip(),
                    fecha_creacion,
                ),
            )
            cita_id = cursor.lastrowid
            cursor.execute(
                "UPDATE disponibilidad_medica SET disponible = 0 WHERE id = ?",
                (disponibilidad_id,),
            )

        cita = self.obtener_por_id(cita_id)
        return cita or {"id": cita_id, "codigo_ticket": codigo_ticket}

    def obtener_por_id(self, cita_id: int) -> dict | None:
        with obtener_conexion() as conexion:
            fila = conexion.execute(
                """
                SELECT c.id, c.codigo_ticket, c.paciente_id, c.doctor_id, c.disponibilidad_id,
                       c.fecha, c.hora, c.canal, c.motivo, c.motivo_cancelacion, c.estado,
                       c.recordatorio_enviado, c.fecha_creacion,
                       up.rut AS rut_paciente, up.nombre || ' ' || up.apellido AS nombre_paciente,
                       up.email AS email_paciente,
                       ud.nombre || ' ' || ud.apellido AS nombre_doctor,
                       d.especialidad, d.box_consulta
                FROM cita_medica c
                JOIN usuario up ON c.paciente_id = up.id
                JOIN usuario ud ON c.doctor_id = ud.id
                JOIN doctor d ON c.doctor_id = d.usuario_id
                WHERE c.id = ?
                """,
                (cita_id,),
            ).fetchone()
            return dict(fila) if fila else None

    def listar_por_paciente(self, paciente_id: int, solo_futuras_desde: str | None = None) -> list[dict]:
        with obtener_conexion() as conexion:
            if solo_futuras_desde:
                filas = conexion.execute(
                    """
                    SELECT c.id, c.codigo_ticket, c.paciente_id, c.doctor_id, c.fecha, c.hora,
                           c.canal, c.motivo, c.motivo_cancelacion, c.estado,
                           ud.nombre || ' ' || ud.apellido AS nombre_doctor,
                           d.especialidad, d.box_consulta
                    FROM cita_medica c
                    JOIN usuario ud ON c.doctor_id = ud.id
                    JOIN doctor d ON c.doctor_id = d.usuario_id
                    WHERE c.paciente_id = ? AND c.fecha >= ?
                    ORDER BY c.fecha ASC, c.hora ASC
                    """,
                    (paciente_id, solo_futuras_desde),
                ).fetchall()
            else:
                filas = conexion.execute(
                    """
                    SELECT c.id, c.codigo_ticket, c.paciente_id, c.doctor_id, c.fecha, c.hora,
                           c.canal, c.motivo, c.motivo_cancelacion, c.estado,
                           ud.nombre || ' ' || ud.apellido AS nombre_doctor,
                           d.especialidad, d.box_consulta
                    FROM cita_medica c
                    JOIN usuario ud ON c.doctor_id = ud.id
                    JOIN doctor d ON c.doctor_id = d.usuario_id
                    WHERE c.paciente_id = ?
                    ORDER BY c.fecha ASC, c.hora ASC
                    """,
                    (paciente_id,),
                ).fetchall()
            return [dict(f) for f in filas]

    def listar_por_doctor(self, doctor_id: int, fecha: str | None = None) -> list[dict]:
        with obtener_conexion() as conexion:
            if fecha:
                filas = conexion.execute(
                    """
                    SELECT c.id, c.codigo_ticket, c.paciente_id, c.doctor_id, c.fecha, c.hora,
                           c.canal, c.motivo, c.estado,
                           up.rut AS rut_paciente, up.nombre || ' ' || up.apellido AS nombre_paciente
                    FROM cita_medica c
                    JOIN usuario up ON c.paciente_id = up.id
                    WHERE c.doctor_id = ? AND c.fecha = ?
                    ORDER BY c.fecha ASC, c.hora ASC
                    """,
                    (doctor_id, fecha.strip()),
                ).fetchall()
            else:
                filas = conexion.execute(
                    """
                    SELECT c.id, c.codigo_ticket, c.paciente_id, c.doctor_id, c.fecha, c.hora,
                           c.canal, c.motivo, c.estado,
                           up.rut AS rut_paciente, up.nombre || ' ' || up.apellido AS nombre_paciente
                    FROM cita_medica c
                    JOIN usuario up ON c.paciente_id = up.id
                    WHERE c.doctor_id = ?
                    ORDER BY c.fecha ASC, c.hora ASC
                    """,
                    (doctor_id,),
                ).fetchall()
            return [dict(f) for f in filas]

    def actualizar_estado(self, cita_id: int, nuevo_estado: str) -> bool:
        if nuevo_estado not in ("agendada", "atendida", "no_asistio", "cancelada"):
            raise ValueError("Estado de cita no válido.")
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cursor.execute(
                "UPDATE cita_medica SET estado = ? WHERE id = ?",
                (nuevo_estado, cita_id),
            )
            return cursor.rowcount > 0

    def cancelar(self, cita_id: int, motivo_cancelacion: str) -> bool:
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cita = cursor.execute(
                "SELECT disponibilidad_id FROM cita_medica WHERE id = ?",
                (cita_id,),
            ).fetchone()
            if not cita:
                return False

            cursor.execute(
                """
                UPDATE cita_medica
                SET estado = 'cancelada', motivo_cancelacion = ?
                WHERE id = ?
                """,
                (motivo_cancelacion.strip(), cita_id),
            )
            if cita["disponibilidad_id"]:
                cursor.execute(
                    "UPDATE disponibilidad_medica SET disponible = 1 WHERE id = ?",
                    (cita["disponibilidad_id"],),
                )
            return cursor.rowcount > 0

    def reasignar_doctor(self, cita_id: int, nuevo_disponibilidad_id: int) -> bool:
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cita = cursor.execute(
                "SELECT id, disponibilidad_id, estado FROM cita_medica WHERE id = ?",
                (cita_id,),
            ).fetchone()
            if not cita or cita["estado"] == "cancelada":
                return False

            nuevo_bloque = cursor.execute(
                """
                SELECT id, doctor_id, fecha, hora_inicio, disponible
                FROM disponibilidad_medica
                WHERE id = ?
                """,
                (nuevo_disponibilidad_id,),
            ).fetchone()
            if not nuevo_bloque or nuevo_bloque["disponible"] != 1:
                raise ValueError("El bloque del doctor seleccionado no está disponible.")

            cursor.execute(
                """
                UPDATE cita_medica
                SET doctor_id = ?, disponibilidad_id = ?, fecha = ?, hora = ?
                WHERE id = ?
                """,
                (
                    nuevo_bloque["doctor_id"],
                    nuevo_bloque["id"],
                    nuevo_bloque["fecha"],
                    nuevo_bloque["hora_inicio"],
                    cita_id,
                ),
            )
            cursor.execute(
                "UPDATE disponibilidad_medica SET disponible = 0 WHERE id = ?",
                (nuevo_disponibilidad_id,),
            )
            if cita["disponibilidad_id"]:
                cursor.execute(
                    "UPDATE disponibilidad_medica SET disponible = 1 WHERE id = ?",
                    (cita["disponibilidad_id"],),
                )
            return cursor.rowcount > 0

    def listar_pendientes_recordatorio(self, fecha_objetivo: str) -> list[dict]:
        with obtener_conexion() as conexion:
            filas = conexion.execute(
                """
                SELECT c.id, c.codigo_ticket, c.fecha, c.hora, c.estado,
                       up.nombre || ' ' || up.apellido AS nombre_paciente, up.email AS email_paciente,
                       ud.nombre || ' ' || ud.apellido AS nombre_doctor, d.especialidad
                FROM cita_medica c
                JOIN usuario up ON c.paciente_id = up.id
                JOIN usuario ud ON c.doctor_id = ud.id
                JOIN doctor d ON c.doctor_id = d.usuario_id
                WHERE c.fecha = ?
                  AND c.estado != 'cancelada'
                  AND c.recordatorio_enviado = 0
                ORDER BY c.hora ASC
                """,
                (fecha_objetivo,),
            ).fetchall()
            return [dict(f) for f in filas]

    def marcar_recordatorio_enviado(self, cita_id: int) -> bool:
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cursor.execute(
                "UPDATE cita_medica SET recordatorio_enviado = 1 WHERE id = ?",
                (cita_id,),
            )
            return cursor.rowcount > 0

    def eliminar(self, cita_id: int) -> bool:
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cursor.execute("DELETE FROM cita_medica WHERE id = ?", (cita_id,))
            return cursor.rowcount > 0


class PagoRepositorio:
    def crear(
        self,
        cita_id: int,
        monto: int,
        fecha: str,
        metodo: str,
        estado: str = "pendiente",
    ) -> Pago:
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cursor.execute(
                """
                INSERT INTO pago (cita_id, monto, fecha, metodo, estado)
                VALUES (?, ?, ?, ?, ?)
                """,
                (cita_id, monto, fecha.strip(), metodo.strip(), estado.strip()),
            )
            pago_id = cursor.lastrowid
        return Pago(pago_id, monto, fecha.strip(), metodo.strip(), estado.strip())

    def obtener_por_id(self, pago_id: int) -> Pago | None:
        with obtener_conexion() as conexion:
            fila = conexion.execute(
                "SELECT id, monto, fecha, metodo, estado FROM pago WHERE id = ?",
                (pago_id,),
            ).fetchone()
            if not fila:
                return None
            return Pago(fila["id"], fila["monto"], fila["fecha"], fila["metodo"], fila["estado"])

    def listar_por_cita(self, cita_id: int) -> list[dict]:
        with obtener_conexion() as conexion:
            filas = conexion.execute(
                "SELECT id, cita_id, monto, fecha, metodo, estado FROM pago WHERE cita_id = ? ORDER BY fecha DESC",
                (cita_id,),
            ).fetchall()
            return [dict(f) for f in filas]

    def actualizar_estado(self, pago_id: int, nuevo_estado: str) -> bool:
        if nuevo_estado not in ("pendiente", "pagado", "anulado"):
            raise ValueError("Estado de pago no válido.")
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cursor.execute(
                "UPDATE pago SET estado = ? WHERE id = ?",
                (nuevo_estado, pago_id),
            )
            return cursor.rowcount > 0

    def eliminar(self, pago_id: int) -> bool:
        with obtener_conexion() as conexion:
            cursor = conexion.cursor()
            cursor.execute("DELETE FROM pago WHERE id = ?", (pago_id,))
            return cursor.rowcount > 0