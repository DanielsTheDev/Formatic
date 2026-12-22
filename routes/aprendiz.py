"""Rutas del módulo del aprendiz (Módulo 3).

Responsabilidades del SRS:
- RF14: Consulta de proyectos asignados
- RF15: Consulta de actividades por proyecto
- RF16 y RF18: Carga de avances/evidencias y subida de nuevas versiones
- RF17, RF19 y RF20: Ver retroalimentación, calificaciones e historial
- RF21: Consulta de notificaciones del sistema
- RNF07: Protección y descarga segura de archivos subidos
"""

import os
import uuid
from datetime import datetime

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.utils import secure_filename

from db import get_connection
from routes.guards import login_requerido, rol_requerido

aprendiz_bp = Blueprint("aprendiz", __name__, url_prefix="/aprendiz")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
EXTENSIONES_PERMITIDAS = {
    "pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx",
    "zip", "rar", "png", "jpg", "jpeg", "webp", "txt",
}


def _aprendiz_actual():
    """Construye el diccionario del aprendiz autenticado desde la sesión."""
    return {
        "id": session["user_id"],
        "nombre": session.get("nombre", ""),
        "apellido": session.get("apellido", ""),
    }


def _contar_notificaciones_no_leidas(cursor, id_aprendiz):
    """Devuelve la cantidad de notificaciones pendientes de leer."""
    cursor.execute(
        "SELECT COUNT(*) AS total FROM notificaciones "
        "WHERE id_aprendiz = %s AND leida = 0",
        (id_aprendiz,),
    )
    fila = cursor.fetchone()
    return int(fila["total"]) if fila else 0


def _calcular_urgencia(fecha_limite, estado):
    """Clasifica la urgencia de entrega para el cronograma con colores."""
    if estado == "requiere_ajustes":
        return "urgente", "Requiere ajustes"

    ahora = datetime.now()
    diferencia = fecha_limite - ahora
    segundos = diferencia.total_seconds()

    if segundos < 0:
        return "urgente", "Vencida"
    if segundos <= 86400:
        return "urgente", "Vence hoy"
    if diferencia.days == 1:
        return "pronto", "Vence mañana"
    if diferencia.days <= 3:
        return "pronto", f"Vence en {diferencia.days} días"
    return "tiempo", f"Faltan {diferencia.days} días"


def _extension_permitida(nombre_archivo):
    """Verifica que el archivo tenga una extensión permitida."""
    if "." not in nombre_archivo:
        return False
    ext = nombre_archivo.rsplit(".", 1)[1].lower()
    return ext in EXTENSIONES_PERMITIDAS


