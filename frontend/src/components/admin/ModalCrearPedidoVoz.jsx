import React, { useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  MapPin,
  Minus,
  Package,
  Plus,
  RotateCcw,
  Search,
  ShoppingCart,
  Trash2,
  User,
  X,
} from "lucide-react";
import Swal from "sweetalert2";
import { api } from "../../services/api";

const money = new Intl.NumberFormat("es-CL", {
  style: "currency",
  currency: "CLP",
});

// Normalización universal: elimina tildes, diacríticos y pasa a minúsculas
export const normalizarTextoBusqueda = (str) => {
  if (!str) return "";
  return str
    .toString()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
};

export const limpiarRutParaBusqueda = (rut) => {
  if (!rut) return "";
  return rut.toString().replace(/[^0-9kK]/g, "").toLowerCase();
};

export const limpiarTelefonoParaBusqueda = (tel) => {
  if (!tel) return "";
  return tel.toString().replace(/[^0-9]/g, "");
};

function getProductUnitPrice(prod) {
  return Number(prod?.precio_cliente ?? prod?.precio ?? 0);
}

function getProductBoxPrice(prod) {
  const unitPrice = getProductUnitPrice(prod);
  if (prod?.precio_caja_cliente != null) return Number(prod.precio_caja_cliente);
  if (prod?.precio_caja != null) return Number(prod.precio_caja);
  const boxQty = Number(prod?.cantidad_caja || 1);
  return unitPrice * boxQty;
}

