"""Rutas del panel y gestión del instructor (Módulo 2).

Responsabilidades del SRS:
- Panel principal del instructor
- RF05: Creación de proyectos formativos (modal en /panel)
- RF06: Asignación y retiro de aprendices (integrantes)
- RF07: Creación de fases y actividades con criterios de evaluación
- RF09, RF10, RF11: Evaluación, retroalimentación y solicitud de versiones
- RF13: Gestión de estados de proyectos
"""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import mysql.connector
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from db import get_connection
from routes.guards import rol_requerido

instructor_bp = Blueprint("instructor", __name__)

ESTADOS_PROYECTO = ("activo", "en_pausa", "finalizado")
JORNADAS_FICHA = ("diurna", "nocturna", "mixta", "virtual")
ESTADOS_FICHA = ("activa", "finalizada")


def _instructor_actual():
    """Construye el diccionario del instructor autenticado desde la sesión."""
    return {
        "id": session["user_id"],
        "nombre": session.get("nombre", ""),
        "apellido": session.get("apellido", ""),
    }


def _obtener_proyecto_del_instructor(cursor, id_proyecto, id_instructor):
    """Devuelve el proyecto (con su ficha) si pertenece al instructor; si no, None."""
    cursor.execute(
        "SELECT p.id_proyecto, p.nombre_proyecto, p.descripcion, p.estado, "
        "p.objetivos, p.fecha_inicio, p.fecha_fin, p.id_metodologia, p.id_ficha, "
        "m.nombre AS metodologia_nombre, "
        "fi.codigo_ficha, fi.programa AS ficha_programa "
        "FROM proyectos p "
        "JOIN metodologias m ON p.id_metodologia = m.id_metodologia "
        "LEFT JOIN fichas fi ON p.id_ficha = fi.id_ficha "
        "WHERE p.id_proyecto = %s AND p.id_instructor = %s",
        (id_proyecto, id_instructor),
    )
    return cursor.fetchone()


def _obtener_ficha_del_instructor(cursor, id_ficha, id_instructor):
    """Devuelve la ficha si pertenece al instructor autenticado; si no, None."""
    cursor.execute(
        "SELECT id_ficha, codigo_ficha, programa, jornada, estado, id_instructor "
        "FROM fichas WHERE id_ficha = %s AND id_instructor = %s",
        (id_ficha, id_instructor),
    )
    return cursor.fetchone()


def _cargar_fichas_instructor(id_instructor):
    """Carga las fichas del instructor con conteo de proyectos, aprendices y entregas."""
    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT fi.id_ficha, fi.codigo_ficha, fi.programa, fi.jornada, fi.estado, "
            "(SELECT COUNT(*) FROM proyectos p WHERE p.id_ficha = fi.id_ficha) "
            "AS total_proyectos, "
            "(SELECT COUNT(*) FROM aprendices ap "
            " WHERE ap.id_ficha = fi.id_ficha AND ap.estado = 'activo') "
            "AS total_aprendices, "
            "(SELECT COUNT(*) FROM asignaciones a "
            " JOIN actividades ac ON a.id_actividad = ac.id_actividad "
            " JOIN fases f ON ac.id_fase = f.id_fase "
            " JOIN proyectos p ON f.id_proyecto = p.id_proyecto "
            " WHERE p.id_ficha = fi.id_ficha "
            " AND a.estado IN ('entregada', 'en_revision')) "
            "AS entregas_pendientes "
            "FROM fichas fi "
            "WHERE fi.id_instructor = %s "
            "ORDER BY (fi.estado = 'activa') DESC, fi.id_ficha DESC",
            (id_instructor,),
        )
        fichas = cursor.fetchall()

        # Respaldo por si llegara a existir algún proyecto antiguo sin ficha
        cursor.execute(
            "SELECT p.id_proyecto, p.nombre_proyecto, p.descripcion, p.estado, "
            "p.fecha_inicio, p.fecha_fin, "
            "(SELECT COUNT(*) FROM integrantes i "
            " WHERE i.id_proyecto = p.id_proyecto AND i.estado = 'activo') "
            "AS total_integrantes "
            "FROM proyectos p "
            "WHERE p.id_instructor = %s AND p.id_ficha IS NULL "
            "ORDER BY p.id_proyecto DESC",
            (id_instructor,),
        )
        proyectos_sin_ficha = cursor.fetchall()
    finally:
        cursor.close()
        conexion.close()

    return fichas, proyectos_sin_ficha


