(function () {
  const form = document.getElementById("loginForm");
  const rolSelect = document.getElementById("rol");
  const documentoInput = document.getElementById("documento");
  const passwordInput = document.getElementById("password");
  const togglePwBtn = document.getElementById("togglePw");

  const rolError = document.getElementById("rolError");
  const docError = document.getElementById("emailError");
  const pwError = document.getElementById("pwError");

  const loginAlert = document.getElementById("loginAlert");
  const loginAlertText = document.getElementById("loginAlertText");
  const loginAlertClose = document.getElementById("loginAlertClose");

  if (togglePwBtn && passwordInput) {
    togglePwBtn.addEventListener("click", function () {
      const isPassword = passwordInput.type === "password";
      passwordInput.type = isPassword ? "text" : "password";
      togglePwBtn.setAttribute("aria-pressed", String(isPassword));
      togglePwBtn.setAttribute(
        "aria-label",
        isPassword ? "Ocultar contraseña" : "Mostrar contraseña",
      );

      const icon = togglePwBtn.querySelector("i");
      if (icon) {
        icon.classList.toggle("fa-eye", !isPassword);
        icon.classList.toggle("fa-eye-slash", isPassword);
      }
    });
  }

  if (documentoInput) {
    documentoInput.addEventListener("input", function () {
      this.value = this.value.replace(/\D+/g, "");
      if (docError && docError.textContent) {
        docError.textContent = "";
        documentoInput.removeAttribute("aria-invalid");
      }
    });
  }

  if (rolSelect && rolError) {
    rolSelect.addEventListener("change", function () {
      rolError.textContent = "";
      rolSelect.removeAttribute("aria-invalid");
    });
  }

  if (passwordInput && pwError) {
    passwordInput.addEventListener("input", function () {
      pwError.textContent = "";
      passwordInput.removeAttribute("aria-invalid");
    });
  }

  let alertTimer;
  let alertStartTime = 0;
  let alertRemaining = 5000;

  function ocultarAlerta() {
    if (!loginAlert || loginAlert.hidden) return;
    clearTimeout(alertTimer);
    loginAlert.classList.add("saliendo");
    alertTimer = setTimeout(function () {
      loginAlert.hidden = true;
      loginAlert.classList.remove("saliendo");
    }, 260);
  }

  function mostrarAlerta(texto) {
    if (!loginAlert || !loginAlertText) return;
    clearTimeout(alertTimer);
    loginAlert.classList.remove("saliendo");
    loginAlertText.textContent = texto;
    loginAlert.hidden = true;
    void loginAlert.offsetWidth; // fuerza al navegador a reiniciar las animaciones
    loginAlert.hidden = false;
    alertRemaining = 5000;
    alertStartTime = Date.now();
    alertTimer = setTimeout(ocultarAlerta, alertRemaining);
  }

  if (loginAlertClose) {
    loginAlertClose.addEventListener("click", ocultarAlerta);
  }

  if (loginAlert) {
    loginAlert.addEventListener("mouseenter", function () {
      if (loginAlert.hidden || loginAlert.classList.contains("saliendo")) return;
      clearTimeout(alertTimer);
      alertRemaining -= Date.now() - alertStartTime;
    });

    loginAlert.addEventListener("mouseleave", function () {
      if (loginAlert.hidden || loginAlert.classList.contains("saliendo")) return;
      alertStartTime = Date.now();
      alertTimer = setTimeout(ocultarAlerta, Math.max(alertRemaining, 300));
    });
  }

  const serverError = document.getElementById("serverError");
  if (form && serverError) {
    form.addEventListener("input", function () {
      serverError.textContent = "";
    });
  }

  if (form) {
    form.addEventListener("submit", function (event) {
      let isValid = true;

      if (loginAlert && loginAlertText) {
        clearTimeout(alertTimer);
        loginAlert.hidden = true;
        loginAlert.classList.remove("saliendo");
        loginAlertText.textContent = "";
      }

        if (rolError) rolError.textContent = "";
        if (docError) docError.textContent = "";
        if (pwError) pwError.textContent = "";
        if (serverError) serverError.textContent = "";

      [rolSelect, documentoInput, passwordInput].forEach(function (el) {
        if (el) el.removeAttribute("aria-invalid");
      });

      if (!rolSelect || !rolSelect.value) {
        isValid = false;
        if (rolSelect) rolSelect.setAttribute("aria-invalid", "true");
        if (rolError)
          rolError.textContent =
            "Selecciona un rol.";
      }

      const docVal = documentoInput ? documentoInput.value.trim() : "";
      if (!docVal) {
        isValid = false;
        if (documentoInput) documentoInput.setAttribute("aria-invalid", "true");
        if (docError) docError.textContent = "Ingresa tu número de documento.";
      } else if (!/^\d{6,12}$/.test(docVal)) {
        isValid = false;
        if (documentoInput) documentoInput.setAttribute("aria-invalid", "true");
        if (docError)
          docError.textContent =
            "El número de documento debe tener entre 6 y 12 dígitos.";
      }

      const pwVal = passwordInput ? passwordInput.value : "";
      if (!pwVal) {
        isValid = false;
        if (passwordInput) passwordInput.setAttribute("aria-invalid", "true");
        if (pwError) pwError.textContent = "Ingresa tu contraseña.";
      }

      if (!isValid) {
        event.preventDefault();
                mostrarAlerta("Por favor corrige los campos marcados antes de continuar.");
        const firstInvalid = form.querySelector('[aria-invalid="true"]');
        if (firstInvalid && typeof firstInvalid.focus === "function") {
          firstInvalid.focus();
        }
      }
    });
  }
})();
