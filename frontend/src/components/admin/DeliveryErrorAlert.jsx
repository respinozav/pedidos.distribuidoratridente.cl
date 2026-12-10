import React, { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  Database,
  Mail,
  MailWarning,
  MessageSquare,
  Package,
  RefreshCw,
  RotateCcw,
  Search,
  ShoppingBag,
  Users,
  X,
} from "lucide-react";
import Swal from "sweetalert2";
import { api, getStoredSession } from "../../services/api";

const timeFormatter = new Intl.DateTimeFormat("es-CL", {
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

// Almacén en memoria compartido entre instancias del botón de errores de hoy
let cachedState = {
  envioLogs: [],
  envioTotal: 0,
  defontanaLogs: [],
  defontanaTotal: 0,
};
let isFetchingErrorLogs = false;
const errorSubscribers = new Set();

function isSuperAdminUser() {
  const session = getStoredSession();
  if (!session || session.role !== "admin") return false;
  const roleName = (
    session.adminProfile?.rol?.nombre ||
    session.payload?.role ||
    ""
  )
    .trim()
    .toUpperCase();
  return roleName === "ADMINISTRADOR";
}

export async function refreshDeliveryErrorLogs() {
  if (!isSuperAdminUser()) {
    cachedState = {
      envioLogs: [],
      envioTotal: 0,
      defontanaLogs: [],
      defontanaTotal: 0,
    };
    errorSubscribers.forEach((fn) => fn(cachedState));
    return;
  }
  if (isFetchingErrorLogs) return;
  isFetchingErrorLogs = true;
  try {
    const [envioRes, defontanaRes] = await Promise.allSettled([
      api.get("/admin/pedidos/logs/errores-hoy", { params: { page: 1, page_size: 100 } }),
      api.get("/admin/defontana/logs/errores-hoy", { params: { page: 1, page_size: 100 } }),
    ]);

    const nextState = { ...cachedState };

    if (envioRes.status === "fulfilled") {
      const items = Array.isArray(envioRes.value.data?.items) ? envioRes.value.data.items : [];
      const total = typeof envioRes.value.data?.total === "number" ? envioRes.value.data.total : items.length;
      nextState.envioLogs = items;
      nextState.envioTotal = total;
    }

    if (defontanaRes.status === "fulfilled") {
      const items = Array.isArray(defontanaRes.value.data?.items) ? defontanaRes.value.data.items : [];
      const total = typeof defontanaRes.value.data?.total === "number" ? defontanaRes.value.data.total : items.length;
      nextState.defontanaLogs = items;
      nextState.defontanaTotal = total;
    }

    cachedState = nextState;
    errorSubscribers.forEach((fn) => fn(cachedState));
  } catch (err) {
    console.error("Error al cargar alertas de logs de hoy:", err);
  } finally {
    isFetchingErrorLogs = false;
  }
}

export default function DeliveryErrorAlert() {
  const [canView] = useState(() => isSuperAdminUser());
  const [alertState, setAlertState] = useState(cachedState);
  const [modalOpen, setModalOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState("ALL"); // "ALL" | "ENVIO" | "DEFONTANA"
  const [searchTerm, setSearchTerm] = useState("");
  const [expandedRowKey, setExpandedRowKey] = useState(null);
  const [retryingKey, setRetryingKey] = useState(null);

  useEffect(() => {
    if (!canView) return undefined;

    const subscriber = (next) => setAlertState(next);
    errorSubscribers.add(subscriber);

    setAlertState(cachedState);
    refreshDeliveryErrorLogs();

    const interval = setInterval(refreshDeliveryErrorLogs, 60000);
    const onFocus = () => refreshDeliveryErrorLogs();
    const onCustomRefresh = () => refreshDeliveryErrorLogs();

    window.addEventListener("focus", onFocus);
    window.addEventListener("delivery-error-refresh", onCustomRefresh);

    return () => {
      errorSubscribers.delete(subscriber);
      clearInterval(interval);
      window.removeEventListener("focus", onFocus);
      window.removeEventListener("delivery-error-refresh", onCustomRefresh);
    };
  }, [canView]);

  useEffect(() => {
    if (!modalOpen) return undefined;
    const onKeyDown = (event) => {
      if (event.key === "Escape") {
        setModalOpen(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [modalOpen]);

  const combinedLogs = useMemo(() => {
    const envioItems = alertState.envioLogs.map((log) => ({
      ...log,
      _source: "ENVIO",
      _rowKey: `ENVIO-${log.id}`,
      _referencia: log.destinatario || "-",
      _orderLabel: log.pedido_id ? `#${log.pedido_id.slice(0, 8).toUpperCase()}` : "Sin pedido",
    }));

    const defontanaItems = alertState.defontanaLogs.map((log) => ({
      ...log,
      _source: "DEFONTANA",
      _rowKey: `DEFONTANA-${log.id}`,
      _referencia: log.referencia || "-",
      _orderLabel: log.pedido_id
        ? `#${log.pedido_id.slice(0, 8).toUpperCase()}`
        : log.folio
        ? `Folio ${log.folio}`
        : log.tipo_operacion,
    }));

    return [...envioItems, ...defontanaItems].sort((a, b) => {
      const ta = a.created_at ? new Date(a.created_at).getTime() : 0;
      const tb = b.created_at ? new Date(b.created_at).getTime() : 0;
      return tb - ta;
    });
  }, [alertState]);

  const filteredLogs = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return combinedLogs.filter((log) => {
      if (activeTab !== "ALL" && log._source !== activeTab) return false;
      if (!q) return true;
      return (
        log._orderLabel.toLowerCase().includes(q) ||
        log._referencia.toLowerCase().includes(q) ||
        (log.canal && log.canal.toLowerCase().includes(q)) ||
        (log.tipo_operacion && log.tipo_operacion.toLowerCase().includes(q)) ||
        (log.accion && log.accion.toLowerCase().includes(q)) ||
        (log.mensaje && log.mensaje.toLowerCase().includes(q)) ||
        (log.error && log.error.toLowerCase().includes(q))
      );
    });
  }, [combinedLogs, activeTab, searchTerm]);

  if (!canView) return null;

  const envioTotal = alertState.envioTotal;
  const defontanaTotal = alertState.defontanaTotal;
  const errorTotal = envioTotal + defontanaTotal;

  const handleOpenModal = async () => {
    setSearchTerm("");
    setActiveTab("ALL");
    setExpandedRowKey(null);
    setModalOpen(true);
    setLoading(true);
    try {
      await refreshDeliveryErrorLogs();
    } finally {
      setLoading(false);
    }
  };

  const handleManualRefresh = async () => {
    setLoading(true);
    try {
      await refreshDeliveryErrorLogs();
    } finally {
      setLoading(false);
    }
  };

  const handleCopyError = (text) => {
    navigator.clipboard.writeText(text);
    Swal.fire({
      toast: true,
      position: "top-end",
      icon: "success",
      title: "Error copiado al portapapeles",
      showConfirmButton: false,
      timer: 1500,
    });
  };

  const handleRetryEnvio = async (log) => {
    if (!log.pedido_id || retryingKey) return;

    const confirmResult = await Swal.fire({
      title: "¿Reenviar notificaciones?",
      text: "Se generará nuevamente el PDF y se reenviarán los avisos por WhatsApp y correo para este pedido.",
      icon: "question",
      showCancelButton: true,
      confirmButtonColor: "#0f766e",
      cancelButtonColor: "#64748b",
      confirmButtonText: "Sí, reenviar ahora",
      cancelButtonText: "Cancelar",
    });

    if (!confirmResult.isConfirmed) return;

    setRetryingKey(log._rowKey);
    try {
      await api.post(`/admin/pedidos/${log.pedido_id}/reintentar-notificaciones`);
      Swal.fire({
        icon: "success",
        title: "Reintento en curso",
        text: "Las notificaciones se están procesando en segundo plano.",
        timer: 2200,
        showConfirmButton: false,
      });
      setTimeout(() => {
        refreshDeliveryErrorLogs();
        window.dispatchEvent(new CustomEvent("delivery-error-refresh"));
      }, 2000);
    } catch (err) {
      const isRateLimit = err.response?.status === 429;
      Swal.fire({
        icon: isRateLimit ? "warning" : "error",
        title: isRateLimit ? "Límite de reenvío alcanzado" : "No fue posible reintentar",
        text: err.response?.data?.detail ?? "Ocurrió un error al solicitar el reintento.",
      });
    } finally {
      setTimeout(() => setRetryingKey(null), 3000);
    }
  };

  const handleRetryDefontana = async (log) => {
    if (!log.pedido_id || retryingKey) return;

    const confirmResult = await Swal.fire({
      title: "¿Reintentar sincronización con Defontana?",
      text: "Se intentará emitir o actualizar nuevamente este pedido en Defontana ERP.",
      icon: "question",
      showCancelButton: true,
      confirmButtonColor: "#0f766e",
      cancelButtonColor: "#64748b",
      confirmButtonText: "Sí, sincronizar ahora",
      cancelButtonText: "Cancelar",
    });

    if (!confirmResult.isConfirmed) return;

    setRetryingKey(log._rowKey);
    try {
      const { data } = await api.post(`/admin/pedidos/${log.pedido_id}/sync-defontana`);
      if (data?.success) {
        Swal.fire({
          icon: "success",
          title: "Sincronización exitosa",
          text: data.message || "Pedido sincronizado correctamente con Defontana.",
          timer: 2200,
          showConfirmButton: false,
        });
      } else {
        Swal.fire({
          icon: "warning",
          title: "Defontana rechazó la sincronización",
          text: data?.message || "Revisa el detalle del error registrado.",
        });
      }
      await refreshDeliveryErrorLogs();
      window.dispatchEvent(new CustomEvent("delivery-error-refresh"));
    } catch (err) {
      Swal.fire({
        icon: "error",
        title: "No fue posible sincronizar",
        text: err.response?.data?.detail ?? "Ocurrió un error al sincronizar con Defontana.",
      });
    } finally {
      setRetryingKey(null);
    }
  };

  const renderSourceAndDetailBadges = (log) => {
    if (log._source === "DEFONTANA") {
      return (
        <div className="d-flex flex-column gap-1 align-items-start">
          <span className="badge bg-dark text-white" style={{ fontSize: "0.68rem" }}>
            <Database size={11} className="me-1" />
            Defontana
          </span>
          {log.tipo_operacion === "PEDIDO" ? (
            <span className="badge-channel badge-email-admin">
              <ShoppingBag size={12} /> Pedido
            </span>
          ) : log.tipo_operacion === "PRODUCTO" ? (
            <span className="badge-channel badge-email-client">
              <Package size={12} /> Producto
            </span>
          ) : (
            <span className="badge-channel badge-whatsapp">
              <Users size={12} /> {log.tipo_operacion || "Cliente"}
            </span>
          )}
        </div>
      );
    }

    return (
      <div className="d-flex flex-column gap-1 align-items-start">
        <span className="badge bg-secondary text-white" style={{ fontSize: "0.68rem" }}>
          <Mail size={11} className="me-1" />
          Envíos
        </span>
        {log.canal === "WHATSAPP" ? (
          <span className="badge-channel badge-whatsapp">
            <MessageSquare size={12} /> WhatsApp
          </span>
        ) : log.canal === "EMAIL_ADMIN" ? (
          <span className="badge-channel badge-email-admin">
            <Mail size={12} /> Correo Admin
          </span>
        ) : log.canal === "EMAIL_CLIENTE" ? (
          <span className="badge-channel badge-email-client">
            <Mail size={12} /> Correo Cliente
          </span>
        ) : (
          <span className="badge-channel badge-system">Sistema</span>
        )}
      </div>
    );
  };

  return (
    <div className="delivery-error-container">
      <button
        type="button"
        className={`delivery-error-alert-btn ${modalOpen ? "is-active" : ""} ${errorTotal > 0 ? "has-errors" : ""}`}
        onClick={handleOpenModal}
        title={
          errorTotal > 0
            ? `${errorTotal} error(es) hoy (Envíos: ${envioTotal} · Defontana: ${defontanaTotal})`
            : "Logs de Envíos y Defontana: sin errores hoy"
        }
        aria-label="Alertas de errores en logs de envíos y Defontana de hoy"
        aria-expanded={modalOpen}
      >
        <MailWarning size={19} className="delivery-error-alert-icon" />
        {errorTotal > 0 && (
          <span className="stock-alert-badge">
            {errorTotal > 99 ? "99+" : errorTotal}
          </span>
        )}
      </button>

      {modalOpen &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            className="modal-backdrop-custom stock-alert-backdrop"
            role="presentation"
            onClick={() => setModalOpen(false)}
          >
            <div
              className="category-modal stock-alert-modal"
              role="dialog"
              aria-modal="true"
              aria-labelledby="delivery-error-alert-title"
              onClick={(e) => e.stopPropagation()}
              style={{ maxWidth: "980px", width: "95%" }}
            >
              <header>
                <div>
                  <p className="eyebrow mb-1">LOGS DE ERRORES · HOY</p>
                  <h2 id="delivery-error-alert-title" className="d-flex align-items-center gap-2">
                    <span>Alertas de Envíos y Defontana</span>
                    {errorTotal > 0 && (
                      <span
                        className="badge bg-danger text-white rounded-pill px-2 py-1"
                        style={{ fontSize: "0.75rem" }}
                      >
                        {errorTotal}
                      </span>
                    )}
                  </h2>
                </div>
                <button
                  type="button"
                  className="icon-button"
                  onClick={() => setModalOpen(false)}
                  aria-label="Cerrar modal"
                >
                  <X size={19} />
                </button>
              </header>

              <div className="modal-body-custom">
                {loading && combinedLogs.length === 0 ? (
                  <p className="text-center text-secondary py-4 mb-0">
                    Consultando logs de errores de hoy...
                  </p>
                ) : errorTotal === 0 ? (
                  <div className="stock-alert-empty-state">
                    <div className="stock-alert-empty-icon">
                      <CheckCircle2 size={38} />
                    </div>
                    <strong>¡Sin errores hoy!</strong>
                    <p className="text-secondary mb-0">
                      No se registran eventos fallidos en Logs de Envíos ni en Log Defontana durante el día de hoy.
                    </p>
                  </div>
                ) : (
                  <>
                    <div className="stock-alert-banner mb-3">
                      <AlertCircle size={18} className="flex-shrink-0" />
                      <span>
                        Se detectaron <strong>{errorTotal}</strong> evento
                        {errorTotal === 1 ? "" : "s"} con error hoy (
                        <strong>{envioTotal}</strong> en Envíos ·{" "}
                        <strong>{defontanaTotal}</strong> en Defontana).
                      </span>
                    </div>

                    <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
                      <div className="btn-group btn-group-sm" role="tablist" aria-label="Origen de errores">
                        <button
                          type="button"
                          className={`btn ${activeTab === "ALL" ? "btn-primary" : "btn-outline-secondary"}`}
                          onClick={() => setActiveTab("ALL")}
                        >
                          Todos ({errorTotal})
                        </button>
                        <button
                          type="button"
                          className={`btn ${activeTab === "ENVIO" ? "btn-primary" : "btn-outline-secondary"}`}
                          onClick={() => setActiveTab("ENVIO")}
                        >
                          Logs de Envíos ({envioTotal})
                        </button>
                        <button
                          type="button"
                          className={`btn ${activeTab === "DEFONTANA" ? "btn-primary" : "btn-outline-secondary"}`}
                          onClick={() => setActiveTab("DEFONTANA")}
                        >
                          Log Defontana ({defontanaTotal})
                        </button>
                      </div>

                      <div
                        className="d-flex align-items-center gap-2 bg-light border rounded px-3 py-1 flex-grow-1"
                        style={{ minWidth: "230px", maxWidth: "420px", height: "34px" }}
                      >
                        <Search size={15} className="text-secondary flex-shrink-0" />
                        <input
                          type="text"
                          placeholder="Buscar por pedido, referencia o error..."
                          className="form-control form-control-sm bg-transparent border-0 p-0 shadow-none"
                          value={searchTerm}
                          onChange={(e) => setSearchTerm(e.target.value)}
                        />
                        {searchTerm && (
                          <button
                            type="button"
                            className="btn-close btn-close-sm"
                            style={{ fontSize: "0.65rem" }}
                            onClick={() => setSearchTerm("")}
                            aria-label="Limpiar búsqueda"
                          />
                        )}
                      </div>
                    </div>

                    <div className="stock-alert-table-container">
                      <table className="stock-alert-table">
                        <thead>
                          <tr>
                            <th style={{ width: "88px" }}>Hora</th>
                            <th style={{ width: "125px" }}>Origen / Tipo</th>
                            <th style={{ width: "110px" }}>Ref.</th>
                            <th style={{ width: "180px" }}>Detalle / Destino</th>
                            <th>Mensaje / Error</th>
                            <th className="text-center" style={{ width: "165px" }}>Acciones</th>
                          </tr>
                        </thead>
                        <tbody>
                          {filteredLogs.length === 0 ? (
                            <tr>
                              <td colSpan={6} className="text-center py-4 text-secondary">
                                No se encontraron eventos con error coincidentes con el filtro.
                              </td>
                            </tr>
                          ) : (
                            filteredLogs.map((log) => {
                              const isExpanded = expandedRowKey === log._rowKey;
                              const isRetrying = retryingKey === log._rowKey;
                              return (
                                <React.Fragment key={log._rowKey}>
                                  <tr>
                                    <td className="font-monospace small text-secondary">
                                      {log.created_at
                                        ? timeFormatter.format(new Date(log.created_at))
                                        : "-"}
                                    </td>
                                    <td>{renderSourceAndDetailBadges(log)}</td>
                                    <td>
                                      <span className="stock-alert-code">{log._orderLabel}</span>
                                    </td>
                                    <td>
                                      <span
                                        className="d-inline-block text-truncate small fw-semibold text-dark"
                                        style={{ maxWidth: "170px" }}
                                        title={log._referencia}
                                      >
                                        {log._referencia}
                                      </span>
                                    </td>
                                    <td>
                                      <div className="small text-dark" style={{ maxWidth: "280px" }}>
                                        {log.mensaje || "Error sin mensaje descriptivo."}
                                      </div>
                                    </td>
                                    <td>
                                      <div className="d-flex align-items-center justify-content-center gap-1">
                                        {log.error && (
                                          <button
                                            type="button"
                                            className="btn btn-sm btn-outline-danger d-inline-flex align-items-center gap-1"
                                            onClick={() =>
                                              setExpandedRowKey((curr) =>
                                                curr === log._rowKey ? null : log._rowKey
                                              )
                                            }
                                            title="Ver traza técnica del error"
                                          >
                                            {isExpanded ? (
                                              <>
                                                <ChevronUp size={13} /> Ocultar
                                              </>
                                            ) : (
                                              <>
                                                <ChevronDown size={13} /> Traza
                                              </>
                                            )}
                                          </button>
                                        )}
                                        {log.pedido_id && log._source === "ENVIO" && (
                                          <button
                                            type="button"
                                            className="btn btn-sm btn-outline-primary d-inline-flex align-items-center gap-1"
                                            disabled={Boolean(retryingKey)}
                                            onClick={() => handleRetryEnvio(log)}
                                            title="Reintentar notificaciones del pedido"
                                          >
                                            <RotateCcw
                                              size={13}
                                              className={isRetrying ? "animate-spin" : ""}
                                            />
                                            <span>Reenviar</span>
                                          </button>
                                        )}
                                        {log.pedido_id && log._source === "DEFONTANA" && (
                                          <button
                                            type="button"
                                            className="btn btn-sm btn-outline-primary d-inline-flex align-items-center gap-1"
                                            disabled={Boolean(retryingKey)}
                                            onClick={() => handleRetryDefontana(log)}
                                            title="Reintentar sincronización con Defontana"
                                          >
                                            <RotateCcw
                                              size={13}
                                              className={isRetrying ? "animate-spin" : ""}
                                            />
                                            <span>Sync</span>
                                          </button>
                                        )}
                                      </div>
                                    </td>
                                  </tr>
                                  {isExpanded && log.error && (
                                    <tr className="delivery-error-trace-row">
                                      <td colSpan={6} className="bg-light p-3">
                                        <div className="d-flex justify-content-between align-items-center mb-2">
                                          <strong className="small text-danger d-flex align-items-center gap-1">
                                            <AlertCircle size={14} /> Error técnico / Respuesta detallada
                                          </strong>
                                          <button
                                            type="button"
                                            className="btn btn-link btn-sm text-secondary p-0 d-inline-flex align-items-center gap-1 text-decoration-none"
                                            onClick={() => handleCopyError(log.error)}
                                          >
                                            <Copy size={13} /> Copiar error
                                          </button>
                                        </div>
                                        <pre className="log-error-console p-2 rounded bg-dark text-light font-monospace small mb-0">
                                          {log.error}
                                        </pre>
                                      </td>
                                    </tr>
                                  )}
                                </React.Fragment>
                              );
                            })
                          )}
                        </tbody>
                      </table>
                    </div>
                  </>
                )}
              </div>

              <footer>
                <div className="d-flex justify-content-between align-items-center w-100 flex-wrap gap-2">
                  <small className="text-secondary" style={{ fontSize: "0.78rem" }}>
                    Mostrando únicamente eventos con estado Fallido del día de hoy (Envíos y Defontana).
                  </small>
                  <div className="d-flex align-items-center gap-2">
                    <button
                      type="button"
                      className="btn btn-outline-secondary d-inline-flex align-items-center gap-2"
                      onClick={handleManualRefresh}
                      disabled={loading}
                    >
                      <RefreshCw size={15} className={loading ? "animate-spin" : ""} />
                      <span>Actualizar</span>
                    </button>
                    <button
                      type="button"
                      className="btn btn-light"
                      onClick={() => setModalOpen(false)}
                    >
                      Cerrar
                    </button>
                  </div>
                </div>
              </footer>
            </div>
          </div>,
          document.body
        )}
    </div>
  );
}