def _cargar_detalle_ficha(id_ficha, id_instructor):
    """Carga ficha, sus proyectos, sus aprendices, entregas pendientes y metodologías."""
    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        ficha = _obtener_ficha_del_instructor(cursor, id_ficha, id_instructor)
        if not ficha:
            return None, [], [], [], [], []

        # 1. Proyectos de esta ficha
        cursor.execute(
            "SELECT p.id_proyecto, p.nombre_proyecto, p.descripcion, p.estado, "
            "p.fecha_inicio, p.fecha_fin, "
            "(SELECT COUNT(*) FROM integrantes i "
            " WHERE i.id_proyecto = p.id_proyecto AND i.estado = 'activo') "
            "AS total_integrantes, "
            "(SELECT COUNT(*) FROM asignaciones a "
            " JOIN actividades ac ON a.id_actividad = ac.id_actividad "
            " JOIN fases f ON ac.id_fase = f.id_fase "
            " WHERE f.id_proyecto = p.id_proyecto "
            " AND a.estado IN ('entregada', 'en_revision')) "
            "AS entregas_pendientes "
            "FROM proyectos p "
            "WHERE p.id_ficha = %s AND p.id_instructor = %s "
            "ORDER BY p.id_proyecto DESC",
            (id_ficha, id_instructor),
        )
        proyectos = cursor.fetchall()

        # 2. Todos los aprendices activos de esta ficha con su proyecto activo (si tienen)
        cursor.execute(
            "SELECT ap.id_aprendiz, ap.n_documento, ap.nombre, ap.apellido, ap.correo, "
            "p.id_proyecto, p.nombre_proyecto "
            "FROM aprendices ap "
            "LEFT JOIN integrantes i ON i.id_aprendiz = ap.id_aprendiz AND i.estado = 'activo' "
            "LEFT JOIN proyectos p ON p.id_proyecto = i.id_proyecto "
            "WHERE ap.id_ficha = %s AND ap.estado = 'activo' "
            "ORDER BY ap.nombre, ap.apellido",
            (id_ficha,),
        )
        aprendices_ficha = cursor.fetchall()

        # 3. Aprendices de esta ficha disponibles (sin proyecto activo asignado)
        aprendices_disponibles = [
            a for a in aprendices_ficha if a["id_proyecto"] is None
        ]

        # 4. Entregas pendientes solo de los proyectos de esta ficha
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
            "WHERE p.id_ficha = %s AND p.id_instructor = %s "
            "AND a.estado IN ('entregada', 'en_revision') "
            "ORDER BY a.fecha_entrega_real ASC",
            (id_ficha, id_instructor),
        )
        entregas = cursor.fetchall()

        # 5. Metodologías para crear proyectos dentro de la ficha
        cursor.execute(
            "SELECT id_metodologia, nombre FROM metodologias ORDER BY nombre"
        )
        metodologias = cursor.fetchall()
    finally:
        cursor.close()
        conexion.close()

    return ficha, proyectos, aprendices_ficha, aprendices_disponibles, entregas, metodologias


@instructor_bp.route("/panel")
@rol_requerido("instructor")
def panel():
    """Panel principal del instructor organizado por fichas de formación."""
    instructor = _instructor_actual()
    fichas, proyectos_sin_ficha = _cargar_fichas_instructor(instructor["id"])

    return render_template(
        "instructor/panel.html",
        instructor=instructor,
        fichas=fichas,
        proyectos_sin_ficha=proyectos_sin_ficha,
        abrir_modal_ficha=False,
        datos_ficha={},
        error_ficha=None,
        pagina_activa="inicio",
    )


@instructor_bp.route("/ficha/crear", methods=["POST"])
@rol_requerido("instructor")
def crear_ficha():
    """Crea una nueva ficha de formación liderada por el instructor."""
    instructor = _instructor_actual()
    codigo_ficha = request.form.get("codigo_ficha", "").strip()
    programa = request.form.get("programa", "").strip()
    jornada = request.form.get("jornada", "diurna").strip()

    datos_ficha = {
        "codigo_ficha": codigo_ficha,
        "programa": programa,
        "jornada": jornada,
    }

    error = None
    if not codigo_ficha or not programa:
        error = "Ingresa el número de ficha y el programa de formación."
    elif not re.fullmatch(r"\d{4,20}", codigo_ficha):
        error = "El código de ficha debe contener entre 4 y 20 dígitos."
    elif len(programa) > 160:
        error = "El nombre del programa no puede superar 160 caracteres."
    elif jornada not in JORNADAS_FICHA:
        error = "Selecciona una jornada válida."

    if error:
        fichas, proyectos_sin_ficha = _cargar_fichas_instructor(instructor["id"])
        return render_template(
            "instructor/panel.html",
            instructor=instructor,
            fichas=fichas,
            proyectos_sin_ficha=proyectos_sin_ficha,
            abrir_modal_ficha=True,
            datos_ficha=datos_ficha,
            error_ficha=error,
            pagina_activa="inicio",
        )

    conexion = get_connection()
    cursor = conexion.cursor()
    try:
        try:
            cursor.execute(
                "INSERT INTO fichas (codigo_ficha, programa, jornada, estado, id_instructor) "
                "VALUES (%s, %s, %s, 'activa', %s)",
                (codigo_ficha, programa, jornada, instructor["id"]),
            )
            id_ficha = cursor.lastrowid
            conexion.commit()
        except mysql.connector.IntegrityError:
            conexion.rollback()
            fichas, proyectos_sin_ficha = _cargar_fichas_instructor(instructor["id"])
            return render_template(
                "instructor/panel.html",
                instructor=instructor,
                fichas=fichas,
                proyectos_sin_ficha=proyectos_sin_ficha,
                abrir_modal_ficha=True,
                datos_ficha=datos_ficha,
                error_ficha=f"La ficha {codigo_ficha} ya está registrada.",
                pagina_activa="inicio",
            )
    finally:
        cursor.close()
        conexion.close()

    flash(f"Ficha {codigo_ficha} creada correctamente.", "exito")
    return redirect(url_for("instructor.ver_ficha", id_ficha=id_ficha))


