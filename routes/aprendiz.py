"""Rutas del módulo del aprendiz (Módulo 3).

Responsabilidades del SRS:
- RF14: Consulta de proyectos asignados
- RF15: Consulta de actividades
- RF16 y RF18: Carga de avances/evidencias y subida de versiones
- RF17, RF19 y RF20: Ver retroalimentación, calificaciones e historial
"""

from flask import Blueprint

aprendiz_bp = Blueprint("aprendiz", __name__, url_prefix="/aprendiz")


@aprendiz_bp.route("/panel")
def panel():
    """Ruta temporal para el panel principal del aprendiz (RF14)."""
    return "pendiente: panel del aprendiz"


@aprendiz_bp.route("/proyecto/<int:id_proyecto>")
def ver_proyecto(id_proyecto):
    """Ruta temporal para ver actividades de un proyecto asignado (RF15)."""
    return f"pendiente: actividades del proyecto {id_proyecto}"


@aprendiz_bp.route("/entrega/<int:id_asignacion>")
def detalle_entrega(id_asignacion):
    """Ruta temporal para subir evidencias/versiones y ver notas (RF16-RF20)."""
    return f"pendiente: entrega {id_asignacion} del aprendiz"