@aprendiz_bp.route("/panel")
@rol_requerido("aprendiz")
def panel():
    """Panel principal del aprendiz: su proyecto activo, cronograma y notificaciones."""
    aprendiz = _aprendiz_actual()
    id_aprendiz = aprendiz["id"]

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        no_leidas = _contar_notificaciones_no_leidas(cursor, id_aprendiz)

        # Ficha a la que pertenece el aprendiz
        cursor.execute(
            "SELECT fi.codigo_ficha, fi.programa "
            "FROM aprendices ap "
            "LEFT JOIN fichas fi ON ap.id_ficha = fi.id_ficha "
            "WHERE ap.id_aprendiz = %s",
            (id_aprendiz,),
        )
        ficha_aprendiz = cursor.fetchone()

        # 1. Único proyecto activo del aprendiz con su resumen de avance
        cursor.execute(
            "SELECT p.id_proyecto, p.nombre_proyecto, p.estado, "
            "p.fecha_inicio, p.fecha_fin, i.id_integrante, "
            "fi.codigo_ficha, fi.programa AS ficha_programa, "
            "CONCAT(ins.nombre, ' ', ins.apellido) AS instructor_nombre, "
            "COUNT(a.id_asignacion) AS total_actividades, "
            "SUM(CASE WHEN a.estado IN ('entregada', 'en_revision', 'calificada') "
            "    THEN 1 ELSE 0 END) AS completadas "
            "FROM integrantes i "
            "JOIN proyectos p ON i.id_proyecto = p.id_proyecto "
            "JOIN instructores ins ON p.id_instructor = ins.id_instructor "
            "LEFT JOIN fichas fi ON p.id_ficha = fi.id_ficha "
            "LEFT JOIN asignaciones a ON a.id_integrante = i.id_integrante "
            "WHERE i.id_aprendiz = %s AND i.estado = 'activo' "
            "GROUP BY p.id_proyecto, p.nombre_proyecto, p.estado, "
            "p.fecha_inicio, p.fecha_fin, i.id_integrante, fi.codigo_ficha, "
            "fi.programa, ins.nombre, ins.apellido "
            "ORDER BY i.fecha_asignacion DESC LIMIT 1",
            (id_aprendiz,),
        )
        proyecto = cursor.fetchone()
        if proyecto:
            proyecto["completadas"] = int(proyecto["completadas"] or 0)

        # 2. Cronograma vertical de actividades pendientes de su proyecto activo
        cronograma = []
        if proyecto:
            cursor.execute(
                "SELECT a.id_asignacion, a.estado, ac.nombre AS actividad_nombre, "
                "ac.fecha_limite, f.nombre AS fase_nombre "
                "FROM asignaciones a "
                "JOIN actividades ac ON a.id_actividad = ac.id_actividad "
                "JOIN fases f ON ac.id_fase = f.id_fase "
                "WHERE a.id_integrante = %s "
                "AND a.estado IN ('pendiente', 'requiere_ajustes') "
                "ORDER BY ac.fecha_limite ASC",
                (proyecto["id_integrante"],),
            )
            cronograma = cursor.fetchall()
            for item in cronograma:
                nivel, etiqueta = _calcular_urgencia(item["fecha_limite"], item["estado"])
                item["urgencia_nivel"] = nivel
                item["urgencia_texto"] = etiqueta

        # 3. Notificaciones recientes del aprendiz
        cursor.execute(
            "SELECT id_notificacion, tipo, mensaje, leida, fecha "
            "FROM notificaciones WHERE id_aprendiz = %s "
            "ORDER BY fecha DESC, id_notificacion DESC LIMIT 8",
            (id_aprendiz,),
        )
        notificaciones = cursor.fetchall()
    finally:
        cursor.close()
        conexion.close()

    return render_template(
        "aprendiz/panel.html",
        aprendiz=aprendiz,
        no_leidas=no_leidas,
        proyecto=proyecto,
        ficha_aprendiz=ficha_aprendiz,
        cronograma=cronograma,
        notificaciones=notificaciones,
        pagina_activa="inicio",
    )


@aprendiz_bp.route("/mi-proyecto")
@rol_requerido("aprendiz")
def mi_proyecto():
    """Redirige directamente al único proyecto activo del aprendiz."""
    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id_proyecto FROM integrantes "
            "WHERE id_aprendiz = %s AND estado = 'activo' "
            "ORDER BY fecha_asignacion DESC LIMIT 1",
            (session["user_id"],),
        )
        fila = cursor.fetchone()
    finally:
        cursor.close()
        conexion.close()

    if not fila:
        flash("Aún no tienes un proyecto asignado.", "error")
        return redirect(url_for("aprendiz.panel"))

    return redirect(url_for("aprendiz.ver_proyecto", id_proyecto=fila["id_proyecto"]))


@aprendiz_bp.route("/notificaciones/leer", methods=["POST"])
@rol_requerido("aprendiz")
def marcar_notificaciones_leidas():
    """Marca como leídas todas las notificaciones del aprendiz autenticado."""
    conexion = get_connection()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            "UPDATE notificaciones SET leida = 1 "
            "WHERE id_aprendiz = %s AND leida = 0",
            (session["user_id"],),
        )
        conexion.commit()
    finally:
        cursor.close()
        conexion.close()

    return redirect(url_for("aprendiz.panel"))