export default function ModalCrearPedidoVoz({ isOpen, onClose, onOrderCreated }) {
  // Estados de Clientes
  const [customers, setCustomers] = useState([]);
  const [loadingCustomers, setLoadingCustomers] = useState(false);
  const [customerSearch, setCustomerSearch] = useState("");
  const [selectedCustomer, setSelectedCustomer] = useState(null);
  const [customerAddresses, setCustomerAddresses] = useState([]);
  const [selectedAddressId, setSelectedAddressId] = useState("");
  const [searchingBackendCustomers, setSearchingBackendCustomers] = useState(false);

  // Estados del Pedido Manual
  const [cartItems, setCartItems] = useState([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [catalogProducts, setCatalogProducts] = useState([]);
  const [loadingCatalog, setLoadingCatalog] = useState(false);
  const [manualSearch, setManualSearch] = useState("");

  const cargarClientes = async () => {
    setLoadingCustomers(true);
    try {
      const { data } = await api.get("/clientes");
      const list = Array.isArray(data) ? data : [];
      setCustomers(list);
    } catch (e) {
      console.error("Error al cargar clientes:", e);
    } finally {
      setLoadingCustomers(false);
    }
  };

  const cargarCatalogo = async (customerId = null) => {
    setLoadingCatalog(true);
    try {
      const params = { page: 1, page_size: 2000, include_images: false };
      if (customerId) {
        params.customer_id = customerId;
      }
      const { data } = await api.get("/productos", { params });
      const items = Array.isArray(data) ? data : data?.items || [];
      setCatalogProducts(items);

      // Si ya hay productos en el borrador, sincronizar precios según el cliente seleccionado
      if (items.length > 0) {
        const byId = new Map(items.map((p) => [p.id, p]));
        setCartItems((prev) =>
          prev.map((line) => {
            const prod = byId.get(line.id);
            if (!prod) return line;
            const hasBox = Boolean(prod.tiene_caja && Number(prod.cantidad_caja) >= 1);
            const effectiveType = line.tipo_empaque === "caja" && hasBox ? "caja" : "unidad";
            const precioUnitario =
              effectiveType === "caja" ? getProductBoxPrice(prod) : getProductUnitPrice(prod);
            return {
              ...line,
              precio_unitario: precioUnitario,
              precio_unidad_base: getProductUnitPrice(prod),
              precio_caja_base: hasBox ? getProductBoxPrice(prod) : null,
              cantidad_caja: prod.cantidad_caja,
              tiene_caja: prod.tiene_caja,
              tipo_empaque: effectiveType,
              subtotal: line.cantidad * precioUnitario,
            };
          })
        );
      }
    } catch (e) {
      console.error("Error al cargar productos:", e);
    } finally {
      setLoadingCatalog(false);
    }
  };

  // Inicializar datos limpios cada vez que se abre el modal
  useEffect(() => {
    if (!isOpen) return;
    setCustomerSearch("");
    setSelectedCustomer(null);
    setCustomerAddresses([]);
    setSelectedAddressId("");
    setCartItems([]);
    setManualSearch("");
    setIsSubmitting(false);
    cargarClientes();
    cargarCatalogo(null);
  }, [isOpen]);

  const handleSelectCustomer = (client) => {
    setSelectedCustomer(client);
    setCustomerSearch("");

    const dirs = (client.direcciones || []).filter((d) => d.activo !== false);
    setCustomerAddresses(dirs);
    const principalDir = dirs.find((d) => d.principal) || dirs[0];
    setSelectedAddressId(principalDir ? principalDir.id : "");

    cargarCatalogo(client.id);
  };

  const handleChangeCustomer = () => {
    setSelectedCustomer(null);
    setCustomerAddresses([]);
    setSelectedAddressId("");
    cargarCatalogo(null);
  };

  const agregarProductoAlBorrador = (prod, cantidad = 1, tipo_empaque = "unidad") => {
    const hasBox = Boolean(prod.tiene_caja && Number(prod.cantidad_caja) >= 1);
    const effectiveType = tipo_empaque === "caja" && hasBox ? "caja" : "unidad";
    const unitPrice = getProductUnitPrice(prod);
    const boxPrice = hasBox ? getProductBoxPrice(prod) : null;
    const precioFinal = effectiveType === "caja" ? boxPrice : unitPrice;
    const qtyToAdd = Math.max(1, Number(cantidad) || 1);

    setCartItems((prev) => {
      const index = prev.findIndex(
        (p) => p.id === prod.id && p.tipo_empaque === effectiveType
      );

      if (index >= 0) {
        const copy = [...prev];
        const nuevaCantidad = copy[index].cantidad + qtyToAdd;
        copy[index] = {
          ...copy[index],
          cantidad: nuevaCantidad,
          precio_unitario: precioFinal,
          subtotal: nuevaCantidad * precioFinal,
        };
        return copy;
      }

      return [
        ...prev,
        {
          id: prod.id,
          codigo: prod.codigo,
          nombre: prod.nombre,
          precio_unitario: precioFinal,
          precio_unidad_base: unitPrice,
          precio_caja_base: boxPrice,
          cantidad: qtyToAdd,
          tipo_empaque: effectiveType,
          cantidad_caja: prod.cantidad_caja,
          tiene_caja: prod.tiene_caja,
          afecto: Boolean(prod.afecto),
          subtotal: qtyToAdd * precioFinal,
        },
      ];
    });
  };

  const actualizarCantidadExacta = (index, rawValue) => {
    const parsed = parseInt(rawValue, 10);
    if (Number.isNaN(parsed)) return;
    const clamped = Math.max(1, parsed);
    setCartItems((prev) => {
      const copy = [...prev];
      const target = copy[index];
      if (!target) return prev;
      copy[index] = {
        ...target,
        cantidad: clamped,
        subtotal: clamped * target.precio_unitario,
      };
      return copy;
    });
  };

  const modificarCantidad = (index, delta) => {
    setCartItems((prev) => {
      const copy = [...prev];
      const target = copy[index];
      if (!target) return prev;
      const newCant = target.cantidad + delta;
      if (newCant <= 0) {
        return copy.filter((_, i) => i !== index);
      }
      copy[index] = {
        ...target,
        cantidad: newCant,
        subtotal: newCant * target.precio_unitario,
      };
      return copy;
    });
  };

  const cambiarEmpaqueLinea = (index, nextType) => {
    setCartItems((prev) => {
      const target = prev[index];
      if (!target) return prev;
      const hasBox = Boolean(target.tiene_caja && Number(target.cantidad_caja) >= 1);
      const effectiveType = nextType === "caja" && hasBox ? "caja" : "unidad";
      if (effectiveType === target.tipo_empaque) return prev;

      const nextPrice =
        effectiveType === "caja"
          ? Number(target.precio_caja_base ?? target.precio_unitario)
          : Number(target.precio_unidad_base ?? target.precio_unitario);

      // Si ya existe otra línea del mismo producto con ese empaque, fusionar cantidades
      const existingIdx = prev.findIndex(
        (line, i) => i !== index && line.id === target.id && line.tipo_empaque === effectiveType
      );
      if (existingIdx >= 0) {
        return prev
          .map((line, i) => {
            if (i === existingIdx) {
              const mergedQty = line.cantidad + target.cantidad;
              return {
                ...line,
                precio_unitario: nextPrice,
                subtotal: mergedQty * nextPrice,
              };
            }
            return line;
          })
          .filter((_, i) => i !== index);
      }

      const copy = [...prev];
      copy[index] = {
        ...target,
        tipo_empaque: effectiveType,
        precio_unitario: nextPrice,
        subtotal: target.cantidad * nextPrice,
      };
      return copy;
    });
  };

  const eliminarLinea = (index) => {
    setCartItems((prev) => prev.filter((_, i) => i !== index));
  };

  const toggleProductoEnBorrador = (prod) => {
    const exists = cartItems.some((item) => item.id === prod.id);
    if (exists) {
      setCartItems((prev) => prev.filter((item) => item.id !== prod.id));
    } else {
      agregarProductoAlBorrador(prod, 1, "unidad");
    }
  };

  // Búsqueda manual de productos por nombre o código (multi-token sin tildes)
  const manualSearchResults = useMemo(() => {
    const raw = manualSearch.trim();
    if (!raw) return [];
    const normQuery = normalizarTextoBusqueda(raw);
    const tokens = normQuery.split(/\s+/).filter(Boolean);

    return catalogProducts
      .filter((p) => {
        if (!p.activo) return false;
        const nameNorm = normalizarTextoBusqueda(p.nombre || "");
        const codeNorm = normalizarTextoBusqueda(p.codigo || "");
        const haystack = `${codeNorm} ${nameNorm}`;
        return tokens.every((tok) => haystack.includes(tok));
      })
      .slice(0, 25);
  }, [manualSearch, catalogProducts]);

  // Búsqueda remota complementaria de clientes
  useEffect(() => {
    if (!isOpen) return;
    const term = customerSearch.trim();
    if (term.length < 2) return;

    const timer = setTimeout(async () => {
      try {
        setSearchingBackendCustomers(true);
        const { data } = await api.get("/clientes", { params: { search: term } });
        if (Array.isArray(data) && data.length > 0) {
          setCustomers((prev) => {
            const existingIds = new Set(prev.map((c) => c.id));
            const newOnes = data.filter((c) => !existingIds.has(c.id));
            return newOnes.length > 0 ? [...prev, ...newOnes] : prev;
          });
        }
      } catch (err) {
        console.warn("Error en búsqueda remota de clientes:", err);
      } finally {
        setSearchingBackendCustomers(false);
      }
    }, 250);

    return () => clearTimeout(timer);
  }, [customerSearch, isOpen]);

  // Filtrado de clientes con ranking multi-token y normalización de tildes
  const filteredCustomers = useMemo(() => {
    if (!customerSearch.trim()) return [];

    const rawTerm = customerSearch.trim();
    const normTerm = normalizarTextoBusqueda(rawTerm);
    const termTokens = normTerm.split(/\s+/).filter(Boolean);
    const cleanRutTerm = limpiarRutParaBusqueda(rawTerm);
    const cleanPhoneTerm = limpiarTelefonoParaBusqueda(rawTerm);

    const scored = [];

    for (const c of customers) {
      if (c.activo === false) continue;

      const aliasNorm = normalizarTextoBusqueda(c.alias || "");
      const nombreNorm = normalizarTextoBusqueda(c.nombre || "");
      const rutClean = limpiarRutParaBusqueda(c.rut || "");
      const phoneClean = limpiarTelefonoParaBusqueda(c.celular || "");
      const correoNorm = normalizarTextoBusqueda(c.correo || "");
      const fullText = `${aliasNorm} ${nombreNorm} ${correoNorm} ${c.rut || ""} ${c.celular || ""}`;

      let score = 0;

      if (aliasNorm === normTerm || nombreNorm === normTerm) {
        score += 200;
      } else if (aliasNorm.startsWith(normTerm) || nombreNorm.startsWith(normTerm)) {
        score += 150;
      } else if (aliasNorm.includes(normTerm) || nombreNorm.includes(normTerm)) {
        score += 100;
      }

      if (cleanRutTerm.length >= 2 && rutClean) {
        if (rutClean === cleanRutTerm) {
          score += 180;
        } else if (rutClean.includes(cleanRutTerm) || cleanRutTerm.includes(rutClean)) {
          score += 120;
        }
      }

      if (cleanPhoneTerm.length >= 4 && phoneClean) {
        if (phoneClean === cleanPhoneTerm) {
          score += 150;
        } else if (phoneClean.includes(cleanPhoneTerm)) {
          score += 90;
        }
      }

      if (termTokens.length > 0) {
        const matchingTokens = termTokens.filter((token) => fullText.includes(token));
        if (matchingTokens.length === termTokens.length) {
          score += 70 + termTokens.length * 10;
        } else if (matchingTokens.length > 0 && matchingTokens.length / termTokens.length >= 0.5) {
          score += 35 * (matchingTokens.length / termTokens.length);
        }
      }

      if (score > 0) {
        scored.push({ customer: c, score });
      }
    }

    scored.sort((a, b) => b.score - a.score);
    return scored.slice(0, 15).map((item) => item.customer);
  }, [customerSearch, customers]);

  const totales = useMemo(() => {
    return cartItems.reduce(
      (acc, line) => {
        acc.total += line.subtotal;
        if (line.afecto) {
          acc.afecto += line.subtotal;
        } else {
          acc.exento += line.subtotal;
        }
        return acc;
      },
      { afecto: 0, exento: 0, total: 0 }
    );
  }, [cartItems]);

  const ejecutarEmisionPedido = async () => {
    if (!selectedCustomer) {
      Swal.fire("Atención", "Debes seleccionar un cliente de destino.", "warning");
      return;
    }
    if (!selectedAddressId) {
      Swal.fire(
        "Atención",
        "El cliente seleccionado debe tener al menos una dirección de despacho activa.",
        "warning"
      );
      return;
    }
    if (!cartItems.length) {
      Swal.fire("Atención", "El pedido no contiene productos.", "warning");
      return;
    }

    setIsSubmitting(true);
    try {
      const payload = {
        cliente_id: selectedCustomer.id,
        direccion_id: selectedAddressId,
        productos: cartItems.map((line) => ({
          producto_id: line.id,
          cantidad: line.cantidad,
          tipo_empaque: line.tipo_empaque || "unidad",
        })),
      };

      const { data } = await api.post("/pedidos/admin/crear-pedido", payload);
      const folio = data.folio_defontana_afecto || data.folio_defontana;

      if (onOrderCreated) {
        onOrderCreated(data);
      }
      onClose();

      Swal.fire({
        icon: "success",
        title: "¡Pedido Emitido con Éxito!",
        html: `
          <p>El pedido <strong>#${data.id?.slice(0, 8).toUpperCase()}</strong> fue generado exitosamente.</p>
          ${
            folio
              ? `<p class="badge bg-success p-2 mt-2">Folio Defontana: ${folio}</p>`
              : ""
          }
        `,
      });
    } catch (e) {
      console.error("Error al emitir pedido:", e);
      const errorMsg =
        e.response?.data?.detail || "Ocurrió un error al emitir el pedido.";
      Swal.fire("Error", errorMsg, "error");
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="modal-backdrop-custom" role="presentation" style={{ zIndex: 1060 }}>
      <div
        className="category-modal"
        style={{
          maxWidth: "1020px",
          width: "95%",
          maxHeight: "94vh",
          display: "flex",
          flexDirection: "column",
          borderRadius: "16px",
        }}
        role="dialog"
        aria-modal="true"
        aria-labelledby="modal-crear-pedido-title"
      >
        {/* Header Modal */}
        <header className="d-flex justify-content-between align-items-center pb-2 border-bottom">
          <div className="d-flex align-items-center gap-3">
            <div
              className="p-2 rounded-circle shadow-sm"
              style={{ backgroundColor: "#eff6ff", color: "#2563eb" }}
            >
              <ShoppingCart size={24} />
            </div>
            <div>
              <span className="eyebrow mb-0 d-block" style={{ color: "#2563eb", fontWeight: 700 }}>
                PEDIDOS · INGRESO MANUAL
              </span>
              <h2 id="modal-crear-pedido-title" className="mb-0" style={{ fontSize: "1.35rem" }}>
                Realizar Pedido Manual
              </h2>
            </div>
          </div>

          <button
            type="button"
            className="icon-button ms-2"
            onClick={onClose}
            aria-label="Cerrar modal"
            disabled={isSubmitting}
          >
            <X size={20} />
          </button>
        </header>

        {/* Cuerpo del Modal */}
        <div
          className="modal-body-custom"
          style={{ overflowY: "auto", flex: "1 1 auto", padding: "1.15rem 0.5rem" }}
        >
          {/* PASO 1: Selector de Cliente */}
          <div className="card mb-3 p-3 shadow-sm border-0" style={{ backgroundColor: "#f8fafc" }}>
            <div className="d-flex align-items-center justify-content-between mb-2">
              <strong className="d-flex align-items-center gap-2 text-dark">
                <User size={18} className="text-primary" /> Paso 1: Cliente de Destino
              </strong>

              {selectedCustomer && (
                <button
                  type="button"
                  className="btn btn-sm btn-outline-secondary py-0"
                  onClick={handleChangeCustomer}
                >
                  Cambiar cliente
                </button>
              )}
            </div>

            {!selectedCustomer ? (
              <div className="position-relative">
                <div className="position-relative">
                  <input
                    type="text"
                    className="form-control"
                    placeholder="Buscar cliente por Razón Social, Alias, RUT o Celular..."
                    value={customerSearch}
                    onChange={(e) => setCustomerSearch(e.target.value)}
                    autoFocus
                  />
                  {(searchingBackendCustomers || loadingCustomers) && (
                    <div
                      className="position-absolute top-50 end-0 translate-middle-y me-3 text-secondary"
                      style={{ fontSize: "0.8rem", pointerEvents: "none" }}
                    >
                      <RotateCcw size={14} className="animate-spin text-primary" />
                    </div>
                  )}
                </div>

                {filteredCustomers.length > 0 && (
                  <div
                    className="dropdown-menu show w-100 position-absolute shadow mt-1"
                    style={{ maxHeight: "260px", overflowY: "auto", zIndex: 1070 }}
                  >
                    {filteredCustomers.map((c) => (
                      <button
                        key={c.id}
                        type="button"
                        className="dropdown-item d-flex justify-content-between align-items-center py-2 border-bottom"
                        onClick={() => handleSelectCustomer(c)}
                      >
                        <div>
                          <strong>{c.alias || c.nombre}</strong>
                          {c.alias && c.nombre && c.alias !== c.nombre && (
                            <small className="text-muted d-block">{c.nombre}</small>
                          )}
                          <div className="d-flex align-items-center gap-2 mt-1">
                            <span className="badge bg-light text-secondary border" style={{ fontSize: "0.75rem" }}>
                              {c.rut || "Sin RUT"}
                            </span>
                            {c.celular && (
                              <small className="text-secondary" style={{ fontSize: "0.75rem" }}>
                                Tel: {c.celular}
                              </small>
                            )}
                          </div>
                        </div>
                        <span className="badge bg-light text-dark border">
                          {c.porcentaje ? `${c.porcentaje}% desc.` : "Precio lista"}
                        </span>
                      </button>
                    ))}
                  </div>
                )}

                {customerSearch.trim().length >= 2 &&
                  filteredCustomers.length === 0 &&
                  !searchingBackendCustomers && (
                    <div
                      className="dropdown-menu show w-100 position-absolute shadow mt-1 p-3 text-center text-secondary small"
                      style={{ zIndex: 1070 }}
                    >
                      No se encontraron clientes para "<strong>{customerSearch}</strong>".
                      <div className="text-muted mt-1" style={{ fontSize: "0.75rem" }}>
                        Intenta con otra palabra, alias o solo los números del RUT.
                      </div>
                    </div>
                  )}
              </div>
            ) : (
              <div className="row g-2 align-items-center">
                <div className="col-md-7">
                  <div className="p-2 bg-white rounded border">
                    <div className="d-flex justify-content-between align-items-start gap-2">
                      <div>
                        <strong className="d-block text-primary">
                          {selectedCustomer.alias || selectedCustomer.nombre}
                        </strong>
                        <small className="text-secondary d-block">
                          {selectedCustomer.nombre && selectedCustomer.alias
                            ? `${selectedCustomer.nombre} · `
                            : ""}
                          {selectedCustomer.rut || "Sin RUT"} · Cel: {selectedCustomer.celular || "-"}
                        </small>
                      </div>
                      {Number(selectedCustomer.porcentaje) > 0 && (
                        <span className="badge bg-primary-subtle text-primary border border-primary-subtle">
                          {selectedCustomer.porcentaje}% desc.
                        </span>
                      )}
                    </div>
                  </div>
                </div>
                <div className="col-md-5">
                  <label className="form-label small text-secondary mb-1">
                    <MapPin size={14} className="me-1" /> Dirección de Despacho
                  </label>
                  {customerAddresses.length > 0 ? (
                    <select
                      className="form-select form-select-sm"
                      value={selectedAddressId}
                      onChange={(e) => setSelectedAddressId(e.target.value)}
                    >
                      {customerAddresses.map((dir) => (
                        <option key={dir.id} value={dir.id}>
                          {dir.direccion} {dir.comuna ? `(${dir.comuna})` : ""}{" "}
                          {dir.principal ? "⭐ Principal" : ""}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <div className="alert alert-warning py-1 px-2 mb-0 small">
                      Este cliente no tiene direcciones activas registradas.
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          {/* PASO 2: Agregar Productos Manualmente */}
          <div className="card mb-3 p-3 border-0 shadow-sm paso2-product-search-card" style={{ backgroundColor: "#f8fafc" }}>
            <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-2">
              <strong className="text-dark d-flex align-items-center gap-2">
                <Search size={18} className="text-primary" /> Paso 2: Agregar Productos Manualmente
              </strong>
              <small className="text-secondary">
                {loadingCatalog
                  ? "Cargando catálogo..."
                  : `${catalogProducts.filter((p) => p.activo).length} productos disponibles`}
              </small>
            </div>

            <div className="position-relative">
              <div className="input-group">
                <span className="input-group-text bg-white text-secondary">
                  <Search size={16} />
                </span>
                <input
                  type="text"
                  className="form-control"
                  placeholder="Buscar producto por nombre o código para agregar..."
                  value={manualSearch}
                  onChange={(e) => setManualSearch(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Escape") {
                      setManualSearch("");
                    }
                  }}
                />
                {manualSearch && (
                  <button
                    type="button"
                    className="btn btn-outline-secondary"
                    onClick={() => setManualSearch("")}
                    title="Limpiar búsqueda"
                  >
                    <X size={16} />
                  </button>
                )}
              </div>

              {manualSearchResults.length > 0 && (
                <div
                  className="dropdown-menu show w-100 position-absolute shadow mt-1 p-0"
                  style={{ maxHeight: "300px", overflowY: "auto", zIndex: 1070 }}
                >
                  <div className="d-flex justify-content-between align-items-center px-3 py-1 bg-light border-bottom small text-secondary sticky-top">
                    <span>Marca el check para agregar/quitar sin cerrar la búsqueda</span>
                    <button
                      type="button"
                      className="btn btn-link btn-sm p-0 text-decoration-none"
                      onClick={() => setManualSearch("")}
                    >
                      Cerrar
                    </button>
                  </div>
                  {manualSearchResults.map((prod) => {
                    const hasBox = Boolean(prod.tiene_caja && Number(prod.cantidad_caja) >= 1);
                    const unitPrice = getProductUnitPrice(prod);
                    const boxPrice = hasBox ? getProductBoxPrice(prod) : null;
                    const cartLinesForProd = cartItems.filter((item) => item.id === prod.id);
                    const isInCart = cartLinesForProd.length > 0;
                    const totalQtyInCart = cartLinesForProd.reduce((sum, item) => sum + item.cantidad, 0);
                    return (
                      <div
                        key={prod.id}
                        className="d-flex flex-wrap justify-content-between align-items-center gap-2 px-3 py-2 border-bottom"
                        style={{ backgroundColor: isInCart ? "#f0fdf4" : "#ffffff" }}
                      >
                        <div className="d-flex align-items-start gap-2" style={{ minWidth: "220px", flex: "1 1 260px" }}>
                          <input
                            type="checkbox"
                            className="form-check-input mt-1 flex-shrink-0"
                            style={{ width: "18px", height: "18px", cursor: "pointer" }}
                            checked={isInCart}
                            onChange={() => toggleProductoEnBorrador(prod)}
                            aria-label={`Seleccionar ${prod.nombre}`}
                          />
                          <div
                            onClick={() => toggleProductoEnBorrador(prod)}
                            style={{ cursor: "pointer", flex: 1 }}
                          >
                            <div className="d-flex flex-wrap align-items-center gap-2">
                              <span className="badge bg-light text-secondary border" style={{ fontSize: "0.72rem" }}>
                                {prod.codigo}
                              </span>
                              <strong className="text-dark" style={{ fontSize: "0.9rem" }}>
                                {prod.nombre}
                              </strong>
                              {isInCart && (
                                <span
                                  className="badge bg-success-subtle text-success border border-success-subtle"
                                  style={{ fontSize: "0.68rem" }}
                                >
                                  En pedido ({totalQtyInCart})
                                </span>
                              )}
                            </div>
                            <div className="d-flex flex-wrap align-items-center gap-2 mt-1 small text-secondary">
                              <span>Stock: <strong>{prod.cantidad}</strong></span>
                              <span>·</span>
                              <span>Unidad: <strong>{money.format(unitPrice)}</strong></span>
                              {hasBox && (
                                <>
                                  <span>·</span>
                                  <span>
                                    Caja x{prod.cantidad_caja}: <strong>{money.format(boxPrice)}</strong>
                                  </span>
                                </>
                              )}
                              <span className={`badge ${prod.afecto ? "bg-primary" : "bg-secondary"}`} style={{ fontSize: "0.65rem" }}>
                                {prod.afecto ? "Afecto" : "Exento"}
                              </span>
                            </div>
                          </div>
                        </div>

                        <div className="d-flex align-items-center gap-2">
                          <button
                            type="button"
                            className="btn btn-sm btn-outline-primary d-inline-flex align-items-center gap-1"
                            onClick={() => agregarProductoAlBorrador(prod, 1, "unidad")}
                          >
                            <Plus size={14} /> Unidad
                          </button>
                          {hasBox && (
                            <button
                              type="button"
                              className="btn btn-sm btn-primary d-inline-flex align-items-center gap-1"
                              onClick={() => agregarProductoAlBorrador(prod, 1, "caja")}
                            >
                              <Plus size={14} /> Caja x{prod.cantidad_caja}
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {manualSearch.trim().length >= 2 && manualSearchResults.length === 0 && !loadingCatalog && (
                <div
                  className="dropdown-menu show w-100 position-absolute shadow mt-1 p-3 text-center text-secondary small"
                  style={{ zIndex: 1070 }}
                >
                  No se encontraron productos activos que coincidan con "<strong>{manualSearch}</strong>".
                </div>
              )}
            </div>
          </div>

          {/* PASO 3: Vista Previa y Detalle del Pedido */}
          <div className="card p-3 border-0 shadow-sm" style={{ backgroundColor: "#f8fafc" }}>
            <div className="d-flex align-items-center justify-content-between mb-2">
              <strong className="text-dark d-flex align-items-center gap-2">
                <Package size={18} className="text-primary" /> Paso 3: Detalle del Pedido
              </strong>
              <span className="badge bg-light text-secondary border">
                {cartItems.length} {cartItems.length === 1 ? "línea" : "líneas"}
              </span>
            </div>

            {cartItems.length === 0 ? (
              <p className="text-secondary text-center py-4 mb-0">
                Aún no has agregado productos al pedido. Busca productos por nombre o código en el paso anterior para agregarlos manualmente.
              </p>
            ) : (
              <div className="table-responsive bg-white rounded border">
                <table className="table table-sm table-hover mb-0 align-middle">
                  <thead className="table-light small">
                    <tr>
                      <th>Código</th>
                      <th>Producto</th>
                      <th className="text-center">Empaque</th>
                      <th className="text-center" style={{ minWidth: "165px", width: "165px" }}>
                        Cantidad
                      </th>
                      <th className="text-end">Precio Unit.</th>
                      <th className="text-end">Subtotal</th>
                      <th style={{ width: "40px" }}></th>
                    </tr>
                  </thead>
                  <tbody>
                    {cartItems.map((item, idx) => {
                      const hasBox = Boolean(item.tiene_caja && Number(item.cantidad_caja) >= 1);
                      return (
                        <tr key={`${item.id}-${item.tipo_empaque}-${idx}`}>
                          <td className="small text-muted">{item.codigo}</td>
                          <td>
                            <strong
                              className="d-inline-block text-truncate align-middle"
                              style={{ maxWidth: "250px" }}
                              title={item.nombre}
                            >
                              {item.nombre}
                            </strong>
                            {item.afecto ? (
                              <span className="badge bg-primary ms-1" style={{ fontSize: "0.65rem" }}>
                                Afecto
                              </span>
                            ) : (
                              <span className="badge bg-secondary ms-1" style={{ fontSize: "0.65rem" }}>
                                Exento
                              </span>
                            )}
                          </td>
                          <td className="text-center">
                            {hasBox ? (
                              <select
                                className="form-select form-select-sm mx-auto"
                                style={{ width: "auto", minWidth: "105px" }}
                                value={item.tipo_empaque}
                                onChange={(e) => cambiarEmpaqueLinea(idx, e.target.value)}
                                aria-label={`Empaque para ${item.nombre}`}
                              >
                                <option value="unidad">Unidad</option>
                                <option value="caja">Caja x{item.cantidad_caja}</option>
                              </select>
                            ) : (
                              <span className="badge bg-light text-dark border">Unidad</span>
                            )}
                          </td>
                          <td>
                            <div className="d-flex align-items-center justify-content-center gap-1">
                              <button
                                type="button"
                                className="btn btn-sm btn-outline-secondary p-1 flex-shrink-0"
                                style={{ width: "28px", height: "28px", lineHeight: 1 }}
                                onClick={() => modificarCantidad(idx, -1)}
                                aria-label="Disminuir cantidad"
                              >
                                <Minus size={12} />
                              </button>
                              <input
                                type="number"
                                min="1"
                                step="1"
                                inputMode="numeric"
                                className="form-control form-control-sm text-center fw-bold no-number-spinners qty-stepper-input"
                                style={{
                                  width: `${Math.max(5, String(item.cantidad ?? "").length + 2)}ch`,
                                  minWidth: "74px",
                                  maxWidth: "115px",
                                  height: "28px",
                                }}
                                value={item.cantidad}
                                onFocus={(e) => e.target.select()}
                                onChange={(e) => actualizarCantidadExacta(idx, e.target.value)}
                                aria-label={`Cantidad de ${item.nombre}`}
                              />
                              <button
                                type="button"
                                className="btn btn-sm btn-outline-secondary p-1 flex-shrink-0"
                                style={{ width: "28px", height: "28px", lineHeight: 1 }}
                                onClick={() => modificarCantidad(idx, 1)}
                                aria-label="Aumentar cantidad"
                              >
                                <Plus size={12} />
                              </button>
                            </div>
                          </td>
                          <td className="text-end">{money.format(item.precio_unitario)}</td>
                          <td className="text-end fw-bold text-success">
                            {money.format(item.subtotal)}
                          </td>
                          <td className="text-center">
                            <button
                              type="button"
                              className="btn btn-sm text-danger p-0"
                              onClick={() => eliminarLinea(idx)}
                              title="Eliminar producto"
                              aria-label={`Eliminar ${item.nombre}`}
                            >
                              <Trash2 size={16} />
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            {/* Resumen de Totales */}
            {cartItems.length > 0 && (
              <div className="d-flex justify-content-end align-items-end mt-3">
                <div className="p-3 bg-white rounded border shadow-sm" style={{ minWidth: "260px" }}>
                  <div className="d-flex justify-content-between small text-secondary mb-1">
                    <span>Subtotal Afecto:</span>
                    <span>{money.format(totales.afecto)}</span>
                  </div>
                  <div className="d-flex justify-content-between small text-secondary mb-2">
                    <span>Subtotal Exento:</span>
                    <span>{money.format(totales.exento)}</span>
                  </div>
                  <div className="d-flex justify-content-between border-top pt-2">
                    <strong className="fs-6">Total Pedido:</strong>
                    <strong className="fs-5 text-success">{money.format(totales.total)}</strong>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Footer Modal */}
        <footer className="d-flex justify-content-between align-items-center pt-3 border-top">
          <button
            type="button"
            className="btn btn-light"
            onClick={onClose}
            disabled={isSubmitting}
          >
            Cancelar
          </button>

          <button
            type="button"
            className="btn btn-primary btn-lg d-flex align-items-center gap-2"
            disabled={
              isSubmitting ||
              !selectedCustomer ||
              !selectedAddressId ||
              cartItems.length === 0
            }
            onClick={ejecutarEmisionPedido}
          >
            {isSubmitting ? (
              <>
                <RotateCcw size={18} className="animate-spin" />
                Emitiendo a Defontana...
              </>
            ) : (
              <>
                <CheckCircle2 size={18} />
                Confirmar y Emitir Pedido ({money.format(totales.total)})
              </>
            )}
          </button>
        </footer>
      </div>
    </div>
  );
}
