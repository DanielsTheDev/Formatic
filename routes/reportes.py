"""Rutas de avances y reportes del instructor (Módulo 4).

Responsabilidades del SRS:
- RF08: Visualización de avances por aprendiz y proyecto
- RF12: Generación y exportación de reportes (PDF/impresión y CSV)
"""

import csv
import io
from datetime import datetime

from flask import (
    Blueprint,
    Response,
    flash,
    redirect,
    render_template,
    session,
    url_for,
)

from db import get_connection
from routes.guards import rol_requerido

reportes_bp = Blueprint("reportes", __name__, url_prefix="/reportes")


def _instructor_actual():
    """Construye el diccionario del instructor autenticado desde la sesión."""
    return {
        "id": session["user_id"],
        "nombre": session.get("nombre", ""),
        "apellido": session.get("apellido", ""),
    }


def _cargar_reporte_proyecto(cursor, id_proyecto, id_instructor):
    """Carga proyecto, avance por aprendiz y resumen por actividad."""
    cursor.execute(
        "SELECT p.id_proyecto, p.nombre_proyecto, p.estado, "
        "p.fecha_inicio, p.fecha_fin, m.nombre AS metodologia_nombre "
        "FROM proyectos p "
        "JOIN metodologias m ON p.id_metodologia = m.id_metodologia "
        "WHERE p.id_proyecto = %s AND p.id_instructor = %s",
        (id_proyecto, id_instructor),
    )
    proyecto = cursor.fetchone()
    if not proyecto:
        return None, [], []

    # 1. Avance por aprendiz activo del proyecto (RF08)
    cursor.execute(
        "SELECT ap.n_documento, ap.nombre, ap.apellido, ap.correo, "
        "COUNT(a.id_asignacion) AS total_asignadas, "
        "SUM(CASE WHEN a.estado IN ('pendiente', 'requiere_ajustes') "
        "    THEN 1 ELSE 0 END) AS pendientes, "
        "SUM(CASE WHEN a.estado IN ('entregada', 'en_revision') "
        "    THEN 1 ELSE 0 END) AS en_revision, "
        "SUM(CASE WHEN a.estado = 'calificada' THEN 1 ELSE 0 END) AS calificadas, "
        "SUM(CASE WHEN a.estado IN ('entregada', 'en_revision', 'calificada') "
        "    THEN 1 ELSE 0 END) AS completadas, "
        "AVG(c.calificacion) AS promedio "
        "FROM integrantes i "
        "JOIN aprendices ap ON i.id_aprendiz = ap.id_aprendiz "
        "LEFT JOIN asignaciones a ON a.id_integrante = i.id_integrante "
        "LEFT JOIN calificaciones c ON c.id_asignacion = a.id_asignacion "
        "WHERE i.id_proyecto = %s AND i.estado = 'activo' "
        "GROUP BY i.id_integrante, ap.n_documento, ap.nombre, ap.apellido, ap.correo "
        "ORDER BY ap.nombre, ap.apellido",
        (id_proyecto,),
    )
    avances_aprendices = cursor.fetchall()
    for row in avances_aprendices:
        total = int(row["total_asignadas"] or 0)
        comp = int(row["completadas"] or 0)
        row["pendientes"] = int(row["pendientes"] or 0)
        row["en_revision"] = int(row["en_revision"] or 0)
        row["calificadas"] = int(row["calificadas"] or 0)
        row["completadas"] = comp
        row["porcentaje"] = round((comp / total) * 100) if total else 0
        row["promedio"] = float(row["promedio"]) if row["promedio"] is not None else None

    # 2. Resumen por fase y actividad
    cursor.execute(
        "SELECT f.nombre AS fase_nombre, ac.nombre AS actividad_nombre, "
        "ac.fecha_limite, "
        "COUNT(a.id_asignacion) AS total_asignadas, "
        "SUM(CASE WHEN a.estado IN ('entregada', 'en_revision', 'calificada') "
        "    THEN 1 ELSE 0 END) AS entregadas, "
        "SUM(CASE WHEN a.estado = 'calificada' THEN 1 ELSE 0 END) AS calificadas "
        "FROM actividades ac "
        "JOIN fases f ON ac.id_fase = f.id_fase "
        "LEFT JOIN asignaciones a ON a.id_actividad = ac.id_actividad "
        "LEFT JOIN integrantes i ON a.id_integrante = i.id_integrante "
        "    AND i.estado = 'activo' "
        "WHERE f.id_proyecto = %s "
        "GROUP BY f.id_fase, f.nombre, ac.id_actividad, ac.nombre, ac.fecha_limite "
        "ORDER BY f.fecha_inicio, ac.fecha_limite",
        (id_proyecto,),
    )
    resumen_actividades = cursor.fetchall()
    for act in resumen_actividades:
        act["total_asignadas"] = int(act["total_asignadas"] or 0)
        act["entregadas"] = int(act["entregadas"] or 0)
        act["calificadas"] = int(act["calificadas"] or 0)

    return proyecto, avances_aprendices, resumen_actividades


