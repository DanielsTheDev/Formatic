"""Rutas del panel y gestión del instructor (Módulo 2).

Responsabilidades del SRS:
- Panel principal del instructor
- RF05: Creación de proyectos formativos (modal en /panel)
- RF06: Asignación de aprendices (al crear y desde el detalle del proyecto)
- RF07: Creación de actividades
- RF09, RF10, RF11: Evaluación, retroalimentación y solicitud de versiones
- RF13: Gestión de estados de proyectos
"""

from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from db import get_connection
from routes.guards import rol_requerido

instructor_bp = Blueprint("instructor", __name__)

ESTADOS_PROYECTO = ("activo", "en_pausa", "finalizado")


def _instructor_actual():
    """Construye el diccionario del instructor autenticado desde la sesión."""
    return {
        "id": session["user_id"],
        "nombre": session.get("nombre", ""),
        "apellido": session.get("apellido", ""),
    }


def _cargar_datos_panel(id_instructor):
    """Obtiene proyectos, entregas, metodologías y aprendices activos para el panel."""
    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        # 1. Proyectos del instructor con total de integrantes activos
        cursor.execute(
            "SELECT p.id_proyecto, p.nombre_proyecto, p.descripcion, p.estado, "
            "p.fecha_inicio, p.fecha_fin, "
            "(SELECT COUNT(*) FROM integrantes i "
            " WHERE i.id_proyecto = p.id_proyecto AND i.estado = 'activo') "
            "AS total_integrantes "
            "FROM proyectos p WHERE p.id_instructor = %s "
            "ORDER BY p.id_proyecto DESC",
            (id_instructor,),
        )
        proyectos = cursor.fetchall()

        # 2. Entregas pendientes ('entregada' o 'en_revision') de sus proyectos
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

        # 3. Metodologías disponibles para el modal de crear proyecto
        cursor.execute(
            "SELECT id_metodologia, nombre FROM metodologias ORDER BY nombre"
        )
        metodologias = cursor.fetchall()

        # 4. Aprendices activos disponibles para asignar al proyecto
        cursor.execute(
            "SELECT id_aprendiz, n_documento, nombre, apellido "
            "FROM aprendices WHERE estado = 'activo' "
            "ORDER BY nombre, apellido"
        )
        aprendices = cursor.fetchall()
    finally:
        cursor.close()
        conexion.close()

    return proyectos, entregas, metodologias, aprendices


@instructor_bp.route("/panel")
@rol_requerido("instructor")
def panel():
    """Carga el panel del instructor autenticado con sus proyectos y entregas."""
    instructor = _instructor_actual()
    proyectos, entregas, metodologias, aprendices = _cargar_datos_panel(
        instructor["id"]
    )

    return render_template(
        "instructor/panel.html",
        instructor=instructor,
        proyectos=proyectos,
        entregas=entregas,
        metodologias=metodologias,
        aprendices=aprendices,
        abrir_modal=False,
        datos={},
        seleccionados=[],
        error_proyecto=None,
        pagina_activa="inicio",
    )


