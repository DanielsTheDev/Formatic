"""Decoradores de control de acceso por sesión y rol (RNF06).

Permiten proteger cualquier ruta en una sola línea:
- @login_requerido           → exige haber iniciado sesión (cualquier rol).
- @rol_requerido("instructor") → exige sesión activa y ese rol específico.
"""

from functools import wraps

from flask import redirect, session, url_for


def login_requerido(vista):
    """Redirige al login si no existe una sesión iniciada."""
    @wraps(vista)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth.login"))
        return vista(*args, **kwargs)

    return wrapper


def rol_requerido(*roles_permitidos):
    """Exige sesión activa y que el rol del usuario esté entre los permitidos."""
    def decorador(vista):
        @wraps(vista)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("auth.login"))

            rol_actual = session.get("rol")
            if rol_actual not in roles_permitidos:
                # Si está logueado pero con otro rol, lo enviamos a su propio panel
                if rol_actual == "instructor":
                    return redirect(url_for("instructor.panel"))
                if rol_actual == "aprendiz":
                    return redirect(url_for("aprendiz.panel"))
                return redirect(url_for("auth.login"))

            return vista(*args, **kwargs)

        return wrapper

    return decorador