@reportes_bp.route("/")
@rol_requerido("instructor")
def inicio():
    """Vista general de avances y reportes de todos los proyectos del instructor."""
    instructor = _instructor_actual()

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT p.id_proyecto, p.nombre_proyecto, p.estado, "
            "p.fecha_inicio, p.fecha_fin, fi.codigo_ficha, "
            "(SELECT COUNT(*) FROM integrantes i "
            " WHERE i.id_proyecto = p.id_proyecto AND i.estado = 'activo') "
            "AS total_integrantes, "
            "(SELECT COUNT(*) FROM actividades ac "
            " JOIN fases f ON ac.id_fase = f.id_fase "
            " WHERE f.id_proyecto = p.id_proyecto) AS total_actividades, "
            "(SELECT COUNT(*) FROM asignaciones a "
            " JOIN integrantes i ON a.id_integrante = i.id_integrante "
            " WHERE i.id_proyecto = p.id_proyecto AND i.estado = 'activo') "
            "AS total_asignaciones, "
            "(SELECT COUNT(*) FROM asignaciones a "
            " JOIN integrantes i ON a.id_integrante = i.id_integrante "
            " WHERE i.id_proyecto = p.id_proyecto AND i.estado = 'activo' "
            " AND a.estado IN ('entregada', 'en_revision', 'calificada')) "
            "AS total_entregadas, "
            "(SELECT AVG(c.calificacion) FROM calificaciones c "
            " JOIN asignaciones a ON c.id_asignacion = a.id_asignacion "
            " JOIN integrantes i ON a.id_integrante = i.id_integrante "
            " WHERE i.id_proyecto = p.id_proyecto AND i.estado = 'activo') "
            "AS promedio_notas "
            "FROM proyectos p "
            "LEFT JOIN fichas fi ON p.id_ficha = fi.id_ficha "
            "WHERE p.id_instructor = %s "
            "ORDER BY fi.codigo_ficha ASC, p.id_proyecto DESC",
            (instructor["id"],),
        )
        proyectos = cursor.fetchall()
        for p in proyectos:
            total = int(p["total_asignaciones"] or 0)
            ent = int(p["total_entregadas"] or 0)
            p["porcentaje"] = round((ent / total) * 100) if total else 0
            p["promedio_notas"] = (
                float(p["promedio_notas"])
                if p["promedio_notas"] is not None
                else None
            )
    finally:
        cursor.close()
        conexion.close()

    return render_template(
        "reportes/index.html",
        instructor=instructor,
        proyectos=proyectos,
        pagina_activa="reportes",
    )


@reportes_bp.route("/proyecto/<int:id_proyecto>")
@rol_requerido("instructor")
def reporte_proyecto(id_proyecto):
    """Reporte detallado de avance por aprendiz y actividad para un proyecto (RF08, RF12)."""
    instructor = _instructor_actual()

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        proyecto, avances_aprendices, resumen_actividades = _cargar_reporte_proyecto(
            cursor, id_proyecto, instructor["id"]
        )
    finally:
        cursor.close()
        conexion.close()

    if not proyecto:
        flash("No se encontró el proyecto solicitado.", "error")
        return redirect(url_for("reportes.inicio"))

    total_asig = sum(a["total_asignadas"] for a in avances_aprendices)
    total_comp = sum(a["completadas"] for a in avances_aprendices)
    avance_global = round((total_comp / total_asig) * 100) if total_asig else 0

    promedios_validos = [
        a["promedio"] for a in avances_aprendices if a["promedio"] is not None
    ]
    promedio_general = (
        sum(promedios_validos) / len(promedios_validos)
        if promedios_validos
        else None
    )

    return render_template(
        "reportes/proyecto.html",
        instructor=instructor,
        proyecto=proyecto,
        avances_aprendices=avances_aprendices,
        resumen_actividades=resumen_actividades,
        avance_global=avance_global,
        promedio_general=promedio_general,
        fecha_generacion=datetime.now().strftime("%Y-%m-%d %H:%M"),
        pagina_activa="reportes",
    )


@reportes_bp.route("/proyecto/<int:id_proyecto>/csv")
@rol_requerido("instructor")
def exportar_csv(id_proyecto):
    """Exporta el reporte de avance por aprendiz en formato CSV compatible con Excel (RF12)."""
    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        proyecto, avances_aprendices, _ = _cargar_reporte_proyecto(
            cursor, id_proyecto, session["user_id"]
        )
    finally:
        cursor.close()
        conexion.close()

    if not proyecto:
        flash("No se encontró el proyecto solicitado.", "error")
        return redirect(url_for("reportes.inicio"))

    salida = io.StringIO()
    salida.write("\ufeff")  # BOM UTF-8 para tildes correctas en Excel
    writer = csv.writer(salida)
    writer.writerow([
        "Proyecto",
        "Documento",
        "Aprendiz",
        "Correo",
        "Asignadas",
        "Pendientes",
        "En revisión",
        "Calificadas",
        "Avance (%)",
        "Promedio",
    ])

    for ap in avances_aprendices:
        writer.writerow([
            proyecto["nombre_proyecto"],
            ap["n_documento"],
            f"{ap['nombre']} {ap['apellido']}",
            ap["correo"],
            ap["total_asignadas"],
            ap["pendientes"],
            ap["en_revision"],
            ap["calificadas"],
            f"{ap['porcentaje']}%",
            f"{ap['promedio']:.2f}" if ap["promedio"] is not None else "Sin nota",
        ])

    return Response(
        salida.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="reporte_proyecto_{id_proyecto}.csv"'
        },
    )