@instructor_bp.route("/ficha/<int:id_ficha>")
@rol_requerido("instructor")
def ver_ficha(id_ficha):
    """Muestra los proyectos, aprendices y entregas pendientes de una ficha."""
    instructor = _instructor_actual()
    (
        ficha,
        proyectos,
        aprendices_ficha,
        aprendices_disponibles,
        entregas,
        metodologias,
    ) = _cargar_detalle_ficha(id_ficha, instructor["id"])

    if not ficha:
        flash("No se encontró la ficha solicitada.", "error")
        return redirect(url_for("instructor.panel"))

    return render_template(
        "instructor/ver_ficha.html",
        instructor=instructor,
        ficha=ficha,
        proyectos=proyectos,
        aprendices_ficha=aprendices_ficha,
        aprendices_disponibles=aprendices_disponibles,
        entregas=entregas,
        metodologias=metodologias,
        abrir_modal=False,
        datos={},
        seleccionados=[],
        error_proyecto=None,
        pagina_activa="fichas",
    )


@instructor_bp.route("/ficha/<int:id_ficha>/estado", methods=["POST"])
@rol_requerido("instructor")
def cambiar_estado_ficha(id_ficha):
    """Cambia el estado de la ficha entre activa y finalizada."""
    nuevo_estado = request.form.get("estado", "").strip()
    if nuevo_estado not in ESTADOS_FICHA:
        flash("El estado seleccionado para la ficha no es válido.", "error")
        return redirect(url_for("instructor.ver_ficha", id_ficha=id_ficha))

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        ficha = _obtener_ficha_del_instructor(cursor, id_ficha, session["user_id"])
        if not ficha:
            flash("No se encontró la ficha solicitada.", "error")
            return redirect(url_for("instructor.panel"))

        cursor.execute(
            "UPDATE fichas SET estado = %s WHERE id_ficha = %s",
            (nuevo_estado, id_ficha),
        )
        conexion.commit()
    finally:
        cursor.close()
        conexion.close()

    flash("Estado de la ficha actualizado.", "exito")
    return redirect(url_for("instructor.ver_ficha", id_ficha=id_ficha))


@instructor_bp.route("/entregas")
@rol_requerido("instructor")
def entregas_pendientes():
    """Vista dedicada de entregas por revisar e historial reciente del instructor."""
    instructor = _instructor_actual()
    id_instructor = instructor["id"]

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        # 1. Entregas pendientes de revisión con código de ficha
        cursor.execute(
            "SELECT a.id_asignacion, "
            "CONCAT(ap.nombre, ' ', ap.apellido) AS aprendiz_nombre, "
            "ac.nombre AS actividad, "
            "p.nombre_proyecto AS proyecto, "
            "fi.codigo_ficha, "
            "a.fecha_entrega_real, a.estado "
            "FROM asignaciones a "
            "JOIN integrantes i ON a.id_integrante = i.id_integrante "
            "JOIN aprendices ap ON i.id_aprendiz = ap.id_aprendiz "
            "JOIN actividades ac ON a.id_actividad = ac.id_actividad "
            "JOIN fases f ON ac.id_fase = f.id_fase "
            "JOIN proyectos p ON f.id_proyecto = p.id_proyecto "
            "LEFT JOIN fichas fi ON p.id_ficha = fi.id_ficha "
            "WHERE p.id_instructor = %s "
            "AND a.estado IN ('entregada', 'en_revision') "
            "ORDER BY a.fecha_entrega_real ASC",
            (id_instructor,),
        )
        pendientes = cursor.fetchall()

        # 2. Entregas recientes ya revisadas (calificadas o con ajustes solicitados)
        cursor.execute(
            "SELECT a.id_asignacion, "
            "CONCAT(ap.nombre, ' ', ap.apellido) AS aprendiz_nombre, "
            "ac.nombre AS actividad, "
            "p.nombre_proyecto AS proyecto, "
            "fi.codigo_ficha, "
            "a.fecha_entrega_real, a.estado, c.calificacion "
            "FROM asignaciones a "
            "JOIN integrantes i ON a.id_integrante = i.id_integrante "
            "JOIN aprendices ap ON i.id_aprendiz = ap.id_aprendiz "
            "JOIN actividades ac ON a.id_actividad = ac.id_actividad "
            "JOIN fases f ON ac.id_fase = f.id_fase "
            "JOIN proyectos p ON f.id_proyecto = p.id_proyecto "
            "LEFT JOIN fichas fi ON p.id_ficha = fi.id_ficha "
            "LEFT JOIN calificaciones c ON c.id_asignacion = a.id_asignacion "
            "WHERE p.id_instructor = %s "
            "AND a.estado IN ('requiere_ajustes', 'calificada') "
            "ORDER BY a.fecha_entrega_real DESC LIMIT 15",
            (id_instructor,),
        )
        historial = cursor.fetchall()
    finally:
        cursor.close()
        conexion.close()

    return render_template(
        "instructor/entregas.html",
        instructor=instructor,
        pendientes=pendientes,
        historial=historial,
        pagina_activa="entregas",
    )


