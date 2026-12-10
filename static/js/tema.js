/* ==========================================================================
   Gestor de tema de FormaTIC ("claro", "oscuro" o "sistema").
   Se carga en <head> para aplicar la preferencia antes de pintar la página
   y evitar el destello blanco al navegar.
   ========================================================================== */
(function () {
    const CLAVE_TEMA = "formatic_tema";
    const MODOS_VALIDOS = ["claro", "oscuro", "sistema"];
    const mediaOscuro = window.matchMedia
        ? window.matchMedia("(prefers-color-scheme: dark)")
        : null;

    // Lee la preferencia guardada; por defecto inicia en modo claro
    function obtenerPreferencia() {
        try {
            const guardado = localStorage.getItem(CLAVE_TEMA);
            return MODOS_VALIDOS.includes(guardado) ? guardado : "claro";
        } catch (_) {
            return "claro";
        }
    }

    // Traduce "sistema" al tema real del dispositivo
    function resolverTemaEfectivo(modo) {
        if (modo === "sistema") {
            return mediaOscuro && mediaOscuro.matches ? "oscuro" : "claro";
        }
        return modo === "oscuro" ? "oscuro" : "claro";
    }

    // Aplica el atributo data-tema en <html> para activar las variables CSS
    function pintarTema(modo) {
        const efectivo = resolverTemaEfectivo(modo);
        if (efectivo === "oscuro") {
            document.documentElement.setAttribute("data-tema", "oscuro");
        } else {
            document.documentElement.removeAttribute("data-tema");
        }
        return efectivo;
    }

    // Guarda la elección del usuario y avisa a cualquier pantalla interesada
    function aplicarTema(modo) {
        const normalizado = MODOS_VALIDOS.includes(modo) ? modo : "claro";
        try {
            localStorage.setItem(CLAVE_TEMA, normalizado);
        } catch (_) {
            // Si el navegador bloquea almacenamiento local, solo aplica en sesión actual
        }
        const efectivo = pintarTema(normalizado);
        window.dispatchEvent(
            new CustomEvent("formatic:tema-cambiado", {
                detail: { modo: normalizado, efectivo: efectivo },
            })
        );
        return efectivo;
    }

    // Ejecución inmediata al cargar el script en <head>
    pintarTema(obtenerPreferencia());

    // Si está en "sistema", reacciona en vivo si el usuario cambia el tema del SO
    if (mediaOscuro && typeof mediaOscuro.addEventListener === "function") {
        mediaOscuro.addEventListener("change", function () {
            if (obtenerPreferencia() === "sistema") {
                pintarTema("sistema");
            }
        });
    }

    // API pública lista para la pantalla de Configuración
    window.FormaticTema = {
        obtener: obtenerPreferencia,
        efectivo: function () {
            return resolverTemaEfectivo(obtenerPreferencia());
        },
        aplicar: aplicarTema,
    };
})();
