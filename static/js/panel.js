(function () {
  const modal = document.getElementById("modalCrearProyecto");
  const btnAbrir = document.getElementById("btnAbrirCrearProyecto");
  const btnCerrar = document.getElementById("btnCerrarModal");
  const btnCancelar = document.getElementById("btnCancelarModal");
  const inputNombre = document.getElementById("nombre_proyecto");

  const buscador = document.getElementById("buscarAprendiz");
  const lista = document.getElementById("listaAprendices");
  const contador = document.getElementById("contadorAprendices");
  const sinResultados = document.getElementById("sinResultadosAprendiz");

  function abrirModal() {
    if (!modal) return;
    modal.hidden = false;
    document.body.classList.add("modal-abierto");
    if (inputNombre) inputNombre.focus();
  }

  function cerrarModal() {
    if (!modal) return;
    modal.hidden = true;
    document.body.classList.remove("modal-abierto");
  }

  function actualizarContador() {
    if (!lista || !contador) return;
    const total = lista.querySelectorAll('input[name="aprendices"]:checked').length;
    contador.textContent =
      total === 1 ? "1 seleccionado" : `${total} seleccionados`;
  }

  if (btnAbrir) {
    btnAbrir.addEventListener("click", abrirModal);
  }

  if (btnCerrar) {
    btnCerrar.addEventListener("click", cerrarModal);
  }

  if (btnCancelar) {
    btnCancelar.addEventListener("click", cerrarModal);
  }

  if (modal) {
    // Cerrar al hacer clic fuera de la tarjeta
    modal.addEventListener("click", function (event) {
      if (event.target === modal) {
        cerrarModal();
      }
    });

    // Si vino abierto desde el servidor (por error de validación), bloquear scroll
    if (!modal.hidden) {
      document.body.classList.add("modal-abierto");
    }
  }

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && modal && !modal.hidden) {
      cerrarModal();
    }
  });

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