@instructor_bp.route("/proyecto/crear", methods=["GET", "POST"])
@rol_requerido("instructor")
def crear_proyecto():
    """Registra un nuevo proyecto dentro de una ficha y asigna sus aprendices (RF05, RF06)."""
    if request.method == "GET":
        return redirect(url_for("instructor.panel"))

    instructor = _instructor_actual()
    id_ficha_str = request.form.get("id_ficha", "").strip()
    if not id_ficha_str.isdigit():
        flash("Selecciona una ficha válida para crear el proyecto.", "error")
        return redirect(url_for("instructor.panel"))

    id_ficha = int(id_ficha_str)
    (
        ficha,
        proyectos,
        aprendices_ficha,
        aprendices_disponibles,
        entregas,
        metodologias,
    ) = _cargar_detalle_ficha(id_ficha, instructor["id"])

    if not ficha:
        flash("No se encontró la ficha solicitada.", "error")
        return redirect(url_for("instructor.panel"))

    datos = {
        "nombre_proyecto": request.form.get("nombre_proyecto", "").strip(),
        "descripcion": request.form.get("descripcion", "").strip(),
        "objetivos": request.form.get("objetivos", "").strip(),
        "fecha_inicio": request.form.get("fecha_inicio", "").strip(),
        "fecha_fin": request.form.get("fecha_fin", "").strip(),
        "estado": request.form.get("estado", "activo").strip(),
        "id_metodologia": request.form.get("id_metodologia", "").strip(),
    }
    seleccionados = list(dict.fromkeys(request.form.getlist("aprendices")))

    error = None
    ids_metodologias = {str(m["id_metodologia"]) for m in metodologias}
    ids_aprendices_validos = {str(a["id_aprendiz"]) for a in aprendices_disponibles}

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
        error = "Uno de los aprendices seleccionados no pertenece a esta ficha o ya tiene proyecto."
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
            "instructor/ver_ficha.html",
            instructor=instructor,
            ficha=ficha,
            proyectos=proyectos,
            aprendices_ficha=aprendices_ficha,
            aprendices_disponibles=aprendices_disponibles,
            entregas=entregas,
            metodologias=metodologias,
            abrir_modal=True,
            datos=datos,
            seleccionados=seleccionados,
            error_proyecto=error,
            pagina_activa="fichas",
        )

    conexion = get_connection()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            "INSERT INTO proyectos "
            "(nombre_proyecto, descripcion, estado, objetivos, "
            " fecha_inicio, fecha_fin, id_metodologia, id_instructor, id_ficha) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                datos["nombre_proyecto"],
                datos["descripcion"],
                datos["estado"],
                datos["objetivos"],
                datos["fecha_inicio"],
                datos["fecha_fin"],
                int(datos["id_metodologia"]),
                instructor["id"],
                id_ficha,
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

    return redirect(url_for("instructor.ver_ficha", id_ficha=id_ficha))


@instructor_bp.route("/proyecto/<int:id_proyecto>")
@rol_requerido("instructor")
def ver_proyecto(id_proyecto):
    """Muestra el detalle del proyecto: estado, fases, actividades e integrantes."""
    instructor = _instructor_actual()

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        proyecto = _obtener_proyecto_del_instructor(
            cursor, id_proyecto, instructor["id"]
        )
        if not proyecto:
            flash("No se encontró el proyecto solicitado.", "error")
            return redirect(url_for("instructor.panel"))

        # 1. Fases del proyecto
        cursor.execute(
            "SELECT id_fase, nombre, descripcion, fecha_inicio, fecha_fin "
            "FROM fases WHERE id_proyecto = %s "
            "ORDER BY fecha_inicio, id_fase",
            (id_proyecto,),
        )
        fases = cursor.fetchall()

        # 2. Actividades de todas las fases del proyecto con conteo de entregas
        cursor.execute(
            "SELECT ac.id_actividad, ac.nombre, ac.descripcion, ac.fecha_limite, "
            "ac.criterios_evaluacion, ac.id_fase, "
            "COUNT(a.id_asignacion) AS total_asignaciones, "
            "SUM(CASE WHEN a.estado IN ('entregada', 'en_revision', 'calificada') "
            "    THEN 1 ELSE 0 END) AS total_entregadas "
            "FROM actividades ac "
            "JOIN fases f ON ac.id_fase = f.id_fase "
            "LEFT JOIN asignaciones a ON a.id_actividad = ac.id_actividad "
            "WHERE f.id_proyecto = %s "
            "GROUP BY ac.id_actividad, ac.nombre, ac.descripcion, ac.fecha_limite, "
            "ac.criterios_evaluacion, ac.id_fase "
            "ORDER BY ac.fecha_limite, ac.id_actividad",
            (id_proyecto,),
        )
        actividades = cursor.fetchall()

        actividades_por_fase = {}
        for act in actividades:
            act["total_entregadas"] = int(act["total_entregadas"] or 0)
            actividades_por_fase.setdefault(act["id_fase"], []).append(act)

        for fase in fases:
            fase["actividades"] = actividades_por_fase.get(fase["id_fase"], [])

        # 3. Integrantes activos del proyecto
        cursor.execute(
            "SELECT i.id_integrante, i.fecha_asignacion, "
            "ap.id_aprendiz, ap.n_documento, ap.nombre, ap.apellido, ap.correo "
            "FROM integrantes i "
            "JOIN aprendices ap ON i.id_aprendiz = ap.id_aprendiz "
            "WHERE i.id_proyecto = %s AND i.estado = 'activo' "
            "ORDER BY ap.nombre, ap.apellido",
            (id_proyecto,),
        )
        integrantes = cursor.fetchall()

        # 4. Aprendices activos de la misma ficha sin ningún proyecto activo asignado
        if proyecto["id_ficha"]:
            cursor.execute(
                "SELECT ap.id_aprendiz, ap.n_documento, ap.nombre, ap.apellido "
                "FROM aprendices ap "
                "WHERE ap.estado = 'activo' AND ap.id_ficha = %s "
                "AND ap.id_aprendiz NOT IN ("
                "    SELECT id_aprendiz FROM integrantes WHERE estado = 'activo'"
                ") "
                "ORDER BY ap.nombre, ap.apellido",
                (proyecto["id_ficha"],),
            )
        else:
            cursor.execute(
                "SELECT ap.id_aprendiz, ap.n_documento, ap.nombre, ap.apellido "
                "FROM aprendices ap "
                "WHERE ap.estado = 'activo' "
                "AND ap.id_aprendiz NOT IN ("
                "    SELECT id_aprendiz FROM integrantes WHERE estado = 'activo'"
                ") "
                "ORDER BY ap.nombre, ap.apellido"
            )
        aprendices_disponibles = cursor.fetchall()
    finally:
        cursor.close()
        conexion.close()

    return render_template(
        "instructor/ver_proyecto.html",
        instructor=instructor,
        proyecto=proyecto,
        fases=fases,
        integrantes=integrantes,
        aprendices_disponibles=aprendices_disponibles,
        pagina_activa="proyectos",
    )


