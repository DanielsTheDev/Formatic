"""Aplicación principal de FormaTIC.

Inicializa Flask y registra los 4 módulos (Blueprints) del sistema para que
cada integrante del equipo pueda trabajar en su propio archivo de rutas:
- routes/auth.py       → páginas públicas y autenticación
- routes/instructor.py → panel del instructor, proyectos y entregas
- routes/aprendiz.py   → panel del aprendiz, evidencias y calificaciones
- routes/reportes.py   → visualización de avances y generación de reportes
"""

from flask import Flask

from config import SECRET_KEY
from routes.aprendiz import aprendiz_bp
from routes.auth import auth_bp
from routes.instructor import instructor_bp
from routes.reportes import reportes_bp

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # Límite de subida: 16 MB

# Registro de los 4 módulos del proyecto
app.register_blueprint(auth_bp)
app.register_blueprint(instructor_bp)
app.register_blueprint(aprendiz_bp)
app.register_blueprint(reportes_bp)


if __name__ == "__main__":
    app.run(debug=True)
