"""Aplicación principal de FormaTIC.

Define la instancia de Flask y las rutas principales de la plataforma:
páginas públicas, inicio de sesión, panel del instructor y rutas
temporales pendientes de implementación.
"""

import bcrypt
from flask import Flask, redirect, render_template, request, url_for

from db import get_connection

app = Flask(__name__)


# =============================================================================
# Rutas públicas y autenticación
# =============================================================================


@app.route("/")
@app.route("/inicio")
def landing_page():
    """Renderiza la página principal (landing page) de FormaTIC."""
    return render_template("landingpage.html")


@app.route("/login", methods=["GET", "POST"])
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


# =============================================================================
# Panel del instructor
# =============================================================================


@app.route("/panel")
def panel():
    """Carga el panel del instructor con sus proyectos y entregas por revisar."""
    id_instructor = 1  # Simulación de un instructor logueado

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)

    # 1. Consultar los proyectos del instructor y el total de integrantes activos
    cursor.execute(
        "SELECT p.id_proyecto, p.nombre_proyecto, p.descripcion, p.estado, "
        "p.fecha_inicio, p.fecha_fin, "
        "(SELECT COUNT(*) FROM integrantes i "
        " WHERE i.id_proyecto = p.id_proyecto AND i.estado = 'activo') "
        "AS total_integrantes "
        "FROM proyectos p WHERE p.id_instructor = %s",
        (id_instructor,),
    )
    proyectos = cursor.fetchall()

    # 2. Consultar entregas pendientes ('entregada' o 'en_revision') de sus proyectos
    cursor.execute(
        "SELECT a.id_asignacion, "
        "CONCAT(ap.nombre, ' ', ap.apellido) AS aprendiz_nombre, "
        "ac.nombre AS actividad, "
        "p.nombre_proyecto AS proyecto, "
        "a.fecha_entrega_real, a.estado "
        "FROM asignaciones a "
        "JOIN integrantes i ON a.id_integrante = i.id_integrante "
        "JOIN aprendices ap ON i.id_aprendiz = ap.id_aprendiz "
        "JOIN actividades ac ON a.id_actividad = ac.id_actividad "
        "JOIN fases f ON ac.id_fase = f.id_fase "
        "JOIN proyectos p ON f.id_proyecto = p.id_proyecto "
        "WHERE p.id_instructor = %s "
        "AND a.estado IN ('entregada', 'en_revision') "
        "ORDER BY a.fecha_entrega_real",
        (id_instructor,),
    )
    entregas = cursor.fetchall()

    cursor.close()
    conexion.close()

    return render_template(
        "instructor/panel.html",
        instructor=id_instructor,
        proyectos=proyectos,
        entregas=entregas,
    )


# =============================================================================
# Rutas temporales (pendientes de implementación: [URGENTE])
# =============================================================================


@app.route("/logout")
def logout():
    """Redirige temporalmente al login (pendiente cierre de sesión real)."""
    return redirect(url_for("login"))


@app.route("/proyecto/crear")
def crear_proyecto():
    """Ruta temporal para la creación de un nuevo proyecto."""
    return "pendiente: crear proyecto"


@app.route("/proyecto/<int:id_proyecto>")
def ver_proyecto(id_proyecto):
    """Ruta temporal para consultar el detalle de un proyecto por su ID."""
    return f"pendiente: proyecto {id_proyecto}"


@app.route("/entrega/<int:id_asignacion>")
def revisar_entrega(id_asignacion):
    """Ruta temporal para revisar y calificar una entrega por ID de asignación."""
    return f"pendiente: entrega {id_asignacion}"


# =============================================================================
# Punto de entrada
# =============================================================================


if __name__ == "__main__":
    app.run(debug=True)