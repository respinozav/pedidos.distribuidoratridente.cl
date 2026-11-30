import React, { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Bug,
  Calendar,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  DollarSign,
  Download,
  Edit3,
  Eye,
  FileText,
  Filter,
  History,
  LifeBuoy,
  MessageSquare,
  Pencil,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  Send,
  Sparkles,
  Tag,
  Ticket,
  User,
  UserCheck,
  Users,
  Wrench,
  X,
} from "lucide-react";
import Swal from "sweetalert2";
import { api } from "../../services/api";
import StockAlertBell from "../../components/admin/StockAlertBell";
import { formatDateTime } from "../../main";

const moneyFormatter = new Intl.NumberFormat("es-CL", {
  style: "currency",
  currency: "CLP",
  maximumFractionDigits: 0,
});

function formatFechaTicket(dateValue) {
  if (!dateValue) return "-";
  try {
    const d = typeof dateValue === "string" ? new Date(dateValue) : dateValue;
    const dia = String(d.getDate()).padStart(2, "0");
    const mes = String(d.getMonth() + 1).padStart(2, "0");
    const anio = d.getFullYear();
    const hora = String(d.getHours()).padStart(2, "0");
    const min = String(d.getMinutes()).padStart(2, "0");
    return `${dia}-${mes}-${anio} · ${hora}:${min} hrs`;
  } catch {
    return formatDateTime(dateValue);
  }
}

