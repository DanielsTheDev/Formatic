"""Rutas públicas y de autenticación (Módulo 1).

Responsabilidades del SRS:
- Página de inicio (landing page)
- RF01: Registro de usuarios
- RF02: Inicio de sesión con sesión activa
- RF04: Cierre de sesión seguro
"""

import re

import bcrypt
import mysql.connector
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from db import get_connection
from routes.guards import login_requerido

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


EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MENSAJE_DUPLICADO = "El número de documento o el correo electrónico ya están registrados."


def _obtener_fichas_activas():
    """Devuelve las fichas activas disponibles para el registro de aprendices."""
    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id_ficha, codigo_ficha, programa, jornada "
            "FROM fichas WHERE estado = 'activa' "
            "ORDER BY codigo_ficha ASC"
        )
        return cursor.fetchall()
    finally:
        cursor.close()
        conexion.close()


@auth_bp.route("/registro", methods=["GET", "POST"])
def registro():
    """Registra una nueva cuenta de aprendiz (RF01).

    Solo permite crear aprendices (el rol queda fijo en 'aprendiz' en servidor,
    ignorando cualquier campo 'rol' enviado en el formulario).
    """
    if request.method == "GET" and "user_id" in session:
        return _redirigir_segun_rol(session.get("rol"))

    fichas = _obtener_fichas_activas()

    if request.method == "POST":
        # Rol fijo en servidor: ignoramos cualquier "rol" que llegue en el formulario
        documento = request.form.get("documento", "").strip()
        nombre = request.form.get("nombre", "").strip()
        apellido = request.form.get("apellido", "").strip()
        correo = request.form.get("correo", "").strip().lower()
        id_ficha_str = request.form.get("id_ficha", "").strip()
        password = request.form.get("password", "")
        confirmar_password = request.form.get("confirmar_password", "")

        datos = {
            "documento": documento,
            "nombre": nombre,
            "apellido": apellido,
            "correo": correo,
            "id_ficha": id_ficha_str,
        }

        ids_fichas_validas = {str(f["id_ficha"]) for f in fichas}
        id_ficha = int(id_ficha_str) if id_ficha_str in ids_fichas_validas else None

        error = None
        if not all([documento, nombre, apellido, correo, password, confirmar_password]):
            error = "Todos los campos son obligatorios."
        elif fichas and id_ficha is None:
            error = "Selecciona una ficha de formación válida."
        elif not re.fullmatch(r"\d{6,12}", documento):
            error = "El número de documento debe tener entre 6 y 12 dígitos."
        elif len(nombre) > 140 or len(apellido) > 140:
            error = "El nombre y el apellido no pueden superar 140 caracteres."
        elif len(correo) > 200 or not EMAIL_REGEX.match(correo):
            error = "Ingresa un correo electrónico válido."
        elif len(password) < 8 or len(password) > 72 or len(password.encode("utf-8")) > 72:
            error = "La contraseña debe tener entre 8 y 72 caracteres."
        elif password != confirmar_password:
            error = "Las contraseñas no coinciden."

        if error:
            return render_template("registro.html", datos=datos, fichas=fichas, error=error)

        conexion = get_connection()
        cursor = conexion.cursor()
        try:
            # Verificar que el documento no exista en aprendices y que el correo
            # no exista en aprendices, instructores ni administradores
            cursor.execute(
                "SELECT 1 FROM aprendices WHERE n_documento = %s "
                "UNION "
                "SELECT 1 FROM aprendices WHERE LOWER(correo) = %s "
                "UNION "
                "SELECT 1 FROM instructores WHERE LOWER(correo) = %s "
                "UNION "
                "SELECT 1 FROM administradores WHERE LOWER(correo) = %s "
                "LIMIT 1",
                (documento, correo, correo, correo),
            )
            if cursor.fetchone():
                return render_template(
                    "registro.html", datos=datos, fichas=fichas, error=MENSAJE_DUPLICADO
                )

            hash_contrasena = bcrypt.hashpw(
                password.encode("utf-8"), bcrypt.gensalt()
            ).decode("utf-8")

            try:
                cursor.execute(
                    "INSERT INTO aprendices "
                    "(n_documento, nombre, apellido, correo, contrasena, id_ficha) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (documento, nombre, apellido, correo, hash_contrasena, id_ficha),
                )
                conexion.commit()
            except mysql.connector.IntegrityError:
                conexion.rollback()
                return render_template(
                    "registro.html", datos=datos, fichas=fichas, error=MENSAJE_DUPLICADO
                )
        finally:
            cursor.close()
            conexion.close()

        flash("Cuenta de aprendiz creada correctamente. Ya puedes iniciar sesión.", "exito")
        return redirect(url_for("auth.login"))

    return render_template("registro.html", datos={}, fichas=fichas, error=None)


