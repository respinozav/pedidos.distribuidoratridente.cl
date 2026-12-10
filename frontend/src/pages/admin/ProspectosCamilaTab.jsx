import React, { useEffect, useState } from "react";
import Swal from "sweetalert2";
import {
  Ban,
  Bot,
  Calendar,
  CheckCircle2,
  Clock,
  FileText,
  KeyRound,
  Mail,
  RefreshCw,
  Search,
  UserCheck,
  Users,
  XCircle,
} from "lucide-react";
import { api } from "../../services/api";
import ModalPlantillaEmail from "../../components/admin/ModalPlantillaEmail";

const DIAS_SEMANA = [
  { value: 0, label: "Lunes" },
  { value: 1, label: "Martes" },
  { value: 2, label: "Miércoles" },
  { value: 3, label: "Jueves" },
  { value: 4, label: "Viernes" },
  { value: 5, label: "Sábado" },
  { value: 6, label: "Domingo" },
];

const DEFAULT_CONFIG = {
  id: 1,
  hora_envio: "09:00:00",
  dia_semana: 3,
  asunto_invitacion: "¡Te invitamos a ser cliente de Distribuidora Tridente!",
  plantilla_invitacion:
    "Hola {{nombre}},\n\n" +
    "Gracias por conversar con Camila, nuestra asistente virtual en Distribuidora Tridente. " +
    "Queremos invitarte formalmente a formar parte de nuestra cartera de clientes para acceder a " +
    "precios mayoristas, despacho directo y atención personalizada.\n\n" +
    "Si deseas activar tu cuenta o realizar tu primer pedido, responde este correo o escríbenos por WhatsApp. " +
    "¡Estaremos encantados de atenderte!",
  activo: true,
};