@aprendiz_bp.route("/proyecto/<int:id_proyecto>")
@rol_requerido("aprendiz")
def ver_proyecto(id_proyecto):
    """Muestra detalle del proyecto asignado, fases, actividades y estado de entregas (RF15)."""
    aprendiz = _aprendiz_actual()
    id_aprendiz = aprendiz["id"]

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        no_leidas = _contar_notificaciones_no_leidas(cursor, id_aprendiz)

        # Verificar que el aprendiz pertenezca activamente al proyecto
        cursor.execute(
            "SELECT p.id_proyecto, p.nombre_proyecto, p.descripcion, p.estado, "
            "p.objetivos, p.fecha_inicio, p.fecha_fin, "
            "m.nombre AS metodologia_nombre, "
            "CONCAT(ins.nombre, ' ', ins.apellido) AS instructor_nombre, "
            "i.id_integrante "
            "FROM integrantes i "
            "JOIN proyectos p ON i.id_proyecto = p.id_proyecto "
            "JOIN metodologias m ON p.id_metodologia = m.id_metodologia "
            "JOIN instructores ins ON p.id_instructor = ins.id_instructor "
            "WHERE i.id_aprendiz = %s AND i.id_proyecto = %s AND i.estado = 'activo'",
            (id_aprendiz, id_proyecto),
        )
        proyecto = cursor.fetchone()
        if not proyecto:
            flash("No tienes acceso a ese proyecto.", "error")
            return redirect(url_for("aprendiz.panel"))

        # Fases del proyecto
        cursor.execute(
            "SELECT id_fase, nombre, descripcion, fecha_inicio, fecha_fin "
            "FROM fases WHERE id_proyecto = %s "
            "ORDER BY fecha_inicio, id_fase",
            (id_proyecto,),
        )
        fases = cursor.fetchall()

        # Actividades con la asignación y calificación de este aprendiz
        cursor.execute(
            "SELECT ac.id_actividad, ac.nombre, ac.descripcion, ac.fecha_limite, "
            "ac.criterios_evaluacion, ac.id_fase, "
            "a.id_asignacion, a.estado AS estado_entrega, a.fecha_entrega_real, "
            "c.calificacion, c.estado AS concepto_nota "
            "FROM actividades ac "
            "JOIN fases f ON ac.id_fase = f.id_fase "
            "LEFT JOIN asignaciones a "
            "    ON a.id_actividad = ac.id_actividad AND a.id_integrante = %s "
            "LEFT JOIN calificaciones c ON c.id_asignacion = a.id_asignacion "
            "WHERE f.id_proyecto = %s "
            "ORDER BY ac.fecha_limite, ac.id_actividad",
            (proyecto["id_integrante"], id_proyecto),
        )
        actividades = cursor.fetchall()

        por_fase = {}
        for act in actividades:
            por_fase.setdefault(act["id_fase"], []).append(act)
        for fase in fases:
            fase["actividades"] = por_fase.get(fase["id_fase"], [])

        # Compañeros activos del proyecto
        cursor.execute(
            "SELECT ap.nombre, ap.apellido "
            "FROM integrantes i "
            "JOIN aprendices ap ON i.id_aprendiz = ap.id_aprendiz "
            "WHERE i.id_proyecto = %s AND i.estado = 'activo' "
            "ORDER BY ap.nombre, ap.apellido",
            (id_proyecto,),
        )
        companeros = cursor.fetchall()
    finally:
        cursor.close()
        conexion.close()

    return render_template(
        "aprendiz/proyecto.html",
        aprendiz=aprendiz,
        no_leidas=no_leidas,
        proyecto=proyecto,
        fases=fases,
        companeros=companeros,
        pagina_activa="proyectos",
    )