export default function TicketeraManager({ activeSection, onNavigate, currentAdmin }) {
  // Tabs: 'mis_tickets' | 'historial'
  const [tab, setTab] = useState(() =>
    activeSection === "tickets_historial" ? "historial" : "mis_tickets"
  );

  useEffect(() => {
    if (activeSection === "tickets_historial") {
      setTab("historial");
    } else if (activeSection === "tickets_mis_tickets" || activeSection === "ticketera") {
      setTab("mis_tickets");
    }
  }, [activeSection]);

  // Lista de administradores activos para asignación
  const [administradores, setAdministradores] = useState([]);
  const [loadingAdmins, setLoadingAdmins] = useState(false);

  // Estados de "Mis Tickets"
  const [misTickets, setMisTickets] = useState([]);
  const [loadingMisTickets, setLoadingMisTickets] = useState(false);
  // Filtro de estado para Mis Tickets (por defecto 'ASIGNADO')
  const [filterMisEstado, setFilterMisEstado] = useState("ASIGNADO");

  // Estados de "Historial de Tickets"
  const [historialTickets, setHistorialTickets] = useState([]);
  const [loadingHistorial, setLoadingHistorial] = useState(false);

  // Filtros de Historial (Por defecto TODOS para ver el historial integral)
  const [filterEstado, setFilterEstado] = useState("TODOS");
  const [filterTipo, setFilterTipo] = useState("TODOS");
  const [filterAsignado, setFilterAsignado] = useState("");
  const [filterFechaDesde, setFilterFechaDesde] = useState("");
  const [filterFechaHasta, setFilterFechaHasta] = useState("");
  const [searchQuery, setSearchQuery] = useState("");

  // Estado para filas tipo cortina (acordeón desplegable de auditoría)
  const [expandedTickets, setExpandedTickets] = useState({});

  // Modal de Crear Ticket
  const [modalCrearOpen, setModalCrearOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [formTitulo, setFormTitulo] = useState("");
  const [formDescripcion, setFormDescripcion] = useState("");
  const [formTipo, setFormTipo] = useState("MEJORA"); // 'BUG' | 'MEJORA'
  const [formCostoClp, setFormCostoClp] = useState("");
  const [formDiasEstimados, setFormDiasEstimados] = useState(7);
  const [formAsignadoA, setFormAsignadoA] = useState("");

  // Modal de Editar Ticket
  const [modalEditarOpen, setModalEditarOpen] = useState(false);
  const [editingTicket, setEditingTicket] = useState(null);
  const [editTitulo, setEditTitulo] = useState("");
  const [editDescripcion, setEditDescripcion] = useState("");
  const [editTipo, setEditTipo] = useState("MEJORA");
  const [editEstado, setEditEstado] = useState("ASIGNADO");
  const [editCostoClp, setEditCostoClp] = useState("");
  const [editDiasEstimados, setEditDiasEstimados] = useState(7);
  const [editAsignadoA, setEditAsignadoA] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);

  // Modal de Detalle de Ticket
  const [selectedTicket, setSelectedTicket] = useState(null);
  const [modalDetalleOpen, setModalDetalleOpen] = useState(false);
  const [updatingEstado, setUpdatingEstado] = useState(false);

  // Estado para exportación a PDF
  const [exportingPdf, setExportingPdf] = useState(false);

  // Estados para comentarios en tickets
  const [nuevoComentario, setNuevoComentario] = useState({});
  const [enviandoComentario, setEnviandoComentario] = useState({});

  // Cargar administradores
  async function loadAdministradores() {
    setLoadingAdmins(true);
    try {
      const res = await api.get("/tickets/administradores");
      setAdministradores(res.data || []);
      if (res.data?.length > 0 && !formAsignadoA) {
        setFormAsignadoA(res.data[0].id);
      }
    } catch (err) {
      console.error("Error al cargar administradores:", err);
    } finally {
      setLoadingAdmins(false);
    }
  }

  // Cargar Mis Tickets
  async function loadMisTickets() {
    setLoadingMisTickets(true);
    try {
      const res = await api.get("/tickets/mis-tickets");
      setMisTickets(res.data || []);
    } catch (err) {
      console.error("Error al cargar mis tickets:", err);
    } finally {
      setLoadingMisTickets(false);
    }
  }

  // Cargar Historial con filtros
  async function loadHistorial() {
    setLoadingHistorial(true);
    try {
      const params = {};
      if (filterEstado && filterEstado !== "TODOS") {
        params.estado = filterEstado;
      } else {
        params.estado = "TODOS";
      }
      if (filterTipo && filterTipo !== "TODOS") {
        params.tipo = filterTipo;
      }
      if (filterAsignado) {
        params.asignado_a_id = filterAsignado;
      }
      if (filterFechaDesde) {
        params.fecha_desde = filterFechaDesde;
      }
      if (filterFechaHasta) {
        params.fecha_hasta = filterFechaHasta;
      }

      const res = await api.get("/tickets", { params });
      setHistorialTickets(res.data || []);
    } catch (err) {
      console.error("Error al cargar historial de tickets:", err);
    } finally {
      setLoadingHistorial(false);
    }
  }

  // Carga inicial
  useEffect(() => {
    loadAdministradores();
  }, []);

  useEffect(() => {
    if (tab === "mis_tickets") {
      loadMisTickets();
    } else {
      loadHistorial();
    }
  }, [tab, filterEstado, filterTipo, filterAsignado, filterFechaDesde, filterFechaHasta]);

  // Manejo de cambio de tab
  function handleSelectTab(newTab) {
    setTab(newTab);
    if (onNavigate) {
      onNavigate(newTab === "historial" ? "tickets_historial" : "tickets_mis_tickets");
    }
  }

  // Alternar cortina desplegable de auditoría
  function toggleTicketExpand(ticketId) {
    setExpandedTickets((prev) => ({
      ...prev,
      [ticketId]: !prev[ticketId],
    }));
  }

  // Restablecer filtros de historial (vuelve a 'TODOS' por defecto)
  function handleResetFilters() {
    setFilterEstado("TODOS");
    setFilterTipo("TODOS");
    setFilterAsignado("");
    setFilterFechaDesde("");
    setFilterFechaHasta("");
    setSearchQuery("");
  }

  // Abrir modal de creación
  function handleOpenModalCrear() {
    setFormTitulo("");
    setFormDescripcion("");
    setFormTipo("MEJORA");
    setFormCostoClp("");
    setFormDiasEstimados(7);
    if (administradores.length > 0 && !formAsignadoA) {
      setFormAsignadoA(administradores[0].id);
    }
    setModalCrearOpen(true);
  }

  // Enviar formulario de creación de ticket (Todos los campos son obligatorios)
  async function handleCrearTicket(e) {
    e.preventDefault();
    if (!formTipo) {
      Swal.fire("Atención", "El tipo de solicitud es obligatorio (Mejora o Bug).", "warning");
      return;
    }
    if (!formTitulo.trim()) {
      Swal.fire("Atención", "El título de la solicitud es obligatorio.", "warning");
      return;
    }
    const cleanCost = formCostoClp !== "" && formCostoClp !== null ? Number(String(formCostoClp).replace(/\D/g, "")) : null;
    if (cleanCost === null || isNaN(cleanCost)) {
      Swal.fire("Atención", "El costo del trabajo es obligatorio (ingresa un valor en CLP, puede ser 0).", "warning");
      return;
    }
    const cleanDias = Number(formDiasEstimados);
    if (!formDiasEstimados || isNaN(cleanDias) || cleanDias < 1) {
      Swal.fire("Atención", "Los días estimados son obligatorios (mínimo 1 día).", "warning");
      return;
    }
    if (!formAsignadoA) {
      Swal.fire("Atención", "Debes seleccionar un administrador responsable obligatorio.", "warning");
      return;
    }
    if (!formDescripcion.trim()) {
      Swal.fire("Atención", "La descripción detallada es obligatoria.", "warning");
      return;
    }

    setCreating(true);
    try {
      const payload = {
        titulo: formTitulo.trim(),
        descripcion: formDescripcion.trim(),
        tipo: formTipo,
        costo_clp: cleanCost,
        dias_estimados: cleanDias,
        asignado_a_id: formAsignadoA,
      };

      const res = await api.post("/tickets", payload);
      Swal.fire({
        icon: "success",
        title: "¡Ticket Creado!",
        text: `Se ha registrado el ticket ${res.data?.codigo || ""}`,
        timer: 2000,
        showConfirmButton: false,
      });

      setModalCrearOpen(false);
      loadMisTickets();
      if (tab === "historial") {
        loadHistorial();
      }
    } catch (err) {
      const rawDetail = err.response?.data?.detail;
      const detail = typeof rawDetail === "string" 
        ? rawDetail 
        : (rawDetail ? JSON.stringify(rawDetail) : "No fue posible crear el ticket");
      Swal.fire("Error", detail, "error");
    } finally {
      setCreating(false);
    }
  }

  // Abrir modal de edición
  function handleOpenModalEditar(ticket) {
    setEditingTicket(ticket);
    setEditTitulo(ticket.titulo || "");
    setEditDescripcion(ticket.descripcion || "");
    setEditTipo(ticket.tipo || "MEJORA");
    setEditEstado(ticket.estado || "ASIGNADO");
    setEditCostoClp(
      ticket.costo_clp !== null && ticket.costo_clp !== undefined ? Number(ticket.costo_clp).toLocaleString("es-CL") : "0"
    );
    setEditDiasEstimados(ticket.dias_estimados ?? 7);
    setEditAsignadoA(ticket.asignado_a_id || "");
    setModalEditarOpen(true);
  }

  // Guardar edición de ticket (Todos los campos son obligatorios)
  async function handleGuardarEdicion(e) {
    e.preventDefault();
    if (!editTipo) {
      Swal.fire("Atención", "El tipo de solicitud es obligatorio.", "warning");
      return;
    }
    if (!editEstado) {
      Swal.fire("Atención", "El estado del ticket es obligatorio.", "warning");
      return;
    }
    if (!editTitulo.trim()) {
      Swal.fire("Atención", "El título es obligatorio.", "warning");
      return;
    }
    const cleanEditCost = editCostoClp !== "" && editCostoClp !== null ? Number(String(editCostoClp).replace(/\D/g, "")) : null;
    if (cleanEditCost === null || isNaN(cleanEditCost)) {
      Swal.fire("Atención", "El costo del trabajo es obligatorio (ingresa un valor en CLP, puede ser 0).", "warning");
      return;
    }
    const cleanEditDias = Number(editDiasEstimados);
    if (!editDiasEstimados || isNaN(cleanEditDias) || cleanEditDias < 1) {
      Swal.fire("Atención", "Los días estimados son obligatorios (mínimo 1 día).", "warning");
      return;
    }
    if (!editAsignadoA) {
      Swal.fire("Atención", "Debes seleccionar un usuario asignado obligatorio.", "warning");
      return;
    }
    if (!editDescripcion.trim()) {
      Swal.fire("Atención", "La descripción es obligatoria.", "warning");
      return;
    }

    setSavingEdit(true);
    try {
      const payload = {
        titulo: editTitulo.trim(),
        descripcion: editDescripcion.trim(),
        tipo: editTipo,
        estado: editEstado,
        costo_clp: cleanEditCost,
        dias_estimados: cleanEditDias,
        asignado_a_id: editAsignadoA,
      };

      const res = await api.put(`/tickets/${editingTicket.id}`, payload);
      Swal.fire({
        icon: "success",
        title: "Ticket Actualizado",
        text: `El ticket ${res.data.codigo} y su historial de auditoría han sido actualizados con éxito.`,
        timer: 2000,
        showConfirmButton: false,
      });

      setModalEditarOpen(false);
      setEditingTicket(null);
      if (selectedTicket && selectedTicket.id === res.data.id) {
        setSelectedTicket(res.data);
      }
      loadMisTickets();
      loadHistorial();
    } catch (err) {
      const detail = err.response?.data?.detail || "No fue posible actualizar el ticket";
      Swal.fire("Error", detail, "error");
    } finally {
      setSavingEdit(false);
    }
  }

  // Cambio de estado de ticket (ASIGNADO -> PRUEBAS_QA -> FINALIZADO)
  async function handleCambiarEstado(ticket, nuevoEstado) {
    const estadoLabels = {
      ASIGNADO: "Asignado",
      PRUEBAS_QA: "Pruebas QA",
      FINALIZADO: "Finalizado",
    };

    const confirm = await Swal.fire({
      title: `¿Cambiar estado a ${estadoLabels[nuevoEstado]}?`,
      text: `El ticket ${ticket.codigo} pasará a estar en ${estadoLabels[nuevoEstado]} y se registrará en la auditoría.`,
      icon: "question",
      showCancelButton: true,
      confirmButtonColor: nuevoEstado === "FINALIZADO" ? "#16a34a" : "#2563eb",
      cancelButtonColor: "#64748b",
      confirmButtonText: "Sí, cambiar",
      cancelButtonText: "Cancelar",
    });

    if (!confirm.isConfirmed) return;

    try {
      setUpdatingEstado(true);
      const res = await api.patch(`/tickets/${ticket.id}/estado`, {
        estado: nuevoEstado,
      });

      Swal.fire({
        icon: "success",
        title: "Estado actualizado",
        text: `El ticket ${res.data.codigo} ahora está en ${estadoLabels[nuevoEstado]}.`,
        timer: 1800,
        showConfirmButton: false,
      });

      if (selectedTicket && selectedTicket.id === ticket.id) {
        setSelectedTicket(res.data);
      }

      loadMisTickets();
      loadHistorial();
    } catch (err) {
      const detail = err.response?.data?.detail || "No se pudo actualizar el estado del ticket";
      Swal.fire("Error", detail, "error");
    } finally {
      setUpdatingEstado(false);
    }
  }

  // Ver Detalle
  function handleVerDetalle(ticket) {
    setSelectedTicket(ticket);
    setModalDetalleOpen(true);
  }

  // Exportar a PDF según los tickets actualmente mostrados
  async function handleExportarPdf() {
    if (ticketsMostrados.length === 0) {
      Swal.fire("Atención", "No hay tickets visibles para exportar según los filtros aplicados.", "info");
      return;
    }
    setExportingPdf(true);
    try {
      const payload = {
        ticket_ids: ticketsMostrados.map((t) => t.id),
        titulo: tab === "mis_tickets" ? "Reporte de Mis Tickets Asignados" : "Reporte General de Tickets",
      };
      const res = await api.post("/tickets/pdf", payload, { responseType: "blob" });
      const blob = new Blob([res.data], { type: "application/pdf" });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const fechaStr = new Date().toISOString().slice(0, 10);
      a.download = `reporte_tickets_${fechaStr}.pdf`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Error al exportar PDF:", err);
      Swal.fire("Error", "No fue posible generar el reporte en PDF.", "error");
    } finally {
      setExportingPdf(false);
    }
  }

  // Agregar comentario en auditoría del ticket
  async function handleAgregarComentario(ticketId) {
    const texto = (nuevoComentario[ticketId] || "").trim();
    if (!texto) {
      Swal.fire("Atención", "Por favor ingresa un comentario.", "warning");
      return;
    }
    setEnviandoComentario((prev) => ({ ...prev, [ticketId]: true }));
    try {
      const res = await api.post(`/tickets/${ticketId}/comentarios`, { comentario: texto });
      const nuevoItem = res.data;

      const updateList = (prevList) =>
        prevList.map((t) => {
          if (t.id === ticketId) {
            const currentHist = t.historial || [];
            return {
              ...t,
              historial: [nuevoItem, ...currentHist],
            };
          }
          return t;
        });

      setMisTickets(updateList);
      setHistorialTickets(updateList);
      if (selectedTicket && selectedTicket.id === ticketId) {
        setSelectedTicket((prev) => ({
          ...prev,
          historial: [nuevoItem, ...(prev.historial || [])],
        }));
      }

      setNuevoComentario((prev) => ({ ...prev, [ticketId]: "" }));

      const Toast = Swal.mixin({
        toast: true,
        position: "top-end",
        showConfirmButton: false,
        timer: 2000,
        timerProgressBar: true,
      });
      Toast.fire({
        icon: "success",
        title: "Comentario agregado a la auditoría",
      });
    } catch (err) {
      const rawDetail = err.response?.data?.detail;
      const detail = typeof rawDetail === "string" ? rawDetail : "No fue posible registrar el comentario";
      Swal.fire("Error", detail, "error");
    } finally {
      setEnviandoComentario((prev) => ({ ...prev, [ticketId]: false }));
    }
  }

  // Filtrado por estado en Mis Tickets y por término de búsqueda
  const ticketsMostrados = useMemo(() => {
    let list = [];
    if (tab === "mis_tickets") {
      list = misTickets.filter((t) => {
        if (filterMisEstado === "ASIGNADO") return t.estado === "ASIGNADO";
        if (filterMisEstado === "PRUEBAS_QA") return t.estado === "PRUEBAS_QA";
        if (filterMisEstado === "ACTIVOS") return t.estado === "ASIGNADO" || t.estado === "PRUEBAS_QA";
        if (filterMisEstado === "FINALIZADO") return t.estado === "FINALIZADO";
        return true; // TODOS
      });
    } else {
      list = historialTickets;
    }

    if (!searchQuery.trim()) return list;
    const q = searchQuery.toLowerCase().trim();
    return list.filter(
      (t) =>
        t.codigo?.toLowerCase().includes(q) ||
        t.titulo?.toLowerCase().includes(q) ||
        t.descripcion?.toLowerCase().includes(q) ||
        t.asignado_a?.nombre?.toLowerCase().includes(q) ||
        t.creado_por?.nombre?.toLowerCase().includes(q)
    );
  }, [tab, misTickets, historialTickets, filterMisEstado, searchQuery]);

  // Contadores para métricas
  const metricas = useMemo(() => {
    const listaCompleta = tab === "mis_tickets" ? misTickets : historialTickets;
    const asignados = listaCompleta.filter((t) => t.estado === "ASIGNADO").length;
    const pruebas = listaCompleta.filter((t) => t.estado === "PRUEBAS_QA").length;
    const finalizados = listaCompleta.filter((t) => t.estado === "FINALIZADO").length;
    const bugsUrgentes = listaCompleta.filter((t) => t.tipo === "BUG" && t.estado !== "FINALIZADO").length;
    return { asignados, pruebas, finalizados, bugsUrgentes, total: listaCompleta.length };
  }, [tab, misTickets, historialTickets]);

  return (
    <>
      <header className="admin-topbar">
        <div className="topbar-title">
          <p className="eyebrow mb-1">SISTEMA Y MEJORAS</p>
          <h1>Ticketera</h1>
        </div>
        <div className="topbar-actions">
          {/* Botón Exportar PDF */}
          <button
            type="button"
            className="btn btn-outline-danger d-inline-flex align-items-center gap-1"
            onClick={handleExportarPdf}
            disabled={exportingPdf || ticketsMostrados.length === 0}
            title="Descargar reporte en PDF con los tickets visibles y filtros aplicados"
            style={{ fontWeight: 600 }}
          >
            {exportingPdf ? (
              <span className="spinner-border spinner-border-sm me-1" role="status" />
            ) : (
              <FileText size={16} />
            )}
            <span>{exportingPdf ? "Generando..." : "Exportar PDF"}</span>
          </button>

          <button
            type="button"
            className="btn btn-primary d-inline-flex align-items-center gap-2"
            onClick={handleOpenModalCrear}
            style={{ fontWeight: 600 }}
          >
            <Plus size={18} />
            <span>+ Nueva Solicitud</span>
          </button>

          <button
            type="button"
            className="btn btn-outline-secondary d-inline-flex align-items-center gap-1"
            onClick={() => {
              if (tab === "mis_tickets") loadMisTickets();
              else loadHistorial();
            }}
            disabled={loadingMisTickets || loadingHistorial}
            title="Recargar tickets"
          >
            <RotateCcw
              size={16}
              className={loadingMisTickets || loadingHistorial ? "spin-animation" : ""}
            />
            <span className="d-none d-sm-inline">Actualizar</span>
          </button>
          <StockAlertBell />
        </div>
      </header>

      <div className="admin-content dashboard-content">
        {/* Banner de Resumen y Selector de Tabs */}
        <section className="dashboard-hero mb-3">
          <div className="d-flex flex-column flex-md-row justify-content-between align-items-md-center gap-3 w-100">
            <div>
              <p className="eyebrow">GESTIÓN DE INCIDENCIAS Y MEJORAS</p>
              <h2>{tab === "mis_tickets" ? "Mis Tickets Asignados" : "Historial General de Tickets"}</h2>
              <p className="mb-0 text-muted">
                {tab === "mis_tickets"
                  ? "Consulta y gestiona las solicitudes de soporte y tareas asignadas directamente a tu usuario."
                  : "Explora el historial integral de solicitudes del sistema con filtros de fecha, estados y asignados."}
              </p>
            </div>

            {/* Selector de submenús / pestañas */}
            <div className="btn-group p-1 bg-white border rounded shadow-sm align-self-start align-self-md-auto">
              <button
                type="button"
                className={`btn btn-sm ${tab === "mis_tickets" ? "btn-primary" : "btn-light"}`}
                onClick={() => handleSelectTab("mis_tickets")}
                style={{ fontWeight: 600, padding: "0.45rem 1rem" }}
              >
                <User size={15} className="me-1 d-inline" />
                Mis Tickets ({misTickets.length})
              </button>
              <button
                type="button"
                className={`btn btn-sm ${tab === "historial" ? "btn-primary" : "btn-light"}`}
                onClick={() => handleSelectTab("historial")}
                style={{ fontWeight: 600, padding: "0.45rem 1rem" }}
              >
                <Clock size={15} className="me-1 d-inline" />
                Historial de Tickets
              </button>
            </div>
          </div>
        </section>

        {/* Tarjetas métricas rápidas */}
        <section className="dashboard-metrics">
          <article
            style={{ "--metric-color": "#b45309", background: "#fef3c7", cursor: "pointer" }}
            onClick={() => {
              if (tab === "mis_tickets") setFilterMisEstado("ASIGNADO");
              else setFilterEstado("ASIGNADO");
            }}
            title="Ver tickets Asignados"
          >
            <span>ASIGNADOS PENDIENTES</span>
            <strong style={{ color: "#b45309" }}>{metricas.asignados}</strong>
            <small style={{ color: "#92400e" }}>En espera de inicio</small>
          </article>
          <article
            style={{ "--metric-color": "#2563eb", background: "#eff6ff", cursor: "pointer" }}
            onClick={() => {
              if (tab === "mis_tickets") setFilterMisEstado("PRUEBAS_QA");
              else setFilterEstado("PRUEBAS_QA");
            }}
            title="Ver tickets en Pruebas QA"
          >
            <span>EN PRUEBAS QA</span>
            <strong style={{ color: "#2563eb" }}>{metricas.pruebas}</strong>
            <small style={{ color: "#1e40af" }}>En revisión y validación</small>
          </article>
          <article
            style={{ "--metric-color": "#15803d", background: "#e9f8ee", cursor: "pointer" }}
            onClick={() => {
              if (tab === "mis_tickets") setFilterMisEstado("FINALIZADO");
              else setFilterEstado("FINALIZADO");
            }}
            title="Ver tickets Finalizados"
          >
            <span>FINALIZADOS</span>
            <strong style={{ color: "#15803d" }}>{metricas.finalizados}</strong>
            <small style={{ color: "#166534" }}>Completados y cerrados</small>
          </article>
          <article style={{ "--metric-color": "#dc2626", background: "#fee2e2" }}>
            <span>BUGS URGENTES ACTIVOS</span>
            <strong style={{ color: "#dc2626" }}>{metricas.bugsUrgentes}</strong>
            <small style={{ color: "#991b1b" }}>Errores críticos del sistema</small>
          </article>
        </section>

        {/* BARRA DE FILTRO POR ESTADO PARA MIS TICKETS (Por defecto ASIGNADO) */}
        {tab === "mis_tickets" && (
          <div className="card border-0 shadow-sm p-3 mb-4 rounded-3" style={{ backgroundColor: "#f8fafc", border: "1px solid #e2e8f0" }}>
            <div className="d-flex flex-column flex-md-row justify-content-between align-items-md-center gap-3">
              <div className="d-flex align-items-center gap-2">
                <Filter size={16} className="text-primary" />
                <span className="text-secondary small fw-bold text-uppercase">
                  Filtrar Mis Tickets por Estado:
                </span>
              </div>

              {/* Selector de píldoras interactivas */}
              <div className="btn-group p-1 bg-white border rounded shadow-sm flex-wrap">
                <button
                  type="button"
                  className={`btn btn-sm ${filterMisEstado === "ASIGNADO" ? "btn-primary fw-bold" : "btn-light text-secondary"}`}
                  onClick={() => setFilterMisEstado("ASIGNADO")}
                  style={{ fontSize: "0.82rem", padding: "0.35rem 0.85rem" }}
                >
                  Asignados ({misTickets.filter((t) => t.estado === "ASIGNADO").length})
                </button>
                <button
                  type="button"
                  className={`btn btn-sm ${filterMisEstado === "PRUEBAS_QA" ? "btn-primary fw-bold" : "btn-light text-secondary"}`}
                  onClick={() => setFilterMisEstado("PRUEBAS_QA")}
                  style={{ fontSize: "0.82rem", padding: "0.35rem 0.85rem" }}
                >
                  Pruebas QA ({misTickets.filter((t) => t.estado === "PRUEBAS_QA").length})
                </button>
                <button
                  type="button"
                  className={`btn btn-sm ${filterMisEstado === "ACTIVOS" ? "btn-primary fw-bold" : "btn-light text-secondary"}`}
                  onClick={() => setFilterMisEstado("ACTIVOS")}
                  style={{ fontSize: "0.82rem", padding: "0.35rem 0.85rem" }}
                >
                  Asignados + QA ({misTickets.filter((t) => t.estado === "ASIGNADO" || t.estado === "PRUEBAS_QA").length})
                </button>
                <button
                  type="button"
                  className={`btn btn-sm ${filterMisEstado === "FINALIZADO" ? "btn-primary fw-bold" : "btn-light text-secondary"}`}
                  onClick={() => setFilterMisEstado("FINALIZADO")}
                  style={{ fontSize: "0.82rem", padding: "0.35rem 0.85rem" }}
                >
                  Finalizados ({misTickets.filter((t) => t.estado === "FINALIZADO").length})
                </button>
                <button
                  type="button"
                  className={`btn btn-sm ${filterMisEstado === "TODOS" ? "btn-primary fw-bold" : "btn-light text-secondary"}`}
                  onClick={() => setFilterMisEstado("TODOS")}
                  style={{ fontSize: "0.82rem", padding: "0.35rem 0.85rem" }}
                >
                  Todos ({misTickets.length})
                </button>
              </div>
            </div>
          </div>
        )}

        {/* BARRA DE FILTROS ORDENADA Y EJECUTIVA (Para Historial) */}
        {tab === "historial" && (
          <div className="card border-0 shadow-sm p-3 mb-4 rounded-3" style={{ backgroundColor: "#f8fafc", border: "1px solid #e2e8f0" }}>
            <div className="d-flex align-items-center justify-content-between mb-2">
              <span className="text-secondary small fw-bold text-uppercase d-flex align-items-center gap-1">
                <Filter size={15} className="text-primary" /> Filtros de Historial
              </span>
              <button
                type="button"
                className="btn btn-outline-secondary btn-sm py-1 px-2 d-inline-flex align-items-center gap-1"
                onClick={handleResetFilters}
                style={{ fontSize: "0.78rem" }}
              >
                <RotateCcw size={13} />
                <span>Restablecer Filtros</span>
              </button>
            </div>

            <div className="row g-2 align-items-end">
              {/* Filtro Estado (Default ASIGNADO) */}
              <div className="col-12 col-sm-6 col-md-3 col-xl-2">
                <label className="form-label text-xs fw-semibold text-muted mb-1">
                  ESTADO
                </label>
                <select
                  className="form-select form-select-sm bg-white"
                  value={filterEstado}
                  onChange={(e) => setFilterEstado(e.target.value)}
                  style={{ height: "36px", fontSize: "0.85rem" }}
                >
                  <option value="TODOS">Todos los estados (Defecto)</option>
                  <option value="ASIGNADO">Asignado</option>
                  <option value="PRUEBAS_QA">Pruebas QA</option>
                  <option value="FINALIZADO">Finalizado</option>
                </select>
              </div>

              {/* Filtro Tipo */}
              <div className="col-12 col-sm-6 col-md-2 col-xl-2">
                <label className="form-label text-xs fw-semibold text-muted mb-1">
                  TIPO
                </label>
                <select
                  className="form-select form-select-sm bg-white"
                  value={filterTipo}
                  onChange={(e) => setFilterTipo(e.target.value)}
                  style={{ height: "36px", fontSize: "0.85rem" }}
                >
                  <option value="TODOS">Todos los tipos</option>
                  <option value="BUG">Bug (Error Urgente)</option>
                  <option value="MEJORA">Mejora</option>
                </select>
              </div>

              {/* Filtro Responsable / Asignado */}
              <div className="col-12 col-sm-6 col-md-3 col-xl-3">
                <label className="form-label text-xs fw-semibold text-muted mb-1">
                  RESPONSABLE ASIGNADO
                </label>
                <select
                  className="form-select form-select-sm bg-white"
                  value={filterAsignado}
                  onChange={(e) => setFilterAsignado(e.target.value)}
                  style={{ height: "36px", fontSize: "0.85rem" }}
                >
                  <option value="">Todos los administradores</option>
                  {administradores.map((admin) => (
                    <option key={admin.id} value={admin.id}>
                      {admin.nombre}
                    </option>
                  ))}
                </select>
              </div>

              {/* Filtro Fecha Desde */}
              <div className="col-12 col-sm-6 col-md-2 col-xl-2">
                <label className="form-label text-xs fw-semibold text-muted mb-1">
                  FECHA DESDE
                </label>
                <input
                  type="date"
                  className="form-control form-control-sm bg-white"
                  value={filterFechaDesde}
                  onChange={(e) => setFilterFechaDesde(e.target.value)}
                  style={{ height: "36px", fontSize: "0.85rem" }}
                />
              </div>

              {/* Filtro Fecha Hasta */}
              <div className="col-12 col-sm-6 col-md-2 col-xl-3">
                <label className="form-label text-xs fw-semibold text-muted mb-1">
                  FECHA HASTA
                </label>
                <input
                  type="date"
                  className="form-control form-control-sm bg-white"
                  value={filterFechaHasta}
                  onChange={(e) => setFilterFechaHasta(e.target.value)}
                  style={{ height: "36px", fontSize: "0.85rem" }}
                />
              </div>
            </div>
          </div>
        )}

        {/* Barra de búsqueda y contador */}
        <div className="d-flex flex-column flex-sm-row justify-content-between align-items-sm-center gap-2 mb-3">
          <div className="position-relative" style={{ maxWidth: "360px", width: "100%" }}>
            <Search
              size={15}
              className="position-absolute text-muted"
              style={{ left: "14px", top: "50%", transform: "translateY(-50%)" }}
            />
            <input
              type="text"
              className="form-control form-control-sm ps-5 rounded-pill bg-white border"
              placeholder="Buscar por código, título o responsable..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{ height: "35px", fontSize: "0.85rem" }}
            />
          </div>
          <span className="text-secondary small">
            Mostrando <strong>{ticketsMostrados.length}</strong> registro(s)
          </span>
        </div>

        {/* TABLA PRINCIPAL LIMPIA Y ORDENADA */}
        <div className="card border-0 shadow-sm rounded-3 overflow-hidden bg-white mb-4" style={{ border: "1px solid #e2e8f0" }}>
          <div className="table-responsive">
            <table className="table align-middle mb-0" style={{ fontSize: "0.88rem" }}>
              <thead style={{ backgroundColor: "#f1f5f9", borderBottom: "2px solid #e2e8f0" }}>
                <tr>
                  <th style={{ minWidth: "220px", padding: "12px 14px", color: "#475569", fontWeight: 700, whiteSpace: "nowrap" }}>
                    Código / Tipo / Título
                  </th>
                  <th style={{ minWidth: "160px", color: "#475569", fontWeight: 700 }}>
                    Responsable
                  </th>
                  <th style={{ width: "140px", color: "#475569", fontWeight: 700 }}>
                    Plazo / Costo
                  </th>
                  <th style={{ width: "130px", color: "#475569", fontWeight: 700 }}>
                    Estado
                  </th>
                  <th style={{ minWidth: "190px", color: "#475569", fontWeight: 700, whiteSpace: "nowrap" }}>
                    Fecha
                  </th>
                  <th style={{ width: "160px", textAlign: "right", paddingRight: "16px", color: "#475569", fontWeight: 700, whiteSpace: "nowrap" }}>
                    Acciones
                  </th>
                </tr>
              </thead>
              <tbody style={{ borderTop: "none" }}>
                {(tab === "mis_tickets" ? loadingMisTickets : loadingHistorial) ? (
                  <tr>
                    <td colSpan={6} className="text-center py-5 text-muted">
                      <div className="spinner-border spinner-border-sm text-primary me-2" role="status" />
                      Cargando información...
                    </td>
                  </tr>
                ) : ticketsMostrados.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="text-center py-5 text-muted">
                      <div className="mb-2">
                        <Ticket size={40} className="text-muted opacity-50" />
                      </div>
                      <p className="mb-1 fw-bold fs-6">No se encontraron tickets</p>
                      <small className="text-secondary">
                        {tab === "mis_tickets"
                          ? "Actualmente no tienes tareas o tickets asignados."
                          : "No hay tickets que coincidan con los filtros seleccionados."}
                      </small>
                    </td>
                  </tr>
                ) : (
                  ticketsMostrados.map((ticket) => {
                    const isBug = ticket.tipo === "BUG";
                    const isExpanded = !!expandedTickets[ticket.id];
                    const tieneCreacion = ticket.historial?.some((h) => h.accion === "CREACION");
                    const historialCompleto = [
                      ...(ticket.historial || []),
                      ...(!tieneCreacion ? [{
                        id: `creacion-${ticket.id}`,
                        accion: "CREACION",
                        created_at: ticket.created_at,
                        usuario: ticket.creado_por,
                        detalle: `Ticket registrado como ${ticket.tipo} con código ${ticket.codigo} asignado a ${ticket.asignado_a?.nombre || "Responsable"}.`,
                      }] : [])
                    ];
                    const historialCount = historialCompleto.length;

                    return (
                      <React.Fragment key={ticket.id}>
                        {/* FILA PRINCIPAL DEL TICKET */}
                        <tr
                          style={{
                            borderBottom: isExpanded ? "none" : "1px solid #f1f5f9",
                            backgroundColor: isExpanded
                              ? "#f8fafc"
                              : ticket.urgente && ticket.estado !== "FINALIZADO"
                              ? "#fff5f5"
                              : "transparent",
                            transition: "background-color 0.15s ease",
                          }}
                        >
                          {/* Columna 1: Código / Tipo / Título + Botón Cortina */}
                          <td style={{ padding: "12px 14px" }}>
                            <div className="d-flex align-items-start gap-2">
                              {/* Botón tipo cortina (desplegable) */}
                              <button
                                type="button"
                                className={`btn btn-sm p-1 border-0 d-inline-flex align-items-center justify-content-center rounded flex-shrink-0 mt-1 ${
                                  isExpanded ? "bg-primary text-white" : "text-muted hover-bg-light"
                                }`}
                                onClick={() => toggleTicketExpand(ticket.id)}
                                title={isExpanded ? "Ocultar solicitud y auditoría" : "Desplegar solicitud y auditoría"}
                                style={{ width: "24px", height: "24px" }}
                              >
                                {isExpanded ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
                              </button>

                              <div style={{ minWidth: 0, maxWidth: "250px" }}>
                                <div className="d-flex align-items-center gap-1 flex-wrap">
                                  {/* Badge de código */}
                                  <span
                                    className="badge font-monospace px-2 py-1"
                                    title={`Ver solicitud: ${ticket.titulo}`}
                                    style={{
                                      backgroundColor: isBug ? "#fee2e2" : "#f1f5f9",
                                      color: isBug ? "#b91c1c" : "#334155",
                                      border: `1px solid ${isBug ? "#fca5a5" : "#cbd5e1"}`,
                                      fontSize: "0.82rem",
                                      cursor: "pointer",
                                    }}
                                    onClick={() => handleVerDetalle(ticket)}
                                  >
                                    {ticket.codigo}
                                  </span>

                                  {/* Badge de Tipo */}
                                  {isBug ? (
                                    <span
                                      className="badge bg-danger text-white py-1 px-1 ms-1 d-inline-flex align-items-center gap-1"
                                      style={{ fontSize: "0.68rem" }}
                                      title="Error del sistema urgente"
                                    >
                                      <Bug size={10} /> BUG
                                    </span>
                                  ) : (
                                    <span
                                      className="badge bg-primary text-white py-1 px-1 ms-1 d-inline-flex align-items-center gap-1"
                                      style={{ fontSize: "0.68rem" }}
                                      title="Mejora del sistema"
                                    >
                                      <Sparkles size={10} /> MEJORA
                                    </span>
                                  )}
                                </div>

                                {/* Título abajo de código y tipo, como texto abajo estilo correo y días */}
                                <small
                                  className="text-muted d-block text-truncate mt-1"
                                  style={{ fontSize: "0.74rem", cursor: "pointer" }}
                                  title={ticket.titulo}
                                  onClick={() => handleVerDetalle(ticket)}
                                >
                                  {ticket.titulo}
                                </small>
                              </div>
                            </div>
                          </td>

                          {/* Columna 2: Responsable / Asignado */}
                          <td>
                            <div className="d-flex align-items-center gap-2">
                              <div
                                className="rounded-circle d-flex align-items-center justify-content-center text-white fw-bold flex-shrink-0"
                                style={{
                                  width: "28px",
                                  height: "28px",
                                  fontSize: "0.75rem",
                                  backgroundColor: "#0284c7",
                                }}
                              >
                                {(ticket.asignado_a?.nombre || "AD").slice(0, 2).toUpperCase()}
                              </div>
                              <div className="text-truncate" style={{ maxWidth: "150px" }}>
                                <span className="d-block fw-semibold text-dark text-truncate" style={{ fontSize: "0.84rem" }}>
                                  {ticket.asignado_a?.nombre || "Sin asignar"}
                                </span>
                                <small className="text-muted d-block text-truncate" style={{ fontSize: "0.74rem" }}>
                                  {ticket.asignado_a?.correo || ""}
                                </small>
                              </div>
                            </div>
                          </td>

                          {/* Columna 3: Plazo / Costo */}
                          <td>
                            {isBug ? (
                              <span className="badge bg-danger-subtle text-danger border border-danger-subtle py-1 px-2 fw-bold" style={{ fontSize: "0.75rem" }}>
                                Inmediato
                              </span>
                            ) : (
                              <div>
                                <strong className="d-block text-dark" style={{ fontSize: "0.84rem" }}>
                                  {ticket.costo_clp ? moneyFormatter.format(Number(ticket.costo_clp)) : "Sin costo"}
                                </strong>
                                <span className="text-muted small" style={{ fontSize: "0.76rem" }}>
                                  {ticket.dias_estimados ? `${ticket.dias_estimados} días` : "7 días"}
                                </span>
                              </div>
                            )}
                          </td>

                          {/* Columna 4: Estado */}
                          <td>
                            {ticket.estado === "ASIGNADO" && (
                              <span
                                className="badge px-2 py-1"
                                style={{
                                  backgroundColor: "#fef3c7",
                                  color: "#92400e",
                                  border: "1px solid #fde68a",
                                  fontSize: "0.78rem",
                                }}
                              >
                                Asignado
                              </span>
                            )}
                            {ticket.estado === "PRUEBAS_QA" && (
                              <span
                                className="badge px-2 py-1"
                                style={{
                                  backgroundColor: "#dbeafe",
                                  color: "#1e40af",
                                  border: "1px solid #bfdbfe",
                                  fontSize: "0.78rem",
                                }}
                              >
                                Pruebas QA
                              </span>
                            )}
                            {ticket.estado === "FINALIZADO" && (
                              <span
                                className="badge px-2 py-1"
                                style={{
                                  backgroundColor: "#dcfce7",
                                  color: "#166534",
                                  border: "1px solid #bbf7d0",
                                  fontSize: "0.78rem",
                                }}
                              >
                                Finalizado
                              </span>
                            )}
                          </td>

                          {/* Columna 5: Fecha */}
                          <td style={{ whiteSpace: "nowrap" }}>
                            <div className="d-flex align-items-center gap-1 text-dark" style={{ whiteSpace: "nowrap" }}>
                              <Calendar size={13} className="text-secondary flex-shrink-0" />
                              <span className="fw-medium small">{formatFechaTicket(ticket.created_at)}</span>
                            </div>
                            {ticket.finalizado_at && (
                              <div className="text-success mt-1 small" style={{ fontSize: "0.74rem", whiteSpace: "nowrap" }}>
                                Fin: {formatFechaTicket(ticket.finalizado_at)}
                              </div>
                            )}
                          </td>

                          {/* Columna 6: Acciones */}
                          <td style={{ textAlign: "right", paddingRight: "16px", whiteSpace: "nowrap" }}>
                            <div className="d-inline-flex align-items-center gap-1">
                              {/* Botón Editar Ticket */}
                              <button
                                type="button"
                                className="btn btn-sm btn-light border text-secondary d-inline-flex align-items-center gap-1"
                                onClick={() => handleOpenModalEditar(ticket)}
                                title="Editar Ticket y registrar auditoría"
                                style={{ padding: "0.25rem 0.5rem" }}
                              >
                                <Pencil size={14} />
                              </button>

                              {/* Botón Ver Detalle (El Ojito) */}
                              <button
                                type="button"
                                className="btn btn-sm btn-light border text-secondary d-inline-flex align-items-center"
                                onClick={() => handleVerDetalle(ticket)}
                                title="Ver solicitud y detalle completo"
                                style={{ padding: "0.25rem 0.5rem" }}
                              >
                                <Eye size={14} />
                              </button>

                              {/* Avance rápido de estado */}
                              {ticket.estado === "ASIGNADO" && (
                                <button
                                  type="button"
                                  className="btn btn-sm btn-outline-primary d-inline-flex align-items-center gap-1"
                                  onClick={() => handleCambiarEstado(ticket, "PRUEBAS_QA")}
                                  disabled={updatingEstado}
                                  title="Pasar a Pruebas QA"
                                  style={{ fontSize: "0.76rem", padding: "0.25rem 0.55rem" }}
                                >
                                  <span>A QA</span>
                                  <ArrowRight size={12} />
                                </button>
                              )}

                              {ticket.estado === "PRUEBAS_QA" && (
                                <button
                                  type="button"
                                  className="btn btn-sm btn-outline-success d-inline-flex align-items-center gap-1"
                                  onClick={() => handleCambiarEstado(ticket, "FINALIZADO")}
                                  disabled={updatingEstado}
                                  title="Finalizar ticket"
                                  style={{ fontSize: "0.76rem", padding: "0.25rem 0.55rem" }}
                                >
                                  <CheckCircle2 size={12} />
                                  <span>Finalizar</span>
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>

                        {/* FILA CORTINA DESPLEGABLE: SOLICITUD Y AUDITORÍA DEL TICKET */}
                        {isExpanded && (
                          <tr style={{ backgroundColor: "#f8fafc", borderBottom: "1px solid #e2e8f0" }}>
                            <td colSpan={6} style={{ padding: "0 14px 16px 14px" }}>
                              <div
                                className="p-3 bg-white rounded-3 shadow-sm"
                                style={{
                                  borderLeft: "4px solid #0284c7",
                                  border: "1px solid #e2e8f0",
                                  borderLeftWidth: "4px",
                                }}
                              >
                                {/* Solicitud y Detalle en la cortina */}
                                <div className="mb-3 p-3 bg-light rounded-3 border">
                                  <div className="d-flex align-items-center gap-2 mb-1">
                                    {isBug ? (
                                      <span className="badge bg-danger text-white d-inline-flex align-items-center gap-1 py-1 px-2" style={{ fontSize: "0.72rem" }}>
                                        <Bug size={11} /> ERROR DEL SISTEMA URGENTE
                                      </span>
                                    ) : (
                                      <span className="badge bg-primary text-white d-inline-flex align-items-center gap-1 py-1 px-2" style={{ fontSize: "0.72rem" }}>
                                        <Sparkles size={11} /> MEJORA DEL SISTEMA
                                      </span>
                                    )}
                                    <strong className="text-dark fs-6">{ticket.titulo}</strong>
                                  </div>
                                  <div className="text-secondary small mt-2" style={{ whiteSpace: "pre-wrap", lineHeight: 1.5 }}>
                                    {ticket.descripcion}
                                  </div>
                                </div>

                                <div className="d-flex align-items-center justify-content-between mb-3 border-bottom pb-2">
                                  <div className="d-flex align-items-center gap-2">
                                    <History size={17} className="text-primary" />
                                    <strong className="text-dark" style={{ fontSize: "0.9rem" }}>
                                      Auditoría y Bitácora de Cambios · Ticket {ticket.codigo}
                                    </strong>
                                    <span className="badge bg-light text-secondary border">
                                      {historialCount} registro(s)
                                    </span>
                                  </div>
                                  <button
                                    type="button"
                                    className="btn btn-sm btn-link text-muted p-0 text-decoration-none small"
                                    onClick={() => handleOpenModalEditar(ticket)}
                                  >
                                    <Pencil size={13} className="me-1 d-inline" />
                                    Editar Ticket
                                  </button>
                                </div>

                                  <div className="d-flex flex-column gap-2">
                                    {historialCompleto.map((item, idx) => {
                                      const isCreacion = item.accion === "CREACION";
                                      const isComentario = item.accion === "COMENTARIO";
                                      const isPrecio = item.accion === "CAMBIO_PRECIO";
                                      const isEstado = item.accion === "CAMBIO_ESTADO";
                                      const isReasig = item.accion === "REASIGNACION";

                                      let badgeBg = "#f1f5f9";
                                      let badgeColor = "#475569";
                                      if (isCreacion) {
                                        badgeBg = "#eff6ff";
                                        badgeColor = "#1d4ed8";
                                      } else if (isComentario) {
                                        badgeBg = "#e0e7ff";
                                        badgeColor = "#4338ca";
                                      } else if (isPrecio) {
                                        badgeBg = "#f0fdf4";
                                        badgeColor = "#15803d";
                                      } else if (isEstado) {
                                        badgeBg = "#fef3c7";
                                        badgeColor = "#92400e";
                                      } else if (isReasig) {
                                        badgeBg = "#f3e8ff";
                                        badgeColor = "#6b21a8";
                                      }

                                      return (
                                        <div
                                          key={item.id || idx}
                                          className="d-flex flex-column flex-sm-row justify-content-between align-items-sm-center p-2 rounded"
                                          style={{
                                            backgroundColor: isComentario ? "#f5f3ff" : "#f8fafc",
                                            border: isComentario ? "1px solid #ddd6fe" : "1px solid #f1f5f9",
                                            fontSize: "0.82rem",
                                          }}
                                        >
                                          <div className="d-flex align-items-start gap-2 mb-1 mb-sm-0">
                                            <span
                                              className="badge mt-1 flex-shrink-0 d-inline-flex align-items-center gap-1"
                                              style={{
                                                backgroundColor: badgeBg,
                                                color: badgeColor,
                                                border: "1px solid rgba(0,0,0,0.06)",
                                                fontSize: "0.72rem",
                                              }}
                                            >
                                              {isComentario && <MessageSquare size={10} />}
                                              {item.accion}
                                            </span>
                                            <div>
                                              <span className={`fw-medium d-block ${isComentario ? "text-dark" : "text-dark"}`}>
                                                {isComentario ? `"${item.detalle}"` : item.detalle}
                                              </span>
                                              {item.valor_anterior && item.valor_nuevo && (
                                                <small className="text-muted">
                                                  Antes: <code className="text-secondary">{item.valor_anterior}</code> ➔ Ahora:{" "}
                                                  <code className="text-primary">{item.valor_nuevo}</code>
                                                </small>
                                              )}
                                            </div>
                                          </div>
                                          <div className="text-muted text-sm-end small flex-shrink-0">
                                            <span>{formatDateTime(item.created_at)}</span>
                                            {item.usuario && (
                                              <span className="d-block text-secondary" style={{ fontSize: "0.72rem" }}>
                                                Por: <strong>{item.usuario.nombre}</strong>
                                              </span>
                                            )}
                                          </div>
                                        </div>
                                      );
                                    })}
                                  </div>

                                  {/* Formulario para agregar comentario rápido al ticket */}
                                  <div className="mt-3 p-3 bg-light rounded-3 border">
                                    <label className="form-label fw-bold small text-secondary d-flex align-items-center gap-1 mb-2">
                                      <MessageSquare size={14} className="text-primary" />
                                      Agregar comentario o nota técnica a la auditoría:
                                    </label>
                                    <div className="d-flex flex-column flex-sm-row gap-2">
                                      <textarea
                                        rows={2}
                                        className="form-control form-control-sm bg-white"
                                        placeholder="Escribe un comentario para que quede registrado en la bitácora con tu nombre y fecha..."
                                        value={nuevoComentario[ticket.id] || ""}
                                        onChange={(e) =>
                                          setNuevoComentario((prev) => ({ ...prev, [ticket.id]: e.target.value }))
                                        }
                                      />
                                      <button
                                        type="button"
                                        className="btn btn-sm btn-primary d-inline-flex align-items-center justify-content-center gap-1 flex-shrink-0 align-self-sm-end px-3"
                                        style={{ height: "36px", fontWeight: 600 }}
                                        onClick={() => handleAgregarComentario(ticket.id)}
                                        disabled={enviandoComentario[ticket.id] || !(nuevoComentario[ticket.id] || "").trim()}
                                      >
                                        {enviandoComentario[ticket.id] ? (
                                          <span className="spinner-border spinner-border-sm" role="status" />
                                        ) : (
                                          <>
                                            <Send size={14} />
                                            <span>Comentar</span>
                                          </>
                                        )}
                                      </button>
                                    </div>
                                  </div>
                              </div>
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
        </div>
      </div>

      {/* MODAL EDITAR TICKET */}
      {modalEditarOpen && editingTicket && (
        <div
          className="modal d-block"
          style={{ backgroundColor: "rgba(15, 23, 42, 0.6)", zIndex: 1050 }}
          tabIndex="-1"
        >
          <div className="modal-dialog modal-dialog-centered modal-lg">
            <div className="modal-content shadow-lg border-0 rounded-4 overflow-hidden">
              <form onSubmit={handleGuardarEdicion}>
                <div className="modal-header bg-light px-4 py-3 border-bottom">
                  <div className="d-flex align-items-center gap-2">
                    <div
                      className="rounded-circle d-flex align-items-center justify-content-center bg-primary-subtle text-primary"
                      style={{ width: 36, height: 36 }}
                    >
                      <Pencil size={18} />
                    </div>
                    <div>
                      <h5 className="modal-title fw-bold mb-0">
                        Editar Ticket {editingTicket.codigo}
                      </h5>
                      <small className="text-secondary">
                        Cada cambio realizado quedará registrado automáticamente en la bitácora de auditoría
                      </small>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn-close"
                    onClick={() => {
                      setModalEditarOpen(false);
                      setEditingTicket(null);
                    }}
                    aria-label="Cerrar"
                  />
                </div>

                <div className="modal-body p-4">
                  {/* Selector de Tipo (BUG vs MEJORA) */}
                  <div className="mb-3">
                    <label className="form-label fw-bold small text-secondary d-block">
                      Tipo de Solicitud *
                    </label>
                    <div className="row g-2">
                      <div className="col-6">
                        <div
                          className={`p-2 border rounded-3 text-center cursor-pointer ${
                            editTipo === "MEJORA" ? "border-primary bg-primary-subtle" : "bg-white"
                          }`}
                          onClick={() => setEditTipo("MEJORA")}
                          style={{ cursor: "pointer" }}
                        >
                          <Sparkles
                            size={18}
                            className={`mb-1 ${editTipo === "MEJORA" ? "text-primary" : "text-muted"}`}
                          />
                          <div className={`fw-bold small ${editTipo === "MEJORA" ? "text-primary" : "text-dark"}`}>
                            Mejora
                          </div>
                        </div>
                      </div>

                      <div className="col-6">
                        <div
                          className={`p-2 border rounded-3 text-center cursor-pointer ${
                            editTipo === "BUG" ? "border-danger bg-danger-subtle" : "bg-white"
                          }`}
                          onClick={() => setEditTipo("BUG")}
                          style={{ cursor: "pointer" }}
                        >
                          <Bug
                            size={18}
                            className={`mb-1 ${editTipo === "BUG" ? "text-danger" : "text-muted"}`}
                          />
                          <div className={`fw-bold small ${editTipo === "BUG" ? "text-danger" : "text-dark"}`}>
                            Bug / Falla
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Estado del Ticket */}
                  <div className="mb-3">
                    <label className="form-label fw-bold small text-secondary">
                      Estado Actual *
                    </label>
                    <select
                      className="form-select"
                      value={editEstado}
                      onChange={(e) => setEditEstado(e.target.value)}
                    >
                      <option value="ASIGNADO">Asignado</option>
                      <option value="PRUEBAS_QA">Pruebas QA</option>
                      <option value="FINALIZADO">Finalizado</option>
                    </select>
                  </div>

                  {/* Título */}
                  <div className="mb-3">
                    <label className="form-label fw-bold small text-secondary">
                      Título *
                    </label>
                    <input
                      type="text"
                      className="form-control"
                      value={editTitulo}
                      onChange={(e) => setEditTitulo(e.target.value)}
                      required
                      maxLength={200}
                    />
                  </div>

                  {/* Campos de Costo y Días (Obligatorios) */}
                  <div className="row g-3 mb-3">
                    <div className="col-md-6">
                      <label className="form-label fw-bold small text-secondary">
                        Costo del trabajo ($ CLP) *
                      </label>
                      <div className="input-group">
                        <span className="input-group-text">$</span>
                        <input
                          type="text"
                          className="form-control"
                          value={editCostoClp}
                          onChange={(e) => {
                            const raw = e.target.value.replace(/\D/g, "");
                            setEditCostoClp(raw ? Number(raw).toLocaleString("es-CL") : "");
                          }}
                          required
                        />
                        <span className="input-group-text text-muted small">CLP</span>
                      </div>
                    </div>

                    <div className="col-md-6">
                      <label className="form-label fw-bold small text-secondary">
                        Días estimados *
                      </label>
                      <div className="input-group">
                        <input
                          type="number"
                          min="1"
                          max="365"
                          className="form-control"
                          value={editDiasEstimados}
                          onChange={(e) => setEditDiasEstimados(e.target.value)}
                          required
                        />
                        <span className="input-group-text text-muted small">Días</span>
                      </div>
                    </div>
                  </div>

                  {/* Asignado a */}
                  <div className="mb-3">
                    <label className="form-label fw-bold small text-secondary">
                      Responsable Asignado *
                    </label>
                    <select
                      className="form-select"
                      value={editAsignadoA}
                      onChange={(e) => setEditAsignadoA(e.target.value)}
                      required
                    >
                      {administradores.map((admin) => (
                        <option key={admin.id} value={admin.id}>
                          {admin.nombre} ({admin.correo})
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* Descripción */}
                  <div className="mb-2">
                    <label className="form-label fw-bold small text-secondary">
                      Descripción *
                    </label>
                    <textarea
                      rows={4}
                      className="form-control"
                      value={editDescripcion}
                      onChange={(e) => setEditDescripcion(e.target.value)}
                      required
                    />
                  </div>
                </div>

                <div className="modal-footer bg-light px-4 py-3 border-top d-flex justify-content-between">
                  <button
                    type="button"
                    className="btn btn-outline-secondary"
                    onClick={() => {
                      setModalEditarOpen(false);
                      setEditingTicket(null);
                    }}
                    disabled={savingEdit}
                  >
                    Cancelar
                  </button>
                  <button
                    type="submit"
                    className="btn btn-primary px-4 fw-bold"
                    disabled={savingEdit}
                  >
                    {savingEdit ? "Guardando..." : "Guardar Cambios"}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}

      {/* MODAL CREAR TICKET */}
      {modalCrearOpen && (
        <div
          className="modal d-block"
          style={{ backgroundColor: "rgba(15, 23, 42, 0.6)", zIndex: 1050 }}
          tabIndex="-1"
        >
          <div className="modal-dialog modal-dialog-centered modal-lg">
            <div className="modal-content shadow-lg border-0 rounded-4 overflow-hidden">
              <form onSubmit={handleCrearTicket}>
                <div className="modal-header bg-light px-4 py-3 border-bottom">
                  <div className="d-flex align-items-center gap-2">
                    <div
                      className="rounded-circle d-flex align-items-center justify-content-center"
                      style={{
                        width: 36,
                        height: 36,
                        backgroundColor: formTipo === "BUG" ? "#fee2e2" : "#eff6ff",
                        color: formTipo === "BUG" ? "#dc2626" : "#2563eb",
                      }}
                    >
                      {formTipo === "BUG" ? <Bug size={20} /> : <Ticket size={20} />}
                    </div>
                    <div>
                      <h5 className="modal-title fw-bold mb-0">Nueva Solicitud en Ticketera</h5>
                      <small className="text-secondary">
                        Reporte de fallas técnicas o solicitud de nuevas funcionalidades
                      </small>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn-close"
                    onClick={() => setModalCrearOpen(false)}
                    aria-label="Cerrar"
                  />
                </div>

                <div className="modal-body p-4">
                  {/* Selector de Tipo (BUG vs MEJORA) */}
                  <div className="mb-4">
                    <label className="form-label fw-bold small text-secondary d-block">
                      Tipo de Solicitud *
                    </label>
                    <div className="row g-2">
                      <div className="col-6">
                        <div
                          className={`p-3 border rounded-3 text-center cursor-pointer ${
                            formTipo === "MEJORA" ? "border-primary bg-primary-subtle" : "bg-white"
                          }`}
                          onClick={() => setFormTipo("MEJORA")}
                          style={{ cursor: "pointer", transition: "all 0.15s ease" }}
                        >
                          <Sparkles
                            size={22}
                            className={`mb-1 ${formTipo === "MEJORA" ? "text-primary" : "text-muted"}`}
                          />
                          <div className={`fw-bold ${formTipo === "MEJORA" ? "text-primary" : "text-dark"}`}>
                            Mejora
                          </div>
                          <small className="text-muted d-block" style={{ fontSize: "0.75rem" }}>
                            Nueva función o ajuste de sistema
                          </small>
                        </div>
                      </div>

                      <div className="col-6">
                        <div
                          className={`p-3 border rounded-3 text-center cursor-pointer ${
                            formTipo === "BUG" ? "border-danger bg-danger-subtle" : "bg-white"
                          }`}
                          onClick={() => setFormTipo("BUG")}
                          style={{ cursor: "pointer", transition: "all 0.15s ease" }}
                        >
                          <Bug
                            size={22}
                            className={`mb-1 ${formTipo === "BUG" ? "text-danger" : "text-muted"}`}
                          />
                          <div className={`fw-bold ${formTipo === "BUG" ? "text-danger" : "text-dark"}`}>
                            Bug / Falla
                          </div>
                          <small className="text-muted d-block" style={{ fontSize: "0.75rem" }}>
                            Error que requiere atención urgente
                          </small>
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* ALERTA VISUAL DESTACADA SI ES BUG */}
                  {formTipo === "BUG" && (
                    <div className="alert alert-danger d-flex align-items-center gap-3 py-3 px-3 mb-4 rounded-3 border-danger shadow-sm">
                      <AlertTriangle size={28} className="text-danger flex-shrink-0" />
                      <div>
                        <strong className="d-block text-danger">Error del sistema urgente</strong>
                        <span className="small text-danger-emphasis">
                          Este reporte será clasificado con prioridad urgente para su atención inmediata.
                        </span>
                      </div>
                    </div>
                  )}

                  {/* Título */}
                  <div className="mb-3">
                    <label className="form-label fw-bold small text-secondary">
                      Título de la Solicitud *
                    </label>
                    <input
                      type="text"
                      className="form-control"
                      placeholder="Ej: Error al calcular IVA en cotizaciones o Filtro por proveedor en catálogo..."
                      value={formTitulo}
                      onChange={(e) => setFormTitulo(e.target.value)}
                      required
                      maxLength={200}
                    />
                  </div>

                  {/* Campos de Costo y Días (Obligatorios en todos los casos) */}
                  <div className="row g-3 mb-3">
                    <div className="col-md-6">
                      <label className="form-label fw-bold small text-secondary">
                        Costo del trabajo ($ CLP) *
                      </label>
                      <div className="input-group">
                        <span className="input-group-text">$</span>
                        <input
                          type="text"
                          className="form-control"
                          placeholder="Ej: 20000 (o 0 si no aplica)"
                          value={formCostoClp}
                          onChange={(e) => {
                            const raw = e.target.value.replace(/\D/g, "");
                            setFormCostoClp(raw ? Number(raw).toLocaleString("es-CL") : "");
                          }}
                          required
                        />
                        <span className="input-group-text text-muted small">CLP</span>
                      </div>
                      <small className="text-muted">Costo acordado en pesos chilenos o 0.</small>
                    </div>

                    <div className="col-md-6">
                      <label className="form-label fw-bold small text-secondary">
                        Días estimados *
                      </label>
                      <div className="input-group">
                        <input
                          type="number"
                          min="1"
                          max="365"
                          className="form-control"
                          value={formDiasEstimados}
                          onChange={(e) => setFormDiasEstimados(e.target.value)}
                          required
                        />
                        <span className="input-group-text text-muted small">Días</span>
                      </div>
                      <small className="text-muted">Plazo estimado de entrega (mínimo 1 día).</small>
                    </div>
                  </div>

                  {/* Asignar a Administrador */}
                  <div className="mb-3">
                    <label className="form-label fw-bold small text-secondary">
                      Asignar a Administrador / Responsable *
                    </label>
                    <select
                      className="form-select"
                      value={formAsignadoA}
                      onChange={(e) => setFormAsignadoA(e.target.value)}
                      required
                    >
                      <option value="" disabled>
                        Seleccionar administrador...
                      </option>
                      {administradores.map((admin) => (
                        <option key={admin.id} value={admin.id}>
                          {admin.nombre} ({admin.correo})
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* Descripción */}
                  <div className="mb-2">
                    <label className="form-label fw-bold small text-secondary">
                      Descripción Detallada *
                    </label>
                    <textarea
                      rows={4}
                      className="form-control"
                      placeholder="Describe los requerimientos, pasos para reproducir o especificaciones técnicas esperadas..."
                      value={formDescripcion}
                      onChange={(e) => setFormDescripcion(e.target.value)}
                      required
                    />
                  </div>
                </div>

                <div className="modal-footer bg-light px-4 py-3 border-top d-flex justify-content-between">
                  <button
                    type="button"
                    className="btn btn-outline-secondary"
                    onClick={() => setModalCrearOpen(false)}
                    disabled={creating}
                  >
                    Cancelar
                  </button>
                  <button
                    type="submit"
                    className={`btn ${formTipo === "BUG" ? "btn-danger" : "btn-primary"} px-4 fw-bold`}
                    disabled={creating}
                  >
                    {creating ? (
                      <>
                        <span className="spinner-border spinner-border-sm me-2" role="status" />
                        Guardando...
                      </>
                    ) : (
                      "Crear Solicitud"
                    )}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}

      {/* MODAL DETALLE DE TICKET */}
      {modalDetalleOpen && selectedTicket && (
        <div
          className="modal d-block"
          style={{ backgroundColor: "rgba(15, 23, 42, 0.6)", zIndex: 1050 }}
          tabIndex="-1"
        >
          <div className="modal-dialog modal-dialog-centered modal-lg">
            <div className="modal-content shadow-lg border-0 rounded-4 overflow-hidden">
              <div className="modal-header bg-light px-4 py-3 border-bottom">
                <div className="d-flex align-items-center gap-2">
                  <span
                    className="badge font-monospace px-2 py-1"
                    style={{
                      backgroundColor: selectedTicket.tipo === "BUG" ? "#fee2e2" : "#eff6ff",
                      color: selectedTicket.tipo === "BUG" ? "#b91c1c" : "#1d4ed8",
                      border: "1px solid #cbd5e1",
                      fontSize: "0.9rem",
                    }}
                  >
                    {selectedTicket.codigo}
                  </span>
                  <h5 className="modal-title fw-bold mb-0 text-dark">{selectedTicket.titulo}</h5>
                </div>
                <button
                  type="button"
                  className="btn-close"
                  onClick={() => setModalDetalleOpen(false)}
                  aria-label="Cerrar"
                />
              </div>

              <div className="modal-body p-4">
                {/* Meta etiquetas */}
                <div className="d-flex flex-wrap gap-2 mb-4">
                  {selectedTicket.tipo === "BUG" ? (
                    <span className="badge bg-danger text-white d-inline-flex align-items-center gap-1 p-2">
                      <Bug size={14} /> Bug - Error Urgente
                    </span>
                  ) : (
                    <span className="badge bg-primary text-white d-inline-flex align-items-center gap-1 p-2">
                      <Sparkles size={14} /> Mejora del Sistema
                    </span>
                  )}

                  {selectedTicket.estado === "ASIGNADO" && (
                    <span
                      className="badge p-2"
                      style={{ backgroundColor: "#fef3c7", color: "#92400e", border: "1px solid #fde68a" }}
                    >
                      Estado: Asignado
                    </span>
                  )}
                  {selectedTicket.estado === "PRUEBAS_QA" && (
                    <span
                      className="badge p-2"
                      style={{ backgroundColor: "#dbeafe", color: "#1e40af", border: "1px solid #bfdbfe" }}
                    >
                      Estado: Pruebas QA
                    </span>
                  )}
                  {selectedTicket.estado === "FINALIZADO" && (
                    <span
                      className="badge p-2"
                      style={{ backgroundColor: "#dcfce7", color: "#166534", border: "1px solid #bbf7d0" }}
                    >
                      Estado: Finalizado
                    </span>
                  )}
                </div>

                {/* Grid de información */}
                <div className="row g-3 mb-4 bg-light p-3 rounded-3 border">
                  <div className="col-sm-6">
                    <span className="text-secondary small d-block">Asignado a:</span>
                    <strong className="text-dark">
                      {selectedTicket.asignado_a?.nombre || "No asignado"}
                    </strong>
                    <div className="small text-muted">{selectedTicket.asignado_a?.correo || "-"}</div>
                  </div>

                  <div className="col-sm-6">
                    <span className="text-secondary small d-block">Creado por:</span>
                    <strong className="text-dark">
                      {selectedTicket.creado_por?.nombre || "Sistema"}
                    </strong>
                    <div className="small text-muted">{selectedTicket.creado_por?.correo || "-"}</div>
                  </div>

                  {selectedTicket.tipo === "MEJORA" && (
                    <>
                      <div className="col-sm-6">
                        <span className="text-secondary small d-block">Costo Estimado:</span>
                        <strong className="text-dark">
                          {selectedTicket.costo_clp
                            ? moneyFormatter.format(Number(selectedTicket.costo_clp))
                            : "Sin costo registrado"}
                        </strong>
                      </div>
                      <div className="col-sm-6">
                        <span className="text-secondary small d-block">Plazo Estimado:</span>
                        <strong className="text-dark">
                          {selectedTicket.dias_estimados
                            ? `${selectedTicket.dias_estimados} días`
                            : "7 días"}
                        </strong>
                      </div>
                    </>
                  )}

                  <div className="col-sm-6">
                    <span className="text-secondary small d-block">Fecha Creación:</span>
                    <span className="text-dark">{formatDateTime(selectedTicket.created_at)}</span>
                  </div>

                  {selectedTicket.finalizado_at && (
                    <div className="col-sm-6">
                      <span className="text-secondary small d-block">Fecha de Finalización:</span>
                      <span className="text-success fw-bold">
                        {formatDateTime(selectedTicket.finalizado_at)}
                      </span>
                    </div>
                  )}
                </div>

                {/* Descripción completa */}
                <div className="mb-4">
                  <h6 className="fw-bold text-secondary mb-2">Descripción del requerimiento:</h6>
                  <div
                    className="p-3 bg-white border rounded-3 text-dark"
                    style={{ whiteSpace: "pre-wrap", lineHeight: 1.6 }}
                  >
                    {selectedTicket.descripcion}
                  </div>
                </div>

                {/* Bitácora de Auditoría en el Detalle */}
                <div>
                  <h6 className="fw-bold text-secondary mb-2 d-flex align-items-center gap-1">
                    <History size={16} /> Historial de Cambios y Auditoría
                  </h6>
                  {(() => {
                    const tieneCreacionDet = selectedTicket.historial?.some((h) => h.accion === "CREACION");
                    const historialDetalle = [
                      ...(selectedTicket.historial || []),
                      ...(!tieneCreacionDet ? [{
                        id: `creacion-${selectedTicket.id}`,
                        accion: "CREACION",
                        created_at: selectedTicket.created_at,
                        usuario: selectedTicket.creado_por,
                        detalle: `Ticket registrado como ${selectedTicket.tipo} con código ${selectedTicket.codigo} asignado a ${selectedTicket.asignado_a?.nombre || "Responsable"}.`,
                      }] : [])
                    ];
                    return (
                      <>
                        <div className="d-flex flex-column gap-2 mb-3" style={{ maxHeight: "240px", overflowY: "auto" }}>
                          {historialDetalle.map((h, i) => {
                            const isComentario = h.accion === "COMENTARIO";
                            return (
                              <div
                                key={h.id || i}
                                className="p-2 border rounded small"
                                style={{
                                  backgroundColor: isComentario ? "#f5f3ff" : "#f8fafc",
                                  border: isComentario ? "1px solid #ddd6fe" : "1px solid #f1f5f9",
                                }}
                              >
                                <div className="d-flex justify-content-between text-muted" style={{ fontSize: "0.75rem" }}>
                                  <span
                                    className={`badge d-inline-flex align-items-center gap-1 ${
                                      h.accion === "CREACION"
                                        ? "bg-primary"
                                        : isComentario
                                        ? "bg-indigo text-white"
                                        : "bg-secondary"
                                    }`}
                                    style={isComentario ? { backgroundColor: "#4f46e5" } : {}}
                                  >
                                    {isComentario && <MessageSquare size={10} />}
                                    {h.accion}
                                  </span>
                                  <span>{formatFechaTicket(h.created_at)} {h.usuario ? `· ${h.usuario.nombre}` : ""}</span>
                                </div>
                                <div className={`mt-1 ${isComentario ? "text-dark fw-medium" : "text-dark"}`}>
                                  {isComentario ? `"${h.detalle}"` : h.detalle}
                                </div>
                              </div>
                            );
                          })}
                        </div>

                        {/* Formulario para agregar comentario rápido en Modal Detalle */}
                        <div className="p-3 bg-light rounded-3 border">
                          <label className="form-label fw-bold small text-secondary d-flex align-items-center gap-1 mb-2">
                            <MessageSquare size={14} className="text-primary" />
                            Agregar comentario a la auditoría:
                          </label>
                          <div className="d-flex flex-column flex-sm-row gap-2">
                            <textarea
                              rows={2}
                              className="form-control form-control-sm bg-white"
                              placeholder="Escribe un comentario..."
                              value={nuevoComentario[selectedTicket.id] || ""}
                              onChange={(e) =>
                                setNuevoComentario((prev) => ({ ...prev, [selectedTicket.id]: e.target.value }))
                              }
                            />
                            <button
                              type="button"
                              className="btn btn-sm btn-primary d-inline-flex align-items-center justify-content-center gap-1 flex-shrink-0 align-self-sm-end px-3"
                              style={{ height: "36px", fontWeight: 600 }}
                              onClick={() => handleAgregarComentario(selectedTicket.id)}
                              disabled={enviandoComentario[selectedTicket.id] || !(nuevoComentario[selectedTicket.id] || "").trim()}
                            >
                              {enviandoComentario[selectedTicket.id] ? (
                                <span className="spinner-border spinner-border-sm" role="status" />
                              ) : (
                                <>
                                  <Send size={14} />
                                  <span>Comentar</span>
                                </>
                              )}
                            </button>
                          </div>
                        </div>
                      </>
                    );
                  })()}
                </div>

                {/* Control de Transición de Estados */}
                <div className="mt-4 pt-3 border-top">
                  <h6 className="fw-bold text-secondary mb-2">Avanzar flujo de trabajo:</h6>
                  <div className="d-flex flex-wrap gap-2">
                    <button
                      type="button"
                      className={`btn btn-sm ${
                        selectedTicket.estado === "ASIGNADO" ? "btn-warning" : "btn-outline-secondary"
                      }`}
                      onClick={() => handleCambiarEstado(selectedTicket, "ASIGNADO")}
                      disabled={selectedTicket.estado === "ASIGNADO" || updatingEstado}
                    >
                      1. Asignado
                    </button>
                    <button
                      type="button"
                      className={`btn btn-sm ${
                        selectedTicket.estado === "PRUEBAS_QA" ? "btn-primary" : "btn-outline-primary"
                      }`}
                      onClick={() => handleCambiarEstado(selectedTicket, "PRUEBAS_QA")}
                      disabled={selectedTicket.estado === "PRUEBAS_QA" || updatingEstado}
                    >
                      2. Pruebas QA
                    </button>
                    <button
                      type="button"
                      className={`btn btn-sm ${
                        selectedTicket.estado === "FINALIZADO" ? "btn-success" : "btn-outline-success"
                      }`}
                      onClick={() => handleCambiarEstado(selectedTicket, "FINALIZADO")}
                      disabled={selectedTicket.estado === "FINALIZADO" || updatingEstado}
                    >
                      3. Finalizado
                    </button>
                  </div>
                </div>
              </div>

              <div className="modal-footer bg-light px-4 py-3 border-top d-flex justify-content-between">
                <button
                  type="button"
                  className="btn btn-primary d-inline-flex align-items-center gap-1"
                  onClick={() => {
                    setModalDetalleOpen(false);
                    handleOpenModalEditar(selectedTicket);
                  }}
                >
                  <Pencil size={15} />
                  <span>Editar Ticket</span>
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setModalDetalleOpen(false)}
                >
                  Cerrar
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
