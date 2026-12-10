from functools import wraps
import re
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from conexion import obtener_conexion
from repositorios import UsuarioRepositorio

auth_bp = Blueprint("auth", __name__)

_RUT_RE = re.compile(r"^\d{1,2}\.?\d{3}\.?\d{3}-?[\dkK]$")


def validar_rut(rut: str) -> bool:
    limpio = rut.replace(".", "").replace("-", "").strip().upper()
    if len(limpio) < 2 or not _RUT_RE.match(rut.strip()):
        return False
    cuerpo, dv = limpio[:-1], limpio[-1]
    if not cuerpo.isdigit():
        return False
    suma, mult = 0, 2
    for ch in reversed(cuerpo):
        suma += int(ch) * mult
        mult = 2 if mult == 7 else mult + 1
    resto = 11 - (suma % 11)
    dv_ok = "0" if resto == 11 else ("K" if resto == 10 else str(resto))
    return dv == dv_ok


def login_requerido(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if "usuario_id" not in session:
            flash("Debes iniciar sesión para continuar.", "warning")
            return redirect(url_for("auth.login"))
        return vista(*args, **kwargs)
    return envoltura


def rol_requerido(*roles_permitidos):
    def decorador(vista):
        @wraps(vista)
        @login_requerido
        def envoltura(*args, **kwargs):
            if session.get("rol") not in roles_permitidos:
                flash("No tienes permisos para acceder a esta sección.", "error")
                return redirect(url_for("dashboard"))
            return vista(*args, **kwargs)
        return envoltura
    return decorador


def _buscar_usuario_login(identificador: str):
    ident = identificador.strip()
    if "@" in ident:
        return UsuarioRepositorio.obtener_por_email(ident)
    con = obtener_conexion()
    fila = con.execute("SELECT * FROM usuarios WHERE UPPER(rut) = ?", (ident.upper(),)).fetchone()
    con.close()
    return fila


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        ident = (request.form.get("email") or request.form.get("identificador") or "").strip()
        usuario = _buscar_usuario_login(ident)
        if usuario and check_password_hash(usuario["password"], request.form["password"]):
            session.clear()
            session.update(usuario_id=usuario["id"], rol=usuario["rol"], nombre=usuario["nombre"])
            return redirect(url_for("dashboard"))
        flash("Correo/RUT o contraseña incorrectos.", "error")
    return render_template("login.html")


@auth_bp.route("/registro", methods=["GET", "POST"])
def registro():
    if request.method == "POST":
        f = request.form
        rut = (f.get("rut") or "").strip()
        if rut and not validar_rut(rut):
            flash("El RUT ingresado no es válido.", "error")
        elif len(f["password"]) < 6:
            flash("La contraseña debe tener al menos 6 caracteres.", "error")
        elif UsuarioRepositorio.crear_paciente(
            f["nombre"],
            f["apellido"],
            f["email"],
            f.get("telefono", ""),
            f["password"],
            f.get("direccion", ""),
            f.get("fecha_nacimiento", ""),
            f.get("prevision", "FONASA"),
            rut=rut or None,
        ):
            flash("Cuenta creada. Ya puedes iniciar sesión.", "info")
            return redirect(url_for("auth.login"))
        else:
            flash("Ese correo o RUT ya está registrado.", "error")
    return render_template("registro.html")


@auth_bp.route("/logout")
@login_requerido
def logout():
    session.clear()
    flash("Sesión cerrada correctamente.", "info")
    return redirect(url_for("auth.login"))