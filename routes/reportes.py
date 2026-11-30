"""Rutas de avances y reportes (Módulo 4).

Responsabilidades del SRS:
- RF08: Visualización de avances por aprendiz y proyecto
- RF12: Generación de reportes de avance
- RF21: Notificaciones del sistema (opcional si alcanza el tiempo)
"""

from flask import Blueprint

from routes.guards import rol_requerido

reportes_bp = Blueprint("reportes", __name__, url_prefix="/reportes")


@reportes_bp.route("/")
@rol_requerido("instructor")
def inicio():
    """Ruta temporal para la vista general de avances y reportes (RF08, RF12)."""
    return "pendiente: vista de reportes y avances"


@reportes_bp.route("/proyecto/<int:id_proyecto>")
@rol_requerido("instructor")
def reporte_proyecto(id_proyecto):
    """Ruta temporal para el reporte de avance de un proyecto (RF12)."""
    return f"pendiente: reporte del proyecto {id_proyecto}"