@instructor_bp.route("/proyecto/crear", methods=["GET", "POST"])
@rol_requerido("instructor")
def crear_proyecto():
    """Registra un nuevo proyecto formativo y asigna aprendices seleccionados (RF05, RF06)."""
    if request.method == "GET":
        return redirect(url_for("instructor.panel"))

    instructor = _instructor_actual()
    proyectos, entregas, metodologias, aprendices = _cargar_datos_panel(
        instructor["id"]
    )

    datos = {
        "nombre_proyecto": request.form.get("nombre_proyecto", "").strip(),
        "descripcion": request.form.get("descripcion", "").strip(),
        "objetivos": request.form.get("objetivos", "").strip(),
        "fecha_inicio": request.form.get("fecha_inicio", "").strip(),
        "fecha_fin": request.form.get("fecha_fin", "").strip(),
        "estado": request.form.get("estado", "activo").strip(),
        "id_metodologia": request.form.get("id_metodologia", "").strip(),
    }
    # Lista de IDs de aprendices marcados (sin duplicados)
    seleccionados = list(dict.fromkeys(request.form.getlist("aprendices")))

    error = None
    ids_metodologias = {str(m["id_metodologia"]) for m in metodologias}
    ids_aprendices_validos = {str(a["id_aprendiz"]) for a in aprendices}

    if not all([
        datos["nombre_proyecto"],
        datos["descripcion"],
        datos["objetivos"],
        datos["fecha_inicio"],
        datos["fecha_fin"],
        datos["id_metodologia"],
    ]):
        error = "Completa todos los campos obligatorios del proyecto."
    elif len(datos["nombre_proyecto"]) > 200:
        error = "El nombre del proyecto no puede superar 200 caracteres."
    elif len(datos["descripcion"]) > 500 or len(datos["objetivos"]) > 500:
        error = "La descripción y los objetivos no pueden superar 500 caracteres."
    elif datos["estado"] not in ESTADOS_PROYECTO:
        error = "El estado seleccionado no es válido."
    elif datos["id_metodologia"] not in ids_metodologias:
        error = "Selecciona una metodología válida."
    elif any(aid not in ids_aprendices_validos for aid in seleccionados):
        error = "Uno de los aprendices seleccionados no es válido."
    else:
        try:
            inicio = date.fromisoformat(datos["fecha_inicio"])
            fin = date.fromisoformat(datos["fecha_fin"])
            if fin < inicio:
                error = "La fecha de finalización no puede ser anterior a la de inicio."
        except ValueError:
            error = "Las fechas ingresadas no tienen un formato válido."

    if error:
        return render_template(
            "instructor/panel.html",
            instructor=instructor,
            proyectos=proyectos,
            entregas=entregas,
            metodologias=metodologias,
            aprendices=aprendices,
            abrir_modal=True,
            datos=datos,
            seleccionados=seleccionados,
            error_proyecto=error,
            pagina_activa="inicio",
        )

    # Insertar proyecto y aprendices seleccionados en una sola transacción
    conexion = get_connection()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            "INSERT INTO proyectos "
            "(nombre_proyecto, descripcion, estado, objetivos, "
            " fecha_inicio, fecha_fin, id_metodologia, id_instructor) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (
                datos["nombre_proyecto"],
                datos["descripcion"],
                datos["estado"],
                datos["objetivos"],
                datos["fecha_inicio"],
                datos["fecha_fin"],
                int(datos["id_metodologia"]),
                instructor["id"],
            ),
        )
        id_proyecto = cursor.lastrowid

        for id_aprendiz in seleccionados:
            cursor.execute(
                "INSERT INTO integrantes (id_aprendiz, id_proyecto) VALUES (%s, %s)",
                (int(id_aprendiz), id_proyecto),
            )

        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        cursor.close()
        conexion.close()

    total_ap = len(seleccionados)
    if total_ap == 1:
        flash("Proyecto creado con 1 aprendiz asignado.", "exito")
    elif total_ap > 1:
        flash(f"Proyecto creado con {total_ap} aprendices asignados.", "exito")
    else:
        flash("Proyecto creado correctamente.", "exito")

    return redirect(url_for("instructor.panel"))


@instructor_bp.route("/proyecto/<int:id_proyecto>")
@rol_requerido("instructor")
def ver_proyecto(id_proyecto):
    """Ruta temporal para consultar el detalle de un proyecto por su ID."""
    return f"pendiente: proyecto {id_proyecto}"


@instructor_bp.route("/entrega/<int:id_asignacion>")
@rol_requerido("instructor")
def revisar_entrega(id_asignacion):
    """Ruta temporal para revisar y calificar una entrega por ID de asignación."""
    return f"pendiente: entrega {id_asignacion}"
