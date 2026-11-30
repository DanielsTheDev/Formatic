"""Rutas públicas y de autenticación (Módulo 1).

Responsabilidades del SRS:
- Página de inicio (landing page)
- RF01: Registro de usuarios
- RF02: Inicio de sesión
- RF04: Cierre de sesión
"""

import bcrypt
from flask import Blueprint, redirect, render_template, request, url_for

from db import get_connection

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
@auth_bp.route("/inicio")
def landing_page():
    """Renderiza la página principal (landing page) de FormaTIC."""
    return render_template("landingpage.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Muestra el formulario de inicio de sesión y valida credenciales.

    - GET: renderiza la vista de login.
    - POST: valida el rol seleccionado, busca el usuario por número de
      documento en la tabla correspondiente y verifica estado y contraseña.
    """
    if request.method == "POST":
        # 1. Obtener los datos enviados desde el formulario
        rol = request.form["rol"]
        documento = request.form["documento"]
        password = request.form["password"]

        # 2. Validar que el rol corresponda a una tabla permitida
        tablas = {"instructor": "instructores", "aprendiz": "aprendices"}
        if rol not in tablas:
            return render_template("login.html", error="Rol no válido.")
        tabla = tablas[rol]

        # 3. Consultar el usuario en la base de datos según su documento
        conexion = get_connection()
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            f"SELECT nombre, contrasena, estado FROM {tabla} WHERE n_documento = %s",
            (documento,),
        )
        usuario = cursor.fetchone()
        cursor.close()
        conexion.close()

        # 4. Verificar que el usuario exista, esté activo y la contraseña coincida
        if (
            usuario
            and usuario["estado"] == "activo"
            and bcrypt.checkpw(
                password.encode("utf-8"),
                usuario["contrasena"].encode("utf-8"),
            )
        ):
            return "correcto: " + usuario["nombre"]

        return render_template(
            "login.html",
            error="Documento o contraseña incorrectos.",
        )

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    """Redirige temporalmente al login (pendiente cierre de sesión real)."""
    return redirect(url_for("auth.login"))


@auth_bp.route("/registro")
def registro():
    """Ruta temporal para el registro de usuarios (RF01)."""
    return "pendiente: registro de usuarios"
