import { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Copy,
  Database,
  Eye,
  Package,
  RefreshCw,
  RotateCcw,
  ShoppingBag,
  Users,
  X,
  XCircle,
} from "lucide-react";
import Swal from "sweetalert2";
import { api } from "../../services/api";
import StockAlertBell from "../../components/admin/StockAlertBell";

const dateFormatter = new Intl.DateTimeFormat("es-CL", {
  dateStyle: "short",
  timeStyle: "short",
});

const getLocalDateString = (d = new Date()) => {
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
};

const getLocalMonthStart = (d = new Date()) => {
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  return `${year}-${month}-01`;
};

const today = getLocalDateString();
const monthStart = getLocalMonthStart();

export default function DefontanaLogs() {
  const [logs, setLogs] = useState([]);
  const [stats, setStats] = useState({
    total: 0,
    exitosos: 0,
    fallidos: 0,
    pedidos_fallidos: 0,
    productos_fallidos: 0,
    clientes_fallidos: 0,
    errores_hoy: 0,
  });
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 20;

  const [filters, setFilters] = useState({
    tipo_operacion: "",
    estado: "",
    search: "",
    desde: monthStart,
    hasta: today,
  });

  const [initialLoading, setInitialLoading] = useState(true);
  const [loading, setLoading] = useState(false);
  const [selectedLog, setSelectedLog] = useState(null);
  const [retrying, setRetrying] = useState(false);

  async function loadStats() {
    try {
      const { data } = await api.get("/admin/defontana/logs/stats");
      setStats(data);
    } catch {
      // Ignorar error secundario de stats
    }
  }

  async function loadLogs(targetPage = page, currentFilters = filters) {
    setLoading(true);
    try {
      const params = {
        page: targetPage,
        page_size: pageSize,
      };
      if (currentFilters.tipo_operacion) params.tipo_operacion = currentFilters.tipo_operacion;
      if (currentFilters.estado) params.estado = currentFilters.estado;
      if (currentFilters.search && currentFilters.search.trim()) {
        params.search = currentFilters.search.trim();
      }
      if (currentFilters.desde) params.desde = currentFilters.desde;
      if (currentFilters.hasta) params.hasta = currentFilters.hasta;

      const { data } = await api.get("/admin/defontana/logs", { params });
      setLogs(data.items);
      setTotal(data.total);
      setPage(data.page);
    } catch {
      Swal.fire({
        icon: "error",
        title: "Error al cargar logs de Defontana",
        text: "No fue posible obtener el registro de auditoría ERP.",
      });
    } finally {
      setLoading(false);
      setInitialLoading(false);
    }
  }

  useEffect(() => {
    loadStats();
    const timer = setTimeout(() => {
      loadLogs(1, filters);
    }, 250);
    return () => clearTimeout(timer);
  }, [filters.tipo_operacion, filters.estado, filters.search, filters.desde, filters.hasta]);

  async function handleRetryDefontanaOrder(orderId) {
    if (!orderId || retrying) return;

    const confirmResult = await Swal.fire({
      title: "¿Reintentar sincronización con Defontana?",
      text: "Se enviará nuevamente este pedido a Defontana ERP para emitir o actualizar su documento.",
      icon: "question",
      showCancelButton: true,
      confirmButtonColor: "#0f766e",
      cancelButtonColor: "#64748b",
      confirmButtonText: "Sí, sincronizar ahora",
      cancelButtonText: "Cancelar",
    });

    if (!confirmResult.isConfirmed) return;

    setRetrying(true);
    try {
      const { data } = await api.post(`/admin/pedidos/${orderId}/sync-defontana`);
      if (data?.success) {
        Swal.fire({
          icon: "success",
          title: "Sincronización exitosa",
          text: data.message || "Pedido sincronizado correctamente con Defontana.",
          timer: 2500,
          showConfirmButton: false,
        });
      } else {
        Swal.fire({
          icon: "warning",
          title: "Defontana rechazó la sincronización",
          text: data?.message || "Revisa el detalle del error registrado.",
        });
      }
      loadStats();
      loadLogs(page, filters);
      window.dispatchEvent(new CustomEvent("delivery-error-refresh"));
    } catch (err) {
      Swal.fire({
        icon: "error",
        title: "No fue posible sincronizar",
        text: err.response?.data?.detail ?? "Ocurrió un error al reintentar la sincronización con Defontana.",
      });
    } finally {
      setRetrying(false);
    }
  }

  function copyToClipboard(text) {
    if (!text) return;
    navigator.clipboard.writeText(text);
    Swal.fire({
      toast: true,
      position: "top-end",
      icon: "success",
      title: "Copiado al portapapeles",
      showConfirmButton: false,
      timer: 1500,
    });
  }

  function renderTypeBadge(tipo) {
    if (tipo === "PEDIDO") {
      return (
        <span className="badge-channel badge-email-admin">
          <ShoppingBag size={13} /> Pedido
        </span>
      );
    }
    if (tipo === "PRODUCTO") {
      return (
        <span className="badge-channel badge-email-client">
          <Package size={13} /> Producto
        </span>
      );
    }
    if (tipo === "CLIENTE") {
      return (
        <span className="badge-channel badge-whatsapp">
          <Users size={13} /> Cliente
        </span>
      );
    }
    if (tipo === "CONEXION") {
      return (
        <span className="badge-channel badge-system">
          <Database size={13} /> Conexión
        </span>
      );
    }
    return (
      <span className="badge-channel badge-system">
        <Database size={13} /> {tipo || "ERP"}
      </span>
    );
  }

  function renderStatusBadge(estado) {
    if (estado === "EXITOSO") {
      return (
        <span className="status-active d-inline-flex align-items-center gap-1">
          <CheckCircle2 size={13} /> Exitoso
        </span>
      );
    }
    if (estado === "OMITIDO") {
      return (
        <span className="status-skipped d-inline-flex align-items-center gap-1">
          <Clock size={13} /> Omitido
        </span>
      );
    }
    return (
      <span className="status-inactive d-inline-flex align-items-center gap-1">
        <XCircle size={13} /> Fallido
      </span>
    );
  }

  const totalPages = Math.ceil(total / pageSize) || 1;

  return (
    <>
      <header className="admin-topbar">
        <div className="topbar-title">
          <p className="eyebrow mb-1">CONFIGURACION</p>
          <h1>Log Defontana</h1>
        </div>
        <div className="topbar-actions">
          <span className="topbar-date d-none d-sm-inline">Auditoría ERP Defontana</span>
          <button
            className="btn btn-outline-secondary d-flex align-items-center gap-2"
            onClick={() => {
              loadStats();
              loadLogs(page, filters);
            }}
            disabled={loading}
          >
            <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
            <span>Actualizar</span>
          </button>
          <StockAlertBell />
        </div>
      </header>

      <div className="admin-content dashboard-content">
        {/* Banner Hero Azul Superior */}
        <section className="dashboard-hero">
          <div>
            <p className="eyebrow">INTEGRACIÓN ERP</p>
            <h2>Historial y Auditoría Defontana</h2>
            <p>Monitorea las sincronizaciones de pedidos, productos y clientes con Defontana ERP.</p>
          </div>
          <div className="dashboard-date-filters">
            <label>
              Desde
              <input
                className="form-control"
                type="date"
                value={filters.desde}
                max={filters.hasta || undefined}
                onChange={(e) => setFilters((curr) => ({ ...curr, desde: e.target.value }))}
              />
            </label>
            <label>
              Hasta
              <input
                className="form-control"
                type="date"
                value={filters.hasta}
                min={filters.desde || undefined}
                max={today}
                onChange={(e) => setFilters((curr) => ({ ...curr, hasta: e.target.value }))}
              />
            </label>
          </div>
        </section>

        {/* Tarjetas de Métricas Resumen */}
        <section className="dashboard-metrics log-metrics mb-4">
          <article>
            <span>TOTAL EVENTOS</span>
            <strong>{stats.total}</strong>
            <small>Operaciones registradas</small>
          </article>
          <article>
            <span>SINCRONIZACIONES EXITOSAS</span>
            <strong className="text-success">{stats.exitosos}</strong>
            <small>Confirmadas por ERP</small>
          </article>
          <article>
            <span>EVENTOS CON ERROR</span>
            <strong className={stats.fallidos > 0 ? "text-danger" : ""}>{stats.fallidos}</strong>
            <small>
              {stats.errores_hoy > 0 ? (
                <span className="text-danger fw-bold">{stats.errores_hoy} hoy</span>
              ) : (
                "0 errores hoy"
              )}
            </small>
          </article>
          <article>
            <span>FALLOS POR ENTIDAD</span>
            <strong>{stats.pedidos_fallidos + stats.productos_fallidos + stats.clientes_fallidos}</strong>
            <small>
              Ped: {stats.pedidos_fallidos} · Prod: {stats.productos_fallidos} · Cli: {stats.clientes_fallidos}
            </small>
          </article>
        </section>

        {/* Panel Principal */}
        <section className="content-panel">
          <div className="panel-heading">
            <div>
              <h2>Listado de registros</h2>
              <p>Filtra por tipo de operación, estado o referencia.</p>
            </div>
            <span className="panel-count">{total} registros</span>
          </div>

          <div className="order-history-filters log-filters">
            <label>
              Tipo
              <select
                className="form-select"
                value={filters.tipo_operacion}
                onChange={(e) => setFilters((curr) => ({ ...curr, tipo_operacion: e.target.value }))}
              >
                <option value="">Todos</option>
                <option value="PEDIDO">Pedido</option>
                <option value="PRODUCTO">Producto</option>
                <option value="CLIENTE">Cliente</option>
                <option value="CONEXION">Conexión</option>
              </select>
            </label>

            <label>
              Estado
              <select
                className="form-select"
                value={filters.estado}
                onChange={(e) => setFilters((curr) => ({ ...curr, estado: e.target.value }))}
              >
                <option value="">Todos</option>
                <option value="EXITOSO">Exitoso</option>
                <option value="FALLIDO">Fallido</option>
                <option value="OMITIDO">Omitido</option>
              </select>
            </label>

            <label>
              Buscar
              <input
                className="form-control"
                type="search"
                placeholder="Ej. folio, código, pedido o error"
                value={filters.search}
                onChange={(e) => setFilters((curr) => ({ ...curr, search: e.target.value }))}
              />
            </label>
          </div>

          {initialLoading ? (
            <p className="mt-4 text-secondary">Cargando registros de Defontana...</p>
          ) : logs.length ? (
            <>
              <div className="admin-log-table mt-4">
                <div className="admin-log-head">
                  <span>Referencia</span>
                  <span>Fecha</span>
                  <span>Tipo</span>
                  <span>Estado</span>
                  <span>Duración / Folio</span>
                  <span>Acciones</span>
                </div>
                {logs.map((log) => (
                  <article className="admin-log-row" key={log.id}>
                    <div>
                      <strong
                        className="d-inline-block text-truncate"
                        style={{ maxWidth: "220px" }}
                        title={log.referencia || ""}
                      >
                        {log.referencia || (log.pedido_id ? `Pedido ${log.pedido_id.slice(0, 8).toUpperCase()}` : "Operación ERP")}
                      </strong>
                      <small className="d-block text-secondary font-monospace" style={{ fontSize: "0.72rem" }}>
                        {log.accion}
                      </small>
                    </div>
                    <span>{log.created_at ? dateFormatter.format(new Date(log.created_at)) : "-"}</span>
                    <div>{renderTypeBadge(log.tipo_operacion)}</div>
                    <div>{renderStatusBadge(log.estado)}</div>
                    <div>
                      <strong className="font-monospace text-secondary d-block">
                        {log.duracion_ms != null
                          ? log.duracion_ms >= 1000
                            ? `${(log.duracion_ms / 1000).toFixed(2)}s`
                            : `${log.duracion_ms}ms`
                          : "-"}
                      </strong>
                      {log.folio && (
                        <small className="text-muted font-monospace" style={{ fontSize: "0.72rem" }}>
                          Folio {log.folio}
                        </small>
                      )}
                    </div>
                    <button
                      className="icon-button category-edit"
                      type="button"
                      onClick={() => setSelectedLog(log)}
                      aria-label="Ver detalle del log"
                      title="Ver detalle completo"
                    >
                      <Eye size={16} />
                    </button>
                  </article>
                ))}
              </div>

              <nav className="product-pagination mt-4" aria-label="Paginación de logs Defontana">
                <small>
                  Página {page} de {totalPages} · {total} registros
                </small>
                <button
                  className="btn btn-outline-primary btn-sm"
                  type="button"
                  disabled={page <= 1}
                  onClick={() => {
                    const newPage = page - 1;
                    setPage(newPage);
                    loadLogs(newPage, filters);
                  }}
                >
                  Anterior
                </button>
                <button
                  className="btn btn-primary btn-sm"
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => {
                    const newPage = page + 1;
                    setPage(newPage);
                    loadLogs(newPage, filters);
                  }}
                >
                  Siguiente
                </button>
              </nav>
            </>
          ) : (
            <p className="history-filter-empty">No hay registros de Defontana que coincidan con los filtros.</p>
          )}
        </section>
      </div>

      {/* Modal de Detalle del Log */}
      {selectedLog && (
        <div className="modal-backdrop-custom">
          <section className="category-modal log-detail-modal" role="dialog" aria-modal="true">
            <header>
              <div>
                <p className="eyebrow">DETALLE DE AUDITORÍA ERP</p>
                <h2>Registro de Defontana</h2>
              </div>
              <button
                className="icon-button"
                type="button"
                onClick={() => setSelectedLog(null)}
                aria-label="Cerrar detalle"
              >
                <X size={19} />
              </button>
            </header>

            <div className="modal-body-custom">
              <div className="log-detail-meta-grid">
                <div>
                  <small className="text-muted d-block">ID de Registro</small>
                  <span className="font-monospace small">{selectedLog.id}</span>
                </div>
                <div>
                  <small className="text-muted d-block">Fecha y Hora</small>
                  <span>
                    {selectedLog.created_at ? dateFormatter.format(new Date(selectedLog.created_at)) : "-"}
                  </span>
                </div>
                <div>
                  <small className="text-muted d-block">Tipo de Operación</small>
                  {renderTypeBadge(selectedLog.tipo_operacion)}
                </div>
                <div>
                  <small className="text-muted d-block">Estado</small>
                  {renderStatusBadge(selectedLog.estado)}
                </div>
                <div>
                  <small className="text-muted d-block">Referencia</small>
                  <strong>{selectedLog.referencia || "-"}</strong>
                </div>
                <div>
                  <small className="text-muted d-block">Folio Defontana</small>
                  <span className="font-monospace">{selectedLog.folio || "-"}</span>
                </div>
                <div>
                  <small className="text-muted d-block">Duración de Ejecución</small>
                  <span className="d-flex align-items-center gap-1 font-monospace">
                    <Clock size={14} />
                    {selectedLog.duracion_ms != null ? `${selectedLog.duracion_ms} ms` : "N/D"}
                  </span>
                </div>
                <div>
                  <small className="text-muted d-block">Acción</small>
                  <span className="badge bg-secondary-subtle text-secondary font-monospace">
                    {selectedLog.accion}
                  </span>
                </div>
              </div>

              <div className="mt-3">
                <label className="form-label fw-bold small text-secondary">Mensaje / Resultado:</label>
                <div className="p-3 bg-light border rounded small">
                  {selectedLog.mensaje || "Sin mensaje descriptivo adicional."}
                </div>
              </div>

              {selectedLog.error && (
                <div className="mt-3">
                  <div className="d-flex justify-content-between align-items-center mb-1">
                    <label className="form-label fw-bold small text-danger mb-0 d-flex align-items-center gap-1">
                      <AlertCircle size={14} /> Error Técnico / Respuesta ERP:
                    </label>
                    <button
                      className="btn btn-link btn-sm text-secondary p-0 d-flex align-items-center gap-1"
                      type="button"
                      onClick={() => copyToClipboard(selectedLog.error)}
                    >
                      <Copy size={13} /> Copiar error
                    </button>
                  </div>
                  <pre className="log-error-console p-3 rounded text-danger-emphasis bg-dark text-light font-monospace small">
                    {selectedLog.error}
                  </pre>
                </div>
              )}
            </div>

            <footer>
              {selectedLog.pedido_id && selectedLog.estado === "FALLIDO" && (
                <button
                  className="btn btn-outline-primary d-flex align-items-center gap-2"
                  type="button"
                  disabled={retrying}
                  onClick={() => handleRetryDefontanaOrder(selectedLog.pedido_id)}
                >
                  <RotateCcw size={16} className={retrying ? "animate-spin" : ""} />
                  {retrying ? "Sincronizando..." : "Reintentar Sync en Defontana"}
                </button>
              )}
              <button className="btn btn-light" type="button" onClick={() => setSelectedLog(null)}>
                Cerrar
              </button>
            </footer>
          </section>
        </div>
      )}
    </>
  );
}
