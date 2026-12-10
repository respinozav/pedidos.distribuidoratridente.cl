export const money = new Intl.NumberFormat("es-CL", { style: "currency", currency: "CLP" });

export function formatDateTime(dateValue, options = {}) {
  if (!dateValue) return "-";
  try {
    const d = typeof dateValue === "string" ? new Date(dateValue) : dateValue;
    return new Intl.DateTimeFormat("es-CL", {
      dateStyle: "short",
      timeStyle: "short",
      timeZone: "America/Santiago",
      ...options,
    }).format(d);
  } catch {
    try {
      const d = typeof dateValue === "string" ? new Date(dateValue) : dateValue;
      return new Intl.DateTimeFormat("es-CL", {
        dateStyle: "short",
        timeStyle: "short",
        ...options,
      }).format(d);
    } catch {
      return String(dateValue);
    }
  }
}

export function normalizeAndValidateRut(value) {
  if (value === null || value === undefined) {
    return { valid: true, formatted: null, error: "" };
  }
  const trimmed = String(value).trim();
  if (!trimmed) {
    return { valid: true, formatted: null, error: "" };
  }
  if (!/^[0-9kK.\-\s]+$/.test(trimmed)) {
    return { valid: false, formatted: null, error: "RUT inválido: usa solo números, guion y dígito verificador (0-9 o K)." };
  }
  if (trimmed.includes("-") && !/^[0-9.\s]+-\s*[0-9kK]$/.test(trimmed)) {
    return { valid: false, formatted: null, error: "RUT inválido: formato incorrecto alrededor del guion (ej: 76599560-4)." };
  }

  const clean = trimmed.replace(/[.\-\s]/g, "").toUpperCase();
  if (clean.length < 2) {
    return { valid: false, formatted: null, error: "RUT inválido: ingresa cuerpo y dígito verificador (ej: 76599560-4)." };
  }

  const bodyRaw = clean.slice(0, -1);
  const dv = clean.slice(-1);
  if (!/^\d+$/.test(bodyRaw) || !/^[0-9K]$/.test(dv)) {
    return { valid: false, formatted: null, error: "RUT inválido: ingresa cuerpo numérico y dígito verificador (0-9 o K)." };
  }

  const bodyInt = Number.parseInt(bodyRaw, 10);
  if (!Number.isFinite(bodyInt) || bodyInt <= 0) {
    return { valid: false, formatted: null, error: "RUT inválido." };
  }
  const body = String(bodyInt);

  let total = 0;
  let multiplier = 2;
  for (let i = body.length - 1; i >= 0; i -= 1) {
    total += Number(body[i]) * multiplier;
    multiplier = multiplier === 7 ? 2 : multiplier + 1;
  }

  const remainder = 11 - (total % 11);
  const expectedDv = remainder === 11 ? "0" : remainder === 10 ? "K" : String(remainder);
  if (dv !== expectedDv) {
    return { valid: false, formatted: null, error: "RUT inválido: el dígito verificador no corresponde." };
  }

  const formatted = `${body}-${dv}`;
  if (formatted.length > 20) {
    return { valid: false, formatted: null, error: "El RUT excede el largo máximo permitido." };
  }
  return { valid: true, formatted, error: "" };
}

export function extractApiErrorDetail(requestError, fallback = "Ocurrió un error inesperado.") {
  const detail = requestError?.response?.data?.detail;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const messages = detail
      .map((item) => {
        if (typeof item === "string") return item;
        const raw = item?.msg ? String(item.msg) : "";
        return raw.replace(/^Value error,\s*/i, "").trim();
      })
      .filter(Boolean);
    if (messages.length > 0) {
      return messages.join(". ");
    }
  }
  return fallback;
}

export function attachCustomerRutValidator({ open, onNormalized } = {}) {
  if (!open) return undefined;
  const rutInput = document.getElementById("customer-rut-new");
  const formEl = rutInput?.closest("form");
  if (!rutInput || !formEl) return undefined;

  const fieldWrapper = rutInput.closest("div");
  if (!rutInput.getAttribute("placeholder")) {
    rutInput.setAttribute("placeholder", "Ej: 76599560-4");
  }
  rutInput.setAttribute("maxlength", "20");

  let feedbackEl = fieldWrapper?.querySelector("[data-rut-feedback]");
  if (!feedbackEl && fieldWrapper) {
    feedbackEl = document.createElement("small");
    feedbackEl.dataset.rutFeedback = "true";
    feedbackEl.className = "form-text d-block mt-1";
    feedbackEl.textContent = "Formato estándar: sin puntos, con guion y K mayúscula.";
    rutInput.after(feedbackEl);
  }

  const showError = (msg) => {
    rutInput.classList.add("is-invalid");
    if (feedbackEl) {
      feedbackEl.className = "text-danger d-block mt-1";
      feedbackEl.textContent = msg;
    }
  };

  const clearError = () => {
    rutInput.classList.remove("is-invalid");
    if (feedbackEl) {
      feedbackEl.className = "form-text d-block mt-1";
      feedbackEl.textContent = "Formato estándar: sin puntos, con guion y K mayúscula.";
    }
  };

  const onInput = () => {
    if (rutInput.classList.contains("is-invalid")) {
      clearError();
    }
  };

  const onBlur = () => {
    const check = normalizeAndValidateRut(rutInput.value);
    if (!check.valid) {
      showError(check.error);
      return;
    }
    clearError();
    if (check.formatted !== null && check.formatted !== rutInput.value && typeof onNormalized === "function") {
      onNormalized(check.formatted);
    }
  };

  const onSubmitCapture = (event) => {
    const check = normalizeAndValidateRut(rutInput.value);
    if (!check.valid) {
      event.preventDefault();
      event.stopPropagation();
      if (typeof event.stopImmediatePropagation === "function") {
        event.stopImmediatePropagation();
      }
      showError(check.error);
      rutInput.focus();
      return;
    }
    clearError();
    if (check.formatted !== null && check.formatted !== rutInput.value && typeof onNormalized === "function") {
      onNormalized(check.formatted);
    }
  };

  rutInput.addEventListener("input", onInput);
  rutInput.addEventListener("blur", onBlur);
  formEl.addEventListener("submit", onSubmitCapture, true);

  return () => {
    rutInput.removeEventListener("input", onInput);
    rutInput.removeEventListener("blur", onBlur);
    formEl.removeEventListener("submit", onSubmitCapture, true);
  };
}
