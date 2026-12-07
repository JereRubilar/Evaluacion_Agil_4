from functools import wraps
import re
from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from conexion import encriptar_password, obtener_conexion
from repositorios import PacienteRepositorio

auth_bp = Blueprint("auth", __name__)
_paciente_repo = PacienteRepositorio()

_RUT_REGEX = re.compile(r"^\d{1,2}\.?\d{3}\.?\d{3}-?[\dkK]$")


def _validar_rut_basico(rut: str) -> bool:
    """Valida formato general del RUT y su dígito verificador."""
    limpio = rut.replace(".", "").replace("-", "").strip().upper()
    if len(limpio) < 2 or not _RUT_REGEX.match(rut.strip()):
        return False

    cuerpo, dv = limpio[:-1], limpio[-1]
    if not cuerpo.isdigit():
        return False

    suma = 0
    multiplicador = 2
    for digito in reversed(cuerpo):
        suma += int(digito) * multiplicador
        multiplicador = 2 if multiplicador == 7 else multiplicador + 1

    resto = 11 - (suma % 11)
    dv_calculado = "0" if resto == 11 else ("K" if resto == 10 else str(resto))
    return dv == dv_calculado


def _autenticar_usuario(identificador: str, password: str) -> dict | None:
    """Busca usuario por email o RUT y verifica su contraseña."""
    ident = identificador.strip()
    if not ident or not password:
        return None

    pw_hash = encriptar_password(password)
    with obtener_conexion() as conexion:
        fila = conexion.execute(
            """
            SELECT id, rut, nombre, apellido, email, telefono, rol, fecha_registro
            FROM usuario
            WHERE (LOWER(email) = LOWER(?) OR LOWER(rut) = LOWER(?))
              AND password_hash = ?
            """,
            (ident, ident, pw_hash),
        ).fetchone()
        return dict(fila) if fila else None


def _url_segura(url_destino: str | None) -> str | None:
    if url_destino and url_destino.startswith("/") and not url_destino.startswith("//"):
        return url_destino
    return None


def login_requerido(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if "usuario_id" not in session:
            flash("Debes iniciar sesión para continuar.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return vista(*args, **kwargs)

    return envoltura


def rol_requerido(*roles_permitidos):
    def decorador(vista):
        @wraps(vista)
        @login_requerido
        def envoltura(*args, **kwargs):
            rol_actual = session.get("rol")
            if rol_actual not in roles_permitidos:
                flash("No tienes permisos para acceder a esta sección.", "error")
                return redirect(url_for("dashboard"))
            return vista(*args, **kwargs)

        return envoltura

    return decorador


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if "usuario_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        identificador = request.form.get("identificador") or request.form.get("email") or ""
        password = request.form.get("password", "")
        siguiente = _url_segura(request.args.get("next") or request.form.get("next"))

        usuario = _autenticar_usuario(identificador, password)
        if not usuario:
            flash("Credenciales inválidas. Verifica tu correo/RUT y contraseña.", "error")
            return render_template("login.html", identificador=identificador.strip(), next=siguiente)

        session.clear()
        session["usuario_id"] = usuario["id"]
        session["rut"] = usuario["rut"]
        session["nombre"] = f"{usuario['nombre']} {usuario['apellido']}"
        session["rol"] = usuario["rol"]

        flash(f"Bienvenido/a, {session['nombre']}.", "success")
        return redirect(siguiente or url_for("dashboard"))

    return render_template("login.html", identificador="", next=_url_segura(request.args.get("next")))


@auth_bp.route("/registro", methods=["GET", "POST"])
def registro():
    if "usuario_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        datos = {
            "rut": request.form.get("rut", "").strip(),
            "nombre": request.form.get("nombre", "").strip(),
            "apellido": request.form.get("apellido", "").strip(),
            "email": request.form.get("email", "").strip(),
            "telefono": request.form.get("telefono", "").strip(),
            "direccion": request.form.get("direccion", "").strip(),
            "fecha_nacimiento": request.form.get("fecha_nacimiento", "").strip(),
            "prevision": request.form.get("prevision", "FONASA").strip() or "FONASA",
            "historial_medico": request.form.get("historial_medico", "").strip(),
        }
        password = request.form.get("password", "")
        password_confirmacion = request.form.get("password_confirmacion", "")

        obligatorios = [
            "rut",
            "nombre",
            "apellido",
            "email",
            "telefono",
            "direccion",
            "fecha_nacimiento",
        ]
        if any(not datos[campo] for campo in obligatorios) or not password:
            flash("Completa todos los campos obligatorios para registrarte.", "warning")
            return render_template("registro.html", form=datos)

        if not _validar_rut_basico(datos["rut"]):
            flash("El RUT ingresado no es válido.", "error")
            return render_template("registro.html", form=datos)

        if len(password) < 6:
            flash("La contraseña debe tener al menos 6 caracteres.", "warning")
            return render_template("registro.html", form=datos)

        if password != password_confirmacion:
            flash("Las contraseñas no coinciden.", "warning")
            return render_template("registro.html", form=datos)

        try:
            _paciente_repo.crear(
                rut=datos["rut"],
                nombre=datos["nombre"],
                apellido=datos["apellido"],
                email=datos["email"],
                telefono=datos["telefono"],
                password=password,
                direccion=datos["direccion"],
                fecha_nacimiento=datos["fecha_nacimiento"],
                historial_medico=datos["historial_medico"],
                prevision=datos["prevision"],
            )
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template("registro.html", form=datos)

        flash("Registro completado. Ya puedes iniciar sesión.", "success")
        return redirect(url_for("auth.login"))

    return render_template("registro.html", form={"prevision": "FONASA"})


@auth_bp.route("/logout")
@login_requerido
def logout():
    session.clear()
    flash("Sesión cerrada correctamente.", "info")
    return redirect(url_for("auth.login"))