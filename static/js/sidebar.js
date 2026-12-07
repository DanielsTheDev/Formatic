(function () {
  const sidebar = document.getElementById("sidebarMenu");
  const overlay = document.getElementById("sidebarOverlay");
  const btnAbrir = document.getElementById("btnAbrirMenu");
  const btnCerrar = document.getElementById("btnCerrarMenu");

  if (!sidebar || !btnAbrir) return;

  function abrirMenu() {
    sidebar.classList.add("abierta");
    if (overlay) overlay.hidden = false;
    btnAbrir.setAttribute("aria-expanded", "true");
    document.body.classList.add("menu-movil-abierto");
  }

  function cerrarMenu() {
    sidebar.classList.remove("abierta");
    if (overlay) overlay.hidden = true;
    btnAbrir.setAttribute("aria-expanded", "false");
    document.body.classList.remove("menu-movil-abierto");
  }

  btnAbrir.addEventListener("click", function () {
    if (sidebar.classList.contains("abierta")) {
      cerrarMenu();
    } else {
      abrirMenu();
    }
  });

  if (btnCerrar) {
    btnCerrar.addEventListener("click", cerrarMenu);
  }

  if (overlay) {
    overlay.addEventListener("click", cerrarMenu);
  }

  sidebar.querySelectorAll("a").forEach(function (enlace) {
    enlace.addEventListener("click", cerrarMenu);
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && sidebar.classList.contains("abierta")) {
      cerrarMenu();
    }
  });

  window.addEventListener("resize", function () {
    if (window.innerWidth >= 768 && sidebar.classList.contains("abierta")) {
      cerrarMenu();
    }
  });
})();
