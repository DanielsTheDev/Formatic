// Script mínimo para manejar pestañas accesibles (.ui-tab-btn / .ui-tab-panel)
(function () {
  // Buscar todos los grupos de pestañas que existan en la página
  const contenedores = document.querySelectorAll("[data-tabs]");

  contenedores.forEach(function (contenedor) {
    // Obtener botones de pestaña y sus paneles asociados dentro de este grupo
    const botones = contenedor.querySelectorAll("[data-tab-target]");
    const paneles = contenedor.querySelectorAll("[data-tab-panel]");

    // Función que activa el panel indicado por su id y oculta los demás
    function activarTab(targetId) {
      botones.forEach(function (btn) {
        const esActivo = btn.getAttribute("data-tab-target") === targetId;
        // Agregar o quitar la clase visual .activa
        btn.classList.toggle("activa", esActivo);
        // Actualizar atributo de accesibilidad para lectores de pantalla
        btn.setAttribute("aria-selected", esActivo ? "true" : "false");
      });

      paneles.forEach(function (panel) {
        const esActivo = panel.getAttribute("data-tab-panel") === targetId;
        // Mostrar solo el panel correspondiente y ocultar el resto
        panel.hidden = !esActivo;
      });
    }

    // Escuchar clics en cada botón de pestaña
    botones.forEach(function (btn) {
      btn.addEventListener("click", function () {
        const targetId = btn.getAttribute("data-tab-target");
        activarTab(targetId);
      });
    });

    // Si la URL trae un hash (#integrantes), abrir esa pestaña automáticamente
    const hashInicial = window.location.hash.replace("#", "");
    if (hashInicial) {
      const existe = contenedor.querySelector(
        '[data-tab-target="' + hashInicial + '"]',
      );
      if (existe) {
        activarTab(hashInicial);
      }
    }
  });
})();