@instructor_bp.route("/proyecto/<int:id_proyecto>/estado", methods=["POST"])
@rol_requerido("instructor")
def cambiar_estado_proyecto(id_proyecto):
    """Actualiza el estado del proyecto (activo, en_pausa, finalizado) (RF13)."""
    nuevo_estado = request.form.get("estado", "").strip()
    if nuevo_estado not in ESTADOS_PROYECTO:
        flash("El estado seleccionado no es válido.", "error")
        return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        proyecto = _obtener_proyecto_del_instructor(
            cursor, id_proyecto, session["user_id"]
        )
        if not proyecto:
            flash("No se encontró el proyecto solicitado.", "error")
            return redirect(url_for("instructor.panel"))

        cursor.execute(
            "UPDATE proyectos SET estado = %s WHERE id_proyecto = %s",
            (nuevo_estado, id_proyecto),
        )
        conexion.commit()
    finally:
        cursor.close()
        conexion.close()

    flash("Estado del proyecto actualizado.", "exito")
    return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))


@instructor_bp.route("/proyecto/<int:id_proyecto>/fase/crear", methods=["POST"])
@rol_requerido("instructor")
def crear_fase(id_proyecto):
    """Crea una nueva fase dentro del proyecto formativo."""
    nombre = request.form.get("nombre", "").strip()
    descripcion = request.form.get("descripcion", "").strip()
    fecha_inicio = request.form.get("fecha_inicio", "").strip()
    fecha_fin = request.form.get("fecha_fin", "").strip()

    if not all([nombre, descripcion, fecha_inicio, fecha_fin]):
        flash("Completa todos los campos de la fase.", "error")
        return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))

    if len(nombre) > 140 or len(descripcion) > 300:
        flash("El nombre o descripción de la fase supera el límite permitido.", "error")
        return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))

    try:
        inicio = date.fromisoformat(fecha_inicio)
        fin = date.fromisoformat(fecha_fin)
        if fin < inicio:
            flash("La fecha fin de la fase no puede ser anterior a la de inicio.", "error")
            return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))
    except ValueError:
        flash("Las fechas de la fase no son válidas.", "error")
        return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        proyecto = _obtener_proyecto_del_instructor(
            cursor, id_proyecto, session["user_id"]
        )
        if not proyecto:
            flash("No se encontró el proyecto solicitado.", "error")
            return redirect(url_for("instructor.panel"))

        cursor.execute(
            "INSERT INTO fases (nombre, descripcion, fecha_inicio, fecha_fin, id_proyecto) "
            "VALUES (%s, %s, %s, %s, %s)",
            (nombre, descripcion, fecha_inicio, fecha_fin, id_proyecto),
        )
        conexion.commit()
    finally:
        cursor.close()
        conexion.close()

    flash("Fase creada correctamente.", "exito")
    return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))


@instructor_bp.route("/proyecto/<int:id_proyecto>/actividad/crear", methods=["POST"])
@rol_requerido("instructor")
def crear_actividad(id_proyecto):
    """Crea una actividad en una fase y la asigna a los integrantes activos (RF07)."""
    id_fase = request.form.get("id_fase", "").strip()
    nombre = request.form.get("nombre", "").strip()
    descripcion = request.form.get("descripcion", "").strip()
    criterios = request.form.get("criterios_evaluacion", "").strip()
    fecha_limite_raw = request.form.get("fecha_limite", "").strip()

    if not all([id_fase, nombre, descripcion, criterios, fecha_limite_raw]):
        flash("Completa todos los campos de la actividad.", "error")
        return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))

    if len(nombre) > 200 or len(descripcion) > 255 or len(criterios) > 500:
        flash("Alguno de los textos de la actividad supera el límite permitido.", "error")
        return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))

    try:
        fecha_limite = datetime.fromisoformat(fecha_limite_raw).strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        id_fase_int = int(id_fase)
    except ValueError:
        flash("La fase o la fecha límite no tienen un formato válido.", "error")
        return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        proyecto = _obtener_proyecto_del_instructor(
            cursor, id_proyecto, session["user_id"]
        )
        if not proyecto:
            flash("No se encontró el proyecto solicitado.", "error")
            return redirect(url_for("instructor.panel"))

        # Verificar que la fase pertenezca realmente a este proyecto
        cursor.execute(
            "SELECT id_fase FROM fases WHERE id_fase = %s AND id_proyecto = %s",
            (id_fase_int, id_proyecto),
        )
        if not cursor.fetchone():
            flash("La fase seleccionada no pertenece a este proyecto.", "error")
            return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))

        cursor.execute(
            "INSERT INTO actividades "
            "(nombre, descripcion, fecha_limite, criterios_evaluacion, id_fase) "
            "VALUES (%s, %s, %s, %s, %s)",
            (nombre, descripcion, fecha_limite, criterios, id_fase_int),
        )
        id_actividad = cursor.lastrowid

        # Asignar automáticamente la actividad a cada integrante activo del proyecto
        cursor.execute(
            "INSERT IGNORE INTO asignaciones (id_actividad, id_integrante) "
            "SELECT %s, id_integrante FROM integrantes "
            "WHERE id_proyecto = %s AND estado = 'activo'",
            (id_actividad, id_proyecto),
        )
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        cursor.close()
        conexion.close()

    flash("Actividad creada y asignada a los integrantes activos.", "exito")
    return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))


