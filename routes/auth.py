"""Rutas públicas y de autenticación (Módulo 1).

Responsabilidades del SRS:
- Página de inicio (landing page)
- RF01: Registro de usuarios
- RF02: Inicio de sesión con sesión activa
- RF04: Cierre de sesión seguro
"""

import bcrypt
from flask import Blueprint, redirect, render_template, request, session, url_for

from db import get_connection

auth_bp = Blueprint("auth", __name__)


def _redirigir_segun_rol(rol):
    """Devuelve la redirección al panel correspondiente al rol."""
    if rol == "instructor":
        return redirect(url_for("instructor.panel"))
    if rol == "aprendiz":
        return redirect(url_for("aprendiz.panel"))
    return redirect(url_for("auth.landing_page"))


@auth_bp.route("/")
@auth_bp.route("/inicio")
def landing_page():
    """Renderiza la página principal (landing page) de FormaTIC."""
    return render_template("landingpage.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Muestra el formulario de inicio de sesión y valida credenciales.

    - GET: si ya hay sesión activa redirige al panel; si no, muestra el login.
    - POST: valida el rol, consulta el usuario en MySQL, verifica estado y
      contraseña con bcrypt, guarda los datos en session y redirige al panel.
    """
    # Si ya inició sesión, evitar mostrar el formulario de login otra vez
    if request.method == "GET" and "user_id" in session:
        return _redirigir_segun_rol(session.get("rol"))

    if request.method == "POST":
        # 1. Obtener los datos enviados desde el formulario
        rol = request.form.get("rol", "").strip()
        documento = request.form.get("documento", "").strip()
        password = request.form.get("password", "")

        # 2. Validar que el rol corresponda a una tabla y columna ID permitidas
        tablas = {
            "instructor": ("instructores", "id_instructor"),
            "aprendiz": ("aprendices", "id_aprendiz"),
        }
        if rol not in tablas:
            return render_template("login.html", error="Rol no válido.")
        tabla, col_id = tablas[rol]

        # 3. Consultar el usuario en la base de datos según su documento
        conexion = get_connection()
        cursor = conexion.cursor(dictionary=True)
        try:
            cursor.execute(
                f"SELECT {col_id} AS id, nombre, apellido, contrasena, estado "
                f"FROM {tabla} WHERE n_documento = %s",
                (documento,),
            )
            usuario = cursor.fetchone()
        finally:
            cursor.close()
            conexion.close()

        # 4. Verificar que el usuario exista, esté activo y la contraseña coincida
        contrasena_valida = False
        if usuario and usuario["estado"] == "activo":
            try:
                contrasena_valida = bcrypt.checkpw(
                    password.encode("utf-8"),
                    usuario["contrasena"].encode("utf-8"),
                )
            except ValueError:
                contrasena_valida = False

        if contrasena_valida:
            # 5. Guardar datos básicos en la sesión y redirigir según el rol
            session.clear()
            session["user_id"] = usuario["id"]
            session["rol"] = rol
            session["nombre"] = usuario["nombre"]
            session["apellido"] = usuario["apellido"]
            return _redirigir_segun_rol(rol)

        return render_template(
            "login.html",
            error="Documento o contraseña incorrectos.",
        )

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    """Cierra la sesión actual limpiando los datos guardados y vuelve al login."""
    session.clear()
    return redirect(url_for("auth.login"))


@auth_bp.route("/registro")
def registro():
    """Ruta temporal para el registro de usuarios (RF01)."""
    return "pendiente: registro de usuarios"
