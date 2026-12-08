(function () {
  const loader = document.getElementById("pageLoader");
  if (!loader) return;

  function ocultarLoader() {
    loader.classList.add("oculto");
  }

  function mostrarLoader() {
    loader.classList.remove("oculto");
  }

  // Ocultar al terminar de cargar o al volver con el botón Atrás del navegador
  if (document.readyState === "complete") {
    ocultarLoader();
  } else {
    window.addEventListener("load", ocultarLoader);
  }
  window.addEventListener("pageshow", ocultarLoader);

  // Mostrar al navegar a otra ruta interna (ignorando descargas, anclas y nuevas pestañas)
  document.addEventListener("click", function (event) {
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.ctrlKey ||
      event.metaKey ||
      event.shiftKey ||
      event.altKey
    ) {
      return;
    }

    const enlace = event.target.closest("a[href]");
    if (!enlace) return;

    const href = enlace.getAttribute("href") || "";
    if (
      !href ||
      href.startsWith("#") ||
      href.startsWith("mailto:") ||
      href.startsWith("tel:") ||
      href.startsWith("javascript:") ||
      enlace.hasAttribute("download") ||
      enlace.target === "_blank"
    ) {
      return;
    }

    let destino;
    try {
      destino = new URL(enlace.href, window.location.href);
    } catch (e) {
      return;
    }

    // No activar en enlaces externos, anclas de la misma página ni descargas
    if (destino.origin !== window.location.origin) return;
    if (
      destino.pathname === window.location.pathname &&
      destino.search === window.location.search &&
      destino.hash
    ) {
      return;
    }
    if (
      destino.pathname.endsWith("/csv") ||
      destino.pathname.includes("/evidencia/")
    ) {
      return;
    }

    mostrarLoader();
  });

  // Mostrar al enviar un formulario válido (después de validaciones como login.js)
  document.addEventListener("submit", function (event) {
    if (event.defaultPrevented) return;
    mostrarLoader();
  });
})();
