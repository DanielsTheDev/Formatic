from flask import Flask, render_template, redirect, url_for
from db import get_connection

app = Flask(__name__)


@app.route("/")
@app.route("/inicio")
def landing_page():
    return render_template("landingpage.html")


@app.route("/login")
def login():
    return render_template("login.html")

# --------------RUTAS TEMPORALES---------------------
@app.route("/logout")
def logout():
    return redirect(url_for("login"))

@app.route("/proyecto/crear")
def crear_proyecto():
    return "pendiente: crear proyecto"

@app.route("/proyecto/<int:id_proyecto>")
def ver_proyecto(id_proyecto):
    return f"pendiente: proyecto {id_proyecto}"

@app.route("/entrega/<int:id_asignacion>")
def revisar_entrega(id_asignacion):
    return f"pendiente: entrega {id_asignacion}"
#----------------------------------------------

@app.route("/panel")
def panel():
    id_instructor = 1  # Simulación de un instructor logueado
    conexion = get_connection()
    cursor = conexion.cursor(dictionary=True)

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
    
    
    
    return render_template("instructor/panel.html",
                        instructor=id_instructor,
                        proyectos=proyectos,
                        entregas=entregas)
    
    
if __name__ == "__main__":
    app.run(debug=True)