def _tabla_por_rol(rol):
    """Devuelve (tabla, columna_id) permitidas según el rol en sesión."""
    tablas = {
        "instructor": ("instructores", "id_instructor"),
        "aprendiz": ("aprendices", "id_aprendiz"),
    }
    return tablas.get(rol)


@auth_bp.route("/configuracion")
@login_requerido
def configuracion():
    """Muestra la pantalla de configuración (tema, cuenta y contraseña)."""
    rol = session.get("rol")
    destino = _tabla_por_rol(rol)
    if not destino:
        session.clear()
        return redirect(url_for("auth.login"))

    tabla, col_id = destino
    user_id = session["user_id"]

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        if rol == "aprendiz":
            cursor.execute(
                "SELECT ap.id_aprendiz AS id, ap.n_documento, ap.nombre, ap.apellido, "
                "ap.correo, ap.estado, fi.codigo_ficha, fi.programa AS ficha_programa "
                "FROM aprendices ap "
                "LEFT JOIN fichas fi ON ap.id_ficha = fi.id_ficha "
                "WHERE ap.id_aprendiz = %s",
                (user_id,),
            )
        else:
            cursor.execute(
                f"SELECT {col_id} AS id, n_documento, nombre, apellido, correo, estado "
                f"FROM {tabla} WHERE {col_id} = %s",
                (user_id,),
            )
        usuario = cursor.fetchone()
        if not usuario:
            session.clear()
            return redirect(url_for("auth.login"))

        no_leidas = 0
        if rol == "aprendiz":
            cursor.execute(
                "SELECT COUNT(*) AS total FROM notificaciones "
                "WHERE id_aprendiz = %s AND leida = 0",
                (user_id,),
            )
            no_leidas = cursor.fetchone()["total"]
    finally:
        cursor.close()
        conexion.close()

    plantilla_base = "instructor/base.html" if rol == "instructor" else "aprendiz/base.html"
    contexto = {
        "plantilla_base": plantilla_base,
        "usuario": usuario,
        "rol": rol,
        "pagina_activa": "configuracion",
        "no_leidas": no_leidas,
    }
    # La barra lateral de cada base espera "instructor" o "aprendiz"
    if rol == "instructor":
        contexto["instructor"] = usuario
    else:
        contexto["aprendiz"] = usuario

    return render_template("configuracion.html", **contexto)


@auth_bp.route("/configuracion/contrasena", methods=["POST"])
@login_requerido
def cambiar_contrasena():
    """Actualiza la contraseña del usuario autenticado verificando la actual."""
    rol = session.get("rol")
    destino = _tabla_por_rol(rol)
    if not destino:
        session.clear()
        return redirect(url_for("auth.login"))

    tabla, col_id = destino
    user_id = session["user_id"]

    actual = request.form.get("contrasena_actual", "")
    nueva = request.form.get("nueva_contrasena", "")
    confirmar = request.form.get("confirmar_contrasena", "")

    if not actual or not nueva or not confirmar:
        flash("Completa todos los campos de contraseña.", "error")
        return redirect(url_for("auth.configuracion"))

    if len(nueva) < 8 or len(nueva) > 72 or len(nueva.encode("utf-8")) > 72:
        flash("La nueva contraseña debe tener entre 8 y 72 caracteres.", "error")
        return redirect(url_for("auth.configuracion"))

    if nueva != confirmar:
        flash("La nueva contraseña y su confirmación no coinciden.", "error")
        return redirect(url_for("auth.configuracion"))

    if nueva == actual:
        flash("La nueva contraseña debe ser diferente a la actual.", "error")
        return redirect(url_for("auth.configuracion"))

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        cursor.execute(
            f"SELECT contrasena FROM {tabla} WHERE {col_id} = %s",
            (user_id,),
        )
        fila = cursor.fetchone()
        if not fila:
            session.clear()
            return redirect(url_for("auth.login"))

        try:
            coincide = bcrypt.checkpw(
                actual.encode("utf-8"),
                fila["contrasena"].encode("utf-8"),
            )
        except ValueError:
            coincide = False

        if not coincide:
            flash("La contraseña actual es incorrecta.", "error")
            return redirect(url_for("auth.configuracion"))

        nuevo_hash = bcrypt.hashpw(
            nueva.encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8")
        cursor.execute(
            f"UPDATE {tabla} SET contrasena = %s WHERE {col_id} = %s",
            (nuevo_hash, user_id),
        )
        conexion.commit()
    finally:
        cursor.close()
        conexion.close()

    flash("Contraseña actualizada correctamente.", "exito")
    return redirect(url_for("auth.configuracion"))
