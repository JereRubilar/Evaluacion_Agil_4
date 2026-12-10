from datetime import datetime, date, timedelta
import os

from flask import Flask, flash, redirect, render_template, request, session, url_for

from auth import auth_bp, login_requerido, rol_requerido
from conexion import inicializar_base_datos
from repositorios import (
    CitaRepositorio,
    DoctorRepositorio,
    PagoRepositorio,
    UsuarioRepositorio,
    HORAS,
    VALOR_CONSULTA,
)


def crear_app():
    app = Flask(__name__)
    app.secret_key = os.getenv("SECRET_KEY", "cambia-esto-en-produccion")
    app.register_blueprint(auth_bp)
    inicializar_base_datos()

    @app.route("/")
    def inicio():
        return redirect(url_for("dashboard"))

    @app.route("/dashboard")
    @login_requerido
    def dashboard():
        if session["rol"] == "recepcionista":
            return redirect(url_for("recepcion"))
        if session["rol"] == "doctor":
            citas = CitaRepositorio.listar_por_doctor(session["usuario_id"])
        else:
            citas = CitaRepositorio.listar_por_paciente(session["usuario_id"])
        return render_template("dashboard.html", citas=citas)

    @app.route("/citas/nueva", methods=["GET", "POST"])
    @rol_requerido("paciente")
    def nueva_cita():
        if request.method == "POST":
            id_doctor = int(request.form["doctor"])
            fecha = request.form["fecha"]
            hora = request.form["hora"]
            motivo = request.form.get("motivo", "")
            if hora not in HORAS or datetime.strptime(fecha, "%Y-%m-%d").date() < date.today():
                flash("Elige una fecha futura y un horario válido.", "error")
            elif CitaRepositorio.crear(session["usuario_id"], id_doctor, fecha, hora, motivo=motivo):
                flash("Cita agendada. Queda pendiente de confirmación por el doctor.", "info")
                return redirect(url_for("dashboard"))
            else:
                flash("Ese horario ya está ocupado, elige otro.", "error")
        return render_template(
            "nueva_cita.html",
            doctores=DoctorRepositorio.listar(),
            horas=HORAS,
            hoy=date.today().isoformat(),
        )

    def _cita_permitida(id_cita):
        cita = CitaRepositorio.obtener(id_cita)
        if not cita:
            return None
        if session["rol"] == "recepcionista":
            return cita
        campo = "id_doctor" if session["rol"] == "doctor" else "id_paciente"
        return cita if getattr(cita, campo) == session["usuario_id"] else None

    @app.route("/citas/<int:id_cita>/<accion>", methods=["POST"])
    @login_requerido
    def accion_cita(id_cita, accion):
        cita = _cita_permitida(id_cita)
        if not cita:
            flash("Cita no encontrada.", "error")
        elif accion == "cancelar" and cita.estado in ("pendiente", "confirmada"):
            motivo = request.form.get("motivo_cancelacion", "Cancelada en sistema")
            CitaRepositorio.cambiar_estado(id_cita, "cancelada", motivo_cancelacion=motivo)
            flash("Cita cancelada y horario liberado.", "info")
        elif accion in ("confirmar", "atender") and session["rol"] in ("doctor", "recepcionista"):
            nuevo = {"confirmar": "confirmada", "atender": "atendida"}[accion]
            CitaRepositorio.cambiar_estado(id_cita, nuevo)
            flash(f"Cita {nuevo}.", "info")
        elif accion == "pagar" and session["rol"] == "paciente" and cita.pago and cita.pago.estado == "pendiente":
            PagoRepositorio.pagar(id_cita, request.form.get("metodo", "Tarjeta"))
            flash(f"Pago de ${VALOR_CONSULTA:,} registrado.".replace(",", "."), "info")
        else:
            flash("Acción no permitida.", "error")

        if session["rol"] == "recepcionista":
            return redirect(url_for("recepcion"))
        return redirect(url_for("dashboard"))

    @app.route("/recepcion", methods=["GET", "POST"])
    @rol_requerido("recepcionista")
    def recepcion():
        rut = (request.args.get("rut") or request.form.get("rut") or "").strip()
        paciente = UsuarioRepositorio.obtener_paciente_por_rut(rut) if rut else None

        if request.method == "POST":
            accion = request.form.get("accion", "")
            if accion == "buscar":
                if not paciente:
                    flash("No se encontró un paciente con ese RUT.", "warning")
                return redirect(url_for("recepcion", rut=rut))

            if accion == "agendar":
                pac_id = int(request.form["id_paciente"])
                doc_id = int(request.form["doctor"])
                fecha = request.form["fecha"]
                hora = request.form["hora"]
                motivo = request.form.get("motivo", "Reserva presencial/telefónica")
                if hora not in HORAS or datetime.strptime(fecha, "%Y-%m-%d").date() < date.today():
                    flash("Elige una fecha futura y un horario válido.", "error")
                elif CitaRepositorio.crear(pac_id, doc_id, fecha, hora, motivo=motivo):
                    flash("Cita registrada correctamente.", "info")
                else:
                    flash("Ese horario ya está ocupado para el doctor seleccionado.", "error")
                return redirect(url_for("recepcion", rut=rut))

            if accion == "reasignar":
                id_cita = int(request.form["id_cita"])
                nuevo_doc = int(request.form["nuevo_doctor"])
                nueva_fecha = request.form["nueva_fecha"]
                nueva_hora = request.form["nueva_hora"]
                if nueva_hora not in HORAS or datetime.strptime(nueva_fecha, "%Y-%m-%d").date() < date.today():
                    flash("Elige una fecha futura y hora válida para reasignar.", "error")
                elif CitaRepositorio.reasignar(id_cita, nuevo_doc, nueva_fecha, nueva_hora):
                    flash("Cita reasignada correctamente.", "info")
                else:
                    flash("No se pudo reasignar: el nuevo horario ya está ocupado.", "error")
                return redirect(url_for("recepcion", rut=rut))

            if accion == "recordatorios":
                manana = (date.today() + timedelta(days=1)).isoformat()
                enviados = CitaRepositorio.marcar_recordatorios_fecha(manana)
                flash(f"Recordatorios procesados para {manana}: {enviados} enviados.", "info")
                return redirect(url_for("recepcion", rut=rut))

        return render_template(
            "recepcion.html",
            rut=rut,
            paciente=paciente,
            citas=CitaRepositorio.listar_todas(),
            doctores=DoctorRepositorio.listar(),
            horas=HORAS,
            hoy=date.today().isoformat(),
        )

    return app


if __name__ == "__main__":
    app = crear_app()
    modo_debug = os.getenv("FLASK_DEBUG", "false").strip().lower() in ("1", "true", "yes")
    app.run(host="127.0.0.1", port=5000, debug=modo_debug)