@instructor_bp.route("/proyecto/<int:id_proyecto>/integrantes/agregar", methods=["POST"])
@rol_requerido("instructor")
def agregar_integrantes(id_proyecto):
    """Agrega (o reactiva) aprendices en el proyecto y les asigna actividades (RF06)."""
    seleccionados = list(dict.fromkeys(request.form.getlist("aprendices")))
    if not seleccionados:
        flash("Selecciona al menos un aprendiz para agregar.", "error")
        return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        proyecto = _obtener_proyecto_del_instructor(
            cursor, id_proyecto, session["user_id"]
        )
        if not proyecto:
            flash("No se encontró el proyecto solicitado.", "error")
            return redirect(url_for("instructor.panel"))

        agregados = 0
        omitidos = 0
        for id_ap_str in seleccionados:
            if not id_ap_str.isdigit():
                continue
            id_aprendiz = int(id_ap_str)

            # Validar pertenencia a la misma ficha si el proyecto tiene ficha asignada
            if proyecto["id_ficha"]:
                cursor.execute(
                    "SELECT 1 FROM aprendices "
                    "WHERE id_aprendiz = %s AND id_ficha = %s AND estado = 'activo' LIMIT 1",
                    (id_aprendiz, proyecto["id_ficha"]),
                )
                if not cursor.fetchone():
                    omitidos += 1
                    continue

            # Validar regla: un aprendiz solo puede estar activo en un proyecto
            cursor.execute(
                "SELECT 1 FROM integrantes "
                "WHERE id_aprendiz = %s AND estado = 'activo' LIMIT 1",
                (id_aprendiz,),
            )
            if cursor.fetchone():
                omitidos += 1
                continue

            cursor.execute(
                "INSERT INTO integrantes (id_aprendiz, id_proyecto) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE estado = 'activo', fecha_baja = NULL, "
                "descripcion_baja = NULL",
                (id_aprendiz, id_proyecto),
            )
            cursor.execute(
                "SELECT id_integrante FROM integrantes "
                "WHERE id_aprendiz = %s AND id_proyecto = %s",
                (id_aprendiz, id_proyecto),
            )
            fila = cursor.fetchone()
            if fila:
                # Asignar al nuevo integrante las actividades ya existentes del proyecto
                cursor.execute(
                    "INSERT IGNORE INTO asignaciones (id_actividad, id_integrante) "
                    "SELECT ac.id_actividad, %s "
                    "FROM actividades ac "
                    "JOIN fases f ON ac.id_fase = f.id_fase "
                    "WHERE f.id_proyecto = %s",
                    (fila["id_integrante"], id_proyecto),
                )
                agregados += 1

        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        cursor.close()
        conexion.close()

    if agregados == 1:
        flash("Se agregó 1 aprendiz al proyecto.", "exito")
    elif agregados > 1:
        flash(f"Se agregaron {agregados} aprendices al proyecto.", "exito")
    elif omitidos:
        flash("Los aprendices seleccionados ya pertenecen a otro proyecto activo.", "error")
    else:
        flash("No se pudo agregar ningún aprendiz válido.", "error")

    return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))


@instructor_bp.route(
    "/proyecto/<int:id_proyecto>/integrantes/<int:id_integrante>/retirar",
    methods=["POST"],
)
@rol_requerido("instructor")
def retirar_integrante(id_proyecto, id_integrante):
    """Marca a un integrante como 'retirado' conservando su historial de entregas."""
    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        proyecto = _obtener_proyecto_del_instructor(
            cursor, id_proyecto, session["user_id"]
        )
        if not proyecto:
            flash("No se encontró el proyecto solicitado.", "error")
            return redirect(url_for("instructor.panel"))

        cursor.execute(
            "UPDATE integrantes "
            "SET estado = 'retirado', fecha_baja = NOW() "
            "WHERE id_integrante = %s AND id_proyecto = %s",
            (id_integrante, id_proyecto),
        )
        conexion.commit()
    finally:
        cursor.close()
        conexion.close()

    flash("Aprendiz retirado del proyecto.", "exito")
    return redirect(url_for("instructor.ver_proyecto", id_proyecto=id_proyecto))


