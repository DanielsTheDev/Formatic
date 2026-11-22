from flask import Flask, render_template, redirect, url_for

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
    instructor = {
        "nombre": "Carlos",
        "apellido": "Ramírez"}
    proyectos = []
    entregas =  []
    return render_template("instructor/panel.html",
                        instructor = instructor,
                        proyectos = proyectos,
                        entregas = entregas)


if __name__ == "__main__":
    app.run(debug=True)