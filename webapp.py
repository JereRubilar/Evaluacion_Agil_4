from datetime import datetime, timedelta
import os
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from auth import _validar_rut_basico, auth_bp, login_requerido, rol_requerido
from conexion import inicializar_base_datos, obtener_conexion
from modelos import *
from repositorios import (
    CitaMedicaRepositorio,
    DoctorRepositorio,
    PacienteRepositorio,
    PagoRepositorio,
    UsuarioRepositorio,
)

_usuario_repo = UsuarioRepositorio()
_paciente_repo = PacienteRepositorio()
_doctor_repo = DoctorRepositorio()
_cita_repo = CitaMedicaRepositorio()
_pago_repo = PagoRepositorio()


def _cargar_datos_demo() -> None:
    with obtener_conexion() as conexion:
        total = conexion.execute("SELECT COUNT(*) AS total FROM usuario").fetchone()["total"]
        if total > 0:
            return

    _usuario_repo.crear_recepcionista(
        rut="12.345.678-5",
        nombre="Camila",
        apellido="Rojas",
        email="recepcion@cesfamanimas.cl",
        telefono="+56911112222",
        password="password123",
    )

    doc1 = _doctor_repo.crear(
        rut="15.432.198-K",
        nombre="Andrés",
        apellido="Mendoza",
        email="amendoza@cesfamanimas.cl",
        telefono="+56922223333",
        password="password123",
        especialidad="Medicina General",
        box_consulta="Box 02",
    )
    doc2 = _doctor_repo.crear(
        rut="16.789.123-4",
        nombre="Valentina",
        apellido="Soto",
        email="vsoto@cesfamanimas.cl",
        telefono="+56933334444",
        password="password123",
        especialidad="Odontología",
        box_consulta="Box 05",
    )

    _paciente_repo.crear(
        rut="18.234.567-9",
        nombre="Sofía",
        apellido="Navarro",
        email="sofia.navarro@ejemplo.cl",
        telefono="+56944445555",
        password="password123",
        direccion="Av. Pedro Montt 410, Valdivia",
        fecha_nacimiento="1995-04-18",
        historial_medico="Control preventivo anual.",
        prevision="FONASA",
    )

    manana = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    _doctor_repo.crear_bloque_disponibilidad(doc1.id, manana, "09:00", "09:30")
    _doctor_repo.crear_bloque_disponibilidad(doc1.id, manana, "09:30", "10:00")
    _doctor_repo.crear_bloque_disponibilidad(doc2.id, manana, "10:30", "11:00")