def _calcular_concepto_nota(nota):
    """Calcula el concepto según la escala 0.00 - 5.00 (sobresaliente es el máximo)."""
    if nota >= Decimal("4.60"):
        return "sobresaliente"
    if nota >= Decimal("4.00"):
        return "excelente"
    if nota >= Decimal("3.50"):
        return "bueno"
    if nota >= Decimal("3.00"):
        return "aceptable"
    return "insuficiente"


def _obtener_asignacion_del_instructor(cursor, id_asignacion, id_instructor):
    """Devuelve el detalle de la asignación si pertenece a un proyecto del instructor."""
    cursor.execute(
        "SELECT a.id_asignacion, a.estado, a.fecha_entrega_real, "
        "ap.id_aprendiz, ap.nombre AS aprendiz_nombre, ap.apellido AS aprendiz_apellido, "
        "ap.n_documento, ap.correo, "
        "ac.id_actividad, ac.nombre AS actividad_nombre, "
        "ac.descripcion AS actividad_descripcion, ac.criterios_evaluacion, "
        "ac.fecha_limite, f.nombre AS fase_nombre, "
        "p.id_proyecto, p.nombre_proyecto "
        "FROM asignaciones a "
        "JOIN integrantes i ON a.id_integrante = i.id_integrante "
        "JOIN aprendices ap ON i.id_aprendiz = ap.id_aprendiz "
        "JOIN actividades ac ON a.id_actividad = ac.id_actividad "
        "JOIN fases f ON ac.id_fase = f.id_fase "
        "JOIN proyectos p ON f.id_proyecto = p.id_proyecto "
        "WHERE a.id_asignacion = %s AND p.id_instructor = %s",
        (id_asignacion, id_instructor),
    )
    return cursor.fetchone()


@instructor_bp.route("/entrega/<int:id_asignacion>")
@rol_requerido("instructor")
def revisar_entrega(id_asignacion):
    """Muestra versiones, evidencias, retroalimentación y calificación de una entrega."""
    instructor = _instructor_actual()

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        entrega = _obtener_asignacion_del_instructor(
            cursor, id_asignacion, instructor["id"]
        )
        if not entrega:
            flash("No se encontró la entrega solicitada.", "error")
            return redirect(url_for("instructor.panel"))

        # Al abrir una entrega recién enviada, marcarla automáticamente como 'en_revision'
        if entrega["estado"] == "entregada":
            cursor.execute(
                "UPDATE asignaciones SET estado = 'en_revision' "
                "WHERE id_asignacion = %s",
                (id_asignacion,),
            )
            conexion.commit()
            entrega["estado"] = "en_revision"

        # 1. Versiones enviadas (más reciente primero)
        cursor.execute(
            "SELECT id_version, numero_version, comentario, fecha_envio "
            "FROM versiones WHERE id_asignacion = %s "
            "ORDER BY numero_version DESC",
            (id_asignacion,),
        )
        versiones = cursor.fetchall()

        # 2. Evidencias y retroalimentaciones asociadas a esas versiones
        if versiones:
            ids_version = [v["id_version"] for v in versiones]
            placeholders = ", ".join(["%s"] * len(ids_version))

            cursor.execute(
                f"SELECT id_evidencia, tipo, ruta_o_url, nombre_original, id_version "
                f"FROM evidencias WHERE id_version IN ({placeholders}) "
                f"ORDER BY id_evidencia",
                tuple(ids_version),
            )
            evidencias_por_version = {}
            for ev in cursor.fetchall():
                evidencias_por_version.setdefault(ev["id_version"], []).append(ev)

            cursor.execute(
                f"SELECT r.id_retroalimentacion, r.comentario, "
                f"r.solicita_nueva_version, r.fecha, r.id_version, "
                f"CONCAT(ins.nombre, ' ', ins.apellido) AS instructor_nombre "
                f"FROM retroalimentaciones r "
                f"JOIN instructores ins ON r.id_instructor = ins.id_instructor "
                f"WHERE r.id_version IN ({placeholders}) "
                f"ORDER BY r.fecha DESC, r.id_retroalimentacion DESC",
                tuple(ids_version),
            )
            retros_por_version = {}
            for ret in cursor.fetchall():
                retros_por_version.setdefault(ret["id_version"], []).append(ret)

            for version in versiones:
                version["evidencias"] = evidencias_por_version.get(
                    version["id_version"], []
                )
                version["retroalimentaciones"] = retros_por_version.get(
                    version["id_version"], []
                )

        # 3. Calificación actual (si ya fue calificada)
        cursor.execute(
            "SELECT id_calificacion, calificacion, estado, observacion_final, fecha "
            "FROM calificaciones WHERE id_asignacion = %s",
            (id_asignacion,),
        )
        calificacion = cursor.fetchone()
    finally:
        cursor.close()
        conexion.close()

    return render_template(
        "instructor/revisar_entrega.html",
        instructor=instructor,
        entrega=entrega,
        versiones=versiones,
        calificacion=calificacion,
        pagina_activa="entregas",
    )