export default function ProspectosCamilaTab({ onUpdateResumen }) {
  const [config, setConfig] = useState(DEFAULT_CONFIG);
  const [loadingConfig, setLoadingConfig] = useState(true);
  const [saving, setSaving] = useState(false);
  const [ejecutandoJob, setEjecutandoJob] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);

  // Listado de prospectos captados por Camila
  const [prospects, setProspects] = useState([]);
  const [resumen, setResumen] = useState({
    total_prospectos: 0,
    con_correo: 0,
    elegibles: 0,
    desuscritos: 0,
    ya_clientes: 0,
  });
  const [pageProspects, setPageProspects] = useState(1);
  const [totalProspects, setTotalProspects] = useState(0);
  const PAGE_SIZE_PROSPECTS = 15;
  const [loadingProspects, setLoadingProspects] = useState(false);
  const [search, setSearch] = useState("");
  const [filtro, setFiltro] = useState("");
  const [togglingEmail, setTogglingEmail] = useState("");

  // Historial de correos enviados
  const [logs, setLogs] = useState([]);
  const [pageLogs, setPageLogs] = useState(1);
  const [totalLogs, setTotalLogs] = useState(0);
  const PAGE_SIZE_LOGS = 15;
  const [loadingLogs, setLoadingLogs] = useState(false);

  const cargarConfig = async () => {
    try {
      setLoadingConfig(true);
      const { data } = await api.get("/configuracion_prospectos_camila");
      setConfig(data || DEFAULT_CONFIG);
    } catch {
      setConfig(DEFAULT_CONFIG);
    } finally {
      setLoadingConfig(false);
    }
  };

  const cargarProspectos = async (targetPage = pageProspects, targetSearch = search, targetFiltro = filtro) => {
    try {
      setLoadingProspects(true);
      const params = { page: targetPage, page_size: PAGE_SIZE_PROSPECTS };
      if (targetSearch && targetSearch.trim()) params.search = targetSearch.trim();
      if (targetFiltro) params.filtro = targetFiltro;
      const { data } = await api.get("/prospectos_camila", { params });
      setProspects(data.items || []);
      setTotalProspects(data.total || 0);
      setPageProspects(data.page || targetPage);
      if (data.resumen) {
        setResumen(data.resumen);
        if (typeof onUpdateResumen === "function") {
          onUpdateResumen(data.resumen);
        }
      }
    } catch {
      setProspects([]);
      setTotalProspects(0);
    } finally {
      setLoadingProspects(false);
    }
  };

  const cargarLogs = async (targetPage = pageLogs) => {
    try {
      setLoadingLogs(true);
      const offset = (targetPage - 1) * PAGE_SIZE_LOGS;
      const response = await api.get(`/prospectos_camila/logs?limit=${PAGE_SIZE_LOGS}&offset=${offset}`);
      const data = Array.isArray(response.data) ? response.data : [];
      setLogs(data);
      const totalHeader = response.headers?.["x-total-count"];
      setTotalLogs(totalHeader !== undefined ? parseInt(totalHeader, 10) || 0 : data.length);
      setPageLogs(targetPage);
    } catch {
      setLogs([]);
      setTotalLogs(0);
    } finally {
      setLoadingLogs(false);
    }
  };

  useEffect(() => {
    cargarConfig();
    cargarLogs(1);
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      cargarProspectos(1, search, filtro);
    }, 250);
    return () => clearTimeout(timer);
  }, [search, filtro]);

  const actualizarConfig = async (patchData) => {
    try {
      setSaving(true);
      const { data } = await api.patch("/configuracion_prospectos_camila", patchData);
      setConfig(data || ((prev) => ({ ...prev, ...patchData })));
      Swal.fire({
        toast: true,
        position: "top-end",
        icon: "success",
        title: "Configuración de prospectos guardada",
        showConfirmButton: false,
        timer: 2000,
      });
    } catch (err) {
      const msg = err.response?.data?.detail || "No se pudo guardar la configuración de prospectos.";
      Swal.fire({
        icon: "error",
        title: "Error al actualizar",
        text: typeof msg === "string" ? msg : JSON.stringify(msg),
      });
    } finally {
      setSaving(false);
    }
  };

  const handleGuardarPlantilla = async ({ asunto, cuerpo }) => {
    await actualizarConfig({
      asunto_invitacion: asunto,
      plantilla_invitacion: cuerpo,
    });
    setModalOpen(false);
  };

  const handleEjecutarAhora = async () => {
    const confirm = await Swal.fire({
      title: "¿Enviar invitaciones a prospectos de Camila?",
      html: `
        <p class="text-muted small mb-3">
          El sistema enviará el correo de invitación a los prospectos captados por Camila que tengan correo válido, no sean clientes registrados y no hayan marcado "no recibir más correos".
        </p>
        <div class="form-check form-switch text-start d-inline-block">
          <input class="form-check-input" type="checkbox" id="check-forzar-prospectos" />
          <label class="form-check-label small fw-semibold" for="check-forzar-prospectos">
            Forzar reenvío (ignorar si ya se enviaron hoy)
          </label>
        </div>
      `,
      icon: "question",
      showCancelButton: true,
      confirmButtonText: "Sí, procesar",
      cancelButtonText: "Cancelar",
      confirmButtonColor: "#0284c7",
      cancelButtonColor: "#64748b",
      preConfirm: () => {
        const checkbox = document.getElementById("check-forzar-prospectos");
        return { forzar: Boolean(checkbox?.checked) };
      },
    });

    if (!confirm.isConfirmed) return;
    const forzar = confirm.value?.forzar || false;

    try {
      setEjecutandoJob(true);
      const { data } = await api.post(`/prospectos_camila/ejecutar?forzar_reenvio=${forzar}`);
      await Promise.all([cargarProspectos(pageProspects, search, filtro), cargarLogs(1)]);

      const enviados = data.enviados || 0;
      Swal.fire({
        icon: enviados > 0 ? "success" : "info",
        title: enviados > 0 ? "Invitaciones enviadas" : "Revisión completada",
        html: `
          <div class="text-start small">
            <ul class="mb-2">
              <li><b>Correos enviados:</b> ${enviados}</li>
              <li><b>Omitidos (desuscritos / no molestar):</b> ${data.omitidos_desuscritos || 0}</li>
              <li><b>Omitidos (ya son clientes):</b> ${data.omitidos_ya_clientes || 0}</li>
              <li><b>Omitidos (ya enviados hoy):</b> ${data.omitidos_ya_enviados_hoy || 0}</li>
              <li><b>Sin correo registrado:</b> ${data.omitidos_sin_correo || 0}</li>
            </ul>
            <p class="text-muted mb-0" style="font-size: 0.78rem;">
              Total prospectos evaluados: ${data.total_evaluados || 0}
            </p>
          </div>
        `,
        confirmButtonColor: "#16a34a",
      });
    } catch (err) {
      const msg = err.response?.data?.detail || "No fue posible ejecutar el envío de invitaciones.";
      Swal.fire({
        icon: "error",
        title: "Error al ejecutar",
        text: typeof msg === "string" ? msg : JSON.stringify(msg),
      });
    } finally {
      setEjecutandoJob(false);
    }
  };

  const handleToggleOptOut = async (prospect) => {
    if (!prospect.correo || togglingEmail) return;
    const nextVal = !prospect.no_recibir_mas;
    setTogglingEmail(prospect.correo);
    try {
      await api.patch("/prospectos_camila/preferencia", {
        correo: prospect.correo,
        no_recibir_mas: nextVal,
      });
      await cargarProspectos(pageProspects, search, filtro);
      Swal.fire({
        toast: true,
        position: "top-end",
        icon: "success",
        title: nextVal
          ? "Prospecto marcado como 'No recibir más correos'"
          : "Prospecto habilitado para recibir correos",
        showConfirmButton: false,
        timer: 2200,
      });
    } catch (err) {
      Swal.fire(
        "Error",
        err.response?.data?.detail || "No fue posible actualizar la preferencia del prospecto.",
        "error"
      );
    } finally {
      setTogglingEmail("");
    }
  };

  if (loadingConfig) {
    return (
      <div className="py-5 text-center text-secondary">
        <div className="spinner-border spinner-border-sm text-primary me-2" role="status" />
        <span>Cargando configuración de Prospectos de Camila...</span>
      </div>
    );
  }

  const diaLabel = DIAS_SEMANA.find((d) => d.value === Number(config?.dia_semana ?? 3))?.label || "Jueves";

  return (
    <div className="d-flex flex-column gap-4">
      {/* SECCIÓN 1: Horario de envío (Día + Hora) y Switch de Activación */}
      <div className="row g-3">
        <div className="col-lg-5 col-md-6">
          <div className="settings-card h-100 mb-0">
            <div className="settings-card-header pb-2">
              <div>
                <h4 className="fs-6 fw-bold mb-1">Programación de Envío</h4>
                <p className="small text-muted mb-0">
                  Día y hora automática semanal de invitación.
                </p>
              </div>
              <Clock size={20} className="text-primary" />
            </div>
            <div className="settings-card-body pt-2">
              <div className="row g-2">
                <div className="col-sm-6">
                  <label className="form-label small text-muted mb-1">Día semanal</label>
                  <select
                    className="form-select"
                    value={Number(config?.dia_semana ?? 3)}
                    onChange={(e) => {
                      const val = Number(e.target.value);
                      setConfig((prev) => ({ ...prev, dia_semana: val }));
                      actualizarConfig({ dia_semana: val });
                    }}
                    disabled={saving}
                  >
                    {DIAS_SEMANA.map((d) => (
                      <option key={d.value} value={d.value}>
                        Todos los {d.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="col-sm-6">
                  <label className="form-label small text-muted mb-1">Hora de ejecución</label>
                  <input
                    type="time"
                    step="1"
                    className="form-control"
                    value={config?.hora_envio ? config.hora_envio.slice(0, 8) : "09:00:00"}
                    onChange={(e) => {
                      const val = e.target.value;
                      setConfig((prev) => ({ ...prev, hora_envio: val }));
                    }}
                    onBlur={(e) => {
                      if (e.target.value) {
                        actualizarConfig({ hora_envio: e.target.value });
                      }
                    }}
                    disabled={saving}
                  />
                </div>
              </div>
              <small className="text-muted mt-2 d-block" style={{ fontSize: "0.78rem" }}>
                Por defecto se envía todos los días jueves; editable en cualquier momento.
              </small>
            </div>
          </div>
        </div>

        <div className="col-lg-7 col-md-6">
          <div className="settings-card h-100 mb-0 d-flex flex-column justify-content-between">
            <div className="settings-card-header pb-2">
              <div>
                <div className="d-flex align-items-center gap-2">
                  <h4 className="fs-6 fw-bold mb-0">Estado del Job Automático</h4>
                  <span
                    className={`badge ${
                      config?.activo
                        ? "bg-success-subtle text-success border border-success-subtle"
                        : "bg-secondary-subtle text-secondary"
                    }`}
                  >
                    {config?.activo ? "Activo" : "Pausado"}
                  </span>
                </div>
                <p className="small text-muted mt-1 mb-0">
                  Despacho automático semanal de correos invitando a prospectos de Camila a ser clientes de Distribuidora Tridente.
                </p>
              </div>
              <div className="form-check form-switch fs-4 mb-0">
                <input
                  className="form-check-input"
                  type="checkbox"
                  role="switch"
                  checked={Boolean(config?.activo)}
                  onChange={(e) => actualizarConfig({ activo: e.target.checked })}
                  disabled={saving}
                />
              </div>
            </div>
            <div className="settings-card-body pt-2 d-flex flex-wrap align-items-center justify-content-between gap-2">
              <small className="text-muted" style={{ fontSize: "0.78rem" }}>
                {config?.activo
                  ? `✓ Se enviará automáticamente cada ${diaLabel} a las ${config?.hora_envio ? config.hora_envio.slice(0, 5) : "09:00"} hrs (hora de Chile).`
                  : "⚠ El envío automático a prospectos se encuentra en pausa."}
              </small>
              <button
                type="button"
                className="btn btn-outline-primary btn-sm d-inline-flex align-items-center gap-1.5"
                disabled={ejecutandoJob}
                onClick={handleEjecutarAhora}
              >
                <RefreshCw size={14} className={ejecutandoJob ? "spinner-border spinner-border-sm" : ""} />
                <span>{ejecutandoJob ? "Procesando..." : "Ejecutar Ahora"}</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* SECCIÓN 2: Plantilla Editable de Invitación a Prospectos */}
      <div>
        <div className="d-flex align-items-center justify-content-between mb-3 flex-wrap gap-2">
          <h4 className="fs-6 fw-bold mb-0 d-flex align-items-center gap-2">
            <Mail size={18} className="text-primary" />
            <span>Plantilla de Correo de Invitación a Prospectos</span>
          </h4>
          <small className="text-muted d-flex align-items-center gap-1">
            <KeyRound size={13} className="text-primary" />
            Cada correo incluye automáticamente una llave única para que el cliente presione si no desea recibir más mensajes.
          </small>
        </div>

        <div className="settings-card mb-0">
          <div className="settings-card-header pb-2">
            <div className="d-flex align-items-center gap-2">
              <span className="p-1 bg-primary-subtle text-primary rounded">
                <Calendar size={18} />
              </span>
              <div>
                <h5 className="fs-6 fw-bold mb-0">Invitación a Ser Cliente</h5>
                <small className="badge bg-primary-subtle text-primary border border-primary-subtle mt-1">
                  Cada {diaLabel} · Editable con llave de desuscripción
                </small>
              </div>
            </div>
            <button
              type="button"
              className="btn btn-outline-primary btn-sm d-inline-flex align-items-center gap-2"
              onClick={() => setModalOpen(true)}
            >
              <FileText size={15} />
              <span>Editar Plantilla Invitación</span>
            </button>
          </div>
          <div className="settings-card-body pt-2">
            <p className="small text-muted mb-2 font-monospace" style={{ fontSize: "0.82rem" }}>
              <strong>Asunto:</strong> {config?.asunto_invitacion}
            </p>
            <div
              className="p-3 rounded-3 font-monospace small mb-0"
              style={{
                whiteSpace: "pre-line",
                backgroundColor: "#f0f9ff",
                border: "1px solid #bae6fd",
                borderLeft: "4px solid #0284c7",
                color: "#0c4a6e",
              }}
            >
              {config?.plantilla_invitacion}
            </div>
          </div>
        </div>
      </div>

      {/* SECCIÓN 3: Prospectos captados por Camila (camila_logs) */}
      <div className="settings-card mb-0">
        <div className="settings-card-header d-flex flex-wrap align-items-center justify-content-between gap-2 pb-3">
          <div>
            <h4 className="fs-6 fw-bold mb-1 d-flex align-items-center gap-2">
              <Bot size={18} className="text-primary" />
              <span>Prospectos Captados por Camila</span>
            </h4>
            <p className="small text-muted mb-0">
              Listado desde <code>camila_logs</code> con estado de elegibilidad y llave de desuscripción.
            </p>
          </div>
          <div className="d-flex flex-wrap align-items-center gap-2">
            <span className="badge bg-light text-dark border">
              <Users size={12} className="me-1" /> Total: {resumen.total_prospectos}
            </span>
            <span className="badge bg-primary-subtle text-primary border border-primary-subtle">
              Elegibles: {resumen.elegibles}
            </span>
            <span className="badge bg-success-subtle text-success border border-success-subtle">
              Ya clientes: {resumen.ya_clientes}
            </span>
            <span className="badge bg-danger-subtle text-danger border border-danger-subtle">
              No recibir más: {resumen.desuscritos}
            </span>
          </div>
        </div>

        <div className="px-3 pb-3 d-flex flex-wrap align-items-center gap-2">
          <div className="input-group input-group-sm" style={{ maxWidth: "340px" }}>
            <span className="input-group-text bg-white">
              <Search size={14} />
            </span>
            <input
              type="search"
              className="form-control"
              placeholder="Buscar por razón social, correo o WhatsApp..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <select
            className="form-select form-select-sm"
            style={{ maxWidth: "220px" }}
            value={filtro}
            onChange={(e) => setFiltro(e.target.value)}
          >
            <option value="">Todos los prospectos</option>
            <option value="ELEGIBLES">Elegibles para envío</option>
            <option value="YA_CLIENTES">Ya son clientes</option>
            <option value="DESUSCRITOS">No recibir más (Desuscritos)</option>
            <option value="SIN_CORREO">Sin correo</option>
          </select>
          <button
            type="button"
            className="btn btn-outline-secondary btn-sm d-inline-flex align-items-center gap-1 ms-auto"
            onClick={() => cargarProspectos(pageProspects, search, filtro)}
            disabled={loadingProspects}
          >
            <RefreshCw size={14} className={loadingProspects ? "spinner-border spinner-border-sm" : ""} />
            <span>Actualizar</span>
          </button>
        </div>

        <div className="settings-card-body p-0">
          <div className="table-responsive">
            <table className="table table-hover align-middle mb-0" style={{ fontSize: "0.85rem" }}>
              <thead className="table-light text-uppercase" style={{ fontSize: "0.75rem", letterSpacing: "0.04em" }}>
                <tr>
                  <th className="px-3 py-2.5">Prospecto / Razón Social</th>
                  <th className="px-3 py-2.5">Correo</th>
                  <th className="px-3 py-2.5">WhatsApp</th>
                  <th className="px-3 py-2.5">Estado</th>
                  <th className="px-3 py-2.5">Envíos</th>
                  <th className="px-3 py-2.5 text-end">No recibir más</th>
                </tr>
              </thead>
              <tbody>
                {loadingProspects && prospects.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="text-center py-4 text-muted">
                      Cargando prospectos captados por Camila...
                    </td>
                  </tr>
                ) : prospects.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="text-center py-4 text-muted">
                      No se encontraron prospectos en camila_logs con los filtros aplicados.
                    </td>
                  </tr>
                ) : (
                  prospects.map((p) => {
                    const hasEmail = Boolean(p.correo && p.correo.includes("@"));
                    return (
                      <tr key={p.camila_log_id}>
                        <td className="px-3 py-2">
                          <strong className="text-dark d-block">{p.razon_social}</strong>
                          <small className="text-muted">
                            Captado: {p.captado_el ? new Date(p.captado_el).toLocaleDateString("es-CL") : "-"}
                          </small>
                        </td>
                        <td className="px-3 py-2">
                          {hasEmail ? (
                            <span className="font-monospace small">{p.correo}</span>
                          ) : (
                            <span className="text-muted small">Sin correo</span>
                          )}
                        </td>
                        <td className="px-3 py-2 font-monospace small text-secondary">
                          {p.whatsapp || "-"}
                        </td>
                        <td className="px-3 py-2">
                          {p.ya_es_cliente ? (
                            <span className="badge bg-success-subtle text-success border border-success-subtle d-inline-flex align-items-center gap-1">
                              <UserCheck size={12} /> Ya es cliente
                            </span>
                          ) : p.no_recibir_mas ? (
                            <span
                              className="badge bg-danger-subtle text-danger border border-danger-subtle d-inline-flex align-items-center gap-1"
                              title={
                                p.desuscrito_el
                                  ? `Desuscrito el ${new Date(p.desuscrito_el).toLocaleString("es-CL")}`
                                  : "Desuscrito"
                              }
                            >
                              <Ban size={12} /> Desuscrito
                            </span>
                          ) : !hasEmail ? (
                            <span className="badge bg-secondary-subtle text-secondary">Sin correo</span>
                          ) : (
                            <span className="badge bg-primary-subtle text-primary border border-primary-subtle">
                              Elegible
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-2 small text-secondary">
                          <strong>{p.total_envios}</strong>
                          {p.ultimo_envio_el && (
                            <small className="d-block text-muted">
                              Últ.: {new Date(p.ultimo_envio_el).toLocaleDateString("es-CL")}
                            </small>
                          )}
                        </td>
                        <td className="px-3 py-2 text-end">
                          {hasEmail ? (
                            <div className="form-check form-switch d-inline-flex align-items-center gap-2 mb-0">
                              <input
                                className="form-check-input"
                                type="checkbox"
                                role="switch"
                                checked={Boolean(p.no_recibir_mas)}
                                disabled={togglingEmail === p.correo}
                                onChange={() => handleToggleOptOut(p)}
                                title={
                                  p.no_recibir_mas
                                    ? "Marcado para no recibir más correos (clic para reactivar)"
                                    : "Suscrito (clic para bloquear envíos)"
                                }
                              />
                            </div>
                          ) : (
                            <span className="text-muted small">-</span>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          {totalProspects > PAGE_SIZE_PROSPECTS && (
            <div className="d-flex align-items-center justify-content-between p-3 border-top bg-light-subtle">
              <small className="text-muted">
                Página <b>{pageProspects}</b> de{" "}
                <b>{Math.max(1, Math.ceil(totalProspects / PAGE_SIZE_PROSPECTS))}</b> · {totalProspects} prospectos
              </small>
              <div className="d-flex align-items-center gap-2">
                <button
                  className="btn btn-outline-secondary btn-sm px-3"
                  type="button"
                  disabled={pageProspects <= 1 || loadingProspects}
                  onClick={() => cargarProspectos(pageProspects - 1, search, filtro)}
                >
                  Anterior
                </button>
                <button
                  className="btn btn-outline-primary btn-sm px-3"
                  type="button"
                  disabled={pageProspects >= Math.ceil(totalProspects / PAGE_SIZE_PROSPECTS) || loadingProspects}
                  onClick={() => cargarProspectos(pageProspects + 1, search, filtro)}
                >
                  Siguiente
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* SECCIÓN 4: Historial de Correos Despachados a Prospectos */}
      <div className="settings-card mb-0">
        <div className="settings-card-header d-flex align-items-center justify-content-between pb-3">
          <div>
            <h4 className="fs-6 fw-bold mb-1 d-flex align-items-center gap-2">
              <Clock size={18} className="text-primary" />
              <span>Historial de Correos Enviados a Prospectos</span>
            </h4>
            <p className="small text-muted mb-0">
              Registro auditado de invitaciones emitidas por el job de Prospectos de Camila.
            </p>
          </div>
          <button
            type="button"
            className="btn btn-outline-secondary btn-sm d-inline-flex align-items-center gap-1"
            onClick={() => cargarLogs(pageLogs)}
            disabled={loadingLogs}
          >
            <RefreshCw size={14} className={loadingLogs ? "spinner-border spinner-border-sm" : ""} />
            <span>Actualizar</span>
          </button>
        </div>

        <div className="settings-card-body p-0">
          <div className="table-responsive">
            <table className="table table-hover align-middle mb-0" style={{ fontSize: "0.85rem" }}>
              <thead className="table-light text-uppercase" style={{ fontSize: "0.75rem", letterSpacing: "0.04em" }}>
                <tr>
                  <th className="px-3 py-2.5">Fecha / Hora</th>
                  <th className="px-3 py-2.5">Destinatario</th>
                  <th className="px-3 py-2.5">Prospecto</th>
                  <th className="px-3 py-2.5">Asunto</th>
                  <th className="px-3 py-2.5 text-end">Estado</th>
                </tr>
              </thead>
              <tbody>
                {logs.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="text-center py-4 text-muted">
                      No hay registros de invitaciones enviadas a prospectos todavía.
                    </td>
                  </tr>
                ) : (
                  logs.map((log) => (
                    <tr key={log.id}>
                      <td className="px-3 py-2 text-nowrap font-monospace text-muted">
                        {log.enviado_el ? new Date(log.enviado_el).toLocaleString("es-CL") : "-"}
                      </td>
                      <td className="px-3 py-2 fw-semibold text-dark text-truncate" style={{ maxWidth: "220px" }} title={log.destinatario || ""}>
                        {log.destinatario}
                      </td>
                      <td className="px-3 py-2 text-secondary text-truncate" style={{ maxWidth: "200px" }}>
                        {log.razon_social || "-"}
                      </td>
                      <td className="px-3 py-2 text-truncate text-secondary" style={{ maxWidth: "250px" }} title={log.asunto || ""}>
                        {log.asunto}
                      </td>
                      <td className="px-3 py-2 text-end">
                        {log.estado === "ENVIADO" ? (
                          <span className="badge bg-success-subtle text-success border border-success-subtle d-inline-flex align-items-center gap-1">
                            <CheckCircle2 size={12} /> ENVIADO
                          </span>
                        ) : (
                          <span
                            className="badge bg-danger-subtle text-danger border border-danger-subtle d-inline-flex align-items-center gap-1"
                            title={log.error || ""}
                          >
                            <XCircle size={12} /> FALLIDO
                          </span>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {totalLogs > PAGE_SIZE_LOGS && (
            <div className="d-flex align-items-center justify-content-between p-3 border-top bg-light-subtle">
              <small className="text-muted">
                Página <b>{pageLogs}</b> de <b>{Math.max(1, Math.ceil(totalLogs / PAGE_SIZE_LOGS))}</b> · {totalLogs} registros
              </small>
              <div className="d-flex align-items-center gap-2">
                <button
                  className="btn btn-outline-secondary btn-sm px-3"
                  type="button"
                  disabled={pageLogs <= 1 || loadingLogs}
                  onClick={() => cargarLogs(pageLogs - 1)}
                >
                  Anterior
                </button>
                <button
                  className="btn btn-outline-primary btn-sm px-3"
                  type="button"
                  disabled={pageLogs >= Math.ceil(totalLogs / PAGE_SIZE_LOGS) || loadingLogs}
                  onClick={() => cargarLogs(pageLogs + 1)}
                >
                  Siguiente
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Modal de edición de plantilla */}
      <ModalPlantillaEmail
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        tipo="PROSPECTO"
        titulo="Plantilla: Invitación a Prospectos de Camila"
        asuntoInicial={config?.asunto_invitacion}
        cuerpoInicial={config?.plantilla_invitacion}
        onGuardar={handleGuardarPlantilla}
        cargando={saving}
      />
    </div>
  );
}
