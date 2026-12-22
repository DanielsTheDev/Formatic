(function () {
  const modales = document.querySelectorAll(".modal-backdrop");
  const botonesAbrir = document.querySelectorAll("[data-abrir-modal]");

  function abrirModal(modal) {
    if (!modal) return;
    modal.hidden = false;
    document.body.classList.add("modal-abierto");
    const primerCampo = modal.querySelector("input, select, textarea");
    if (primerCampo) primerCampo.focus();
  }

  function cerrarModal(modal) {
    if (!modal) return;
    modal.hidden = true;
    const algunAbierto = Array.from(modales).some(function (m) {
      return !m.hidden;
    });
    if (!algunAbierto) {
      document.body.classList.remove("modal-abierto");
    }
  }

  botonesAbrir.forEach(function (btn) {
    btn.addEventListener("click", function () {
      const targetId = btn.getAttribute("data-abrir-modal");
      abrirModal(document.getElementById(targetId));
    });
  });

  modales.forEach(function (modal) {
    modal.addEventListener("click", function (event) {
      if (event.target === modal) {
        cerrarModal(modal);
      }
    });

    modal.querySelectorAll("[data-cerrar-modal]").forEach(function (btnCerrar) {
      btnCerrar.addEventListener("click", function () {
        cerrarModal(modal);
      });
    });
  });

  // Si algún modal ya viene abierto desde servidor (error de validación), bloqueamos el scroll
  if (Array.from(modales).some(function (m) { return !m.hidden; })) {
    document.body.classList.add("modal-abierto");
  }

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      modales.forEach(function (modal) {
        if (!modal.hidden) cerrarModal(modal);
      });
    }
  });

  // Buscador y contador del modal "Agregar aprendices"
  const buscador = document.getElementById("buscarAprendizDetalle");
  const lista = document.getElementById("listaAprendicesDetalle");
  const contador = document.getElementById("contadorAprendicesDetalle");
  const sinResultados = document.getElementById("sinResultadosDetalle");

  function actualizarContador() {
    if (!lista || !contador) return;
    const total = lista.querySelectorAll('input[name="aprendices"]:checked').length;
    contador.textContent =
      total === 1 ? "1 seleccionado" : `${total} seleccionados`;
  }

  if (lista) {
    lista.addEventListener("change", actualizarContador);
    actualizarContador();
  }

  if (buscador && lista) {
    buscador.addEventListener("input", function () {
      const termino = this.value.trim().toLowerCase();
      const items = lista.querySelectorAll(".aprendiz-item");
      let visibles = 0;

      items.forEach(function (item) {
        const texto = item.dataset.filtro || "";
        const coincide = !termino || texto.includes(termino);
        item.hidden = !coincide;
        if (coincide) visibles += 1;
      });

      if (sinResultados) {
        sinResultados.hidden = visibles > 0;
      }
    });
  }
})();