@instructor_bp.route(
    "/entrega/<int:id_asignacion>/retroalimentar", methods=["POST"]
)
@rol_requerido("instructor")
def retroalimentar_entrega(id_asignacion):
    """Guarda retroalimentación sobre una versión y opcionalmente pide ajustes (RF10, RF11)."""
    id_version = request.form.get("id_version", "").strip()
    comentario = request.form.get("comentario", "").strip()
    solicita_nueva = 1 if request.form.get("solicita_nueva_version") == "1" else 0

    if not id_version.isdigit() or not comentario:
        flash("Selecciona una versión y escribe un comentario de retroalimentación.", "error")
        return redirect(
            url_for("instructor.revisar_entrega", id_asignacion=id_asignacion)
        )

    if len(comentario) > 500:
        flash("El comentario no puede superar 500 caracteres.", "error")
        return redirect(
            url_for("instructor.revisar_entrega", id_asignacion=id_asignacion)
        )

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        entrega = _obtener_asignacion_del_instructor(
            cursor, id_asignacion, session["user_id"]
        )
        if not entrega:
            flash("No se encontró la entrega solicitada.", "error")
            return redirect(url_for("instructor.panel"))

        # Verificar que la versión pertenezca a esta asignación
        cursor.execute(
            "SELECT id_version, numero_version FROM versiones "
            "WHERE id_version = %s AND id_asignacion = %s",
            (int(id_version), id_asignacion),
        )
        version = cursor.fetchone()
        if not version:
            flash("La versión seleccionada no corresponde a esta entrega.", "error")
            return redirect(
                url_for("instructor.revisar_entrega", id_asignacion=id_asignacion)
            )

        cursor.execute(
            "INSERT INTO retroalimentaciones "
            "(comentario, solicita_nueva_version, id_version, id_instructor) "
            "VALUES (%s, %s, %s, %s)",
            (comentario, solicita_nueva, version["id_version"], session["user_id"]),
        )

        if solicita_nueva:
            cursor.execute(
                "UPDATE asignaciones SET estado = 'requiere_ajustes' "
                "WHERE id_asignacion = %s",
                (id_asignacion,),
            )
            mensaje_notif = (
                f"Se solicitaron ajustes en '{entrega['actividad_nombre']}' "
                f"(v{version['numero_version']}). Revisa la retroalimentación."
            )[:300]
        else:
            mensaje_notif = (
                f"Tu instructor dejó una retroalimentación en "
                f"'{entrega['actividad_nombre']}' (v{version['numero_version']})."
            )[:300]

        cursor.execute(
            "INSERT INTO notificaciones (tipo, mensaje, id_aprendiz) "
            "VALUES ('retroalimentacion', %s, %s)",
            (mensaje_notif, entrega["id_aprendiz"]),
        )
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        cursor.close()
        conexion.close()

    if solicita_nueva:
        flash("Retroalimentación enviada y se solicitó nueva versión al aprendiz.", "exito")
    else:
        flash("Retroalimentación enviada correctamente.", "exito")

    return redirect(
        url_for("instructor.revisar_entrega", id_asignacion=id_asignacion)
    )


@instructor_bp.route("/entrega/<int:id_asignacion>/calificar", methods=["POST"])
@rol_requerido("instructor")
def calificar_entrega(id_asignacion):
    """Registra o actualiza la calificación numérica y concepto automático (RF09)."""
    nota_raw = request.form.get("calificacion", "").strip().replace(",", ".")
    observacion = request.form.get("observacion_final", "").strip()

    if len(observacion) > 255:
        flash("La observación final no puede superar 255 caracteres.", "error")
        return redirect(
            url_for("instructor.revisar_entrega", id_asignacion=id_asignacion)
        )

    try:
        nota = Decimal(nota_raw).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if nota < Decimal("0.00") or nota > Decimal("5.00"):
            raise InvalidOperation
    except InvalidOperation:
        flash("Ingresa una calificación válida entre 0.00 y 5.00.", "error")
        return redirect(
            url_for("instructor.revisar_entrega", id_asignacion=id_asignacion)
        )

    concepto = _calcular_concepto_nota(nota)

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        entrega = _obtener_asignacion_del_instructor(
            cursor, id_asignacion, session["user_id"]
        )
        if not entrega:
            flash("No se encontró la entrega solicitada.", "error")
            return redirect(url_for("instructor.panel"))

        cursor.execute(
            "INSERT INTO calificaciones "
            "(calificacion, estado, observacion_final, id_asignacion, id_instructor) "
            "VALUES (%s, %s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE "
            "calificacion = VALUES(calificacion), "
            "estado = VALUES(estado), "
            "observacion_final = VALUES(observacion_final), "
            "fecha = NOW(), "
            "id_instructor = VALUES(id_instructor)",
            (nota, concepto, observacion or None, id_asignacion, session["user_id"]),
        )

        cursor.execute(
            "UPDATE asignaciones SET estado = 'calificada' "
            "WHERE id_asignacion = %s",
            (id_asignacion,),
        )

        mensaje_notif = (
            f"Tu entrega de '{entrega['actividad_nombre']}' fue calificada "
            f"con {nota:.2f} ({concepto.capitalize()})."
        )[:300]
        cursor.execute(
            "INSERT INTO notificaciones (tipo, mensaje, id_aprendiz) "
            "VALUES ('calificacion', %s, %s)",
            (mensaje_notif, entrega["id_aprendiz"]),
        )
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        cursor.close()
        conexion.close()

    flash(
        f"Calificación guardada: {nota:.2f} ({concepto.capitalize()}).",
        "exito",
    )
    return redirect(
        url_for("instructor.revisar_entrega", id_asignacion=id_asignacion)
    )
