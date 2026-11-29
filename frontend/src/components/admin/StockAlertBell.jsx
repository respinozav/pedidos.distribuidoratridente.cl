import React, { useState, useEffect, useRef, useMemo } from "react";
import { createPortal } from "react-dom";
import {
  Bell,
  AlertTriangle,
  AlertCircle,
  X,
  ChevronRight,
  Package,
  CheckCircle2,
  Save,
  Plus,
  Minus,
  Search,
  Check,
  RotateCcw,
  Sparkles,
  ArrowRight,
} from "lucide-react";
import Swal from "sweetalert2";
import { api } from "../../services/api";

// Almacén en memoria compartido entre todas las instancias de la campana
let cachedAlertProducts = [];
let hasFetchedAlerts = false;
let isFetchingAlerts = false;
const alertSubscribers = new Set();

export async function refreshStockAlerts() {
  if (isFetchingAlerts) return;
  isFetchingAlerts = true;
  try {
    const res = await api.get("/admin/productos/alertas-stock");
    if (Array.isArray(res.data)) {
      cachedAlertProducts = res.data;
      hasFetchedAlerts = true;
      alertSubscribers.forEach((fn) => fn(cachedAlertProducts));
    }
  } catch (err) {
    console.error("Error al cargar productos para alerta de stock:", err);
  } finally {
    isFetchingAlerts = false;
  }
}

const imageSource = (value) => {
  if (!value) return null;
  if (value.startsWith("data:") || value.startsWith("http")) return value;
  return `data:image/jpeg;base64,${value}`;
};

