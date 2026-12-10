"""Aplicación principal de FormaTIC.

Inicializa Flask y registra los 4 módulos (Blueprints) del sistema para que
cada integrante del equipo pueda trabajar en su propio archivo de rutas:
- routes/auth.py       → páginas públicas y autenticación
- routes/instructor.py → panel del instructor, proyectos y entregas
- routes/aprendiz.py   → panel del aprendiz, evidencias y calificaciones
- routes/reportes.py   → visualización de avances y generación de reportes
"""

from datetime import date, datetime

from flask import Flask

from config import SECRET_KEY
from routes.aprendiz import aprendiz_bp
from routes.auth import auth_bp
from routes.instructor import instructor_bp
from routes.reportes import reportes_bp

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # Límite de subida: 16 MB

# Meses abreviados en español (sin depender del locale del sistema operativo)
MESES_ES = (
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sep", "oct", "nov", "dic",
)


def _normalizar_fecha(valor):
    """Convierte date, datetime o texto ISO a objeto fecha/hora; None si está vacío."""
    if not valor:
        return None
    if isinstance(valor, (datetime, date)):
        return valor
    if isinstance(valor, str):
        texto = valor.strip()
        if not texto:
            return None
        try:
            return datetime.fromisoformat(texto)
        except ValueError:
            try:
                return date.fromisoformat(texto[:10])
            except ValueError:
                return None
    return None


@app.template_filter("fecha_corta")
def filtro_fecha_corta(valor):
    """Formatea una fecha legible en español, ej. '9 oct 2026'."""
    dt = _normalizar_fecha(valor)
    if dt is None:
        return "—"
    return f"{dt.day} {MESES_ES[dt.month - 1]} {dt.year}"


@app.template_filter("fecha_hora")
def filtro_fecha_hora(valor):
    """Formatea fecha y hora en formato 12h, ej. '9 oct 2026, 10:25 a. m.'."""
    dt = _normalizar_fecha(valor)
    if dt is None:
        return "—"
    fecha_txt = f"{dt.day} {MESES_ES[dt.month - 1]} {dt.year}"
    if not isinstance(dt, datetime):
        return fecha_txt
    hora_12 = dt.hour % 12 or 12
    periodo = "a. m." if dt.hour < 12 else "p. m."
    return f"{fecha_txt}, {hora_12}:{dt.minute:02d} {periodo}"

# Registro de los 4 módulos del proyecto
app.register_blueprint(auth_bp)
app.register_blueprint(instructor_bp)
app.register_blueprint(aprendiz_bp)
app.register_blueprint(reportes_bp)


if __name__ == "__main__":
    app.run(debug=True)
