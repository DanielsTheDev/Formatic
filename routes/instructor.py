"""Rutas del panel y gestión del instructor (Módulo 2).

Responsabilidades del SRS:
- Panel principal del instructor
- RF05: Creación de proyectos formativos
- RF06: Asignación de aprendices
- RF07: Creación de actividades
- RF09, RF10, RF11: Evaluación, retroalimentación y solicitud de versiones
- RF13: Gestión de estados de proyectos
"""

from flask import Blueprint, render_template

from db import get_connection

instructor_bp = Blueprint("instructor", __name__)


@instructor_bp.route("/panel")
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


@instructor_bp.route("/proyecto/crear")
def crear_proyecto():
    """Ruta temporal para la creación de un nuevo proyecto (RF05)."""
    return "pendiente: crear proyecto"


@instructor_bp.route("/proyecto/<int:id_proyecto>")
def ver_proyecto(id_proyecto):
    """Ruta temporal para consultar el detalle de un proyecto por su ID."""
    return f"pendiente: proyecto {id_proyecto}"


@instructor_bp.route("/entrega/<int:id_asignacion>")
def revisar_entrega(id_asignacion):
    """Ruta temporal para revisar y calificar una entrega por ID de asignación."""
    return f"pendiente: entrega {id_asignacion}"