def crear_app() -> Flask:
    app = Flask(__name__)
    app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-cesfam-las-animas")

    inicializar_base_datos()
    if os.getenv("SEED_DEMO_DATA", "true").strip().lower() in ("1", "true", "yes"):
        _cargar_datos_demo()

    app.register_blueprint(auth_bp)

    @app.route("/")
    def index():
        if "usuario_id" in session:
            return redirect(url_for("dashboard"))
        return redirect(url_for("auth.login"))

    @app.route("/dashboard")
    @login_requerido
    def dashboard():
        rol = session.get("rol")
        if rol == "paciente":
            return redirect(url_for("portal_paciente"))
        if rol == "doctor":
            return redirect(url_for("portal_doctor"))
        if rol == "recepcionista":
            return redirect(url_for("portal_recepcion"))
        flash("Rol no reconocido.", "warning")
        return redirect(url_for("auth.logout"))

    @app.route("/paciente", methods=["GET", "POST"])
    @rol_requerido("paciente")
    def portal_paciente():
        paciente_id = session["usuario_id"]

        if request.method == "POST":
            disponibilidad_raw = request.form.get("disponibilidad_id", "").strip()
            motivo = request.form.get("motivo", "").strip()
            if not disponibilidad_raw.isdigit():
                flash("Selecciona un bloque horario válido.", "warning")
                return redirect(url_for("portal_paciente"))

            try:
                cita = _cita_repo.agendar_desde_bloque(
                    paciente_id=paciente_id,
                    disponibilidad_id=int(disponibilidad_raw),
                    canal="online",
                    motivo=motivo,
                )
                flash(
                    f"Cita agendada. Tu código de ticket es: {cita.get('codigo_ticket')}",
                    "success",
                )
            except ValueError as exc:
                flash(str(exc), "error")
            return redirect(url_for("portal_paciente"))

        especialidad = request.args.get("especialidad", "").strip() or None
        fecha = request.args.get("fecha", "").strip() or None
        hoy = datetime.now().strftime("%Y-%m-%d")

        bloques_disponibles = _doctor_repo.listar_disponibilidad(
            fecha=fecha,
            especialidad=especialidad,
            solo_disponibles=True,
        )
        citas_futuras = _cita_repo.listar_por_paciente(paciente_id, solo_futuras_desde=hoy)
        historial_citas = _cita_repo.listar_por_paciente(paciente_id)
        doctores = _doctor_repo.listar()
        especialidades = sorted({d["especialidad"] for d in doctores if d.get("especialidad")})

        return render_template(
            "paciente_dashboard.html",
            bloques_disponibles=bloques_disponibles,
            citas_futuras=citas_futuras,
            historial_citas=historial_citas,
            especialidades=especialidades,
            filtro_especialidad=especialidad or "",
            filtro_fecha=fecha or "",
        )

    @app.route("/doctor", methods=["GET", "POST"])
    @rol_requerido("doctor")
    def portal_doctor():
        doctor_id = session["usuario_id"]

        if request.method == "POST":
            accion = request.form.get("accion", "").strip()

            if accion == "crear_bloque":
                fecha = request.form.get("fecha", "").strip()
                hora_inicio = request.form.get("hora_inicio", "").strip()
                hora_fin = request.form.get("hora_fin", "").strip()

                if not fecha or not hora_inicio or not hora_fin:
                    flash("Completa fecha, hora de inicio y hora de término.", "warning")
                elif hora_fin <= hora_inicio:
                    flash("La hora de término debe ser posterior a la hora de inicio.", "warning")
                else:
                    try:
                        _doctor_repo.crear_bloque_disponibilidad(
                            doctor_id=doctor_id,
                            fecha=fecha,
                            hora_inicio=hora_inicio,
                            hora_fin=hora_fin,
                        )
                        flash("Bloque de disponibilidad agregado correctamente.", "success")
                    except ValueError as exc:
                        flash(str(exc), "error")

            elif accion == "actualizar_estado":
                cita_raw = request.form.get("cita_id", "").strip()
                nuevo_estado = request.form.get("estado", "").strip()
                if cita_raw.isdigit():
                    try:
                        actualizada = _cita_repo.actualizar_estado(int(cita_raw), nuevo_estado)
                        if actualizada:
                            flash("Estado de la cita actualizado.", "success")
                        else:
                            flash("No se encontró la cita indicada.", "warning")
                    except ValueError as exc:
                        flash(str(exc), "error")

            return redirect(url_for("portal_doctor"))

        fecha_filtro = request.args.get("fecha", "").strip() or None
        citas = _cita_repo.listar_por_doctor(doctor_id, fecha=fecha_filtro)
        bloques = _doctor_repo.listar_disponibilidad(
            doctor_id=doctor_id,
            fecha=fecha_filtro,
            solo_disponibles=False,
        )

        return render_template(
            "doctor_dashboard.html",
            citas=citas,
            bloques=bloques,
            filtro_fecha=fecha_filtro or "",
        )

    @app.route("/recepcion", methods=["GET", "POST"])
    @rol_requerido("recepcionista")
    def portal_recepcion():
        paciente_buscado = None
        rut_busqueda = request.args.get("rut", "").strip() or request.form.get("rut_busqueda", "").strip()

        if rut_busqueda:
            paciente_buscado = _paciente_repo.obtener_por_rut(rut_busqueda)
            if not paciente_buscado and request.method == "GET" and "rut" in request.args:
                flash("No se encontró ningún paciente con ese RUT.", "warning")

        if request.method == "POST":
            accion = request.form.get("accion", "").strip()

            if accion == "buscar_paciente":
                if not paciente_buscado:
                    flash("No se encontró ningún paciente con el RUT ingresado.", "warning")
                return redirect(url_for("portal_recepcion", rut=rut_busqueda))

            if accion == "agendar_presencial":
                paciente_raw = request.form.get("paciente_id", "").strip()
                bloque_raw = request.form.get("disponibilidad_id", "").strip()
                canal = request.form.get("canal", "presencial").strip()
                if canal not in ("presencial", "telefonica", "online"):
                    canal = "presencial"
                motivo = request.form.get("motivo", "").strip()

                if not paciente_raw.isdigit() or not bloque_raw.isdigit():
                    flash("Selecciona un paciente y un bloque horario válido.", "warning")
                else:
                    try:
                        cita = _cita_repo.agendar_desde_bloque(
                            paciente_id=int(paciente_raw),
                            disponibilidad_id=int(bloque_raw),
                            canal=canal,
                            motivo=motivo,
                        )
                        flash(
                            f"Cita registrada ({canal}). Ticket: {cita.get('codigo_ticket')}",
                            "success",
                        )
                    except ValueError as exc:
                        flash(str(exc), "error")
                return redirect(url_for("portal_recepcion", rut=rut_busqueda))

            if accion == "cancelar_cita":
                cita_raw = request.form.get("cita_id", "").strip()
                motivo_cancelacion = request.form.get("motivo_cancelacion", "").strip()
                if not cita_raw.isdigit() or not motivo_cancelacion:
                    flash("Indica el motivo de cancelación para liberar el horario.", "warning")
                else:
                    if _cita_repo.cancelar(int(cita_raw), motivo_cancelacion):
                        flash("Cita cancelada y bloque horario liberado.", "success")
                    else:
                        flash("No se pudo cancelar la cita.", "error")
                return redirect(url_for("portal_recepcion", rut=rut_busqueda))

            if accion == "reasignar_doctor":
                cita_raw = request.form.get("cita_id", "").strip()
                nuevo_bloque_raw = request.form.get("nuevo_disponibilidad_id", "").strip()
                if not cita_raw.isdigit() or not nuevo_bloque_raw.isdigit():
                    flash("Selecciona una cita y un nuevo bloque disponible.", "warning")
                else:
                    try:
                        if _cita_repo.reasignar_doctor(int(cita_raw), int(nuevo_bloque_raw)):
                            flash("Cita reasignada correctamente.", "success")
                        else:
                            flash("La cita no existe o está cancelada.", "warning")
                    except ValueError as exc:
                        flash(str(exc), "error")
                return redirect(url_for("portal_recepcion", rut=rut_busqueda))

            if accion == "enviar_recordatorios":
                fecha_objetivo = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
                pendientes = _cita_repo.listar_pendientes_recordatorio(fecha_objetivo)
                enviados = 0
                for cita in pendientes:
                    if _cita_repo.marcar_recordatorio_enviado(cita["id"]):
                        enviados += 1
                flash(
                    f"Recordatorios procesados para {fecha_objetivo}: {enviados} enviados.",
                    "info",
                )
                return redirect(url_for("portal_recepcion", rut=rut_busqueda))

        fecha_agenda = request.args.get("fecha", "").strip() or None
        hoy = datetime.now().strftime("%Y-%m-%d")
        citas_activas = _cita_repo.listar_por_paciente(paciente_buscado["id"]) if paciente_buscado else []
        bloques_disponibles = _doctor_repo.listar_disponibilidad(solo_disponibles=True)

        with obtener_conexion() as conexion:
            if fecha_agenda:
                filas = conexion.execute(
                    """
                    SELECT c.id, c.codigo_ticket, c.paciente_id, c.doctor_id, c.fecha, c.hora,
                           c.canal, c.motivo, c.motivo_cancelacion, c.estado, c.recordatorio_enviado,
                           up.rut AS rut_paciente, up.nombre || ' ' || up.apellido AS nombre_paciente,
                           ud.nombre || ' ' || ud.apellido AS nombre_doctor, d.especialidad
                    FROM cita_medica c
                    JOIN usuario up ON c.paciente_id = up.id
                    JOIN usuario ud ON c.doctor_id = ud.id
                    JOIN doctor d ON c.doctor_id = d.usuario_id
                    WHERE c.fecha = ?
                    ORDER BY c.fecha ASC, c.hora ASC
                    """,
                    (fecha_agenda,),
                ).fetchall()
            else:
                filas = conexion.execute(
                    """
                    SELECT c.id, c.codigo_ticket, c.paciente_id, c.doctor_id, c.fecha, c.hora,
                           c.canal, c.motivo, c.motivo_cancelacion, c.estado, c.recordatorio_enviado,
                           up.rut AS rut_paciente, up.nombre || ' ' || up.apellido AS nombre_paciente,
                           ud.nombre || ' ' || ud.apellido AS nombre_doctor, d.especialidad
                    FROM cita_medica c
                    JOIN usuario up ON c.paciente_id = up.id
                    JOIN usuario ud ON c.doctor_id = ud.id
                    JOIN doctor d ON c.doctor_id = d.usuario_id
                    WHERE c.fecha >= ?
                    ORDER BY c.fecha ASC, c.hora ASC
                    """,
                    (hoy,),
                ).fetchall()
            todas_citas = [dict(f) for f in filas]

        return render_template(
            "recepcion_dashboard.html",
            rut_busqueda=rut_busqueda,
            paciente=paciente_buscado,
            citas_paciente=citas_activas,
            bloques_disponibles=bloques_disponibles,
            citas_agenda=todas_citas,
            filtro_fecha=fecha_agenda or "",
        )

    return app


if __name__ == "__main__":
    app = crear_app()
    modo_debug = os.getenv("FLASK_DEBUG", "false").strip().lower() in ("1", "true", "yes")
    app.run(host="127.0.0.1", port=5000, debug=modo_debug)