@aprendiz_bp.route("/entrega/<int:id_asignacion>", methods=["GET", "POST"])
@rol_requerido("aprendiz")
def detalle_entrega(id_asignacion):
    """Permite subir evidencias/versiones y consultar historial, retroalimentación y nota."""
    aprendiz = _aprendiz_actual()
    id_aprendiz = aprendiz["id"]

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        no_leidas = _contar_notificaciones_no_leidas(cursor, id_aprendiz)

        # Verificar que la asignación pertenezca al aprendiz logueado
        cursor.execute(
            "SELECT a.id_asignacion, a.estado, a.fecha_entrega_real, "
            "ac.id_actividad, ac.nombre AS actividad_nombre, "
            "ac.descripcion AS actividad_descripcion, ac.criterios_evaluacion, "
            "ac.fecha_limite, f.nombre AS fase_nombre, "
            "p.id_proyecto, p.nombre_proyecto "
            "FROM asignaciones a "
            "JOIN integrantes i ON a.id_integrante = i.id_integrante "
            "JOIN actividades ac ON a.id_actividad = ac.id_actividad "
            "JOIN fases f ON ac.id_fase = f.id_fase "
            "JOIN proyectos p ON f.id_proyecto = p.id_proyecto "
            "WHERE a.id_asignacion = %s AND i.id_aprendiz = %s AND i.estado = 'activo'",
            (id_asignacion, id_aprendiz),
        )
        entrega = cursor.fetchone()
        if not entrega:
            flash("No se encontró la entrega solicitada.", "error")
            return redirect(url_for("aprendiz.panel"))

        # --- Procesar subida de nueva versión (RF16, RF18) ---
        if request.method == "POST":
            comentario = request.form.get("comentario", "").strip()
            enlace = request.form.get("enlace", "").strip()
            nombre_enlace = request.form.get("nombre_enlace", "").strip()
            archivo = request.files.get("archivo")
            tiene_archivo = bool(archivo and archivo.filename and archivo.filename.strip())

            if not enlace and not tiene_archivo:
                flash("Debes adjuntar al menos un enlace o un archivo de evidencia.", "error")
                return redirect(
                    url_for("aprendiz.detalle_entrega", id_asignacion=id_asignacion)
                )

            if len(comentario) > 255:
                flash("El comentario de la versión no puede superar 255 caracteres.", "error")
                return redirect(
                    url_for("aprendiz.detalle_entrega", id_asignacion=id_asignacion)
                )

            if enlace:
                if len(enlace) > 500 or not enlace.startswith(("http://", "https://")):
                    flash("El enlace debe comenzar por http:// o https://.", "error")
                    return redirect(
                        url_for("aprendiz.detalle_entrega", id_asignacion=id_asignacion)
                    )

            nombre_guardado = None
            nombre_original_archivo = None
            if tiene_archivo:
                if not _extension_permitida(archivo.filename):
                    flash(
                        "Tipo de archivo no permitido. Usa PDF, Office, ZIP, imagen o TXT.",
                        "error",
                    )
                    return redirect(
                        url_for("aprendiz.detalle_entrega", id_asignacion=id_asignacion)
                    )
                os.makedirs(UPLOAD_DIR, exist_ok=True)
                seguro = secure_filename(archivo.filename)
                nombre_guardado = f"{uuid.uuid4().hex[:12]}_{seguro}"
                nombre_original_archivo = archivo.filename[:255]
                archivo.save(os.path.join(UPLOAD_DIR, nombre_guardado))

            try:
                cursor.execute(
                    "SELECT COALESCE(MAX(numero_version), 0) + 1 AS siguiente "
                    "FROM versiones WHERE id_asignacion = %s",
                    (id_asignacion,),
                )
                siguiente_version = int(cursor.fetchone()["siguiente"])

                cursor.execute(
                    "INSERT INTO versiones (numero_version, comentario, id_asignacion) "
                    "VALUES (%s, %s, %s)",
                    (siguiente_version, comentario or None, id_asignacion),
                )
                id_version = cursor.lastrowid

                if enlace:
                    cursor.execute(
                        "INSERT INTO evidencias (tipo, ruta_o_url, nombre_original, id_version) "
                        "VALUES ('enlace', %s, %s, %s)",
                        (enlace, (nombre_enlace or enlace)[:255], id_version),
                    )

                if nombre_guardado:
                    cursor.execute(
                        "INSERT INTO evidencias (tipo, ruta_o_url, nombre_original, id_version) "
                        "VALUES ('archivo', %s, %s, %s)",
                        (nombre_guardado, nombre_original_archivo, id_version),
                    )

                cursor.execute(
                    "UPDATE asignaciones "
                    "SET estado = 'entregada', fecha_entrega_real = NOW() "
                    "WHERE id_asignacion = %s",
                    (id_asignacion,),
                )
                conexion.commit()
            except Exception:
                conexion.rollback()
                if nombre_guardado:
                    ruta_tmp = os.path.join(UPLOAD_DIR, nombre_guardado)
                    if os.path.exists(ruta_tmp):
                        os.remove(ruta_tmp)
                raise

            flash(f"Versión {siguiente_version} enviada correctamente.", "exito")
            return redirect(
                url_for("aprendiz.detalle_entrega", id_asignacion=id_asignacion)
            )

        # --- Cargar historial de versiones, evidencias, retroalimentaciones y nota ---
        cursor.execute(
            "SELECT id_version, numero_version, comentario, fecha_envio "
            "FROM versiones WHERE id_asignacion = %s "
            "ORDER BY numero_version DESC",
            (id_asignacion,),
        )
        versiones = cursor.fetchall()

        if versiones:
            ids_version = [v["id_version"] for v in versiones]
            placeholders = ", ".join(["%s"] * len(ids_version))

            cursor.execute(
                f"SELECT id_evidencia, tipo, ruta_o_url, nombre_original, id_version "
                f"FROM evidencias WHERE id_version IN ({placeholders}) "
                f"ORDER BY id_evidencia",
                tuple(ids_version),
            )
            ev_por_version = {}
            for ev in cursor.fetchall():
                ev_por_version.setdefault(ev["id_version"], []).append(ev)

            cursor.execute(
                f"SELECT r.comentario, r.solicita_nueva_version, r.fecha, r.id_version, "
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
                version["evidencias"] = ev_por_version.get(version["id_version"], [])
                version["retroalimentaciones"] = retros_por_version.get(
                    version["id_version"], []
                )

        cursor.execute(
            "SELECT calificacion, estado, observacion_final, fecha "
            "FROM calificaciones WHERE id_asignacion = %s",
            (id_asignacion,),
        )
        calificacion = cursor.fetchone()
    finally:
        cursor.close()
        conexion.close()

    return render_template(
        "aprendiz/entrega.html",
        aprendiz=aprendiz,
        no_leidas=no_leidas,
        entrega=entrega,
        versiones=versiones,
        calificacion=calificacion,
        pagina_activa="proyectos",
    )


@aprendiz_bp.route("/calificaciones")
@rol_requerido("aprendiz")
def calificaciones():
    """Boletín de calificaciones del aprendiz por proyecto y actividad (RF19)."""
    aprendiz = _aprendiz_actual()
    id_aprendiz = aprendiz["id"]

    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        no_leidas = _contar_notificaciones_no_leidas(cursor, id_aprendiz)

        cursor.execute(
            "SELECT c.calificacion, c.estado AS concepto, c.observacion_final, c.fecha, "
            "a.id_asignacion, ac.nombre AS actividad_nombre, "
            "f.nombre AS fase_nombre, p.nombre_proyecto "
            "FROM calificaciones c "
            "JOIN asignaciones a ON c.id_asignacion = a.id_asignacion "
            "JOIN integrantes i ON a.id_integrante = i.id_integrante "
            "JOIN actividades ac ON a.id_actividad = ac.id_actividad "
            "JOIN fases f ON ac.id_fase = f.id_fase "
            "JOIN proyectos p ON f.id_proyecto = p.id_proyecto "
            "WHERE i.id_aprendiz = %s "
            "ORDER BY c.fecha DESC",
            (id_aprendiz,),
        )
        notas = cursor.fetchall()
    finally:
        cursor.close()
        conexion.close()

    promedio = None
    if notas:
        promedio = sum(float(n["calificacion"]) for n in notas) / len(notas)

    return render_template(
        "aprendiz/calificaciones.html",
        aprendiz=aprendiz,
        no_leidas=no_leidas,
        notas=notas,
        promedio=promedio,
        pagina_activa="calificaciones",
    )


@aprendiz_bp.route("/evidencia/<int:id_evidencia>")
@login_requerido
def descargar_evidencia(id_evidencia):
    """Descarga protegida de archivos de evidencia (RNF07): solo dueño o su instructor."""
    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT ev.tipo, ev.ruta_o_url, ev.nombre_original, "
            "i.id_aprendiz, p.id_instructor "
            "FROM evidencias ev "
            "JOIN versiones v ON ev.id_version = v.id_version "
            "JOIN asignaciones a ON v.id_asignacion = a.id_asignacion "
            "JOIN integrantes i ON a.id_integrante = i.id_integrante "
            "JOIN proyectos p ON i.id_proyecto = p.id_proyecto "
            "WHERE ev.id_evidencia = %s",
            (id_evidencia,),
        )
        ev = cursor.fetchone()
    finally:
        cursor.close()
        conexion.close()

    if not ev or ev["tipo"] != "archivo":
        abort(404)

    rol = session.get("rol")
    user_id = session.get("user_id")
    autorizado = (
        (rol == "aprendiz" and ev["id_aprendiz"] == user_id)
        or (rol == "instructor" and ev["id_instructor"] == user_id)
    )
    if not autorizado:
        abort(403)

    ruta_completa = os.path.join(UPLOAD_DIR, ev["ruta_o_url"])
    if not os.path.isfile(ruta_completa):
        abort(404)

    return send_from_directory(
        UPLOAD_DIR,
        ev["ruta_o_url"],
        as_attachment=True,
        download_name=ev["nombre_original"] or ev["ruta_o_url"],
    )
