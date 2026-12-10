/* ==========================================================================
   Interacción de la pantalla Configuración (/configuracion).
   Conecta los 3 botones de tema con window.FormaticTema (static/js/tema.js).
   ========================================================================== */
document.addEventListener("DOMContentLoaded", function () {
    const botonesTema = document.querySelectorAll("[data-modo-tema]");
    const etiquetaEstado = document.getElementById("estadoTema");

    // Si no existen los controles o el gestor de tema, salimos sin error
    if (!botonesTema.length || !window.FormaticTema) {
        return;
    }

    const textosEstado = {
        claro: "Modo claro activo",
        oscuro: "Modo oscuro activo",
        sistema: "Siguiendo el tema del dispositivo",
    };

    // Marca el botón elegido y actualiza la nota de estado
    function sincronizarBotones(modoActual) {
        botonesTema.forEach(function (btn) {
            const esActivo = btn.dataset.modoTema === modoActual;
            btn.classList.toggle("activo", esActivo);
            btn.setAttribute("aria-pressed", esActivo ? "true" : "false");
        });

        if (etiquetaEstado) {
            etiquetaEstado.textContent = textosEstado[modoActual] || textosEstado.claro;
        }
    }

    // Estado inicial según la preferencia guardada
    sincronizarBotones(window.FormaticTema.obtener());

    // Al hacer clic en una tarjeta de tema, aplicamos y guardamos al instante
    botonesTema.forEach(function (btn) {
        btn.addEventListener("click", function () {
            const modoElegido = btn.dataset.modoTema;
            window.FormaticTema.aplicar(modoElegido);
            sincronizarBotones(modoElegido);
        });
    });
});
