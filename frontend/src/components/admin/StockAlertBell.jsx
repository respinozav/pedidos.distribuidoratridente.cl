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
} from "lucide-react";
import Swal from "sweetalert2";
import { api } from "../../services/api";
import DeliveryErrorAlert from "./DeliveryErrorAlert";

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

  // Estado simple: { [productId]: nuevoStockNumber }
  const [newStock, setNewStock] = useState({});
  const [searchTerm, setSearchTerm] = useState("");
  const [saving, setSaving] = useState(false);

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

  // Al abrir el modal, inicializar estado limpio
  useEffect(() => {
    if (modalOpen) {
      setNewStock({});
      setSearchTerm("");
    }
  }, [modalOpen]);

  const alertCount = alertProducts.length;

  // Filtrado rápido por código o nombre
  const productosFiltrados = useMemo(() => {
    if (!searchTerm.trim()) return alertProducts;
    const q = searchTerm.toLowerCase().trim();
    return alertProducts.filter(
      (p) =>
        (p.codigo && p.codigo.toLowerCase().includes(q)) ||
        (p.nombre && p.nombre.toLowerCase().includes(q))
    );
  }, [alertProducts, searchTerm]);

  // Obtener el valor actual mostrado en el input de un producto
  const getVal = (prod) => {
    if (newStock[prod.id] !== undefined) {
      return newStock[prod.id];
    }
    return Number(prod.cantidad || 0);
  };

  // Saber si un producto tiene cambios respecto a su stock real
  const isChanged = (prod) => {
    if (newStock[prod.id] === undefined) return false;
    const currentReal = Number(prod.cantidad || 0);
    const entered = typeof newStock[prod.id] === "number" ? newStock[prod.id] : parseInt(newStock[prod.id], 10);
    return !isNaN(entered) && entered !== currentReal;
  };

  // Contar cuántos productos fueron modificados
  const cambiosCount = useMemo(() => {
    return alertProducts.filter((p) => isChanged(p)).length;
  }, [alertProducts, newStock]);

  // Manejador de cambio manual en el input
  const handleManualChange = (prodId, raw) => {
    if (raw === "") {
      setNewStock((prev) => ({ ...prev, [prodId]: "" }));
      return;
    }
    const val = Math.max(0, parseInt(raw, 10) || 0);
    setNewStock((prev) => ({ ...prev, [prodId]: val }));
  };

  // Manejador del botón sumar / restar (+1, -1, +10)
  const handleStep = (prod, delta) => {
    const currentVal = typeof newStock[prod.id] === "number" ? newStock[prod.id] : (Number(prod.cantidad) || 0);
    const nextVal = Math.max(0, currentVal + delta);
    setNewStock((prev) => ({ ...prev, [prod.id]: nextVal }));
  };

  // Guardar todos los productos modificados (1 o más)
  const handleGuardar = async () => {
    const modificados = alertProducts
      .filter((p) => isChanged(p))
      .map((p) => {
        const val = typeof newStock[p.id] === "number" ? newStock[p.id] : parseInt(newStock[p.id], 10) || 0;
        return {
          producto_id: p.id,
          tipo_ajuste: "FIJAR",
          cantidad: Math.max(0, val),
        };
      });

    if (modificados.length === 0) {
      Swal.fire("Sin cambios", "No has modificado el stock de ningún producto.", "info");
      return;
    }

    setSaving(true);
    try {
      const res = await api.patch("/admin/productos/stock-lote", { cambios: modificados });
      const updatedList = res.data || [];

      // Sincronizar lista local
      const updatedMap = new Map(updatedList.map((p) => [p.id, p]));
      setAlertProducts((prev) =>
        prev.map((p) => (updatedMap.has(p.id) ? { ...p, cantidad: updatedMap.get(p.id).cantidad } : p))
      );

      setNewStock({});

      // Notificar al sistema y refrescar alertas
      await refreshStockAlerts();
      window.dispatchEvent(new CustomEvent("products-updated"));

      Swal.fire({
        icon: "success",
        title: "¡Stock Guardado!",
        text: `Se actualizó el stock de ${modificados.length} producto${modificados.length === 1 ? "" : "s"} con éxito.`,
        timer: 2000,
        showConfirmButton: false,
      });

      setModalOpen(false);
    } catch (err) {
      console.error("Error al guardar stock:", err);
      const detail = err.response?.data?.detail || "No fue posible guardar los cambios de stock.";
      Swal.fire("Error", detail, "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="topbar-alerts-group">
      <DeliveryErrorAlert />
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

      {/* Menú desplegable chico */}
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

      {/* Modal centrado en pantalla completa (Portal directo a document.body) */}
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
            style={{ maxWidth: "860px", width: "95%" }}
          >
            <header>
              <div>
                <p className="eyebrow mb-1">INVENTARIO</p>
                <h2 id="stock-alert-title" className="d-flex align-items-center gap-2">
                  <span>Alerta de Productos en Stock</span>
                  {alertCount > 0 && (
                    <span className="badge bg-danger text-white rounded-pill px-2 py-1" style={{ fontSize: "0.75rem" }}>
                      {alertCount}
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
                  {/* Banner de alerta */}
                  <div className="stock-alert-banner mb-3">
                    <AlertCircle size={18} className="flex-shrink-0" />
                    <span>
                      Se detectaron <strong>{alertCount}</strong> producto{alertCount === 1 ? "" : "s"} sin stock disponible o bajo su umbral de aviso.
                    </span>
                  </div>

                  {/* Barra de búsqueda si hay varios productos */}
                  {alertCount > 3 && (
                    <div className="d-flex align-items-center gap-2 bg-light border rounded px-3 py-2 mb-3">
                      <Search size={15} className="text-secondary flex-shrink-0" />
                      <input
                        type="text"
                        placeholder="Buscar por código o nombre..."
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
                  )}

                  {/* Tabla directa: Código, Producto, Stock Real y Nuevo Stock */}
                  <div className="stock-alert-table-container">
                    <table className="stock-alert-table">
                      <thead>
                        <tr>
                          <th style={{ width: "90px" }}>Código</th>
                          <th>Producto</th>
                          <th className="text-center" style={{ width: "140px" }}>Stock disponible</th>
                          <th className="text-center" style={{ width: "220px" }}>Nuevo Stock</th>
                        </tr>
                      </thead>
                      <tbody>
                        {productosFiltrados.length === 0 ? (
                          <tr>
                            <td colSpan={4} className="text-center py-4 text-secondary">
                              No se encontraron productos coincidentes.
                            </td>
                          </tr>
                        ) : (
                          productosFiltrados.map((prod) => {
                            const realStock = Number(prod.cantidad || 0);
                            const isCritical = realStock <= 0;
                            const currentVal = getVal(prod);
                            const changed = isChanged(prod);

                            return (
                              <tr key={prod.id} className={changed ? "stock-row-modified" : ""}>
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
                                          ? `Umbral: ≤ ${prod.stock_notificacion} uds.`
                                          : "Umbral: Sin stock"}
                                      </small>
                                    </div>
                                  </div>
                                </td>

                                {/* 3. STOCK REAL ACTUAL */}
                                <td className="text-center">
                                  <span className={`stock-status-pill ${isCritical ? "critical" : "warning"}`}>
                                    {realStock <= 0
                                      ? "Agotado (0 uds.)"
                                      : `${realStock} ${realStock === 1 ? "ud." : "uds."}`}
                                  </span>
                                </td>

                                {/* 4. NUEVO STOCK (Input manual con botón al lado para sumar) */}
                                <td>
                                  <div className="d-flex align-items-center justify-content-center gap-1">
                                    <button
                                      type="button"
                                      className="btn btn-sm btn-outline-secondary d-flex align-items-center justify-content-center p-0 flex-shrink-0"
                                      style={{ width: "30px", height: "30px", borderRadius: "6px" }}
                                      onClick={() => handleStep(prod, -1)}
                                      disabled={Number(currentVal) <= 0}
                                      title="Restar 1 unidad"
                                    >
                                      <Minus size={14} />
                                    </button>

                                    <input
                                      type="number"
                                      min="0"
                                      step="1"
                                      className="form-control form-control-sm text-center fw-bold"
                                      style={{
                                        width: "75px",
                                        height: "30px",
                                        fontSize: "0.92rem",
                                        borderRadius: "6px",
                                        borderColor: changed ? "#10b981" : "#cbd5e1",
                                        backgroundColor: changed ? "#f0fdf4" : "#ffffff",
                                        color: changed ? "#065f46" : "#0f172a",
                                      }}
                                      value={currentVal}
                                      onChange={(e) => handleManualChange(prod.id, e.target.value)}
                                      onFocus={(e) => e.target.select()}
                                    />

                                    <button
                                      type="button"
                                      className="btn btn-sm btn-primary d-flex align-items-center justify-content-center p-0 flex-shrink-0"
                                      style={{ width: "30px", height: "30px", borderRadius: "6px" }}
                                      onClick={() => handleStep(prod, 1)}
                                      title="Sumar 1 unidad"
                                    >
                                      <Plus size={14} />
                                    </button>

                                    <button
                                      type="button"
                                      className="btn btn-sm btn-light border text-primary fw-bold px-2 flex-shrink-0"
                                      style={{ height: "30px", fontSize: "0.78rem", borderRadius: "6px" }}
                                      onClick={() => handleStep(prod, 10)}
                                      title="Sumar +10 unidades"
                                    >
                                      +10
                                    </button>

                                    {changed && (
                                      <span
                                        className="badge bg-success-subtle text-success border border-success ms-1"
                                        style={{ fontSize: "0.7rem", padding: "3px 5px" }}
                                        title="Stock modificado"
                                      >
                                        +{Math.max(0, Number(currentVal) - realStock)}
                                      </span>
                                    )}
                                  </div>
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

            {/* Footer con el botón único Guardar para todos */}
            <footer>
              <div className="d-flex justify-content-between align-items-center w-100 flex-wrap gap-2">
                <div>
                  {cambiosCount > 0 ? (
                    <span className="badge bg-primary text-white px-2 py-1" style={{ fontSize: "0.78rem" }}>
                      {cambiosCount} producto{cambiosCount === 1 ? "" : "s"} con stock modificado
                    </span>
                  ) : (
                    <small className="text-secondary" style={{ fontSize: "0.78rem" }}>
                      Modifica el stock manualmente o con los botones + para guardar.
                    </small>
                  )}
                </div>

                <div className="d-flex align-items-center gap-2">
                  <button
                    type="button"
                    className="btn btn-light"
                    onClick={() => setModalOpen(false)}
                    disabled={saving}
                  >
                    Cerrar
                  </button>

                  <button
                    type="button"
                    className="btn btn-primary d-inline-flex align-items-center gap-2 px-3"
                    onClick={handleGuardar}
                    disabled={cambiosCount === 0 || saving}
                    style={{ fontWeight: 600 }}
                  >
                    {saving ? (
                      <>
                        <span className="spinner-border spinner-border-sm" role="status" />
                        <span>Guardando...</span>
                      </>
                    ) : (
                      <>
                        <Save size={16} />
                        <span>Guardar {cambiosCount > 0 ? `(${cambiosCount})` : ""}</span>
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
    </div>
  );
}