export default function StockAlertBell({ initialProducts = null }) {
  const [alertProducts, setAlertProducts] = useState(
    Array.isArray(initialProducts) ? initialProducts : cachedAlertProducts
  );
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const containerRef = useRef(null);

  // Estados para edición y adición de stock
  const [searchTerm, setSearchTerm] = useState("");
  const [globalModo, setGlobalModo] = useState("AGREGAR"); // 'AGREGAR' (sumar) | 'FIJAR' (reemplazar)
  const [edits, setEdits] = useState({}); // { [prodId]: { modo: 'AGREGAR'|'FIJAR', valor: number, touched: boolean } }
  const [savingRow, setSavingRow] = useState({}); // { [prodId]: boolean }
  const [savedRow, setSavedRow] = useState({}); // { [prodId]: boolean }
  const [savingBatch, setSavingBatch] = useState(false);

  useEffect(() => {
    const subscriber = (items) => setAlertProducts(items);
    alertSubscribers.add(subscriber);

    setAlertProducts(cachedAlertProducts);
    refreshStockAlerts();

    // Actualizar periódicamente cada 60 segundos o cuando la ventana recupere foco
    const interval = setInterval(refreshStockAlerts, 60000);
    const onFocus = () => refreshStockAlerts();
    const onStockAlertRefresh = () => refreshStockAlerts();

    window.addEventListener("focus", onFocus);
    window.addEventListener("stock-alert-refresh", onStockAlertRefresh);

    return () => {
      alertSubscribers.delete(subscriber);
      clearInterval(interval);
      window.removeEventListener("focus", onFocus);
      window.removeEventListener("stock-alert-refresh", onStockAlertRefresh);
    };
  }, []);

  // Si cambia initialProducts desde props, sincronizar
  useEffect(() => {
    if (initialProducts && Array.isArray(initialProducts)) {
      setAlertProducts(initialProducts);
    }
  }, [initialProducts]);

  // Manejador para cerrar dropdown al hacer clic fuera
  useEffect(() => {
    const handleClickOutside = (event) => {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setDropdownOpen(false);
      }
    };
    if (dropdownOpen) {
      document.addEventListener("mousedown", handleClickOutside);
    }
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, [dropdownOpen]);

  // Al abrir el modal, limpiar búsquedas y ediciones previas
  useEffect(() => {
    if (modalOpen) {
      setSearchTerm("");
      setEdits({});
      setSavedRow({});
    }
  }, [modalOpen]);

  const alertCount = alertProducts.length;

  // Filtrado de productos por término de búsqueda (código o nombre)
  const productosFiltrados = useMemo(() => {
    if (!searchTerm.trim()) return alertProducts;
    const q = searchTerm.toLowerCase().trim();
    return alertProducts.filter(
      (p) =>
        (p.codigo && p.codigo.toLowerCase().includes(q)) ||
        (p.nombre && p.nombre.toLowerCase().includes(q))
    );
  }, [alertProducts, searchTerm]);

  // Calcular estado de edición para un producto
  const getProductEdit = (prod) => {
    const currentStock = Number(prod.cantidad || 0);
    const itemEdit = edits[prod.id];
    const modo = itemEdit?.modo || globalModo;
    const valor = itemEdit ? itemEdit.valor : 0;
    const touched = !!itemEdit?.touched;

    let resultingStock = currentStock;
    let diff = 0;
    if (modo === "AGREGAR") {
      const toAdd = Number(valor) || 0;
      resultingStock = Math.max(0, currentStock + toAdd);
      diff = resultingStock - currentStock;
    } else {
      const toSet = Number(valor) || 0;
      resultingStock = Math.max(0, toSet);
      diff = resultingStock - currentStock;
    }

    const hasChanged = touched && (modo === "AGREGAR" ? Number(valor) > 0 : resultingStock !== currentStock);
    return { modo, valor, currentStock, resultingStock, diff, touched, hasChanged };
  };

  // Cantidad total de productos con cambios pendientes
  const cambiosPendientesCount = useMemo(() => {
    return alertProducts.filter((p) => getProductEdit(p).hasChanged).length;
  }, [alertProducts, edits, globalModo]);

  // Cambiar modo individual de un producto
  const handleItemModoChange = (prodId, newModo) => {
    setEdits((prev) => {
      const current = prev[prodId] || { modo: globalModo, valor: 0, touched: false };
      return {
        ...prev,
        [prodId]: {
          ...current,
          modo: newModo,
        },
      };
    });
  };

  // Cambiar valor de ajuste para un producto
  const handleItemValorChange = (prodId, rawValue) => {
    const num = Math.max(0, parseInt(rawValue, 10) || 0);
    setEdits((prev) => {
      const current = prev[prodId] || { modo: globalModo, valor: 0, touched: false };
      return {
        ...prev,
        [prodId]: {
          ...current,
          valor: num,
          touched: true,
        },
      };
    });
  };

  // Sumar o restar en stepper (+1 o -1)
  const handleItemStepper = (prod, delta) => {
    const { modo, valor, currentStock } = getProductEdit(prod);
    let nextVal = 0;
    if (modo === "AGREGAR") {
      nextVal = Math.max(0, (Number(valor) || 0) + delta);
    } else {
      const base = edits[prod.id]?.touched ? Number(valor) : currentStock;
      nextVal = Math.max(0, base + delta);
    }
    setEdits((prev) => ({
      ...prev,
      [prod.id]: {
        modo,
        valor: nextVal,
        touched: true,
      },
    }));
  };

  // Acceso rápido a botones pill (+5, +10, +25, +50, +100)
  const handleItemQuickAdd = (prod, amount) => {
    const { modo, valor, currentStock } = getProductEdit(prod);
    let nextVal = 0;
    if (modo === "AGREGAR") {
      nextVal = (Number(valor) || 0) + amount;
    } else {
      const base = edits[prod.id]?.touched ? Number(valor) : currentStock;
      nextVal = base + amount;
    }
    setEdits((prev) => ({
      ...prev,
      [prod.id]: {
        modo,
        valor: nextVal,
        touched: true,
      },
    }));
  };

  // Restablecer todas las ediciones
  const handleResetAllEdits = () => {
    setEdits({});
  };

  // Cambiar modo global
  const handleGlobalModoToggle = (newModo) => {
    setGlobalModo(newModo);
    // Actualizar modo de los items que no han sido modificados individualmente
    setEdits((prev) => {
      const updated = { ...prev };
      Object.keys(updated).forEach((id) => {
        if (!updated[id].touched) {
          updated[id].modo = newModo;
        }
      });
      return updated;
    });
  };

  // Guardar individualmente un producto
  const handleGuardarSingle = async (prod) => {
    const edit = getProductEdit(prod);
    if (!edit.hasChanged) return;

    setSavingRow((prev) => ({ ...prev, [prod.id]: true }));
    try {
      const payload = {
        producto_id: prod.id,
        tipo_ajuste: edit.modo,
        cantidad: Number(edit.valor),
      };

      const res = await api.patch(`/admin/productos/${prod.id}/stock`, payload);
      const updatedProduct = res.data;

      // Actualizar producto en la lista local
      setAlertProducts((prev) =>
        prev.map((p) => (p.id === prod.id ? { ...p, cantidad: updatedProduct.cantidad } : p))
      );

      // Limpiar edición para este producto
      setEdits((prev) => {
        const copy = { ...prev };
        delete copy[prod.id];
        return copy;
      });

      // Feedback visual temporal
      setSavedRow((prev) => ({ ...prev, [prod.id]: true }));
      setTimeout(() => {
        setSavedRow((prev) => ({ ...prev, [prod.id]: false }));
      }, 3500);

      // Notificar al sistema
      refreshStockAlerts();
      window.dispatchEvent(new CustomEvent("products-updated"));

      const Toast = Swal.mixin({
        toast: true,
        position: "top-end",
        showConfirmButton: false,
        timer: 2500,
        timerProgressBar: true,
      });
      Toast.fire({
        icon: "success",
        title: `Stock de "${prod.nombre}" actualizado a ${updatedProduct.cantidad} uds.`,
      });
    } catch (err) {
      console.error("Error al actualizar stock individual:", err);
      const detail = err.response?.data?.detail || "No fue posible actualizar el stock del producto.";
      Swal.fire("Error al guardar", detail, "error");
    } finally {
      setSavingRow((prev) => ({ ...prev, [prod.id]: false }));
    }
  };

  // Guardar todos los productos modificados en lote
  const handleGuardarBatch = async () => {
    const modificados = alertProducts
      .map((p) => ({ prod: p, edit: getProductEdit(p) }))
      .filter((item) => item.edit.hasChanged);

    if (modificados.length === 0) {
      Swal.fire("Sin cambios", "No hay cambios pendientes de stock para guardar.", "info");
      return;
    }

    setSavingBatch(true);
    try {
      const payload = {
        cambios: modificados.map(({ prod, edit }) => ({
          producto_id: prod.id,
          tipo_ajuste: edit.modo,
          cantidad: Number(edit.valor),
        })),
      };

      const res = await api.patch("/admin/productos/stock-lote", payload);
      const updatedList = res.data || [];

      // Mapear productos actualizados
      const updatedMap = new Map(updatedList.map((p) => [p.id, p]));
      setAlertProducts((prev) =>
        prev.map((p) => (updatedMap.has(p.id) ? { ...p, cantidad: updatedMap.get(p.id).cantidad } : p))
      );

      // Marcar todas como guardadas
      const newSavedMap = {};
      modificados.forEach(({ prod }) => {
        newSavedMap[prod.id] = true;
      });
      setSavedRow(newSavedMap);
      setTimeout(() => setSavedRow({}), 4000);

      // Limpiar ediciones
      setEdits({});

      // Notificar a la aplicación y refrescar alertas
      refreshStockAlerts();
      window.dispatchEvent(new CustomEvent("products-updated"));

      Swal.fire({
        icon: "success",
        title: "¡Stock Actualizado!",
        text: `Se actualizó exitosamente el stock de ${modificados.length} producto${modificados.length === 1 ? "" : "s"}.`,
        timer: 2200,
        showConfirmButton: false,
      });
    } catch (err) {
      console.error("Error al guardar lote de stock:", err);
      const detail = err.response?.data?.detail || "Ocurrió un error al guardar los cambios de stock en lote.";
      Swal.fire("Error al guardar", detail, "error");
    } finally {
      setSavingBatch(false);
    }
  };

  return (
    <div className="stock-alert-container" ref={containerRef}>
      <button
        type="button"
        className={`stock-alert-bell-btn ${dropdownOpen ? "is-active" : ""} ${alertCount > 0 ? "has-alerts" : ""}`}
        onClick={() => {
          setDropdownOpen((prev) => !prev);
        }}
        title={alertCount > 0 ? `${alertCount} producto(s) con alerta de stock` : "Alertas de stock"}
        aria-label="Campana de alertas de stock"
        aria-expanded={dropdownOpen}
      >
        <Bell size={19} className="stock-alert-bell-icon" />
        {alertCount > 0 && (
          <span className="stock-alert-badge">
            {alertCount > 99 ? "99+" : alertCount}
          </span>
        )}
      </button>

      {/* Menú chico desplegable */}
      {dropdownOpen && (
        <div className="stock-alert-dropdown" role="menu">
          <div className="stock-alert-dropdown-header">
            <span>Notificaciones</span>
            {alertCount > 0 ? (
              <span className="stock-alert-count-pill">{alertCount} en alerta</span>
            ) : (
              <span className="stock-alert-count-pill success">Sin alertas</span>
            )}
          </div>
          <div className="stock-alert-dropdown-body">
            <button
              type="button"
              className="stock-alert-item"
              onClick={() => {
                setDropdownOpen(false);
                setModalOpen(true);
              }}
            >
              <div className={`stock-alert-item-icon ${alertCount > 0 ? "has-alert" : ""}`}>
                <AlertTriangle size={18} />
              </div>
              <div className="stock-alert-item-content">
                <strong className="stock-alert-item-title">Alerta de Productos en Stock</strong>
                <small className="stock-alert-item-subtitle">
                  {alertCount > 0
                    ? `${alertCount} producto${alertCount === 1 ? "" : "s"} sin stock o con stock crítico`
                    : "Inventario al día (sin alertas)"}
                </small>
              </div>
              <ChevronRight size={16} className="stock-alert-item-arrow" />
            </button>
          </div>
        </div>
      )}

      {/* Modal interactivo con listado, edición, adición y guardado de stock (Renderizado via Portal al body) */}
      {modalOpen && typeof document !== "undefined" && createPortal(
        <div
          className="modal-backdrop-custom stock-alert-backdrop"
          role="presentation"
          onClick={() => setModalOpen(false)}
        >
          <div
            className="category-modal stock-alert-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="stock-alert-title"
            onClick={(e) => e.stopPropagation()}
          >
            <header>
              <div>
                <p className="eyebrow mb-1">INVENTARIO Y STOCK</p>
                <h2 id="stock-alert-title" className="d-flex align-items-center gap-2">
                  <span>Alerta y Gestión de Stock de Productos</span>
                  {alertCount > 0 && (
                    <span className="badge bg-danger text-white rounded-pill px-2 py-1" style={{ fontSize: "0.75rem" }}>
                      {alertCount} por reponer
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
              {alertCount === 0 ? (
                <div className="stock-alert-empty-state">
                  <div className="stock-alert-empty-icon">
                    <CheckCircle2 size={38} />
                  </div>
                  <strong>¡Inventario al día!</strong>
                  <p className="text-secondary mb-0">
                    No existen productos que hayan alcanzado o bajado de su umbral de notificación de stock.
                  </p>
                </div>
              ) : (
                <>
                  {/* Banner de alerta descriptivo */}
                  <div className="stock-alert-banner">
                    <AlertCircle size={18} className="flex-shrink-0" />
                    <div className="d-flex flex-column flex-sm-row justify-content-between align-items-sm-center w-100 gap-2">
                      <span>
                        Se detectaron <strong>{alertCount}</strong> producto{alertCount === 1 ? "" : "s"} sin stock disponible o bajo su umbral de aviso.
                      </span>
                      <small className="text-danger fw-semibold">
                        Puedes sumar o fijar stock directamente y guardar cambios.
                      </small>
                    </div>
                  </div>

                  {/* Barra de herramientas: Búsqueda y Modo Global */}
                  <div className="stock-alert-toolbar">
                    <div className="stock-alert-search-wrap">
                      <Search size={15} className="text-secondary flex-shrink-0" />
                      <input
                        type="text"
                        placeholder="Buscar producto por código o nombre..."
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

                    <div className="stock-global-mode-wrap">
                      <span className="text-secondary small fw-bold">Modo por defecto:</span>
                      <div className="btn-group btn-group-sm" role="group">
                        <button
                          type="button"
                          className={`btn ${globalModo === "AGREGAR" ? "btn-primary" : "btn-outline-secondary"}`}
                          style={{ fontSize: "0.78rem", fontWeight: 600 }}
                          onClick={() => handleGlobalModoToggle("AGREGAR")}
                          title="Suma unidades al stock existente del producto"
                        >
                          <Plus size={13} className="me-1" />
                          Sumar Stock
                        </button>
                        <button
                          type="button"
                          className={`btn ${globalModo === "FIJAR" ? "btn-primary" : "btn-outline-secondary"}`}
                          style={{ fontSize: "0.78rem", fontWeight: 600 }}
                          onClick={() => handleGlobalModoToggle("FIJAR")}
                          title="Fija el valor exacto de stock disponible"
                        >
                          Fijar Stock Exacto
                        </button>
                      </div>
                    </div>
                  </div>

                  {/* Tabla interactiva con editor de stock */}
                  <div className="stock-alert-table-container">
                    <table className="stock-alert-table">
                      <thead>
                        <tr>
                          <th style={{ width: "90px" }}>Código</th>
                          <th>Producto</th>
                          <th className="text-center" style={{ width: "135px" }}>Stock actual</th>
                          <th style={{ width: "260px" }}>Modificar / Agregar Stock</th>
                          <th className="text-center" style={{ width: "115px" }}>Acción</th>
                        </tr>
                      </thead>
                      <tbody>
                        {productosFiltrados.length === 0 ? (
                          <tr>
                            <td colSpan={5} className="text-center py-4 text-secondary">
                              No se encontraron productos coincidentes con "{searchTerm}".
                            </td>
                          </tr>
                        ) : (
                          productosFiltrados.map((prod) => {
                            const edit = getProductEdit(prod);
                            const isCritical = edit.currentStock <= 0;
                            const isRowSaving = !!savingRow[prod.id];
                            const isRowSaved = !!savedRow[prod.id];

                            return (
                              <tr
                                key={prod.id}
                                className={`${edit.hasChanged ? "stock-row-modified" : ""} ${isRowSaved ? "stock-row-saved" : ""}`}
                              >
                                {/* 1. CÓDIGO */}
                                <td>
                                  <span className="stock-alert-code">{prod.codigo || "-"}</span>
                                </td>

                                {/* 2. PRODUCTO */}
                                <td>
                                  <div className="stock-alert-prod-cell">
                                    <span className="stock-alert-prod-thumb">
                                      {prod.imagen_url ? (
                                        <img src={imageSource(prod.imagen_url)} alt={prod.nombre} />
                                      ) : (
                                        <Package size={17} />
                                      )}
                                    </span>
                                    <div className="stock-alert-prod-info" style={{ minWidth: 0, overflow: "hidden" }}>
                                      <strong className="stock-alert-prod-name text-truncate" title={prod.nombre}>
                                        {prod.nombre}
                                      </strong>
                                      <small className="text-secondary d-block" style={{ fontSize: "0.74rem" }}>
                                        {prod.stock_notificacion != null
                                          ? `Aviso si stock ≤ ${prod.stock_notificacion} uds.`
                                          : "Aviso por stock agotado (≤ 0)"}
                                      </small>
                                    </div>
                                  </div>
                                </td>

                                {/* 3. STOCK ACTUAL */}
                                <td className="text-center">
                                  <span
                                    className={`stock-status-pill ${
                                      isRowSaved ? "badge bg-success text-white" : isCritical ? "critical" : "warning"
                                    }`}
                                  >
                                    {isRowSaved ? (
                                      <>
                                        <Check size={11} className="me-1" />
                                        {edit.currentStock} uds.
                                      </>
                                    ) : edit.currentStock <= 0 ? (
                                      "Agotado (0 uds.)"
                                    ) : (
                                      `${edit.currentStock} ${edit.currentStock === 1 ? "ud." : "uds."}`
                                    )}
                                  </span>
                                </td>

                                {/* 4. MODIFICAR / AGREGAR STOCK */}
                                <td>
                                  <div className="d-flex flex-column gap-1">
                                    {/* Toggle Modo: Sumar vs Fijar */}
                                    <div className="d-flex align-items-center justify-content-between gap-1 mb-1">
                                      <div className="btn-group btn-group-sm" role="group" style={{ height: "22px" }}>
                                        <button
                                          type="button"
                                          className={`btn py-0 px-2 ${edit.modo === "AGREGAR" ? "btn-primary" : "btn-outline-secondary"}`}
                                          style={{ fontSize: "0.7rem", lineHeight: "20px" }}
                                          onClick={() => handleItemModoChange(prod.id, "AGREGAR")}
                                          title="Sumar unidades al stock actual"
                                        >
                                          + Sumar
                                        </button>
                                        <button
                                          type="button"
                                          className={`btn py-0 px-2 ${edit.modo === "FIJAR" ? "btn-primary" : "btn-outline-secondary"}`}
                                          style={{ fontSize: "0.7rem", lineHeight: "20px" }}
                                          onClick={() => handleItemModoChange(prod.id, "FIJAR")}
                                          title="Fijar valor exacto de stock"
                                        >
                                          = Fijar
                                        </button>
                                      </div>

                                      {/* Previsualización del stock final resultante */}
                                      <span
                                        className={`badge ${
                                          edit.hasChanged
                                            ? "bg-success text-white"
                                            : "bg-light text-secondary border"
                                        }`}
                                        style={{ fontSize: "0.72rem", padding: "3px 6px" }}
                                      >
                                        {edit.hasChanged ? (
                                          <>
                                            ➔ Nuevo: <strong>{edit.resultingStock}</strong> ({edit.diff >= 0 ? `+${edit.diff}` : edit.diff})
                                          </>
                                        ) : (
                                          `Final: ${edit.resultingStock} uds.`
                                        )}
                                      </span>
                                    </div>

                                    {/* Stepper y Entrada numérica */}
                                    <div className="d-flex align-items-center gap-1">
                                      <button
                                        type="button"
                                        className="btn btn-sm btn-outline-secondary d-flex align-items-center justify-content-center p-0 flex-shrink-0"
                                        style={{ width: "26px", height: "26px" }}
                                        onClick={() => handleItemStepper(prod, -1)}
                                        title="Disminuir 1"
                                      >
                                        <Minus size={13} />
                                      </button>

                                      <input
                                        type="number"
                                        min="0"
                                        step="1"
                                        className="form-control form-control-sm text-center fw-bold px-1"
                                        style={{
                                          width: "70px",
                                          height: "26px",
                                          fontSize: "0.82rem",
                                          borderColor: edit.hasChanged ? "#10b981" : "#cbd5e1",
                                          backgroundColor: edit.hasChanged ? "#f0fdf4" : "#fff",
                                        }}
                                        value={edit.touched ? edit.valor : edit.modo === "AGREGAR" ? "" : edit.currentStock}
                                        placeholder={edit.modo === "AGREGAR" ? "+0" : String(edit.currentStock)}
                                        onChange={(e) => handleItemValorChange(prod.id, e.target.value)}
                                      />

                                      <button
                                        type="button"
                                        className="btn btn-sm btn-outline-secondary d-flex align-items-center justify-content-center p-0 flex-shrink-0"
                                        style={{ width: "26px", height: "26px" }}
                                        onClick={() => handleItemStepper(prod, 1)}
                                        title="Aumentar 1"
                                      >
                                        <Plus size={13} />
                                      </button>

                                      {/* Pastillas rápidas para agregar múltiplos */}
                                      <div className="d-flex gap-1 ms-1 flex-wrap">
                                        {[5, 10, 25, 50].map((num) => (
                                          <button
                                            key={num}
                                            type="button"
                                            className="btn btn-sm btn-light border py-0 px-1 text-primary fw-bold"
                                            style={{ fontSize: "0.68rem", height: "26px", minWidth: "28px" }}
                                            onClick={() => handleItemQuickAdd(prod, num)}
                                            title={`Sumar +${num} unidades`}
                                          >
                                            +{num}
                                          </button>
                                        ))}
                                      </div>
                                    </div>
                                  </div>
                                </td>

                                {/* 5. BOTÓN GUARDAR FILA */}
                                <td className="text-center">
                                  {isRowSaved ? (
                                    <span className="badge bg-success-subtle text-success border border-success d-inline-flex align-items-center gap-1 py-1 px-2">
                                      <Check size={12} />
                                      Guardado
                                    </span>
                                  ) : (
                                    <button
                                      type="button"
                                      className={`btn btn-sm d-inline-flex align-items-center gap-1 ${
                                        edit.hasChanged ? "btn-success text-white fw-bold shadow-sm" : "btn-outline-secondary opacity-75"
                                      }`}
                                      style={{ height: "30px", fontSize: "0.78rem" }}
                                      onClick={() => handleGuardarSingle(prod)}
                                      disabled={!edit.hasChanged || isRowSaving || savingBatch}
                                      title={edit.hasChanged ? "Guardar cambio de stock para este producto" : "Modifica el stock para guardar"}
                                    >
                                      {isRowSaving ? (
                                        <span className="spinner-border spinner-border-sm" role="status" />
                                      ) : (
                                        <>
                                          <Save size={13} />
                                          <span>Guardar</span>
                                        </>
                                      )}
                                    </button>
                                  )}
                                </td>
                              </tr>
                            );
                          })
                        )}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
            </div>

            {/* Footer con acciones principales */}
            <footer>
              <div className="d-flex justify-content-between align-items-center w-100 flex-wrap gap-2">
                {/* Resumen de cambios pendientes */}
                <div>
                  {cambiosPendientesCount > 0 ? (
                    <div className="d-flex align-items-center gap-2">
                      <span className="badge bg-primary text-white px-2 py-1" style={{ fontSize: "0.78rem" }}>
                        {cambiosPendientesCount} producto{cambiosPendientesCount === 1 ? "" : "s"} con cambios listos
                      </span>
                      <button
                        type="button"
                        className="btn btn-sm btn-link text-secondary p-0 text-decoration-none"
                        style={{ fontSize: "0.78rem" }}
                        onClick={handleResetAllEdits}
                        disabled={savingBatch}
                      >
                        <RotateCcw size={12} className="me-1" />
                        Descartar cambios
                      </button>
                    </div>
                  ) : (
                    <small className="text-secondary" style={{ fontSize: "0.78rem" }}>
                      Modifica las cantidades en la tabla para habilitar el guardado general.
                    </small>
                  )}
                </div>

                {/* Botones de acción */}
                <div className="d-flex align-items-center gap-2">
                  <button
                    type="button"
                    className="btn btn-light"
                    onClick={() => setModalOpen(false)}
                    disabled={savingBatch}
                  >
                    Cerrar
                  </button>

                  <button
                    type="button"
                    className="btn btn-primary d-inline-flex align-items-center gap-2"
                    onClick={handleGuardarBatch}
                    disabled={cambiosPendientesCount === 0 || savingBatch}
                    style={{ fontWeight: 600 }}
                  >
                    {savingBatch ? (
                      <>
                        <span className="spinner-border spinner-border-sm" role="status" />
                        <span>Guardando stock...</span>
                      </>
                    ) : (
                      <>
                        <Save size={16} />
                        <span>Guardar Todo el Stock {cambiosPendientesCount > 0 ? `(${cambiosPendientesCount})` : ""}</span>
                      </>
                    )}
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
