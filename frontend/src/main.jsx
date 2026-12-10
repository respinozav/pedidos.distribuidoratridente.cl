import React, { Component, StrictMode, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Activity, AlertCircle, Bell, Bot, Boxes, Briefcase, Calculator, Check, CheckCircle2, ChevronDown, ChevronRight, ClipboardList, Clock, Database, DollarSign, Eye, FileText, FolderTree, HelpCircle, KeyRound, LayoutDashboard, LogOut, Mail, MapPin, Megaphone, Menu, Mic, MicOff, Minus, Package, Pencil, Plus, RotateCcw, Save, Search, Send, Settings, ShoppingBag, SlidersHorizontal, Sparkles, Ticket, Trash2, TrendingUp, User, Users, Video, X } from "lucide-react";
import "bootstrap/dist/css/bootstrap.min.css";
import "./styles.css";
import Swal from "sweetalert2";
import { api, clearSessionStorage, getStoredAdminProfile, getStoredSession, saveAdminProfileStorage, saveSessionStorage, setAdminToken, setCustomerToken } from "./services/api";
import SystemSettings from "./pages/admin/SystemSettings";
import CommercialSettings from "./pages/admin/CommercialSettings";
import NotificationLogs from "./pages/admin/NotificationLogs";
import SessionLogs from "./pages/admin/SessionLogs";
import CamilaLogs from "./pages/admin/CamilaLogs";
import DefontanaLogs from "./pages/admin/DefontanaLogs";
import PublicidadManager from "./pages/admin/PublicidadManager";
import CotizadorManager from "./pages/admin/CotizadorManager";
import TicketeraManager from "./pages/admin/TicketeraManager";
import AdminAccount from "./pages/admin/AdminAccount";
import PromoBannerCarousel from "./components/PromoBannerCarousel";
import ProductImageLightbox from "./components/ProductImageLightbox";
import StockAlertBell from "./components/admin/StockAlertBell";
import PublicPublicidades from "./pages/public/PublicPublicidades";
import VendedorVentasRealizadas from "./pages/admin/VendedorVentasRealizadas";
import AdminVentasManager from "./pages/admin/AdminVentasManager";
import AdminCarteraManager from "./pages/admin/AdminCarteraManager";
import AgenteTridenteIA from "./pages/admin/AgenteTridenteIA";
import FaqTutorials from "./components/FaqTutorials";
import ModalCrearPedidoVoz from "./components/admin/ModalCrearPedidoVoz";
import { useSessionInactivity } from "./hooks/useSessionInactivity";
import LoadingScreen from "./components/LoadingScreen";
import ViewLoading from "./components/ViewLoading";
import { loadingService } from "./services/loadingService";
import { attachCustomerRutValidator } from "./utils/formatters";


const money = new Intl.NumberFormat("es-CL", { style: "currency", currency: "CLP" });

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

function productImageSource(imageBase64) {
  if (!imageBase64) return null;
  return imageBase64.startsWith("http") ? imageBase64 : `data:image/jpeg;base64,${imageBase64}`;
}

function BrandMark({ className = "" }) {
  return (
    <span className={`brand-mark ${className}`} aria-label="Distribuidora Tridente">
      <img src="/logo_tridente.png" alt="Distribuidora Tridente" />
    </span>
  );
}

function ResetPasswordView({ token, onCompleted, onCancel }) {
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    if (password.length < 8) {
      setError("La nueva contraseña debe tener al menos 8 caracteres.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Las contraseñas no coinciden.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const { data } = await api.post("/clientes/recuperar-clave/restablecer", {
        token,
        nueva_contrasena: password,
      });
      await Swal.fire({
        icon: "success",
        title: "¡Contraseña actualizada!",
        text: data.message || "Tu contraseña fue actualizada correctamente. Ya puedes iniciar sesión con tu nueva contraseña.",
        confirmButtonText: "Iniciar sesión",
        confirmButtonColor: "#146cce",
      });
      onCompleted();
    } catch (reqError) {
      const detail = reqError.response?.data?.detail;
      const status = reqError.response?.status;
      if (status === 404 || detail === "Not Found") {
        setError("El servicio no se encuentra disponible momentáneamente. Por favor, reintenta en unos instantes.");
      } else {
        setError(detail ?? "No fue posible restablecer la contraseña. El enlace puede haber caducado.");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="access-shell">
      <section className="access-brand">
        <div className="access-brand-content">
          <h1>Pedidos simples.<br />Despachos claros.</h1>
          <p>Haz tu pedido y revisa su estado desde un solo lugar.</p>
        </div>
        <div className="access-brand-footer">
          <small>
            Aplicación desarrollada por{" "}
            <a href="https://raevsi.cl/" target="_blank" rel="noopener noreferrer">
              <strong>RAEV Soluciones Informática SpA</strong>
            </a>{" "}
            | Roderick Espinoza
          </small>
        </div>
      </section>

      <div className="access-form-container">
        <form className="access-form" onSubmit={handleSubmit}>
          <div className="access-form-heading">
            <BrandMark />
            <p className="eyebrow">PORTAL DE CLIENTES</p>
            <h2>Nueva contraseña</h2>
            <p className="access-subheading">
              Ingresa tu nueva contraseña para acceder a tu cuenta.
            </p>
          </div>

          <div className="access-fields">
            <label htmlFor="reset-new-password" className="form-label">Nueva contraseña</label>
            <input
              id="reset-new-password"
              className="form-control"
              type="password"
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Mínimo 8 caracteres"
              required
              autoFocus
            />

            <label htmlFor="reset-confirm-password" className="form-label mt-3">Confirmar nueva contraseña</label>
            <input
              id="reset-confirm-password"
              className="form-control"
              type="password"
              minLength={8}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Repite la nueva contraseña"
              required
            />
          </div>

          <div className="access-error-slot">
            {error && <p className="text-danger m-0">{error}</p>}
          </div>

          <button className="btn btn-primary btn-lg w-100 mt-2" disabled={loading}>
            {loading ? "Guardando contraseña..." : "Restablecer contraseña"}
          </button>

          <div className="text-center mt-3">
            <button
              type="button"
              className="btn btn-link text-decoration-none text-secondary"
              style={{ fontSize: "0.85rem" }}
              onClick={onCancel}
            >
              ← Cancelar y volver al inicio
            </button>
          </div>
        </form>

        <footer className="access-mobile-footer">
          <small>
            Aplicación desarrollada por{" "}
            <a href="https://raevsi.cl/" target="_blank" rel="noopener noreferrer">
              <strong>RAEV Soluciones Informática SpA</strong>
            </a>{" "}
            | Roderick Espinoza
          </small>
        </footer>
      </div>
    </main>
  );
}

function Access({ onCustomerLogin, onAdminLogin }) {
  const [customerAccess, setCustomerAccess] = useState(true);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const [forgotPasswordView, setForgotPasswordView] = useState(false);
  const [forgotEmail, setForgotEmail] = useState("");
  const [forgotLoading, setForgotLoading] = useState(false);
  const [forgotError, setForgotError] = useState("");
  const [forgotSent, setForgotSent] = useState(false);

  async function handleRequestPasswordReset(event) {
    event.preventDefault();
    setForgotLoading(true);
    setForgotError("");
    try {
      const { data } = await api.post("/clientes/recuperar-clave/solicitar", { correo: forgotEmail });
      setForgotSent(true);
      Swal.fire({
        icon: "info",
        title: "Correo enviado",
        text: data.message || "Si tu correo se encuentra registrado, recibirás un enlace válido por 15 minutos. Revisa también tu carpeta de spam.",
        confirmButtonText: "Entendido",
        confirmButtonColor: "#146cce",
      });
    } catch (reqError) {
      const detail = reqError.response?.data?.detail;
      const status = reqError.response?.status;
      if (status === 404 || detail === "Not Found") {
        setForgotError("El servicio de recuperación se está actualizando en el servidor. Por favor, reintenta en unos instantes.");
      } else {
        setForgotError(detail ?? "No fue posible procesar la solicitud.");
      }
    } finally {
      setForgotLoading(false);
    }
  }

  async function submit(event) {
    event.preventDefault();
    setLoading(true);
    loadingService.show("Iniciando sesión...");
    setError("");
    try {
      if (customerAccess) {
        const { data } = await api.post("/clientes/login", { correo: email, password });
        setCustomerToken(data.access_token);
        const profile = await api.get("/cliente/perfil");
        saveSessionStorage(data.access_token, "customer", profile.data);
        onCustomerLogin(profile.data);
      } else {
        const { data } = await api.post("/login", { correo: email, password });
        setAdminToken(data.access_token);
        saveSessionStorage(data.access_token, "admin");
        try {
          const profileRes = await api.get("/admin/perfil");
          saveAdminProfileStorage(profileRes.data);
        } catch {}
        delete window.__vendedorDefaultSection;
        delete window.__openVendedorGenerarVentaModal;
        onAdminLogin();
      }
    } catch (err) {
      const serverDetail = err?.response?.data?.detail;
      const status = err?.response?.status;
      if (status === 500) {
        setError("Error en el servidor al autenticar (500).");
      } else if (serverDetail && serverDetail !== "Credenciales invalidas") {
        setError(serverDetail);
      } else {
        setError("Correo o contraseña incorrectos.");
      }
    } finally {
      setLoading(false);
      loadingService.hide();
    }
  }

  if (forgotPasswordView) {
    return (
      <main className="access-shell">
        <section className="access-brand">
          <div className="access-brand-content">
            <h1>Pedidos simples.<br />Despachos claros.</h1>
            <p>Haz tu pedido y revisa su estado desde un solo lugar.</p>
          </div>
          <div className="access-brand-footer">
            <small>
              Aplicación desarrollada por{" "}
              <a href="https://raevsi.cl/" target="_blank" rel="noopener noreferrer">
                <strong>RAEV Soluciones Informática SpA</strong>
              </a>{" "}
              | Roderick Espinoza
            </small>
          </div>
        </section>

        <div className="access-form-container">
          <form className="access-form" onSubmit={handleRequestPasswordReset}>
            <div className="access-form-heading">
              <BrandMark />

              <p className="eyebrow">PORTAL DE CLIENTES</p>
              <h2>Recuperar contraseña</h2>
              <p className="access-subheading">
                Ingresa tu correo y te enviaremos un enlace seguro para restablecerla.
              </p>
            </div>

            {forgotSent ? (
              <div className="text-center py-2">
                <div className="alert alert-info text-start mb-3" style={{ fontSize: "0.86rem", lineHeight: 1.5 }}>
                  <strong>¡Enlace solicitado!</strong> Si tu correo está registrado en el portal de clientes, recibirás un mensaje con las instrucciones. El enlace será válido por <strong>15 minutos</strong>.
                  <br /><br />
                  <small className="text-muted d-block">Revisa también tu carpeta de spam o correo no deseado.</small>
                </div>
                <button
                  type="button"
                  className="btn btn-primary w-100"
                  onClick={() => {
                    setForgotPasswordView(false);
                    setForgotSent(false);
                    setEmail(forgotEmail);
                  }}
                >
                  Volver a iniciar sesión
                </button>
              </div>
            ) : (
              <>
                <div className="access-fields">
                  <label htmlFor="forgot-email" className="form-label">Correo electrónico</label>
                  <input
                    id="forgot-email"
                    className="form-control"
                    type="email"
                    value={forgotEmail}
                    onChange={(event) => setForgotEmail(event.target.value)}
                    placeholder="ejemplo@cliente.cl"
                    required
                    autoFocus
                  />
                </div>

                <div className="access-error-slot">
                  {forgotError && <p className="text-danger m-0">{forgotError}</p>}
                </div>

                <button className="btn btn-primary btn-lg w-100 mt-2" disabled={forgotLoading}>
                  {forgotLoading ? "Enviando enlace..." : "Enviar enlace de recuperación"}
                </button>

                <div className="text-center mt-3">
                  <button
                    type="button"
                    className="btn btn-link text-decoration-none text-secondary"
                    style={{ fontSize: "0.85rem" }}
                    onClick={() => {
                      setForgotPasswordView(false);
                      setForgotError("");
                    }}
                  >
                    ← Volver a iniciar sesión
                  </button>
                </div>
              </>
            )}
          </form>

          <footer className="access-mobile-footer">
            <small>
              Aplicación desarrollada por{" "}
              <a href="https://raevsi.cl/" target="_blank" rel="noopener noreferrer">
                <strong>RAEV Soluciones Informática SpA</strong>
              </a>{" "}
              | Roderick Espinoza
            </small>
          </footer>
        </div>
      </main>
    );
  }

  return (
    <main className="access-shell">
      <section className="access-brand">
        <div className="access-brand-content">
          <h1>Pedidos simples.<br />Despachos claros.</h1>
          <p>Haz tu pedido y revisa su estado desde un solo lugar.</p>
        </div>
        <div className="access-brand-footer">
          <small>
            Aplicación desarrollada por{" "}
            <a href="https://raevsi.cl/" target="_blank" rel="noopener noreferrer">
              <strong>RAEV Soluciones Informática SpA</strong>
            </a>{" "}
            | Roderick Espinoza
          </small>
        </div>
      </section>

      <div className="access-form-container">
        <form className="access-form" onSubmit={submit}>
          <div className="access-form-heading">
            <BrandMark />

            <p className="eyebrow">{customerAccess ? "PORTAL DE CLIENTES" : "ADMINISTRACIÓN"}</p>
            <h2>{customerAccess ? "Realiza tu pedido" : "Panel Administrativo"}</h2>
            <p className="access-subheading">
              {customerAccess
                ? "Ingresa con tu correo electrónico y contraseña."
                : "Ingresa con tus credenciales de administración."}
            </p>

            <div className="access-tabs" role="tablist" aria-label="Modo de acceso">
              <button
                type="button"
                role="tab"
                aria-selected={customerAccess}
                className={`access-tab ${customerAccess ? "active" : ""}`}
                onClick={() => { setCustomerAccess(true); setError(""); }}
              >
                <Users size={18} />
                <span>Acceso Cliente</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={!customerAccess}
                className={`access-tab ${!customerAccess ? "active" : ""}`}
                onClick={() => { setCustomerAccess(false); setError(""); }}
              >
                <Settings size={18} />
                <span>Administración</span>
              </button>
            </div>
          </div>

          <div className="access-fields">
            <label htmlFor="access-email" className="form-label">Correo electrónico</label>
            <input
              id="access-email"
              className="form-control"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="Correo Electrónico"
              required
            />

            <label htmlFor="access-password" className="form-label mt-3">Contraseña</label>
            <input
              id="access-password"
              className="form-control"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />

            {customerAccess && (
              <div className="d-flex justify-content-end mt-1">
                <button
                  type="button"
                  className="btn btn-link p-0 text-decoration-none"
                  style={{ fontSize: "0.82rem", color: "var(--blue)" }}
                  onClick={() => {
                    setForgotPasswordView(true);
                    setForgotEmail(email);
                    setForgotError("");
                    setForgotSent(false);
                  }}
                >
                  ¿Olvidaste tu contraseña?
                </button>
              </div>
            )}
          </div>

          <div className="access-error-slot">
            {error && <p className="text-danger m-0">{error}</p>}
          </div>

          <button className="btn btn-primary btn-lg w-100 mt-2" disabled={loading}>
            {loading ? "Ingresando..." : "Ingresar"}
          </button>
        </form>

        <footer className="access-mobile-footer">
          <small>
            Aplicación desarrollada por{" "}
            <a href="https://raevsi.cl/" target="_blank" rel="noopener noreferrer">
              <strong>RAEV Soluciones Informática SpA</strong>
            </a>{" "}
            | Roderick Espinoza
          </small>
        </footer>
      </div>
    </main>
  );
}

function AdminAccess({ onLogin, onCustomerAccess }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setLoading(true);
    loadingService.show("Iniciando sesión...");
    setError("");
    try {
      const { data } = await api.post("/login", { correo: email, password });
      setAdminToken(data.access_token);
      saveSessionStorage(data.access_token, "admin");
      try {
        const profileRes = await api.get("/admin/perfil");
        saveAdminProfileStorage(profileRes.data);
      } catch {}
      delete window.__vendedorDefaultSection;
      delete window.__openVendedorGenerarVentaModal;
      onLogin();
    } catch {
      setError("Correo o contraseña incorrectos.");
    } finally {
      setLoading(false);
      loadingService.hide();
    }
  }

  return (
    <main className="access-shell">
      <section className="access-brand">
        <div className="access-brand-content">
          <h1>Pedidos simples.<br />Despachos claros.</h1>
          <p>Haz tu pedido y revisa su estado desde un solo lugar.</p>
        </div>
        <div className="access-brand-footer">
          <small>
            Aplicación desarrollada por{" "}
            <a href="https://raevsi.cl/" target="_blank" rel="noopener noreferrer">
              <strong>RAEV Soluciones Informática SpA</strong>
            </a>{" "}
            | Roderick Espinoza
          </small>
        </div>
      </section>

      <div className="access-form-container">
        <form className="access-form" onSubmit={submit}>
          <div className="access-form-heading">
            <BrandMark />

            <p className="eyebrow">ADMINISTRACIÓN</p>
            <h2>Panel Administrativo</h2>
            <p className="access-subheading">Ingresa con tus credenciales de administración.</p>

            <div className="access-tabs" role="tablist" aria-label="Modo de acceso">
              <button
                type="button"
                role="tab"
                aria-selected={false}
                className="access-tab"
                onClick={onCustomerAccess}
              >
                <Users size={18} />
                <span>Acceso Cliente</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={true}
                className="access-tab active"
              >
                <Settings size={18} />
                <span>Administración</span>
              </button>
            </div>
          </div>

          <div className="access-fields">
            <label htmlFor="admin-email" className="form-label">Correo electrónico</label>
            <input
              id="admin-email"
              className="form-control"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="Correo Electrónico"
              required
            />

            <label htmlFor="admin-password" className="form-label mt-3">Contraseña</label>
            <input
              id="admin-password"
              className="form-control"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </div>

          <div className="access-error-slot">
            {error && <p className="text-danger m-0">{error}</p>}
          </div>

          <button className="btn btn-primary btn-lg w-100 mt-2" disabled={loading}>
            {loading ? "Ingresando..." : "Ingresar"}
          </button>
        </form>

        <footer className="access-mobile-footer">
          <small>
            Aplicación desarrollada por{" "}
            <a href="https://raevsi.cl/" target="_blank" rel="noopener noreferrer">
              <strong>RAEV Soluciones Informática SpA</strong>
            </a>{" "}
            | Roderick Espinoza
          </small>
        </footer>
      </div>
    </main>
  );
}

function ProductManagerLegacy({ categories }) {
  const emptyProduct = { categoria_id: "", codigo: "", nombre: "", precio: "", cantidad: "0", imagen_url: "", activo: true, afecto: false, tiene_caja: false, cantidad_caja: "", precio_caja: "", notificar_stock: false, stock_notificacion: "" };
  const [products, setProducts] = useState([]);
  const [form, setForm] = useState(emptyProduct);
  const [editingProduct, setEditingProduct] = useState(null);
const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  async function loadProducts(silent = false) {
    if (!silent) loadingService.show("Cargando....");
    try {
      const { data } = await api.get("/admin/productos");
      setProducts(data);
    } catch {
      setError("No fue posible cargar los productos.");
    } finally {
      setLoading(false);
      if (!silent) loadingService.hide();
    }
  }

  useEffect(() => {
    loadProducts();
    const handleProductsUpdated = () => loadProducts(true);
    window.addEventListener("products-updated", handleProductsUpdated);
    return () => window.removeEventListener("products-updated", handleProductsUpdated);
  }, []);

  function setField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function attachImage(event) {
    const [file] = event.target.files;
    if (!file) return;
    if (file.type !== "image/jpeg" || !/\.jpe?g$/i.test(file.name)) {
      setError("Adjunta solo una imagen JPG.");
      event.target.value = "";
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("La imagen JPG no puede superar 5 MB.");
      event.target.value = "";
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      setField("imagen_url", String(reader.result).split(",")[1]);
      setError("");
    };
    reader.readAsDataURL(file);
  }

  function openCreate() {
    setEditingProduct(null);
    setForm({ ...emptyProduct, categoria_id: categories.find((category) => category.activo)?.id ?? "" });
    setError("");
  }

  function openEdit(product) {
    setEditingProduct(product);
    setForm({ ...product, precio: String(product.precio), cantidad: String(product.cantidad), imagen_url: product.imagen_url ?? "", afecto: product.afecto ?? false, tiene_caja: product.tiene_caja ?? false, cantidad_caja: product.cantidad_caja != null ? String(product.cantidad_caja) : "", precio_caja: product.precio_caja != null ? String(product.precio_caja) : "", notificar_stock: product.notificar_stock ?? false, stock_notificacion: product.stock_notificacion != null ? String(product.stock_notificacion) : "" });
    setError("");
  }

  async function saveProduct(event) {
    event.preventDefault();
    if (!form.categoria_id) {
      setError("Selecciona una categoría para el producto.");
      return;
    }
    if (form.tiene_caja && (!form.cantidad_caja || Number(form.cantidad_caja) <= 0)) {
      setError("Indica una cantidad válida de unidades por caja (mayor a 0).");
      return;
    }
    if (form.tiene_caja && form.precio_caja && Number(form.precio_caja) <= 0) {
      setError("Indica un precio por caja válido (mayor a 0).");
      return;
    }
    if (form.notificar_stock) {
      const notifVal = Number(form.stock_notificacion);
      if (!form.stock_notificacion || isNaN(notifVal) || notifVal < 1) {
        setError("Para notificar stock, debes indicar un número de stock igual o mayor a 1.");
        return;
      }
    }
    setSaving(true);
    const payload = { ...form, codigo: editingProduct ? form.codigo : undefined, nombre: form.nombre.trim(), precio: Number(form.precio), cantidad: Number(form.cantidad), imagen_url: form.imagen_url || null, afecto: Boolean(form.afecto), tiene_caja: Boolean(form.tiene_caja), cantidad_caja: form.tiene_caja && form.cantidad_caja ? Number(form.cantidad_caja) : null, precio_caja: form.tiene_caja && form.precio_caja ? Number(form.precio_caja) : null, notificar_stock: Boolean(form.notificar_stock), stock_notificacion: form.notificar_stock && form.stock_notificacion ? Number(form.stock_notificacion) : null };
    try {
      if (editingProduct) {
        await api.put(`/productos/${editingProduct.id}`, payload);
        Swal.fire({
          icon: "success",
          title: "Producto actualizado",
          text: `El producto "${payload.nombre}" (${form.codigo}) se actualizó correctamente en la app y en Defontana ERP.`,
          timer: 3000,
          timerProgressBar: true,
          confirmButtonColor: "#1e3a8a",
        });
      } else {
        const { data: createdProduct } = await api.post("/productos", payload);
        Swal.fire({
          icon: "success",
          title: "Producto creado",
          text: `El producto "${createdProduct.nombre}" (${createdProduct.codigo}) fue registrado exitosamente con código oficial asignado por Defontana ERP.`,
          timer: 3500,
          timerProgressBar: true,
          confirmButtonColor: "#1e3a8a",
        });
      }
      setEditingProduct(null);
      setForm(emptyProduct);
      setError("");
      await loadProducts();
    } catch (err) {
      const errMsg = err?.response?.data?.detail || err?.message || "No fue posible guardar el producto. Revisa que el código no esté repetido.";
      setError(errMsg);
      Swal.fire({
        icon: "error",
        title: editingProduct ? "Error al actualizar producto" : "Error al crear producto",
        text: errMsg,
        confirmButtonText: "Entendido",
        confirmButtonColor: "#dc2626",
      });
    } finally {
      setSaving(false);
    }
  }

  const categoryName = (id) => categories.find((category) => category.id === id)?.nombre ?? "Sin categoría";
  return <><header className="admin-topbar"><div className="topbar-title"><p className="eyebrow mb-1">CATALOGO</p><h1>Productos</h1></div><div className="topbar-actions"><span className="topbar-date d-none d-sm-inline">Gestión de inventario</span><button className="btn btn-primary" onClick={openCreate}><Plus size={18} />Nuevo producto</button><StockAlertBell /></div></header><div className="admin-content"><section className="admin-summary"><div><p className="eyebrow">INVENTARIO</p><h2>Controla tu Productos</h2><p>Gestiona precios, disponibilidad y stock para los pedidos de clientes.</p></div><div className="summary-metric"><span>{products.length}</span><small>Productos registrados</small></div></section><section className="content-panel"><div className="panel-heading"><div><h2>Listado de productos</h2><p>Productos activos e inactivos del catálogo.</p></div><span className="panel-count">{products.length} registros</span></div>{error && <div className="alert alert-danger mt-3 mb-0">{error}</div>}{loading ? <p className="mt-4 text-secondary">Cargando productos...</p> : <div className="product-table mt-4"><div className="product-table-head"><span>Producto</span><span className="d-none d-md-block">Categoría</span><span>Precio</span><span>Stock</span><span>Notif. Stock</span><span>IVA</span><span>Estado</span><span>Acciones</span></div>{products.length ? products.map((product) => <div className="product-row" key={product.id}><div className="product-name"><span className="product-thumb">{product.imagen_url ? <img src={product.imagen_url} alt="" /> : <Package size={18} />}</span><div><strong>{product.nombre}</strong><small>{product.codigo}{product.tiene_caja && product.cantidad_caja ? ` · Caja x${product.cantidad_caja}` : ""}</small></div></div><span className="d-none d-md-block product-category">{categoryName(product.categoria_id)}</span><strong>{money.format(product.precio)}</strong><span>{product.cantidad}</span><span>{product.notificar_stock ? <span className="status-active" title={`Notificar stock <= ${product.stock_notificacion}`}>Sí ({product.stock_notificacion})</span> : <span className="status-inactive">No</span>}</span><span className={product.afecto ? "status-active" : "status-inactive"}>{product.afecto ? "Afecto" : "Exento"}</span><span className={product.activo ? "status-active" : "status-inactive"}>{product.activo ? "Activo" : "Inactivo"}</span><button className="icon-button category-edit" onClick={() => openEdit(product)} aria-label={`Editar ${product.nombre}`}><Pencil size={16} /></button></div>) : <p className="text-secondary p-4 mb-0">Aún no hay productos. Agrega el primero para comenzar.</p>}</div>}</section></div>{(editingProduct || form.categoria_id) && <div className="modal-backdrop-custom" role="presentation"><form className="category-modal product-modal" onSubmit={saveProduct} role="dialog" aria-modal="true" aria-labelledby="product-form-title"><header><div><p className="eyebrow">CATALOGO</p><h2 id="product-form-title">{editingProduct ? "Editar producto" : "Nuevo producto"}</h2></div><button type="button" className="icon-button" onClick={() => { setEditingProduct(null); setForm(emptyProduct); }} aria-label="Cerrar formulario"><X size={19} /></button></header><div className="modal-body-custom"><div className="product-form-grid"><div className="product-form-wide"><label htmlFor="product-category" className="form-label">Categoría</label><select id="product-category" className="form-select" value={form.categoria_id} onChange={(event) => setField("categoria_id", event.target.value)} required><option value="">Selecciona una categoría</option>{categories.filter((category) => category.activo || category.id === form.categoria_id).map((category) => <option key={category.id} value={category.id}>{category.nombre}</option>)}</select></div><div><label htmlFor="product-code" className="form-label">Código</label><input id="product-code" className="form-control" value={editingProduct ? form.codigo : ""} placeholder="Asignado automáticamente por Defontana" readOnly disabled style={{ backgroundColor: "#f1f5f9", cursor: "not-allowed", color: "#64748b" }} /><small className="form-text text-muted">{editingProduct ? "El código es gobernado por Defontana ERP." : "Defontana ERP asignará el código oficial automáticamente al guardar."}</small></div><div><label htmlFor="product-stock" className="form-label">Stock</label><input id="product-stock" className="form-control" type="number" step="1" value={form.cantidad} onChange={(event) => setField("cantidad", event.target.value)} required /></div><div className="product-form-wide"><label htmlFor="product-name" className="form-label">Nombre</label><input id="product-name" className="form-control" value={form.nombre} onChange={(event) => setField("nombre", event.target.value)} maxLength="180" required autoFocus /></div><div><label htmlFor="product-price" className="form-label">Precio base</label><input id="product-price" className="form-control" type="number" min="1" step="1" value={form.precio} onChange={(event) => setField("precio", event.target.value)} required /></div><div><label htmlFor="product-image" className="form-label">URL imagen</label><input id="product-image" className="form-control" type="url" placeholder="https://..." value={form.imagen_url} onChange={(event) => setField("imagen_url", event.target.value)} /></div></div><div className="status-toggle"><div><strong>¿Tiene caja?</strong><small>{form.tiene_caja ? "El producto se comercializa o empaqueta por caja." : "El producto se comercializa por unidad individual."}</small></div><label className="switch"><input type="checkbox" checked={form.tiene_caja} onChange={(event) => setField("tiene_caja", event.target.checked)} /><span /></label></div>{form.tiene_caja && <div className="product-form-grid mt-2"><div><label htmlFor="product-box-qty" className="form-label">Cantidad por caja (unidades)</label><input id="product-box-qty" className="form-control" type="number" min="1" placeholder="Ej: 12, 24, 50..." value={form.cantidad_caja} onChange={(event) => setField("cantidad_caja", event.target.value)} required={form.tiene_caja} /></div><div><label htmlFor="product-box-price" className="form-label">Precio por caja</label><input id="product-box-price" className="form-control" type="number" min="1" step="1" placeholder="Ej: 15000" value={form.precio_caja} onChange={(event) => setField("precio_caja", event.target.value)} /></div></div>}<div className="status-toggle"><div><strong>¿Notificar stock?</strong><small>{form.notificar_stock ? "Notificación activada (Sí)." : "No notificar stock (No)."}</small></div><label className="switch"><input type="checkbox" checked={form.notificar_stock} onChange={(event) => { const checked = event.target.checked; setField("notificar_stock", checked); if (!checked) setField("stock_notificacion", ""); }} /><span /></label></div>{form.notificar_stock && <div className="product-form-grid mt-2"><div className="product-form-wide"><label htmlFor="product-stock-notif-legacy" className="form-label">Número de stock para notificación (debe ser igual o mayor a 1)</label><input id="product-stock-notif-legacy" className="form-control" type="number" min="1" step="1" placeholder="Ej: 5, 10..." value={form.stock_notificacion} onChange={(event) => setField("stock_notificacion", event.target.value)} required={form.notificar_stock} /><small className="form-text">Indica el nivel de stock para notificación (debe ser igual o mayor a 1).</small></div></div>}<div className="status-toggle"><div><strong>Producto disponible</strong><small>Los productos inactivos no aparecen a los clientes.</small></div><label className="switch"><input type="checkbox" checked={form.activo} onChange={(event) => setField("activo", event.target.checked)} /><span /></label></div><div className="status-toggle"><div><strong>{form.afecto ? "Producto Afecto a IVA" : "Producto Exento de IVA"}</strong><small>{form.afecto ? "Marcado como afecto a impuestos (afecto = true)." : "Marcado como exento de impuestos (afecto = false)."}</small></div><label className="switch"><input type="checkbox" checked={form.afecto} onChange={(event) => setField("afecto", event.target.checked)} /><span /></label></div></div><footer><button type="button" className="btn btn-light" onClick={() => { setEditingProduct(null); setForm(emptyProduct); }}>Cancelar</button><button className="btn btn-primary" disabled={saving}>{saving ? "Guardando..." : <><Save size={17} />Guardar producto</>}</button></footer></form></div>}</>;
}

function ProductManager({ categories }) {
  const blankProduct = { categoria_id: "", codigo: "", nombre: "", precio: "", cantidad: "0", imagen_url: "", activo: true, afecto: false, tiene_caja: false, cantidad_caja: "", precio_caja: "", notificar_stock: false, stock_notificacion: "" };
  const [products, setProducts] = useState([]);
  const [totalProducts, setTotalProducts] = useState(0);
  const [selectedCategory, setSelectedCategory] = useState("");
  const [productSearch, setProductSearch] = useState("");
  const [stockThreshold, setStockThreshold] = useState("");
  const [page, setPage] = useState(1);
  const [product, setProduct] = useState(null);
  const [form, setForm] = useState(blankProduct);
const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [originalImage, setOriginalImage] = useState(null);
  const [improvedImage, setImprovedImage] = useState(null);
  const [selectedImageVersion, setSelectedImageVersion] = useState("improved");
  const [enhancingImage, setEnhancingImage] = useState(false);
  const [imageEnhanceError, setImageEnhanceError] = useState("");
  const [lightboxProduct, setLightboxProduct] = useState(null);

  const imageSource = (value) => value ? (value.startsWith("http") || value.startsWith("data:") ? value : `data:image/jpeg;base64,${value}`) : null;
  const categoryName = (id) => categories.find((category) => category.id === id)?.nombre ?? "Sin categoría";

  async function loadProducts() {
    setLoading(true);
    try {
      const { data } = await api.get("/admin/productos", { params: { category_id: selectedCategory || undefined, search: productSearch.trim() || undefined, stock_lt: stockThreshold === "" ? undefined : Number(stockThreshold), page, page_size: 10 } });
      setProducts(data.items);
      setTotalProducts(data.total);
    } catch {
      setError("No fue posible cargar los productos.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const timer = setTimeout(loadProducts, 200);
    return () => clearTimeout(timer);
  }, [selectedCategory, productSearch, stockThreshold, page]);

  const downloadFullCatalog = () => {
    Swal.fire({
      title: "Generando full catálogo...",
      html: '<div style="background:#e5e9f0;border-radius:999px;height:10px;overflow:hidden;margin-top:6px"><div id="catalog-progress-bar" style="background:#146cce;height:100%;width:0%;transition:width .15s"></div></div><p id="catalog-progress-text" style="margin:10px 0 0;font-weight:700;color:#146cce">0%</p>',
      allowOutsideClick: false,
      allowEscapeKey: false,
      showConfirmButton: false,
      animation: false,
    });
    api
      .get("/admin/catalogo/pdf", {
        responseType: "blob",
        onDownloadProgress: (event) => {
          const percent = event.total ? Math.round((event.loaded / event.total) * 100) : 0;
          const bar = document.getElementById("catalog-progress-bar");
          const text = document.getElementById("catalog-progress-text");
          if (bar) bar.style.width = `${percent}%`;
          if (text) text.textContent = `${percent}%`;
        },
      })
      .then(({ data }) => {
        const objectUrl = URL.createObjectURL(data);
        const link = document.createElement("a");
        link.href = objectUrl;
        link.download = `full-catalogo-tridente-${new Date().toISOString().slice(0, 10)}.pdf`;
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(objectUrl), 1500);
        Swal.close();
      })
      .catch(() => {
        Swal.fire({ icon: "error", title: "No fue posible generar el catálogo", text: "Intenta nuevamente en unos minutos." });
      });
  };

  useEffect(() => {
    const table = document.querySelector(".product-table");
    if (!table) return undefined;
    const filters = document.createElement("div");
    filters.className = "product-filters mt-4";
    const categorySelect = document.createElement("select");
    categorySelect.className = "form-select";
    categorySelect.setAttribute("aria-label", "Filtrar por categoría");
    categorySelect.append(new Option("Todas las categorías", ""));
    categories.forEach((category) => categorySelect.append(new Option(category.nombre, category.id)));
    const searchField = document.createElement("div");
    searchField.className = "product-search";
    const searchInput = document.createElement("input");
    searchInput.className = "form-control";
    searchInput.placeholder = "Buscar por producto o código";
    searchInput.setAttribute("aria-label", "Buscar por producto o código");
    searchField.append(searchInput);
    const stockField = document.createElement("div");
    stockField.className = "product-stock-filter";
    const stockLabel = document.createElement("label");
    stockLabel.htmlFor = "product-stock-threshold";
    stockLabel.textContent = "Stock <";
    const stockInput = document.createElement("input");
    stockInput.id = "product-stock-threshold";
    stockInput.className = "form-control";
    stockInput.type = "number";
    stockInput.placeholder = "Sin límite";
    stockInput.setAttribute("aria-label", "Filtrar productos con stock menor a");
    stockField.append(stockLabel, stockInput);
    const catalogBtn = document.createElement("button");
    catalogBtn.type = "button";
    catalogBtn.className = "btn btn-outline-primary btn-full-catalog";
    catalogBtn.setAttribute("aria-label", "Descargar Full Catálogo en PDF");
    catalogBtn.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/></svg><span>Full Catálogo</span>';
    catalogBtn.addEventListener("click", downloadFullCatalog);
    filters.append(categorySelect, searchField, stockField, catalogBtn);
    table.before(filters);
    function filterProducts() {
      setSelectedCategory(categorySelect.value);
      setProductSearch(searchInput.value);
      setStockThreshold(stockInput.value);
      setPage(1);
    }
    categorySelect.addEventListener("change", filterProducts);
    searchInput.addEventListener("input", filterProducts);
    stockInput.addEventListener("input", filterProducts);
    return () => {
      categorySelect.removeEventListener("change", filterProducts);
      searchInput.removeEventListener("input", filterProducts);
      stockInput.removeEventListener("input", filterProducts);
      catalogBtn.removeEventListener("click", downloadFullCatalog);
      filters.remove();
    };
  }, [categories, loading]);

  useEffect(() => {
    document.querySelectorAll(".product-table .product-row").forEach((row) => {
      row.children[3]?.classList.toggle("stock-critical", Number(row.children[3]?.textContent) <= 0);
    });
  }, [products]);

  useEffect(() => {
    const table = document.querySelector(".product-table");
    if (!table || totalProducts <= 10) return undefined;
    const totalPages = Math.ceil(totalProducts / 10);
    const pager = document.createElement("nav");
    pager.className = "product-pagination";
    pager.setAttribute("aria-label", "Paginación de productos");
    const summary = document.createElement("small");
    summary.textContent = `Página ${page} de ${totalPages} · ${totalProducts} productos`;
    const previous = document.createElement("button");
    previous.className = "btn btn-outline-primary btn-sm";
    previous.type = "button";
    previous.textContent = "Anterior";
    previous.disabled = page === 1;
    const next = document.createElement("button");
    next.className = "btn btn-primary btn-sm";
    next.type = "button";
    next.textContent = "Siguiente";
    next.disabled = page === totalPages;
    const goPrevious = () => setPage((current) => Math.max(1, current - 1));
    const goNext = () => setPage((current) => Math.min(totalPages, current + 1));
    previous.addEventListener("click", goPrevious);
    next.addEventListener("click", goNext);
    pager.append(summary, previous, next);
    table.after(pager);
    return () => {
      previous.removeEventListener("click", goPrevious);
      next.removeEventListener("click", goNext);
      pager.remove();
    };
  }, [page, totalProducts]);

  function setField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function openProduct(current = null) {
    setProduct(current);
    setForm(current ? { ...current, precio: String(current.precio), cantidad: String(current.cantidad), imagen_url: current.imagen_url ?? "", afecto: current.afecto ?? false, tiene_caja: current.tiene_caja ?? false, cantidad_caja: current.cantidad_caja != null ? String(current.cantidad_caja) : "", precio_caja: current.precio_caja != null ? String(current.precio_caja) : "", notificar_stock: current.notificar_stock ?? false, stock_notificacion: current.stock_notificacion != null ? String(current.stock_notificacion) : "" } : { ...blankProduct, categoria_id: categories.find((category) => category.activo)?.id ?? "" });
    setError("");
    setImprovedImage(null);
    setEnhancingImage(false);
    setImageEnhanceError("");
    if (current && current.imagen_url) {
      const estKb = Math.round((current.imagen_url.length * 0.75) / 1024);
      setOriginalImage({ b64: current.imagen_url, sizeKb: estKb });
      setSelectedImageVersion("original");
    } else {
      setOriginalImage(null);
      setSelectedImageVersion("improved");
    }
  }

  function handleRemoveImage() {
    setField("imagen_url", "");
    setOriginalImage(null);
    setImprovedImage(null);
    setSelectedImageVersion("improved");
    setImageEnhanceError("");
    const fileInput = document.getElementById("product-image-base64");
    if (fileInput) fileInput.value = "";
  }

  function selectImageVersion(version) {
    setSelectedImageVersion(version);
    if (version === "original" && originalImage) {
      setField("imagen_url", originalImage.b64);
    } else if (version === "improved" && improvedImage) {
      setField("imagen_url", improvedImage.b64);
    }
  }

  async function handleEnhanceImage(base64Data, origKb) {
    if (!base64Data) return;
    setEnhancingImage(true);
    setImageEnhanceError("");
    try {
      const categoryObj = categories.find((category) => category.id === form.categoria_id);
      const categoryName = categoryObj ? categoryObj.nombre : null;
      const { data } = await api.post("/productos/mejorar-imagen", {
        imagen_base64: base64Data,
        categoria_nombre: categoryName,
      });
      setImprovedImage({
        b64: data.imagen_base64,
        sizeKb: data.peso_kb,
        width: data.ancho,
        height: data.alto,
        metodo: data.metodo,
        mensaje: data.mensaje,
      });
      setSelectedImageVersion("improved");
      setField("imagen_url", data.imagen_base64);
    } catch (err) {
      const msg = err.response?.data?.detail || "No fue posible mejorar la imagen con IA.";
      setImageEnhanceError(msg);
      setSelectedImageVersion("original");
      setField("imagen_url", base64Data);
    } finally {
      setEnhancingImage(false);
    }
  }

  function attachImage(event) {
    const [file] = event.target.files;
    if (!file) return;
    if (!/\.(jpe?g|png|webp)$/i.test(file.name) && !file.type.match(/^image\/(jpeg|png|webp)$/)) {
      setError("Adjunta una imagen en formato JPG, PNG o WebP.");
      event.target.value = "";
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("La imagen no puede superar los 5 MB.");
      event.target.value = "";
      return;
    }
    setError("");
    const origKb = Math.round(file.size / 1024);
    const reader = new FileReader();
    reader.onload = () => {
      const rawResult = String(reader.result);
      const base64Data = rawResult.includes(",") ? rawResult.split(",")[1] : rawResult;
      setOriginalImage({ b64: base64Data, sizeKb: origKb });
      setImprovedImage(null);
      handleEnhanceImage(base64Data, origKb);
    };
    reader.readAsDataURL(file);
  }

  async function saveProduct(event) {
    event.preventDefault();
    if (!form.categoria_id) {
      setError("Selecciona una categoría.");
      return;
    }
    if (form.tiene_caja && (!form.cantidad_caja || Number(form.cantidad_caja) <= 0)) {
      setError("Indica una cantidad válida de unidades por caja (mayor a 0).");
      return;
    }
    if (form.tiene_caja && form.precio_caja && Number(form.precio_caja) <= 0) {
      setError("Indica un precio por caja válido (mayor a 0).");
      return;
    }
    if (form.notificar_stock) {
      const notifVal = Number(form.stock_notificacion);
      if (!form.stock_notificacion || isNaN(notifVal) || notifVal < 1) {
        setError("Para notificar stock, debes indicar un número de stock igual o mayor a 1.");
        return;
      }
    }
    const payload = { ...form, codigo: product ? form.codigo : undefined, nombre: form.nombre.trim(), precio: Number(form.precio), cantidad: Number(form.cantidad), imagen_url: form.imagen_url || null, afecto: Boolean(form.afecto), tiene_caja: Boolean(form.tiene_caja), cantidad_caja: form.tiene_caja && form.cantidad_caja ? Number(form.cantidad_caja) : null, precio_caja: form.tiene_caja && form.precio_caja ? Number(form.precio_caja) : null, notificar_stock: Boolean(form.notificar_stock), stock_notificacion: form.notificar_stock && form.stock_notificacion ? Number(form.stock_notificacion) : null };
    setSaving(true);
    try {
      if (product) {
        await api.put(`/productos/${product.id}`, payload);
        Swal.fire({
          icon: "success",
          title: "Producto actualizado",
          text: `El producto "${payload.nombre}" (${form.codigo}) se actualizó correctamente en la app y en Defontana ERP.`,
          timer: 3000,
          timerProgressBar: true,
          confirmButtonColor: "#1e3a8a",
        });
      } else {
        const { data: createdProduct } = await api.post("/productos", payload);
        Swal.fire({
          icon: "success",
          title: "Producto creado",
          text: `El producto "${createdProduct.nombre}" (${createdProduct.codigo}) fue registrado exitosamente con código oficial asignado por Defontana ERP.`,
          timer: 3500,
          timerProgressBar: true,
          confirmButtonColor: "#1e3a8a",
        });
      }
      setProduct(null);
      setForm(blankProduct);
      setError("");
      await loadProducts();
      window.dispatchEvent(new CustomEvent("stock-alert-refresh"));
    } catch (err) {
      const errMsg = err?.response?.data?.detail || err?.message || "No fue posible guardar el producto. Revisa sus datos y el código.";
      setError(errMsg);
      Swal.fire({
        icon: "error",
        title: product ? "Error al actualizar producto" : "Error al crear producto",
        text: errMsg,
        confirmButtonText: "Entendido",
        confirmButtonColor: "#dc2626",
      });
    } finally {
      setSaving(false);
    }
  }

  return <><header className="admin-topbar"><div className="topbar-title"><p className="eyebrow mb-1">CATALOGO</p><h1>Productos</h1></div><div className="topbar-actions"><span className="topbar-date d-none d-sm-inline">Gestión de Productos</span><button className="btn btn-primary" onClick={() => openProduct()}><Plus size={18} />Nuevo producto</button><StockAlertBell /></div></header><div className="admin-content"><section className="admin-summary"><div><p className="eyebrow">INVENTARIO</p><h2>Controla tus Productos</h2><p>Gestiona precios, disponibilidad y stock para los pedidos de clientes.</p></div><div className="summary-metric"><span>{totalProducts}</span><small>Productos registrados</small></div></section><section className="content-panel view-loading-host"><div className="panel-heading"><div><h2>Listado de productos</h2><p>Productos activos e inactivos del catálogo.</p></div><span className="panel-count">{totalProducts} registros</span></div>{error && <div className="alert alert-danger mt-3">{error}</div>}<ViewLoading loading={loading} hasData={products.length > 0} variant="table" title="Cargando productos..." subtitle="Consultando catálogo e inventario" />{(!loading || products.length > 0) && <div className="product-table mt-4"><div className="product-table-head"><span>Producto</span><span>Categoría</span><span>Precio</span><span>Stock</span><span>Notif. Stock</span><span>IVA</span><span>Estado</span><span>Acciones</span></div>{products.map((item) => <div className="product-row" key={item.id}>        <div className="product-name">
          <span
            className={`product-thumb position-relative ${item.imagen_url ? "product-image-clickable" : ""}`}
            style={{ cursor: item.imagen_url ? "zoom-in" : "default" }}
            onClick={() => {
              if (item.imagen_url) {
                setLightboxProduct({
                  nombre: item.nombre,
                  codigo: item.codigo,
                  imagen_url: item.imagen_url,
                  categoria: { nombre: categoryName(item.categoria_id) },
                });
              }
            }}
            role={item.imagen_url ? "button" : undefined}
            tabIndex={item.imagen_url ? 0 : undefined}
            onKeyDown={(e) => {
              if ((e.key === "Enter" || e.key === " ") && item.imagen_url) {
                e.preventDefault();
                setLightboxProduct({
                  nombre: item.nombre,
                  codigo: item.codigo,
                  imagen_url: item.imagen_url,
                  categoria: { nombre: categoryName(item.categoria_id) },
                });
              }
            }}
            title={item.imagen_url ? "Pincha la lupa o la imagen para ver en grande" : undefined}
          >
            {imageSource(item.imagen_url) ? (
              <>
                <img src={imageSource(item.imagen_url)} alt={item.nombre} />
                <span
                  className="product-image-zoom-hint"
                  aria-hidden="true"
                  title="Ampliar imagen"
                  style={{ width: "18px", height: "18px", bottom: "1px", right: "1px", borderRadius: "3px" }}
                >
                  <Search size={11} />
                </span>
              </>
            ) : (
              <Package size={18} />
            )}
          </span>
          <div>
            <strong>{item.nombre}</strong>
            <small>
              {item.codigo}
              {item.tiene_caja && item.cantidad_caja ? ` · Caja x${item.cantidad_caja}${item.precio_caja ? ` (${money.format(item.precio_caja)})` : ""}` : ""}
            </small>
          </div>
        </div><span className="product-category">{categoryName(item.categoria_id)}</span><strong>{money.format(item.precio)}</strong><span>{item.cantidad}</span><span>{item.notificar_stock ? <span className="status-active" title={`Notificar stock <= ${item.stock_notificacion}`}>Sí ({item.stock_notificacion})</span> : <span className="status-inactive">No</span>}</span><span className={item.afecto ? "status-active" : "status-inactive"}>{item.afecto ? "Afecto" : "Exento"}</span><span className={item.activo ? "status-active" : "status-inactive"}>{item.activo ? "Activo" : "Inactivo"}</span><button className="icon-button category-edit" onClick={() => openProduct(item)} aria-label={`Editar ${item.nombre}`}><Pencil size={16} /></button></div>)}</div>}</section></div>{(product || form.categoria_id) && <div className="modal-backdrop-custom"><form className="category-modal product-modal" onSubmit={saveProduct}><header><div><p className="eyebrow">CATALOGO</p><h2>{product ? "Editar producto" : "Nuevo producto"}</h2></div><button type="button" className="icon-button" onClick={() => { setProduct(null); setForm(blankProduct); }}><X size={19} /></button></header><div className="modal-body-custom"><div className="product-form-grid"><div className="product-form-wide"><label className="form-label" htmlFor="product-category-base64">Categoría</label><select id="product-category-base64" className="form-select" value={form.categoria_id} onChange={(event) => setField("categoria_id", event.target.value)} required><option value="">Selecciona una categoría</option>{categories.filter((category) => category.activo || category.id === form.categoria_id).map((category) => <option key={category.id} value={category.id}>{category.nombre}</option>)}</select></div><div><label className="form-label" htmlFor="product-code-base64">Código</label><input id="product-code-base64" className="form-control" value={product ? form.codigo : ""} placeholder="Asignado automáticamente por Defontana" readOnly disabled style={{ backgroundColor: "#f1f5f9", cursor: "not-allowed", color: "#64748b" }} /><small className="form-text text-muted">{product ? "El código es gobernado por Defontana ERP." : "Defontana ERP asignará el código oficial automáticamente al guardar."}</small></div><div><label className="form-label" htmlFor="product-stock-base64">Stock</label><input id="product-stock-base64" className="form-control" type="number" step="1" value={form.cantidad} onChange={(event) => setField("cantidad", event.target.value)} required /></div><div className="product-form-wide"><label className="form-label" htmlFor="product-name-base64">Nombre</label><input id="product-name-base64" className="form-control" value={form.nombre} onChange={(event) => setField("nombre", event.target.value.toUpperCase())} required /></div><div><label className="form-label" htmlFor="product-price-base64">Precio base</label><input id="product-price-base64" className="form-control" type="number" min="1" value={form.precio} onChange={(event) => setField("precio", event.target.value)} required /></div><div><label className="form-label" htmlFor="product-image-base64">Imagen del producto</label><input id="product-image-base64" className="form-control" type="file" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp" onChange={attachImage} disabled={enhancingImage} /><small className="form-text">JPG, PNG o WebP, máx. 5 MB. Se optimizará a JPG &le; 100 KB sobre fondo blanco puro.</small></div></div>{enhancingImage && (<div className="p-3 my-3 border rounded-3 bg-light text-center"><div className="d-flex align-items-center justify-content-center gap-2 mb-1"><div className="spinner-border spinner-border-sm text-primary" role="status" /><strong className="text-primary" style={{ fontSize: "0.88rem" }}>Mejorando imagen con IA...</strong></div><small className="text-muted d-block" style={{ fontSize: "0.76rem" }}>Restaurando nitidez, aislando fondo blanco puro (#FFFFFF) y ajustando a JPG &le; 100 KB</small></div>)}{imageEnhanceError && (<div className="alert alert-warning py-2 px-3 my-2 d-flex align-items-center justify-content-between" style={{ fontSize: "0.82rem" }}><span>{imageEnhanceError}</span><button type="button" className="btn-close btn-sm ms-2" onClick={() => setImageEnhanceError("")} /></div>)}{!enhancingImage && improvedImage && originalImage && (<div className="my-3 p-3 border rounded-3 bg-light"><div className="d-flex align-items-center justify-content-between mb-2"><span className="fw-semibold text-secondary" style={{ fontSize: "0.82rem" }}>Comparativa de optimización</span><div className="d-flex gap-2"><button type="button" className="btn btn-sm btn-outline-primary d-inline-flex align-items-center gap-1" style={{ fontSize: "0.75rem", padding: "3px 8px" }} onClick={() => handleEnhanceImage(originalImage.b64, originalImage.sizeKb)} title="Volver a procesar imagen"><RotateCcw size={13} /> Volver a mejorar</button><button type="button" className="btn btn-sm btn-outline-danger" style={{ fontSize: "0.75rem", padding: "3px 8px" }} onClick={handleRemoveImage} title="Quitar imagen">Quitar</button></div></div><div className="row g-2"><div className="col-6"><div onClick={() => selectImageVersion("original")} className={`p-2 border rounded-3 h-100 text-center position-relative ${selectedImageVersion === "original" ? "border-primary bg-white shadow-sm" : "bg-light opacity-75"}`} style={{ cursor: "pointer", transition: "all 0.15s ease", borderWidth: selectedImageVersion === "original" ? "2px" : "1px" }}><div className="d-flex justify-content-between align-items-center mb-1"><span className="badge bg-secondary" style={{ fontSize: "0.68rem" }}>Antes (Original)</span><small className="text-muted fw-bold" style={{ fontSize: "0.72rem" }}>{originalImage.sizeKb} KB</small></div><div className="product-image-clickable position-relative d-flex align-items-center justify-content-center mx-auto rounded overflow-hidden" style={{ width: "90px", height: "90px", backgroundColor: "#f8fafc", border: "1px solid #e2e8f0", cursor: "zoom-in" }} onClick={(e) => { e.stopPropagation(); setLightboxProduct({ nombre: `${form.nombre || "Producto"} — Original (Antes)`, codigo: form.codigo, imagen_url: originalImage.b64, categoria: { nombre: `${categoryName(form.categoria_id)} · ${originalImage.sizeKb} KB` } }); }} title="Pincha la lupa o la imagen para ver en grande"><img src={imageSource(originalImage.b64)} alt="Original" style={{ maxWidth: "100%", maxHeight: "100%", objectFit: "contain" }} /><span className="product-image-zoom-hint" style={{ opacity: 0.9, transform: "none", width: "22px", height: "22px", bottom: "3px", right: "3px", borderRadius: "4px", background: "rgba(15, 23, 42, 0.75)", cursor: "pointer", pointerEvents: "auto" }} title="Ampliar con lupa"><Search size={12} /></span></div><div className="mt-1 d-flex justify-content-center"><button type="button" className="btn btn-sm btn-link text-decoration-none p-0 d-inline-flex align-items-center gap-1 text-secondary" style={{ fontSize: "0.7rem" }} onClick={(e) => { e.stopPropagation(); setLightboxProduct({ nombre: `${form.nombre || "Producto"} — Original (Antes)`, codigo: form.codigo, imagen_url: originalImage.b64, categoria: { nombre: `${categoryName(form.categoria_id)} · ${originalImage.sizeKb} KB` } }); }}><Search size={10} /> Ver en grande</button></div><div className="mt-2"><button type="button" className={`btn btn-sm w-100 py-1 ${selectedImageVersion === "original" ? "btn-secondary text-white" : "btn-outline-secondary"}`} style={{ fontSize: "0.72rem" }} onClick={(e) => { e.stopPropagation(); selectImageVersion("original"); }}>{selectedImageVersion === "original" ? "✓ Seleccionada" : "Conservar original"}</button></div></div></div><div className="col-6"><div onClick={() => selectImageVersion("improved")} className={`p-2 border rounded-3 h-100 text-center position-relative ${selectedImageVersion === "improved" ? "border-success bg-white shadow-sm" : "bg-light opacity-75"}`} style={{ cursor: "pointer", transition: "all 0.15s ease", borderWidth: selectedImageVersion === "improved" ? "2px" : "1px" }}><div className="d-flex justify-content-between align-items-center mb-1"><span className="badge bg-success" style={{ fontSize: "0.68rem" }}><Sparkles size={10} className="me-1" /> Después (Catálogo)</span><span className="badge bg-success text-white" style={{ fontSize: "0.72rem", fontWeight: 700 }}>{improvedImage.sizeKb} KB · JPG</span></div><div className="product-image-clickable position-relative d-flex align-items-center justify-content-center mx-auto rounded overflow-hidden" style={{ width: "90px", height: "90px", backgroundColor: "#FFFFFF", border: "1px solid #cbd5e1", cursor: "zoom-in" }} onClick={(e) => { e.stopPropagation(); setLightboxProduct({ nombre: `${form.nombre || "Producto"} — Optimizada con IA (Después)`, codigo: form.codigo, imagen_url: improvedImage.b64, categoria: { nombre: `${categoryName(form.categoria_id)} · ${improvedImage.sizeKb} KB · JPG` } }); }} title="Pincha la lupa o la imagen para ver en grande"><img src={imageSource(improvedImage.b64)} alt="Mejorada" style={{ maxWidth: "100%", maxHeight: "100%", objectFit: "contain" }} /><span className="product-image-zoom-hint" style={{ opacity: 0.9, transform: "none", width: "22px", height: "22px", bottom: "3px", right: "3px", borderRadius: "4px", background: "rgba(16, 185, 129, 0.85)", cursor: "pointer", pointerEvents: "auto" }} title="Ampliar con lupa"><Search size={12} /></span></div><div className="mt-1 d-flex justify-content-center"><button type="button" className="btn btn-sm btn-link text-decoration-none p-0 d-inline-flex align-items-center gap-1 text-success fw-semibold" style={{ fontSize: "0.7rem" }} onClick={(e) => { e.stopPropagation(); setLightboxProduct({ nombre: `${form.nombre || "Producto"} — Optimizada con IA (Después)`, codigo: form.codigo, imagen_url: improvedImage.b64, categoria: { nombre: `${categoryName(form.categoria_id)} · ${improvedImage.sizeKb} KB · JPG` } }); }}><Search size={10} /> Ver en grande</button></div><div className="mt-2"><button type="button" className={`btn btn-sm w-100 py-1 ${selectedImageVersion === "improved" ? "btn-success text-white fw-semibold" : "btn-outline-success"}`} style={{ fontSize: "0.72rem" }} onClick={(e) => { e.stopPropagation(); selectImageVersion("improved"); }}>{selectedImageVersion === "improved" ? "✓ Usar mejorada (Activa)" : "Usar mejorada"}</button></div></div></div></div><div className="mt-2 text-center"><small className="text-muted" style={{ fontSize: "0.72rem" }}>{improvedImage.metodo === "gemini" ? "✨ Optimizado con IA Gemini sobre fondo blanco puro." : "🛡️ Optimizado con estudio profesional sobre fondo blanco puro."} Peso garantizado &le; 100 KB.</small></div></div>)}{!enhancingImage && !improvedImage && form.imagen_url && (<div className="d-flex align-items-center justify-content-between p-2 my-2 border rounded-3 bg-light"><div className="d-flex align-items-center gap-2"><div className="product-image-clickable position-relative d-flex align-items-center justify-content-center rounded overflow-hidden" style={{ width: "52px", height: "52px", backgroundColor: "#fff", border: "1px solid #e2e8f0", cursor: "zoom-in" }} onClick={() => { setLightboxProduct({ nombre: form.nombre || "Producto", codigo: form.codigo, imagen_url: form.imagen_url, categoria: { nombre: categoryName(form.categoria_id) } }); }} title="Pincha la lupa o la imagen para ver en grande"><img src={imageSource(form.imagen_url)} alt="Vista previa" style={{ maxWidth: "100%", maxHeight: "100%", objectFit: "contain" }} /><span className="product-image-zoom-hint" style={{ opacity: 0.9, transform: "none", width: "18px", height: "18px", bottom: "2px", right: "2px", borderRadius: "3px", background: "rgba(15, 23, 42, 0.75)", cursor: "pointer" }} title="Ampliar con lupa"><Search size={11} /></span></div><div><strong className="d-block" style={{ fontSize: "0.82rem" }}>Imagen actual</strong><small className="text-muted" style={{ fontSize: "0.74rem" }}>{originalImage?.sizeKb || Math.round((form.imagen_url.length * 0.75) / 1024)} KB</small></div></div><div className="d-flex align-items-center gap-2"><button type="button" className="btn btn-sm btn-outline-secondary d-inline-flex align-items-center gap-1" style={{ fontSize: "0.78rem" }} onClick={() => { setLightboxProduct({ nombre: form.nombre || "Producto", codigo: form.codigo, imagen_url: form.imagen_url, categoria: { nombre: categoryName(form.categoria_id) } }); }} title="Ver imagen actual en grande"><Search size={13} /> Ver en grande</button><button type="button" className="btn btn-sm btn-outline-primary d-inline-flex align-items-center gap-1" style={{ fontSize: "0.78rem" }} onClick={() => handleEnhanceImage(form.imagen_url, originalImage?.sizeKb || Math.round((form.imagen_url.length * 0.75) / 1024))}><Sparkles size={14} /> Mejorar con IA</button><button type="button" className="btn btn-link btn-sm text-danger p-0" style={{ fontSize: "0.78rem" }} onClick={handleRemoveImage}>Quitar</button></div></div>)}<div className="status-toggle"><div><strong>¿Tiene caja?</strong><small>{form.tiene_caja ? "El producto se comercializa o empaqueta por caja." : "El producto se comercializa por unidad individual."}</small></div><label className="switch"><input type="checkbox" checked={form.tiene_caja} onChange={(event) => setField("tiene_caja", event.target.checked)} /><span /></label></div>{form.tiene_caja && <div className="product-form-grid mt-2"><div><label className="form-label" htmlFor="product-box-qty-base64">Cantidad por caja (unidades)</label><input id="product-box-qty-base64" className="form-control" type="number" min="1" placeholder="Ej: 12, 24, 50..." value={form.cantidad_caja} onChange={(event) => setField("cantidad_caja", event.target.value)} required={form.tiene_caja} /></div><div><label className="form-label" htmlFor="product-box-price-base64">Precio por caja</label><input id="product-box-price-base64" className="form-control" type="number" min="1" step="1" placeholder="Ej: 15000" value={form.precio_caja} onChange={(event) => setField("precio_caja", event.target.value)} /></div></div>}<div className="status-toggle"><div><strong>¿Notificar stock?</strong><small>{form.notificar_stock ? "Notificación activada (Sí)." : "No notificar stock (No)."}</small></div><label className="switch"><input type="checkbox" checked={form.notificar_stock} onChange={(event) => { const checked = event.target.checked; setField("notificar_stock", checked); if (!checked) setField("stock_notificacion", ""); }} /><span /></label></div>{form.notificar_stock && <div className="product-form-grid mt-2"><div className="product-form-wide"><label className="form-label" htmlFor="product-stock-notif-base64">Número de stock para notificación (debe ser igual o mayor a 1)</label><input id="product-stock-notif-base64" className="form-control" type="number" min="1" step="1" placeholder="Ej: 5, 10..." value={form.stock_notificacion} onChange={(event) => setField("stock_notificacion", event.target.value)} required={form.notificar_stock} /><small className="form-text">Indica el nivel de stock para notificación (debe ser igual o mayor a 1).</small></div></div>}<div className="status-toggle"><div><strong>Producto disponible</strong><small>Los productos inactivos no aparecen a los clientes.</small></div><label className="switch"><input type="checkbox" checked={form.activo} onChange={(event) => setField("activo", event.target.checked)} /><span /></label></div><div className="status-toggle"><div><strong>{form.afecto ? "Producto Afecto a IVA" : "Producto Exento de IVA"}</strong><small>{form.afecto ? "Marcado como afecto a impuestos (afecto = true)." : "Marcado como exento de impuestos (afecto = false)."}</small></div><label className="switch"><input type="checkbox" checked={form.afecto} onChange={(event) => setField("afecto", event.target.checked)} /><span /></label></div></div><footer><button className="btn btn-light" type="button" onClick={() => { setProduct(null); setForm(blankProduct); }}>Cancelar</button><button className="btn btn-primary" disabled={saving}>{saving ? "Guardando..." : <><Save size={17} />Guardar producto</>}</button></footer></form></div>}{lightboxProduct && (<ProductImageLightbox product={lightboxProduct} onClose={() => setLightboxProduct(null)} />)}</>;
}

function UserManager() {
  const blankUser = { nombre: "", correo: "", celular: "", recibe_pedido: false, recibe_camila_whatsapp: false, recibe_camila_email: false, password: "", rol_id: "", activo: true };
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [user, setUser] = useState(null);
  const [form, setForm] = useState(blankUser);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  async function loadUsers() {
    try {
      const [{ data: userData }, { data: roleData }] = await Promise.all([api.get("/usuarios"), api.get("/roles")]);
      setUsers(userData);
      setRoles(roleData);
    } catch {
      setError("No fue posible cargar los usuarios.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadUsers(); }, []);

  function setField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function openUser(current = null) {
    setUser(current);
    setForm(current ? { nombre: current.nombre, correo: current.correo, celular: current.celular ?? "", recibe_pedido: current.recibe_pedido ?? false, recibe_camila_whatsapp: current.recibe_camila_whatsapp ?? false, recibe_camila_email: current.recibe_camila_email ?? false, password: "", rol_id: current.rol_id, activo: current.activo } : { ...blankUser, rol_id: roles[0]?.id ?? "" });
    setError("");
  }

  async function saveUser(event) {
    event.preventDefault();
    if (!user && form.password.length < 8) {
      setError("La clave debe tener al menos 8 caracteres.");
      return;
    }
    setSaving(true);
    const payload = { ...form, nombre: form.nombre.trim(), correo: form.correo.trim(), celular: form.celular?.trim() || null, recibe_pedido: Boolean(form.recibe_pedido), recibe_camila_whatsapp: Boolean(form.recibe_camila_whatsapp), recibe_camila_email: Boolean(form.recibe_camila_email) };
    if (user && !payload.password) delete payload.password;
    try {
      if (user) {
        await api.put(`/usuarios/${user.id}`, payload);
        Swal.fire({ icon: "success", title: "Usuario actualizado correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      } else {
        await api.post("/usuarios", payload);
        Swal.fire({ icon: "success", title: "Usuario agregado correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      }
      setUser(null);
      setForm(blankUser);
      setError("");
      await loadUsers();
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible guardar el usuario. Revisa el correo y los datos ingresados.");
    } finally {
      setSaving(false);
    }
  }

  return <><header className="admin-topbar"><div className="topbar-title"><p className="eyebrow mb-1">CONFIGURACION</p><h1>Usuarios</h1></div><div className="topbar-actions"><span className="topbar-date d-none d-sm-inline">Gestión de usuarios</span><button className="btn btn-primary" onClick={() => openUser()}><Plus size={18} />Nuevo usuario</button><StockAlertBell /></div></header><div className="admin-content"><section className="admin-summary"><div><p className="eyebrow">ACCESOS</p><h2>Administra tus usuarios</h2><p>Controla los accesos, roles y estado de cada cuenta.</p></div><div className="summary-metric"><span>{users.length}</span><small>Usuarios registrados</small></div></section><section className="content-panel"><div className="panel-heading"><div><h2>Listado de usuarios</h2><p>Usuarios activos e inactivos de la plataforma.</p></div><span className="panel-count">{users.length} registros</span></div>{error && <div className="alert alert-danger mt-3">{error}</div>}{loading ? <p className="mt-4 text-secondary">Cargando usuarios...</p> : <div className="user-table mt-4"><div className="user-table-head"><span>Usuario</span><span>Celular</span><span>Rol</span><span>Recibe pedidos</span><span>Envío de Camila</span><span>Estado</span><span>Acciones</span></div>{users.length ? users.map((item) => <div className="user-row" key={item.id}><div className="user-name"><span className="user-avatar">{(item.nombre || "US").trim().slice(0, 2).toUpperCase()}</span><div><strong>{item.nombre}</strong><small>{item.correo}</small></div></div><span className="user-phone">{item.celular || "-"}</span><span className="user-role">{item.rol.nombre}</span><span className={item.recibe_pedido ? "status-active" : "status-inactive"}>{item.recibe_pedido ? "Sí" : "No"}</span><div className="camila-channels">{item.recibe_camila_whatsapp && <span className="camila-badge camila-badge-wsp">WhatsApp</span>}{item.recibe_camila_email && <span className="camila-badge camila-badge-mail">Correo</span>}{!item.recibe_camila_whatsapp && !item.recibe_camila_email && <span className="status-inactive">No</span>}</div><span className={item.activo ? "status-active" : "status-inactive"}>{item.activo ? "Activo" : "Inactivo"}</span><button className="icon-button category-edit" onClick={() => openUser(item)} aria-label={`Editar ${item.nombre}`}><Pencil size={16} /></button></div>) : <p className="text-secondary p-4 mb-0">Aún no hay usuarios registrados.</p>}</div>}</section></div>{(user || form.rol_id) && <div className="modal-backdrop-custom"><form className="category-modal" onSubmit={saveUser}><header><div><p className="eyebrow">CONFIGURACION</p><h2>{user ? "Editar usuario" : "Nuevo usuario"}</h2></div><button type="button" className="icon-button" onClick={() => { setUser(null); setForm(blankUser); }} aria-label="Cerrar formulario"><X size={19} /></button></header><div className="modal-body-custom"><label className="form-label" htmlFor="user-name">Nombre</label><input id="user-name" className="form-control" value={form.nombre} onChange={(event) => setField("nombre", event.target.value)} maxLength="150" required autoFocus /><label className="form-label mt-3" htmlFor="user-email">Correo</label><input id="user-email" className="form-control" type="email" value={form.correo} onChange={(event) => setField("correo", event.target.value)} required /><label className="form-label mt-3" htmlFor="user-phone">Celular</label><input id="user-phone" className="form-control" value={form.celular} onChange={(event) => setField("celular", event.target.value)} placeholder="+56 9 1234 5678" maxLength="30" /><label className="form-label mt-3" htmlFor="user-password">{user ? "Nueva clave" : "Clave"}</label><input id="user-password" className="form-control" type="password" value={form.password} onChange={(event) => setField("password", event.target.value)} minLength="8" required={!user} />{user && <small className="form-text">Déjala vacía para mantener la clave actual.</small>}<label className="form-label mt-3" htmlFor="user-role">Rol</label><select id="user-role" className="form-select" value={form.rol_id} onChange={(event) => setField("rol_id", event.target.value)} required><option value="">Selecciona un rol</option>{roles.map((role) => <option key={role.id} value={role.id}>{role.nombre}</option>)}</select><div className="status-toggle"><div className="status-toggle-info"><strong>Usuario activo</strong><small>Los usuarios inactivos no pueden iniciar sesión.</small></div><label className="switch"><input type="checkbox" checked={form.activo} onChange={(event) => setField("activo", event.target.checked)} /><span /></label></div><div className="status-toggle"><div className="status-toggle-info"><strong>Recibe pedidos</strong><small>Recibe notificaciones por correo de nuevos pedidos.</small></div><label className="switch"><input type="checkbox" checked={form.recibe_pedido} onChange={(event) => setField("recibe_pedido", event.target.checked)} /><span /></label></div><div className="status-toggle"><div className="status-toggle-info"><strong>Recibe venta de camila por wathsapp</strong><small>Recibe notificaciones por WhatsApp cuando Camila captura un prospecto o venta.</small></div><label className="switch"><input type="checkbox" checked={form.recibe_camila_whatsapp} onChange={(event) => setField("recibe_camila_whatsapp", event.target.checked)} /><span /></label></div><div className="status-toggle"><div className="status-toggle-info"><strong>Recibe venta de camila por mail</strong><small>Recibe notificaciones por correo cuando Camila captura un prospecto o venta.</small></div><label className="switch"><input type="checkbox" checked={form.recibe_camila_email} onChange={(event) => setField("recibe_camila_email", event.target.checked)} /><span /></label></div></div><footer><button className="btn btn-light" type="button" onClick={() => { setUser(null); setForm(blankUser); }}>Cancelar</button><button className="btn btn-primary" disabled={saving}>{saving ? "Guardando..." : <><Save size={17} />Guardar usuario</>}</button></footer></form></div>}</>;
}

function CustomerManagerLegacy() {
  const blankCustomer = { rut: "", nombre: "", celular: "", correo: "", porcentaje: "0", activo: true };
  const blankAddress = { direccion: "", comuna: "", principal: false, activo: true };
  const [customers, setCustomers] = useState([]);
  const [customer, setCustomer] = useState(null);
  const [customerFormOpen, setCustomerFormOpen] = useState(false);
  const [form, setForm] = useState(blankCustomer);
  const [addressForm, setAddressForm] = useState(blankAddress);
  const [addressCustomer, setAddressCustomer] = useState(null);
const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  async function loadCustomers() {
    try {
      const { data } = await api.get("/clientes");
      setCustomers(data);
    } catch {
      setError("No fue posible cargar los clientes.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadCustomers(); }, []);

  useEffect(() => {
    if (!customerFormOpen) return undefined;
    const modal = document.querySelector(".category-modal");
    const submitButton = modal?.querySelector('button[type="submit"]');
    if (!modal || !submitButton || modal.querySelector("#customer-password")) return undefined;
    const label = document.createElement("label");
    label.className = "form-label mt-3";
    label.htmlFor = "customer-password";
    label.textContent = selectedCustomer ? "Nueva contraseña (opcional)" : "Contraseña";
    const input = document.createElement("input");
    input.id = "customer-password";
    input.className = "form-control";
    input.type = "password";
    input.minLength = 8;
    input.required = !selectedCustomer;
    input.autocomplete = "new-password";
    submitButton.before(label, input);
    return () => {
      label.remove();
      input.remove();
    };
  }, [customerFormOpen, selectedCustomer]);
  useEffect(() => {
    const table = document.querySelector(".customer-row")?.parentElement;
    function handleCustomerClick(event) {
      if (event.target.closest("button")) return;
      const row = event.target.closest(".customer-row");
      if (!row) return;
      const rowIndex = [...table.querySelectorAll(".customer-row")].indexOf(row);
      if (customers[rowIndex]) openAddresses(customers[rowIndex]);
    }
    table?.addEventListener("click", handleCustomerClick);
    return () => table?.removeEventListener("click", handleCustomerClick);
  }, [customers]);
  const setField = (field, value) => setForm((current) => ({ ...current, [field]: value }));

  function openCustomer(current = null) {
    setCustomer(current);
    setCustomerFormOpen(true);
    setForm(current ? { rut: current.rut ?? "", nombre: current.nombre ?? "", celular: current.celular ?? "", correo: current.correo ?? "", porcentaje: String(current.porcentaje), activo: current.activo } : blankCustomer);
    setError("");
  }

  async function saveCustomer(event) {
    event.preventDefault();
    if (![form.rut, form.nombre, form.celular].some((value) => value.trim())) return setError("Indica al menos RUT, nombre o celular.");
    setSaving(true);
    const payload = { ...form, rut: form.rut.trim() || null, nombre: form.nombre.trim() || null, celular: form.celular.trim() || null, correo: form.correo.trim() || null, porcentaje: Number(form.porcentaje) };
    try {
      if (customer) { await api.put(`/clientes/${customer.id}`, payload); Swal.fire({ icon: "success", title: "Cliente actualizado correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true }); } else { await api.post("/clientes", payload); Swal.fire({ icon: "success", title: "Cliente agregado correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true }); }
      setCustomer(null); setCustomerFormOpen(false); setForm(blankCustomer); setError(""); await loadCustomers();
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible guardar el cliente. Revisa que RUT y celular no estén repetidos.");
    } finally { setSaving(false); }
  }

  function openAddresses(current) { setAddressCustomer(current); setAddressForm(blankAddress); setError(""); }
  async function saveAddress(event) {
    event.preventDefault();
    if (!addressCustomer) return;
    setSaving(true);
    try {
      await api.post(`/clientes/${addressCustomer.id}/direcciones`, addressForm);
      setAddressForm(blankAddress); Swal.fire({ icon: "success", title: "Dirección agregada correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      const { data } = await api.get("/clientes");
      setCustomers(data); setAddressCustomer(data.find((item) => item.id === addressCustomer.id) ?? null);
    } catch (requestError) { setError(requestError.response?.data?.detail ?? "No fue posible guardar la dirección."); } finally { setSaving(false); }
  }

  return <><header className="admin-topbar"><div className="topbar-title"><p className="eyebrow mb-1">CONFIGURACION</p><h1>Clientes</h1></div><div className="topbar-actions"><span className="topbar-date d-none d-sm-inline">Gestión de clientes</span><button className="btn btn-primary" onClick={() => openCustomer()}><Plus size={18} />Nuevo cliente</button><StockAlertBell /></div></header><div className="admin-content"><section className="admin-summary"><div><p className="eyebrow">CLIENTES</p><h2>Administra tus clientes</h2><p>Gestiona sus datos, descuento y direcciones de despacho.</p></div><div className="summary-metric"><span>{customers.length}</span><small>Clientes registrados</small></div></section><section className="content-panel"><div className="panel-heading"><div><h2>Listado de clientes</h2><p>Clientes activos e inactivos registrados en la plataforma.</p></div><span className="panel-count">{customers.length} registros</span></div>{error && <div className="alert alert-danger mt-3">{error}</div>}{loading ? <p className="mt-4 text-secondary">Cargando clientes...</p> : <div className="user-table mt-4"><div className="user-table-head customer-table-head"><span>RUT</span><span>Nombre</span><span>Celular</span><span className="customer-email">Correo</span><span>%</span><span>Activo</span><span>Acciones</span></div>{customers.length ? customers.map((item) => <div className="user-row customer-row" key={item.id}><span title={item.rut || ""}>{item.rut || "-"}</span><strong title={item.nombre || ""}>{item.nombre || "-"}</strong><span title={item.celular || ""}>{item.celular || "-"}</span><span className="customer-email" title={item.correo || ""}>{item.correo || "-"}</span><span>{Number(item.porcentaje)}%</span><span className={item.activo ? "status-active" : "status-inactive"}>{item.activo ? "Activo" : "Inactivo"}</span><button className="icon-button category-edit" onClick={() => openCustomer(item)} aria-label="Editar cliente"><Pencil size={16} /></button></div>) : <p className="text-secondary p-4 mb-0">Aún no hay clientes registrados.</p>}</div>}</section></div>{customerFormOpen && <div className="modal-backdrop-custom"><form className="category-modal product-modal" onSubmit={saveCustomer}><header><div><p className="eyebrow">CONFIGURACION</p><h2>{customer ? "Editar cliente" : "Nuevo cliente"}</h2></div><button type="button" className="icon-button" onClick={() => { setCustomer(null); setCustomerFormOpen(false); setForm(blankCustomer); }} aria-label="Cerrar formulario"><X size={19} /></button></header><div className="modal-body-custom"><p className="form-text mt-0">Completa al menos uno: RUT, nombre o celular.</p><div className="product-form-grid"><div><label className="form-label" htmlFor="customer-rut">RUT</label><input id="customer-rut" className="form-control" value={form.rut} onChange={(event) => setField("rut", event.target.value)} /></div><div><label className="form-label" htmlFor="customer-name">Nombre</label><input id="customer-name" className="form-control" value={form.nombre} onChange={(event) => setField("nombre", event.target.value)} autoFocus /></div><div><label className="form-label" htmlFor="customer-phone">Celular</label><input id="customer-phone" className="form-control" value={form.celular} onChange={(event) => setField("celular", event.target.value)} /></div><div><label className="form-label" htmlFor="customer-email">Correo</label><input id="customer-email" className="form-control" type="email" value={form.correo} onChange={(event) => setField("correo", event.target.value)} /></div><div><label className="form-label" htmlFor="customer-percentage">Porcentaje</label><input id="customer-percentage" className="form-control" type="number" min="0" max="100" step="0.01" value={form.porcentaje} onChange={(event) => setField("porcentaje", event.target.value)} required /></div></div><div className="status-toggle"><div><strong>Cliente activo</strong><small>Los clientes inactivos no pueden acceder al portal.</small></div><label className="switch"><input type="checkbox" checked={form.activo} onChange={(event) => setField("activo", event.target.checked)} /><span /></label></div></div><footer><button className="btn btn-light" type="button" onClick={() => { setCustomer(null); setCustomerFormOpen(false); setForm(blankCustomer); }}>Cancelar</button><button className="btn btn-primary" disabled={saving}>{saving ? "Guardando..." : <><Save size={17} />Guardar cliente</>}</button></footer></form></div>}{addressCustomer && <div className="modal-backdrop-custom"><form className="category-modal product-modal" onSubmit={saveAddress}><header><div><p className="eyebrow">DIRECCIONES</p><h2>{addressCustomer.nombre || addressCustomer.rut || "Cliente"}</h2></div><button type="button" className="icon-button" onClick={() => setAddressCustomer(null)} aria-label="Cerrar direcciones"><X size={19} /></button></header><div className="modal-body-custom"><div className="address-list">{addressCustomer.direcciones?.length ? addressCustomer.direcciones.map((address) => <div className="address-item" key={address.id}><div><strong>{address.direccion}</strong><small>{address.comuna || "Sin comuna"}</small></div>{address.principal && <span className="status-active">Principal</span>}</div>) : <p className="text-secondary mb-3">Aún no hay direcciones. La primera se asignará como principal.</p>}</div><div className="product-form-grid"><div className="product-form-wide"><label className="form-label" htmlFor="address-value">Dirección</label><input id="address-value" className="form-control" value={addressForm.direccion} onChange={(event) => setAddressForm((current) => ({ ...current, direccion: event.target.value }))} required /></div><div><label className="form-label" htmlFor="address-district">Comuna</label><input id="address-district" className="form-control" value={addressForm.comuna} onChange={(event) => setAddressForm((current) => ({ ...current, comuna: event.target.value }))} /></div></div><div className="status-toggle"><div><strong>Dirección principal</strong><small>Se usará por defecto para los despachos.</small></div><label className="switch"><input type="checkbox" checked={addressForm.principal} onChange={(event) => setAddressForm((current) => ({ ...current, principal: event.target.checked }))} /><span /></label></div></div><footer><button className="btn btn-light" type="button" onClick={() => setAddressCustomer(null)}>Cerrar</button><button className="btn btn-primary" disabled={saving}>{saving ? "Guardando..." : <><Save size={17} />Agregar dirección</>}</button></footer></form></div>}</>;
}

function CustomerManager() {
  const blankCustomer = { rut: "", nombre: "", alias: "", celular: "", correo: "", password: "", porcentaje: "0", dias_credito: "0", activo: true };
  const blankAddress = { direccion: "", comuna: "", principal: false, activo: true };
  const [customers, setCustomers] = useState([]);
  const [search, setSearch] = useState("");
  const [customerFormOpen, setCustomerFormOpen] = useState(false);
  const [selectedCustomer, setSelectedCustomer] = useState(null);
  const [addressCustomer, setAddressCustomer] = useState(null);
  const [form, setForm] = useState(blankCustomer);
  const [addressForm, setAddressForm] = useState(blankAddress);
  const [error, setError] = useState("");
  const [addressNotice, setAddressNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [defontanaConditions, setDefontanaConditions] = useState([]);

  async function loadCustomers() {
    try {
      const { data } = await api.get("/clientes");
      setCustomers(data);
      return data;
    } catch {
      setError("No fue posible cargar los clientes.");
      return [];
    } finally {
      setLoading(false);
    }
  }

  async function loadDefontanaConditions() {
    try {
      const { data } = await api.get("/admin/defontana/payment-conditions");
      if (data?.configured && Array.isArray(data.items)) {
        setDefontanaConditions(data.items);
      }
    } catch {
      // Ignorar si no hay condiciones disponibles
    }
  }

  useEffect(() => {
    loadCustomers();
    loadDefontanaConditions();
  }, []);

  useEffect(() => {
    if (!customerFormOpen) return undefined;
    const emailInput = document.getElementById("customer-email-new");
    const emailField = emailInput?.closest("div");
    if (!emailField || emailField.parentElement?.querySelector("#customer-password")) return undefined;
    const passwordField = document.createElement("div");
    const label = document.createElement("label");
    label.className = "form-label";
    label.htmlFor = "customer-password";
    label.textContent = selectedCustomer ? "Nueva contraseña (opcional)" : "Contraseña";
    const input = document.createElement("input");
    input.id = "customer-password";
    input.className = "form-control";
    input.type = "password";
    input.minLength = 8;
    input.required = !selectedCustomer;
    input.autocomplete = "new-password";
    const updatePassword = (event) => setField("password", event.target.value);
    input.addEventListener("input", updatePassword);
    passwordField.append(label, input);
    emailField.after(passwordField);
    return () => {
      input.removeEventListener("input", updatePassword);
      passwordField.remove();
    };
  }, [customerFormOpen, selectedCustomer]);

  useEffect(() => attachCustomerRutValidator({
    open: customerFormOpen,
    onNormalized: (formatted) => setField("rut", formatted),
  }), [customerFormOpen]);

  function setField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function openCustomer(customer = null) {
    if (!defontanaConditions.length) {
      loadDefontanaConditions();
    }
    setSelectedCustomer(customer);
    setForm(customer ? { rut: customer.rut ?? "", nombre: customer.nombre ?? "", alias: customer.alias ?? "", celular: customer.celular ?? "", correo: customer.correo ?? "", password: "", porcentaje: String(customer.porcentaje), dias_credito: String(customer.dias_credito ?? 0), activo: customer.activo } : blankCustomer);
    setError("");
    setCustomerFormOpen(true);
  }

  async function saveCustomer(event) {
    event.preventDefault();
    if (!form.correo.trim()) {
      setError("El correo electrónico es obligatorio.");
      return;
    }
    if (!selectedCustomer && form.password.length < 8) {
      setError("La contraseña debe tener al menos 8 caracteres.");
      return;
    }
    setSaving(true);
    const payload = { ...form, rut: form.rut.trim() || null, nombre: form.nombre.trim() || null, alias: form.alias.trim() || null, celular: form.celular.trim() || null, correo: form.correo.trim(), porcentaje: Number(form.porcentaje), dias_credito: Number(form.dias_credito || 0) };
    if (selectedCustomer && !payload.password) delete payload.password;
    try {
      const res = selectedCustomer
        ? await api.put(`/clientes/${selectedCustomer.id}`, payload)
        : await api.post("/clientes", payload);
      const saved = res?.data;
      const syncStatus = saved?.defontana_credito_sync;
      const syncMsg = saved?.defontana_credito_mensaje;
      const baseTitle = selectedCustomer ? "Cliente actualizado correctamente." : "Cliente agregado correctamente.";
      if (syncStatus === true) {
        Swal.fire({
          icon: "success",
          title: baseTitle,
          text: syncMsg || "Días de crédito sincronizados con Defontana.",
          toast: true,
          position: "top-end",
          showConfirmButton: false,
          timer: 4500,
          timerProgressBar: true,
        });
      } else if (syncStatus === false) {
        Swal.fire({
          icon: "warning",
          title: selectedCustomer ? "Cliente actualizado con aviso" : "Cliente agregado con aviso",
          text: syncMsg || "No fue posible sincronizar los días de crédito con Defontana.",
          toast: true,
          position: "top-end",
          showConfirmButton: false,
          timer: 6000,
          timerProgressBar: true,
        });
      } else {
        Swal.fire({ icon: "success", title: baseTitle, toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      }
      setCustomerFormOpen(false);
      setSelectedCustomer(null);
      setForm(blankCustomer);
      setError("");
      await loadCustomers();
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible guardar el cliente.");
    } finally {
      setSaving(false);
    }
  }

  function openAddresses(customer) {
    setAddressCustomer(customer);
    setAddressForm(blankAddress);
    setAddressNotice("");
    setError("");
  }

  async function refreshAddressCustomer() {
    const data = await loadCustomers();
    setAddressCustomer(data.find((item) => item.id === addressCustomer.id) ?? null);
  }

  async function saveAddress(event) {
    event.preventDefault();
    setSaving(true);
    try {
      await api.post(`/clientes/${addressCustomer.id}/direcciones`, addressForm);
      setAddressForm(blankAddress);
      setAddressNotice("Dirección agregada correctamente.");
      Swal.fire({ icon: "success", title: "Dirección agregada correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      setError("");
      await refreshAddressCustomer();
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible agregar la dirección.");
    } finally {
      setSaving(false);
    }
  }

  async function updateAddress(address, updates) {
    setSaving(true);
    try {
      await api.put(`/clientes/${addressCustomer.id}/direcciones/${address.id}`, { ...address, ...updates });
      setError("");
      await refreshAddressCustomer();
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible actualizar la dirección.");
    } finally {
      setSaving(false);
    }
  }

  const creditDayOptions = useMemo(() => {
    const fallback = [
      { value: 0, label: "0 días (Contado)" },
      { value: 2, label: "2 días (crédito 2)" },
      { value: 7, label: "7 días (crédito7)" },
      { value: 10, label: "10 días (Credito10)" },
      { value: 14, label: "14 días (Credito14)" },
      { value: 15, label: "15 días (Credito15)" },
      { value: 17, label: "17 días (Crédito17)" },
    ];
    if (!defontanaConditions.length) return fallback;
    const byDays = new Map();
    for (const cond of defontanaConditions) {
      const isCash =
        String(cond.type || "").toLowerCase() === "cash" ||
        Number(cond.daysBetweenPayments || 0) === 0 ||
        String(cond.code || "").toLowerCase().includes("contado");
      const match = String(cond.name || cond.code || "").match(/\d+/);
      const days = isCash
        ? 0
        : match
        ? Number(match[0])
        : Number(cond.daysBetweenPayments || 0);
      if (!byDays.has(days)) {
        byDays.set(days, {
          value: days,
          label: days === 0 ? "0 días (Contado)" : `${days} días (${cond.name || cond.code})`,
        });
      }
    }
    return Array.from(byDays.values()).sort((a, b) => a.value - b.value);
  }, [defontanaConditions]);

  const filteredCustomers = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return customers;
    const cleanQ = q.replace(/[^0-9kK]/g, "");
    return customers.filter((customer) => {
      const alias = (customer.alias || "").toLowerCase();
      const nombre = (customer.nombre || "").toLowerCase();
      const rut = (customer.rut || "").toLowerCase();
      const celular = (customer.celular || "").toLowerCase();
      const correo = (customer.correo || "").toLowerCase();
      const cleanCustomerRut = rut.replace(/[^0-9kK]/g, "");
      return alias.includes(q) || nombre.includes(q) || rut.includes(q) || (cleanQ.length >= 3 && cleanCustomerRut.includes(cleanQ)) || celular.includes(q) || correo.includes(q);
    });
  }, [customers, search]);

  return <><header className="admin-topbar"><div className="topbar-title"><p className="eyebrow mb-1">CONFIGURACION</p><h1>Clientes</h1></div><div className="topbar-actions"><span className="topbar-date d-none d-sm-inline">Gestión de clientes</span><button className="btn btn-primary" onClick={() => openCustomer()}><Plus size={18} />Nuevo cliente</button><StockAlertBell /></div></header><div className="admin-content"><section className="admin-summary"><div><p className="eyebrow">CLIENTES</p><h2>Administra tus clientes</h2><p>Gestiona sus datos, alias comercial, descuento y direcciones de despacho.</p></div><div className="summary-metric"><span>{customers.length}</span><small>Clientes registrados</small></div></section><section className="content-panel"><div className="panel-heading"><div><h2>Listado de clientes</h2><p>Clientes activos e inactivos registrados en la plataforma.</p></div><span className="panel-count">{filteredCustomers.length} {filteredCustomers.length === 1 ? "registro" : "registros"}{search.trim() ? ` (de ${customers.length})` : ""}</span></div><div className="admin-order-filters customer-filters"><label className="filter-cliente">Cliente<input className="form-control" type="search" placeholder="Buscar por alias (fantasía), razón social, RUT o celular..." value={search} onChange={(event) => setSearch(event.target.value)} /></label></div>{error && !customerFormOpen && !addressCustomer && <div className="alert alert-danger mt-3">{error}</div>}{loading ? <p className="mt-4 text-secondary">Cargando clientes...</p> : <div className="customer-table mt-4"><div className="customer-table-head"><span>RUT</span><span>Razón Social / Nombre</span><span>Alias (Fantasía)</span><span>Celular</span><span className="customer-email">Correo</span><span>%</span><span>Crédito</span><span>Activo</span><span>Acciones</span></div>{filteredCustomers.length ? filteredCustomers.map((customer) => <div className="customer-row" key={customer.id}><span title={customer.rut || ""}>{customer.rut || "-"}</span><strong title={customer.nombre || ""}>{customer.nombre || "-"}</strong><span>{customer.alias ? <span className="customer-alias-tag" title={customer.alias}>{customer.alias}</span> : <span className="text-muted">-</span>}</span><span title={customer.celular || ""}>{customer.celular || "-"}</span><span className="customer-email" title={customer.correo || ""}>{customer.correo || "-"}</span><span>{Number(customer.porcentaje)}%</span><span>{customer.dias_credito ? `${customer.dias_credito} d` : "0 d"}</span><span className={customer.activo ? "status-active" : "status-inactive"}>{customer.activo ? "Activo" : "Inactivo"}</span><div className="customer-actions"><button className="icon-button category-edit" type="button" onClick={() => openAddresses(customer)} aria-label="Gestionar direcciones" title="Direcciones"><MapPin size={16} /></button><button className="icon-button category-edit" type="button" onClick={() => openCustomer(customer)} aria-label="Editar cliente" title="Editar cliente"><Pencil size={16} /></button></div></div>) : <p className="text-secondary p-4 mb-0">{search.trim() ? "No se encontraron clientes que coincidan con la búsqueda." : "Aún no hay clientes registrados."}</p>}</div>}</section></div>{customerFormOpen && <div className="modal-backdrop-custom"><form className="category-modal product-modal" onSubmit={saveCustomer}><header><div><p className="eyebrow">CONFIGURACION</p><h2>{selectedCustomer ? "Editar cliente" : "Nuevo cliente"}</h2></div><button type="button" className="icon-button" onClick={() => { setCustomerFormOpen(false); setSelectedCustomer(null); setForm(blankCustomer); }} aria-label="Cerrar formulario"><X size={19} /></button></header><div className="modal-body-custom">{error && <div className="alert alert-danger mb-3">{error}</div>}<p className="form-text mt-0">Completa al menos uno: RUT, razón social, alias o celular.</p><div className="product-form-grid"><div><label className="form-label" htmlFor="customer-rut-new">RUT</label><input id="customer-rut-new" className="form-control" value={form.rut} onChange={(event) => setField("rut", event.target.value)} /></div><div><label className="form-label" htmlFor="customer-name-new">Razón Social / Nombre</label><input id="customer-name-new" className="form-control" value={form.nombre} onChange={(event) => setField("nombre", event.target.value)} /></div><div><label className="form-label" htmlFor="customer-alias-new">Alias / Nombre de Fantasía</label><input id="customer-alias-new" className="form-control" placeholder="Ej: Minimarket Don Pepe" maxLength="180" value={form.alias} onChange={(event) => setField("alias", event.target.value)} /></div><div><label className="form-label" htmlFor="customer-phone-new">Celular</label><input id="customer-phone-new" className="form-control" value={form.celular} onChange={(event) => setField("celular", event.target.value)} /></div><div><label className="form-label" htmlFor="customer-email-new">Correo</label><input id="customer-email-new" className="form-control" type="email" value={form.correo} onChange={(event) => setField("correo", event.target.value)} /></div><div><label className="form-label" htmlFor="customer-percentage-new">Porcentaje</label><input id="customer-percentage-new" className="form-control" type="number" min="0" max="100" step="0.01" value={form.porcentaje} onChange={(event) => setField("porcentaje", event.target.value)} required /></div><div><label className="form-label" htmlFor="customer-credit-days-new">Días de crédito</label><select id="customer-credit-days-new" className="form-select" value={String(form.dias_credito ?? "0")} onChange={(event) => setField("dias_credito", event.target.value)} required>{!creditDayOptions.some((opt) => String(opt.value) === String(form.dias_credito ?? "0")) && <option value={String(form.dias_credito)} disabled>{form.dias_credito} días (actual · no disponible en Defontana)</option>}{creditDayOptions.map((opt) => <option key={opt.value} value={String(opt.value)}>{opt.label}</option>)}</select></div></div><div className="status-toggle"><div><strong>Cliente activo</strong><small>Los clientes inactivos no pueden acceder al portal.</small></div><label className="switch"><input type="checkbox" checked={form.activo} onChange={(event) => setField("activo", event.target.checked)} /><span /></label></div></div><footer><button className="btn btn-light" type="button" onClick={() => { setCustomerFormOpen(false); setSelectedCustomer(null); setForm(blankCustomer); }}>Cancelar</button><button className="btn btn-primary" disabled={saving}>{saving ? "Guardando..." : <><Save size={17} />Guardar cliente</>}</button></footer></form></div>}{addressCustomer && <div className="modal-backdrop-custom"><form className="category-modal product-modal" onSubmit={saveAddress}><header><div><p className="eyebrow">DIRECCIONES</p><h2>{addressCustomer.nombre || addressCustomer.alias || addressCustomer.rut || "Cliente"}</h2></div><button type="button" className="icon-button" onClick={() => setAddressCustomer(null)} aria-label="Cerrar direcciones"><X size={19} /></button></header><div className="modal-body-custom">{error && <div className="alert alert-danger mb-3">{error}</div>}<div className="address-table"><div className="address-table-head"><span>Dirección</span><span>Comuna</span><span>Principal</span><span>Activo</span></div>{addressCustomer.direcciones?.map((address) => <div className="address-row" key={address.id}><span>{address.direccion}</span><span>{address.comuna || "-"}</span><label className="switch"><input type="checkbox" checked={address.principal} disabled={saving} onChange={(event) => updateAddress(address, { principal: event.target.checked })} /><span /></label><label className="switch"><input type="checkbox" checked={address.activo} disabled={saving || address.principal} onChange={(event) => updateAddress(address, { activo: event.target.checked })} /><span /></label></div>)}{!addressCustomer.direcciones?.length && <p className="text-secondary py-3 mb-0">Aún no hay direcciones.</p>}</div><div className="address-form"><div><label className="form-label" htmlFor="new-address">Dirección</label><input id="new-address" className="form-control" value={addressForm.direccion} onChange={(event) => setAddressForm((current) => ({ ...current, direccion: event.target.value }))} required /></div><div><label className="form-label" htmlFor="new-district">Comuna</label><input id="new-district" className="form-control" value={addressForm.comuna} onChange={(event) => setAddressForm((current) => ({ ...current, comuna: event.target.value }))} /></div><label className="switch address-principal"><input type="checkbox" checked={addressForm.principal} onChange={(event) => setAddressForm((current) => ({ ...current, principal: event.target.checked }))} /><span /></label><label className="switch address-active"><input type="checkbox" checked={addressForm.activo} onChange={(event) => setAddressForm((current) => ({ ...current, activo: event.target.checked }))} /><span /></label></div></div><footer><button className="btn btn-light" type="button" onClick={() => setAddressCustomer(null)}>Cerrar</button><button className="btn btn-primary" disabled={saving}>{saving ? "Guardando..." : <><Plus size={17} />Agregar dirección</>}</button></footer></form></div>}</>;
}

function AdminOrderManager({ initialOpenCrearPedidoVoz = false, onResetInitialOpenCrearPedidoVoz } = {}) {
  const [orders, setOrders] = useState([]);
  const [states, setStates] = useState([]);
  const [filters, setFilters] = useState({ estado: "Pedido", cliente: "", codigo: "", desde: "", hasta: "" });
  const [orderPage, setOrderPage] = useState(1);
  const pageSize = 10;
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [expandedOrders, setExpandedOrders] = useState({});
  const [orderLogs, setOrderLogs] = useState([]);
  const [loadingLogs, setLoadingLogs] = useState(false);
  const [retryingLogs, setRetryingLogs] = useState(false);
  const [retryingDefontana, setRetryingDefontana] = useState({});
  const [batchSyncingDefontana, setBatchSyncingDefontana] = useState(false);
  const [confirmation, setConfirmation] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [updatingState, setUpdatingState] = useState(false);
  const [deliveryPayment, setDeliveryPayment] = useState(null);
  const [creditDays, setCreditDays] = useState("");

  const [isCreateVoiceModalOpen, setIsCreateVoiceModalOpen] = useState(false);

  useEffect(() => {
    if (initialOpenCrearPedidoVoz) {
      setIsCreateVoiceModalOpen(true);
      if (onResetInitialOpenCrearPedidoVoz) onResetInitialOpenCrearPedidoVoz();
    }
  }, [initialOpenCrearPedidoVoz]);

  const [orderToEdit, setOrderToEdit] = useState(null);
  const [editingLines, setEditingLines] = useState([]);
  const [productSearch, setProductSearch] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [isSavingEdit, setIsSavingEdit] = useState(false);
  const [isSearching, setIsSearching] = useState(false);

  const handleStartEditOrder = (order) => {
    setOrderToEdit(order);
    setEditingLines(
      (order.detalles || []).map((d) => {
        const cantidad = Math.max(1, Number(d.cantidad) || 1);
        const precioUnitario = Number(d.precio_unitario) || 0;
        const rawSub = Number(d.subtotal);
        const subtotal = Number.isFinite(rawSub) && rawSub > 0 ? rawSub : (cantidad * precioUnitario);
        return {
          ...d,
          cantidad,
          precio_unitario: precioUnitario,
          subtotal,
        };
      })
    );
    setProductSearch("");
    setSearchResults([]);
  };

  const editModalTotal = useMemo(() => {
    if (!Array.isArray(editingLines) || editingLines.length === 0) return 0;
    return editingLines.reduce((acc, l) => {
      const q = Math.max(1, Number(l?.cantidad) || 1);
      const p = Number(l?.precio_unitario) || 0;
      const rawSub = Number(l?.subtotal);
      const lineVal = Number.isFinite(rawSub) && rawSub > 0 ? rawSub : (q * p);
      return acc + (Number.isFinite(lineVal) ? lineVal : 0);
    }, 0);
  }, [editingLines]);

  useEffect(() => {
    if (productSearch.trim().length >= 2 && orderToEdit) {
      setIsSearching(true);
      const delay = setTimeout(() => {
        api.get("/productos", { params: { search: productSearch, page_size: 5, include_images: false } })
          .then(({ data }) => setSearchResults(data.items || data || []))
          .catch(() => setSearchResults([]))
          .finally(() => setIsSearching(false));
      }, 500);
      return () => clearTimeout(delay);
    } else {
      setSearchResults([]);
    }
  }, [productSearch, orderToEdit]);

  const addEditLine = (prod) => {
    const existing = editingLines.find(l => l.producto_id === prod.id);
    if (existing) {
      setEditingLines(editingLines.map(l => {
        if (l.producto_id === prod.id) {
          const newQ = (Number(l.cantidad) || 0) + 1;
          const unitPrice = Number(l.precio_unitario) || (Number(prod.precio) || 0);
          return { ...l, cantidad: newQ, precio_unitario: unitPrice, subtotal: newQ * unitPrice };
        }
        return l;
      }));
    } else {
      const price = Number(prod.precio) || 0;
      setEditingLines([...editingLines, {
        producto_id: prod.id,
        nombre_producto: prod.nombre,
        cantidad: 1,
        precio_unitario: price,
        subtotal: price,
        tipo_empaque: "unidad",
        cantidad_caja: prod.unidades_por_caja,
        afecto: prod.afecto
      }]);
    }
    setProductSearch("");
    setSearchResults([]);
  };

  const removeEditLine = (index) => {
    setEditingLines(editingLines.filter((_, i) => i !== index));
  };

  const changeEditLineQuantity = (index, delta) => {
    setEditingLines(editingLines.map((l, i) => {
      if (i === index) {
        const newQ = Math.max(1, (Number(l.cantidad) || 1) + delta);
        const unitPrice = Number(l.precio_unitario) || 0;
        return { ...l, cantidad: newQ, precio_unitario: unitPrice, subtotal: newQ * unitPrice };
      }
      return l;
    }));
  };

  const changeEditLinePrice = (index, rawValue) => {
    setEditingLines(editingLines.map((l, i) => {
      if (i === index) {
        const newPrice = rawValue === "" ? "" : rawValue;
        const numPrice = Number(newPrice) || 0;
        const q = Math.max(1, Number(l.cantidad) || 1);
        return { ...l, precio_unitario: newPrice, subtotal: numPrice > 0 ? q * numPrice : 0 };
      }
      return l;
    }));
  };

  const saveOrderEdit = async () => {
    if (!editingLines.length) return Swal.fire("Error", "El pedido no puede quedar vacío.", "warning");
    if (!orderToEdit) return;
    setIsSavingEdit(true);
    try {
      const payload = {
        productos: editingLines.map(l => {
          const precioNum = Number(l.precio_unitario);
          return {
            producto_id: l.producto_id,
            cantidad: Math.max(1, Number(l.cantidad) || 1),
            tipo_empaque: l.tipo_empaque || "unidad",
            ...(Number.isFinite(precioNum) && precioNum > 0 ? { precio_unitario: precioNum } : {})
          };
        })
      };
      const { data } = await api.put(`/pedidos/${orderToEdit.id}`, payload);
      setOrders(current => current.map(o => o.id === data.id ? data : o));
      window.dispatchEvent(new CustomEvent("stock-alert-refresh"));
      setOrderToEdit(null);
      Swal.fire({ icon: "success", title: "Actualizado", text: "Pedido actualizado y sincronizado con Defontana.", timer: 2500, showConfirmButton: false });
    } catch (err) {
      const errorMsg = err.response?.data?.detail ?? "No se pudo actualizar el pedido.";
      Swal.fire({
        icon: "error",
        title: "Modificación no permitida",
        text: errorMsg,
      });
    } finally {
      setIsSavingEdit(false);
    }
  };

  async function loadOrders() {
    setLoading(true);
    try {
      const [{ data: ordersData }, { data: statesData }] = await Promise.all([api.get("/pedidos"), api.get("/estados")]);
      setOrders(ordersData);
      setStates(statesData);
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible cargar los pedidos.");
    } finally {
      setLoading(false);
    }
  }

  async function loadOrderLogs(orderId) {
    if (!orderId) return;
    setLoadingLogs(true);
    try {
      const { data } = await api.get(`/admin/pedidos/${orderId}/logs`);
      setOrderLogs(data);
    } catch {
      setOrderLogs([]);
    } finally {
      setLoadingLogs(false);
    }
  }

  async function retryOrderNotifications(orderId) {
    if (!orderId || retryingLogs) return;

    const confirmResult = await Swal.fire({
      title: "¿Reenviar notificaciones?",
      text: "Se generará nuevamente el PDF y se reenviarán los avisos por WhatsApp y correo. Evita hacer reenvíos seguidos para prevenir que WhatsApp o el servidor de correos bloqueen los mensajes por spam.",
      icon: "question",
      showCancelButton: true,
      confirmButtonColor: "#0f766e",
      cancelButtonColor: "#64748b",
      confirmButtonText: "Sí, reenviar ahora",
      cancelButtonText: "Cancelar",
    });

    if (!confirmResult.isConfirmed) return;

    setRetryingLogs(true);
    try {
      await api.post(`/admin/pedidos/${orderId}/reintentar-notificaciones`);
      Swal.fire({
        icon: "success",
        title: "Reintento solicitado",
        text: "Las notificaciones se están procesando en segundo plano.",
        timer: 2500,
        showConfirmButton: false,
      });
      setTimeout(() => {
        loadOrderLogs(orderId);
      }, 2000);
    } catch (err) {
      const isRateLimit = err.response?.status === 429;
      Swal.fire({
        icon: isRateLimit ? "warning" : "error",
        title: isRateLimit ? "Límite de reenvío" : "Error al reintentar",
        text: err.response?.data?.detail ?? "No fue posible reintentar las notificaciones.",
      });
    } finally {
      setTimeout(() => setRetryingLogs(false), 3000);
    }
  }

  async function retryOrderDefontana(orderId) {
    if (!orderId || retryingDefontana[orderId]) return;
    const confirmResult = await Swal.fire({
      title: "¿Sincronizar con Defontana?",
      text: "Se enviará este pedido a Defontana ERP para registrarlo y obtener sus folios de factura.",
      icon: "question",
      showCancelButton: true,
      confirmButtonText: "Sí, sincronizar",
      cancelButtonText: "Cancelar",
      confirmButtonColor: "#0d6efd",
    });
    if (!confirmResult.isConfirmed) return;

    setRetryingDefontana((prev) => ({ ...prev, [orderId]: true }));
    try {
      const response = await api.post(`/admin/pedidos/${orderId}/sync-defontana`);
      const data = response.data;
      if (data.success) {
        Swal.fire({
          icon: "success",
          title: "Sincronizado con éxito",
          text: data.message || "Pedido registrado correctamente en Defontana ERP.",
        });
        setOrders((prev) =>
          prev.map((o) =>
            o.id === orderId
              ? {
                  ...o,
                  folio_defontana_afecto: data.folio_afecto ?? o.folio_defontana_afecto,
                  folio_defontana: data.folio_exento ?? o.folio_defontana,
                  defontana_sincronizado: true,
                  defontana_error: null,
                }
              : o
          )
        );
        if (selectedOrder && selectedOrder.id === orderId) {
          setSelectedOrder((prev) => ({
            ...prev,
            folio_defontana_afecto: data.folio_afecto ?? prev.folio_defontana_afecto,
            folio_defontana: data.folio_exento ?? prev.folio_defontana,
            defontana_sincronizado: true,
            defontana_error: null,
          }));
        }
      } else {
        Swal.fire({
          icon: "error",
          title: "Fallo en Defontana",
          text: data.message || "Defontana rechazó la creación del pedido.",
        });
        setOrders((prev) =>
          prev.map((o) =>
            o.id === orderId
              ? { ...o, defontana_sincronizado: false, defontana_error: data.defontana_error || data.message }
              : o
          )
        );
      }
    } catch (err) {
      const msg = err?.response?.data?.detail || err?.response?.data?.message || err?.message || "Error al conectar con Defontana";
      Swal.fire({
        icon: "error",
        title: "Error al sincronizar",
        text: msg,
      });
    } finally {
      setRetryingDefontana((prev) => ({ ...prev, [orderId]: false }));
    }
  }

  async function syncAllDefontanaPending() {
    if (batchSyncingDefontana) return;
    const confirmResult = await Swal.fire({
      title: "¿Sincronizar pedidos pendientes?",
      text: "Se intentará registrar en Defontana todos los pedidos que no tengan folio o que hayan presentado error.",
      icon: "question",
      showCancelButton: true,
      confirmButtonText: "Sí, sincronizar lote",
      cancelButtonText: "Cancelar",
      confirmButtonColor: "#0d6efd",
    });
    if (!confirmResult.isConfirmed) return;

    setBatchSyncingDefontana(true);
    try {
      const response = await api.post("/admin/pedidos/sync-defontana-batch");
      const data = response.data;
      Swal.fire({
        icon: data.failed_count === 0 && data.success_count > 0 ? "success" : "info",
        title: "Proceso completado",
        text: data.message || `Exitosos: ${data.success_count}, Fallidos: ${data.failed_count}`,
      });
      loadOrders();
    } catch (err) {
      const msg = err?.response?.data?.detail || err?.response?.data?.message || err?.message || "Error al procesar lote en Defontana";
      Swal.fire({
        icon: "error",
        title: "Error",
        text: msg,
      });
    } finally {
      setBatchSyncingDefontana(false);
    }
  }

  useEffect(() => { loadOrders(); }, []);

  useEffect(() => {
    if (selectedOrder) {
      loadOrderLogs(selectedOrder.id);
    } else {
      setOrderLogs([]);
    }
  }, [selectedOrder]);

  function getOrderStateName(order) {
    if (!order) return "";
    if (typeof order.estado === "string") return order.estado;
    return order.estado?.nombre || "";
  }

  function availableTransitions(order) {
    if (!order) return [];
    const stateName = getOrderStateName(order)?.trim();
    const transitions = {
      Pedido: ["Despachado", "Cancelado"],
      Pendiente: ["Despachado", "Cancelado"],
      Nuevo: ["Despachado", "Cancelado"],
      Despachado: ["Entregado", "Cancelado"],
    };
    return transitions[stateName] ?? [];
  }

  async function changeOrderStatus() {
    if (!confirmation) return;
    const targetState = confirmation.nextState?.trim().toLowerCase();
    let nextState = states.find((state) => state.nombre?.trim().toLowerCase() === targetState);
    if (!nextState) {
      try {
        const { data: freshStates } = await api.get("/estados");
        setStates(freshStates);
        nextState = freshStates.find((state) => state.nombre?.trim().toLowerCase() === targetState);
      } catch {
        // ignore
      }
    }
    if (!nextState) {
      Swal.fire({
        icon: "error",
        title: "Estado no disponible",
        text: `No fue posible encontrar el estado "${confirmation.nextState}" en el sistema.`,
      });
      setConfirmation(null);
      return;
    }
    if (confirmation.nextState === "Entregado" && deliveryPayment === null) {
      Swal.fire({
        icon: "warning",
        title: "Pago requerido",
        text: "Indica si el cliente pagó el pedido.",
      });
      return;
    }
    if (confirmation.nextState === "Entregado" && !deliveryPayment && (!Number.isInteger(Number(creditDays)) || Number(creditDays) < 1)) {
      Swal.fire({
        icon: "warning",
        title: "Días de crédito requeridos",
        text: "Indica una cantidad válida de días de crédito (al menos 1 día).",
      });
      return;
    }
    setUpdatingState(true);
    try {
      const payload = { estado_id: nextState.id };
      if (confirmation.nextState === "Entregado") {
        payload.pagado = deliveryPayment;
        if (!deliveryPayment) payload.dias_credito = Number(creditDays);
      }
      const { data } = await api.patch(`/pedidos/${confirmation.order.id}/estado`, payload);
      setOrders((current) => current.map((order) => order.id === data.id ? data : order));
      setSelectedOrder(data);
      Swal.fire({
        icon: "success",
        title: "Estado actualizado",
        text: `Pedido ${data.id?.slice(0, 8).toUpperCase()} actualizado a ${getOrderStateName(data)}.`,
        timer: 2000,
        showConfirmButton: false,
      });
      setError("");
      Swal.fire({ icon: "success", title: "", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      setConfirmation(null);
      setDeliveryPayment(null);
      setCreditDays("");
    } catch (requestError) {
      Swal.fire({
        icon: "error",
        title: "Error al actualizar",
        text: requestError.response?.data?.detail ?? "No fue posible actualizar el estado del pedido.",
      });
      setConfirmation(null);
    } finally {
      setUpdatingState(false);
    }
  }

  async function exportOrderPdf(order) {
    if (!order) return;
    const code = order.id?.slice(0, 8).toUpperCase() || "ORDEN";
    try {
      const { data } = await api.get(`/pedidos/${order.id}/pdf`, { responseType: "blob" });
      const url = URL.createObjectURL(data);
      const link = document.createElement("a");
      link.href = url;
      link.download = `pedido-${code}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      Swal.fire({
        icon: "error",
        title: "Error al exportar PDF",
        text: "No fue posible descargar el comprobante en PDF.",
      });
    }
  }

  useEffect(() => {
    setOrderPage(1);
  }, [filters.estado, filters.cliente, filters.codigo, filters.desde, filters.hasta]);

  const visibleOrders = orders.filter((order) => {
    const code = (filters.codigo || "").trim().toUpperCase();
    const clienteFilter = (filters.cliente || "").trim().toLowerCase();
    const createdAt = order.created_at ? new Date(order.created_at) : null;
    const from = filters.desde ? new Date(`${filters.desde}T00:00:00`) : null;
    const to = filters.hasta ? new Date(`${filters.hasta}T23:59:59.999`) : null;
    const stateName = getOrderStateName(order);

    let matchesClient = true;
    if (clienteFilter) {
      const cleanRutSearch = clienteFilter.replace(/[\.\-]/g, "");
      const orderRut = (order.cliente?.rut || "").toLowerCase().replace(/[\.\-]/g, "");
      const orderName = (order.cliente?.nombre || "").toLowerCase();
      const orderAlias = (order.cliente?.alias || "").toLowerCase();
      const orderPhone = (order.cliente?.celular || "").toLowerCase();
      const orderEmail = (order.cliente?.correo || "").toLowerCase();

      matchesClient = orderAlias.includes(clienteFilter)
        || orderName.includes(clienteFilter)
        || (cleanRutSearch.length >= 2 && orderRut.includes(cleanRutSearch))
        || orderPhone.includes(clienteFilter)
        || orderEmail.includes(clienteFilter);
    }

    return stateName.toLowerCase() === filters.estado.toLowerCase()
      && (!code || order.id?.slice(0, 8).toUpperCase().includes(code))
      && matchesClient
      && (!from || (createdAt && createdAt >= from))
      && (!to || (createdAt && createdAt <= to));
  });

  const totalPages = Math.ceil(visibleOrders.length / pageSize) || 1;
  const paginatedOrders = visibleOrders.slice((orderPage - 1) * pageSize, orderPage * pageSize);

  function toggleOrderExpand(orderId) {
    setExpandedOrders((prev) => ({
      ...prev,
      [orderId]: !prev[orderId],
    }));
  }

  return <><header className="admin-topbar"><div className="topbar-title"><p className="eyebrow mb-1">OPERACION</p><h1>Pedidos</h1></div><div className="topbar-actions"><button type="button" className="btn btn-outline-secondary d-flex align-items-center gap-2 shadow-sm" onClick={syncAllDefontanaPending} disabled={batchSyncingDefontana} title="Sincronizar pedidos pendientes con Defontana ERP"><RotateCcw size={16} className={batchSyncingDefontana ? "animate-spin" : ""} /><span>{batchSyncingDefontana ? "Sincronizando..." : "Sincronizar Defontana"}</span></button><button type="button" className="btn btn-primary d-flex align-items-center gap-2 shadow-sm" onClick={() => setIsCreateVoiceModalOpen(true)}><Plus size={17} /><span>Realizar pedido</span></button><span className="topbar-date d-none d-sm-inline">Seguimiento de pedidos</span><StockAlertBell /></div></header><div className="admin-content"><section className="admin-summary"><div><p className="eyebrow">PEDIDOS</p><h2>Controla todos los pedidos</h2><p>Consulta solicitudes de todos tus clientes y revisa su detalle.</p></div><div className="summary-metric"><span>{visibleOrders.length}</span><small>Pedidos visibles</small></div></section><section className="content-panel view-loading-host"><div className="panel-heading"><div><h2>Listado de pedidos</h2><p>Filtra por estado, cliente, código de pedido o rango de fechas.</p></div><span className="panel-count">{visibleOrders.length} pedidos</span></div><div className="admin-order-filters"><label className="filter-estado">Estado<select className="form-select" value={filters.estado} onChange={(event) => setFilters((current) => ({ ...current, estado: event.target.value }))}><option>Pedido</option><option>Despachado</option><option>Entregado</option><option>Cancelado</option></select></label><label className="filter-cliente">Cliente<input className="form-control" type="search" placeholder="Alias, nombre, RUT o celular..." value={filters.cliente} onChange={(event) => setFilters((current) => ({ ...current, cliente: event.target.value }))} /></label><label className="filter-pedido">Pedido<input className="form-control" type="search" placeholder="Ej. 4CB969B1" value={filters.codigo} onChange={(event) => setFilters((current) => ({ ...current, codigo: event.target.value }))} /></label><label className="filter-desde">Desde<input className="form-control" type="date" value={filters.desde} onChange={(event) => setFilters((current) => ({ ...current, desde: event.target.value }))} /></label><label className="filter-hasta">Hasta<input className="form-control" type="date" value={filters.hasta} onChange={(event) => setFilters((current) => ({ ...current, hasta: event.target.value }))} /></label></div>{error && <div className="alert alert-danger mt-3 mb-0">{error}</div>}<ViewLoading loading={loading} hasData={orders.length > 0} variant="table" title="Cargando pedidos..." subtitle="Obteniendo órdenes y estados de despacho" />{(!loading || orders.length > 0) && <><div className="admin-order-table mt-4"><div className="admin-order-head"><span>Pedido</span><span>Cliente</span><span>Fecha</span><span>Estado</span><span>Total</span><span>Acciones</span></div>{paginatedOrders.map((order) => {
    const stateName = getOrderStateName(order);
    const customerName = order.cliente?.alias || order.cliente?.nombre || order.cliente?.rut || order.cliente?.celular || "Cliente";
    const customerSub = order.cliente?.alias
      ? `${order.cliente.nombre || ""} ${order.cliente.rut ? `· ${order.cliente.rut}` : ""}`.trim()
      : (order.cliente?.rut || order.cliente?.celular || "Sin identificador");
    const isExpanded = !!expandedOrders[order.id];
    const canExpand = order.defontana_sincronizado === true || !!order.folio_defontana || !!order.folio_defontana_afecto || !!order.defontana_error;

    return (
      <React.Fragment key={order.id}>
        <article className={`admin-order-row ${isExpanded ? "order-row-expanded" : ""}`}>
          <div className="d-flex align-items-center gap-2">
            {canExpand && (
              <button
                type="button"
                className={`btn-defontana-toggle ${isExpanded ? "active" : ""}`}
                onClick={() => toggleOrderExpand(order.id)}
                title={isExpanded ? "Ocultar estado Defontana" : "Ver estado Defontana"}
                aria-expanded={isExpanded}
              >
                {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
              </button>
            )}
            <div>
              <strong>Pedido {order.id?.slice(0, 8).toUpperCase()}</strong>
              <small>{order.detalles?.length ?? 0} productos</small>
            </div>
          </div>
          <div><strong>{customerName}</strong><small>{customerSub}</small></div>
          <span>{formatDateTime(order.created_at)}</span>
          <span className={`order-status order-${stateName.toLowerCase()}`}>{stateName || "-"}</span>
          <strong>{money.format(order.total ?? 0)}</strong>
          <div className="d-flex align-items-center justify-content-center gap-1">
            <button className="icon-button category-edit" type="button" onClick={() => setSelectedOrder(order)} aria-label={`Ver detalle del pedido ${order.id?.slice(0, 8).toUpperCase()}`}><Eye size={16} /></button>
            {!["Despachado", "Entregado", "Cancelado"].includes(stateName) && (
              <button className="icon-button category-edit" type="button" onClick={() => handleStartEditOrder(order)} aria-label={`Editar pedido ${order.id?.slice(0, 8).toUpperCase()}`}><Pencil size={16} /></button>
            )}
          </div>
        </article>

        {canExpand && isExpanded && (
          <div className="admin-order-defontana-panel">
            <div className="defontana-panel-inner">
              <div className="defontana-brand-badge">
                <span className="defontana-dot"></span>
                <strong>Defontana ERP</strong>
              </div>

              {order.defontana_error ? (
                <div className="defontana-status-box defontana-status-error">
                  <div className="d-flex align-items-center gap-2 mb-1 flex-wrap">
                    <AlertCircle size={16} className="text-danger flex-shrink-0" />
                    <span className="badge-defontana-error">ERROR DE SINCRONIZACIÓN</span>
                    <div className="ms-auto d-flex align-items-center gap-2 flex-wrap">
                      {order.folio_defontana_afecto ? (
                        <span className="defontana-folio-pill">Factura 33 (Afecta): #{order.folio_defontana_afecto}</span>
                      ) : null}
                      {order.folio_defontana ? (
                        <span className="defontana-folio-pill">Factura 34 (Exenta): #{order.folio_defontana}</span>
                      ) : null}
                    </div>
                  </div>
                  <p className="defontana-error-text mb-0">
                    {order.defontana_error}
                  </p>
                  <div className="mt-2">
                    <button
                      type="button"
                      className="btn btn-sm btn-outline-danger d-inline-flex align-items-center gap-1"
                      disabled={retryingDefontana[order.id]}
                      onClick={() => retryOrderDefontana(order.id)}
                    >
                      <RotateCcw size={13} className={retryingDefontana[order.id] ? "animate-spin" : ""} />
                      <span>{retryingDefontana[order.id] ? "Reintentando..." : "Reintentar en Defontana"}</span>
                    </button>
                  </div>
                </div>
              ) : (
                <div className="defontana-status-box defontana-status-success">
                  <div className="d-flex align-items-center gap-2 flex-wrap">
                    <CheckCircle2 size={16} className="text-success flex-shrink-0" />
                    <span className="badge-defontana-ok">OK</span>
                    <span className="defontana-ok-text">Sincronizado correctamente</span>
                    <div className="ms-auto d-flex align-items-center gap-2 flex-wrap">
                      {order.folio_defontana_afecto && (
                        <span className="defontana-folio-pill">
                          Factura 33 (Afecta): <strong>#{order.folio_defontana_afecto}</strong>
                        </span>
                      )}
                      {order.folio_defontana && (
                        <span className="defontana-folio-pill">
                          Factura 34 (Exenta): <strong>#{order.folio_defontana}</strong>
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </React.Fragment>
    );
  })}{!visibleOrders.length && <p className="history-filter-empty">No hay pedidos que coincidan con los filtros.</p>}</div>{visibleOrders.length > pageSize && <nav className="product-pagination mt-4" aria-label="Paginación de pedidos"><small>Página {orderPage} de {totalPages} · {visibleOrders.length} pedidos</small><button className="btn btn-outline-primary btn-sm" type="button" disabled={orderPage === 1} onClick={() => setOrderPage((current) => Math.max(1, current - 1))}>Anterior</button><button className="btn btn-primary btn-sm" type="button" disabled={orderPage === totalPages} onClick={() => setOrderPage((current) => Math.min(totalPages, current + 1))}>Siguiente</button></nav>}</>}</section></div>{selectedOrder && <div className="modal-backdrop-custom"><section className="category-modal product-modal order-detail-modal" role="dialog" aria-modal="true"><header><div><p className="eyebrow">PEDIDO</p><h2>Detalle del pedido</h2></div><button className="icon-button" type="button" onClick={() => setSelectedOrder(null)} aria-label="Cerrar detalle"><X size={19} /></button></header><div className="modal-body-custom"><div className="order-detail-meta"><span>Pedido {selectedOrder.id?.slice(0, 8).toUpperCase()}</span><span>{selectedOrder.cliente?.nombre || selectedOrder.cliente?.rut || selectedOrder.cliente?.celular || "Cliente"}</span><span>{formatDateTime(selectedOrder.created_at)}</span>{selectedOrder.folio_defontana_afecto && <span className="badge bg-primary ms-1">Factura 33: #{selectedOrder.folio_defontana_afecto}</span>}{selectedOrder.folio_defontana && <span className="badge bg-secondary ms-1">Factura 34: #{selectedOrder.folio_defontana}</span>}</div><div className="order-detail-lines"><div><span>Producto</span><span>Cantidad</span><span>IVA</span><span>Precio</span><span>Subtotal</span></div>{(selectedOrder.detalles || []).map((line) => <div key={line.producto_id || line.id || Math.random()}><span>{line.nombre_producto}{line.tipo_empaque === "caja" ? <span className="badge bg-secondary ms-1" style={{ fontSize: "0.75rem" }}>Caja{line.cantidad_caja ? ` x${line.cantidad_caja}` : ""}</span> : null}</span><span>{line.cantidad} {line.tipo_empaque === "caja" ? (line.cantidad === 1 ? "cj." : "cjs.") : "un."}</span><span className={line.afecto ? "status-active" : "status-inactive"}>{line.afecto ? "Afecto" : "Exento"}</span><span>{money.format(line.precio_unitario ?? 0)}</span><strong>{money.format(line.subtotal ?? 0)}</strong></div>)}</div><div className="order-detail-total"><strong>Total</strong><strong>{money.format(selectedOrder.total ?? 0)}</strong></div>

<div className="order-defontana-section mt-4 pt-3 border-top">
  <div className="d-flex justify-content-between align-items-center mb-2">
    <h6 className="mb-0 fw-bold d-flex align-items-center gap-2">
      <CheckCircle2 size={16} className="text-primary" />
      Defontana ERP
    </h6>
    <button
      className="btn btn-outline-primary btn-sm d-flex align-items-center gap-1"
      type="button"
      disabled={retryingDefontana[selectedOrder.id]}
      onClick={() => retryOrderDefontana(selectedOrder.id)}
    >
      <RotateCcw size={14} className={retryingDefontana[selectedOrder.id] ? "animate-spin" : ""} />
      {retryingDefontana[selectedOrder.id] ? "Sincronizando..." : "Sincronizar en Defontana"}
    </button>
  </div>
  {selectedOrder.defontana_error ? (
    <div className="defontana-status-box defontana-status-error mb-2">
      <div className="d-flex align-items-center gap-2 mb-1 flex-wrap">
        <AlertCircle size={15} className="text-danger flex-shrink-0" />
        <span className="badge-defontana-error">ERROR DE REGISTRO</span>
      </div>
      <p className="defontana-error-text mb-0 small">{selectedOrder.defontana_error}</p>
    </div>
  ) : (selectedOrder.folio_defontana || selectedOrder.folio_defontana_afecto) ? (
    <div className="d-flex align-items-center gap-2 flex-wrap mb-2">
      <span className="badge-defontana-ok">OK</span>
      {selectedOrder.folio_defontana_afecto && (
        <span className="badge bg-primary">Factura 33 (Afecta): #{selectedOrder.folio_defontana_afecto}</span>
      )}
      {selectedOrder.folio_defontana && (
        <span className="badge bg-secondary">Factura 34 (Exenta): #{selectedOrder.folio_defontana}</span>
      )}
    </div>
  ) : (
    <p className="small text-secondary mb-2">Pedido pendiente de sincronización con Defontana.</p>
  )}
</div>

<div className="order-notifications-section mt-4 pt-3 border-top">
  <div className="d-flex justify-content-between align-items-center mb-2">
    <h6 className="mb-0 fw-bold d-flex align-items-center gap-2">
      <Activity size={16} className="text-primary" />
      Estado de Notificaciones
    </h6>
    <button
      className="btn btn-outline-secondary btn-sm d-flex align-items-center gap-1"
      type="button"
      disabled={retryingLogs}
      onClick={() => retryOrderNotifications(selectedOrder.id)}
    >
      <RotateCcw size={14} className={retryingLogs ? "animate-spin" : ""} />
      {retryingLogs ? "Reenviando..." : "Reenviar avisos"}
    </button>
  </div>
  {loadingLogs ? (
    <p className="small text-secondary mb-0">Cargando estado de envíos...</p>
  ) : orderLogs.length ? (
    <div className="order-logs-mini-list">
      {orderLogs.map((log) => (
        <div key={log.id} className="order-log-mini-item">
          <div className="d-flex align-items-center gap-2">
            <span className={`badge-channel badge-${log.canal.toLowerCase().replace('_', '-')}`}>
              {log.canal === "WHATSAPP" ? "WhatsApp" : log.canal === "EMAIL_ADMIN" ? "Correo Admin" : log.canal === "EMAIL_CLIENTE" ? "Correo Cliente" : "Sistema"}
            </span>
            <span className={`badge-status-pill status-${log.estado === "ENVIADO" ? "success" : log.estado === "FALLIDO" ? "failed" : "skipped"}`}>
              {log.estado}
            </span>
            <small className="text-muted text-truncate" style={{ maxWidth: "200px" }}>{log.destinatario}</small>
          </div>
          {log.error ? (
            <small className="text-danger fw-semibold d-block mt-1">{log.mensaje || log.error}</small>
          ) : (
            <small className="text-secondary d-block mt-1">{log.mensaje}</small>
          )}
        </div>
      ))}
    </div>
  ) : (
    <p className="small text-muted mb-0">Sin registros de notificación para este pedido.</p>
  )}
</div>

</div><footer><div className="order-state-actions"><button className="btn btn-outline-primary export-order-pdf" type="button" onClick={() => exportOrderPdf(selectedOrder)}>Exportar PDF</button>{availableTransitions(selectedOrder).map((nextState) => <button className={nextState === "Cancelado" ? "btn btn-outline-danger" : "btn btn-primary"} type="button" key={nextState} onClick={() => { setDeliveryPayment(null); setCreditDays(selectedOrder?.cliente?.dias_credito && selectedOrder.cliente.dias_credito > 0 ? String(selectedOrder.cliente.dias_credito) : ""); setConfirmation({ order: selectedOrder, nextState }); }}>{nextState === "Despachado" ? "Despachar" : nextState === "Entregado" ? "Entregar" : "Cancelar pedido"}</button>)}</div><button className="btn btn-light" type="button" onClick={() => setSelectedOrder(null)}>Cerrar</button></footer></section></div>}{orderToEdit && (
  <div className="modal-backdrop-custom">
    <section className="category-modal product-modal order-detail-modal" role="dialog" aria-modal="true">
      <header>
        <div>
          <p className="eyebrow">PEDIDO</p>
          <h2>Editar pedido</h2>
        </div>
        <button className="icon-button" type="button" onClick={() => setOrderToEdit(null)} aria-label="Cerrar edición">
          <X size={19} />
        </button>
      </header>
      <div className="modal-body-custom">
        <div className="order-detail-meta">
          <span>Pedido {orderToEdit.id?.slice(0, 8).toUpperCase()}</span>
          <span>{orderToEdit.cliente?.nombre || orderToEdit.cliente?.rut || orderToEdit.cliente?.celular || "Cliente"}</span>
          <span>{formatDateTime(orderToEdit.created_at)}</span>
          {orderToEdit.folio_defontana_afecto && <span className="badge bg-primary ms-1">Factura 33: #{orderToEdit.folio_defontana_afecto}</span>}
          {orderToEdit.folio_defontana && <span className="badge bg-secondary ms-1">Factura 34: #{orderToEdit.folio_defontana}</span>}
        </div>
        <div className="order-edit-section mt-3">
          <div className="mb-3 position-relative">
            <label className="form-label text-secondary small mb-1">Agregar Producto</label>
            <input
              className="form-control"
              placeholder="Buscar por producto o código..."
              value={productSearch}
              onChange={(e) => setProductSearch(e.target.value)}
            />
            {isSearching && (
              <div className="position-absolute end-0 top-50 translate-middle-y me-3 mt-2">
                <RotateCcw size={14} className="animate-spin text-secondary" />
              </div>
            )}
            {searchResults.length > 0 && (
              <div className="dropdown-menu show w-100 position-absolute shadow-sm" style={{ top: "100%", zIndex: 1050, maxHeight: "200px", overflowY: "auto" }}>
                {searchResults.map(prod => (
                  <button
                    key={prod.id}
                    type="button"
                    className="dropdown-item d-flex justify-content-between align-items-center py-2 border-bottom"
                    onClick={() => addEditLine(prod)}
                  >
                    <span>
                      <strong className="d-block text-truncate" style={{ maxWidth: "280px" }}>{prod.nombre}</strong>
                      <small className="text-muted">{prod.codigo ? `${prod.codigo} · ` : ""}{money.format(Number(prod.precio) || 0)}</small>
                    </span>
                    <Plus size={16} className="text-primary" />
                  </button>
                ))}
              </div>
            )}
          </div>
          <div className="order-detail-lines mt-3 order-edit-lines">
            <div>
              <span>Producto</span>
              <span className="text-center">Cant.</span>
              <span>Precio Unit.</span>
              <span>Subtotal</span>
              <span></span>
            </div>
            {editingLines.map((line, idx) => (
              <div key={line.producto_id || idx} className="align-items-center">
                <span>
                  {line.nombre_producto}
                  {line.tipo_empaque === "caja" ? <span className="badge bg-secondary ms-1" style={{ fontSize: "0.75rem" }}>Caja{line.cantidad_caja ? ` x${line.cantidad_caja}` : ""}</span> : null}
                </span>
                <div className="d-flex align-items-center gap-1 justify-content-center">
                  <button className="btn btn-sm btn-light p-1" type="button" onClick={() => changeEditLineQuantity(idx, -1)}>
                    <Minus size={14} />
                  </button>
                  <span style={{ minWidth: "20px", textAlign: "center" }}>{line.cantidad}</span>
                  <button className="btn btn-sm btn-light p-1" type="button" onClick={() => changeEditLineQuantity(idx, 1)}>
                    <Plus size={14} />
                  </button>
                </div>
                <div>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    className="form-control form-control-sm"
                    style={{ width: "110px" }}
                    value={line.precio_unitario}
                    onChange={(e) => changeEditLinePrice(idx, e.target.value)}
                    aria-label={`Precio unitario de ${line.nombre_producto}`}
                  />
                </div>
                <strong>{money.format(Number.isFinite(Number(line.subtotal)) && Number(line.subtotal) > 0 ? Number(line.subtotal) : (Math.max(1, Number(line.cantidad) || 1) * (Number(line.precio_unitario) || 0)))}</strong>
                <button className="btn btn-sm btn-outline-danger p-1 border-0" type="button" onClick={() => removeEditLine(idx)}>
                  <Trash2 size={16} />
                </button>
              </div>
            ))}
          </div>
          <div className="order-detail-total mt-3">
            <strong>Total Estimado</strong>
            <strong>{money.format(Number.isFinite(editModalTotal) ? editModalTotal : 0)}</strong>
          </div>
        </div>
      </div>
      <footer>
        <button className="btn btn-light" type="button" onClick={() => setOrderToEdit(null)}>Cancelar</button>
        <button className="btn btn-primary d-flex align-items-center gap-2" type="button" disabled={isSavingEdit} onClick={saveOrderEdit}>
          {isSavingEdit ? <RotateCcw size={16} className="animate-spin" /> : <Save size={16} />} Guardar cambios
        </button>
      </footer>
    </section>
  </div>
)}
<ModalCrearPedidoVoz
  isOpen={isCreateVoiceModalOpen}
  onClose={() => setIsCreateVoiceModalOpen(false)}
  onOrderCreated={() => {
    loadOrders();
  }}
/>
{confirmation && <div className="modal-backdrop-custom"><section className="category-modal confirmation-modal" role="dialog" aria-modal="true"><header><div><p className="eyebrow">CONFIRMAR ACCION</p><h2>{confirmation.nextState === "Entregado" ? "¿Cliente pagó su pedido?" : "¿Cambiar estado del pedido?"}</h2></div><button className="icon-button" type="button" onClick={() => setConfirmation(null)} aria-label="Cerrar confirmación"><X size={19} /></button></header><div className="modal-body-custom"><p>El pedido <strong>{confirmation.order?.id?.slice(0, 8).toUpperCase()}</strong> cambiará de <strong>{getOrderStateName(confirmation.order)}</strong> a <strong>{confirmation.nextState}</strong>.</p>{confirmation.nextState === "Entregado" ? <><div className="payment-choice"><button type="button" className={deliveryPayment === true ? "btn btn-primary" : "btn btn-outline-primary"} onClick={() => { setDeliveryPayment(true); setCreditDays(""); }}>Sí, pagó</button><button type="button" className={deliveryPayment === false ? "btn btn-primary" : "btn btn-outline-primary"} onClick={() => { setDeliveryPayment(false); const defaultDays = confirmation.order?.cliente?.dias_credito; if (!creditDays && defaultDays && defaultDays > 0) setCreditDays(String(defaultDays)); }}>No, queda a crédito</button></div>{deliveryPayment === false && <div className="mt-3"><label className="form-label" htmlFor="credit-days">Días de crédito</label><input id="credit-days" className="form-control" type="number" min="1" step="1" placeholder="Ej. 15, 30" value={creditDays} onChange={(event) => setCreditDays(event.target.value)} required autoFocus /><small className="form-text">El vencimiento se calcula desde la fecha de entrega.</small></div>}</> : <p className="mb-0">Esta acción actualizará el estado visible para el cliente.</p>}</div><footer><button className="btn btn-light" type="button" disabled={updatingState} onClick={() => setConfirmation(null)}>Volver</button><button className={confirmation.nextState === "Cancelado" ? "btn btn-danger" : "btn btn-primary"} type="button" disabled={updatingState} onClick={changeOrderStatus}>{updatingState ? "Actualizando..." : confirmation.nextState === "Entregado" ? "Finalizar entrega" : "Confirmar cambio"}</button></footer></section></div>}</>;
}

function CreditManager() {
  const [credits, setCredits] = useState([]);
  const [paidFilter, setPaidFilter] = useState("pending");
  const [selectedCredit, setSelectedCredit] = useState(null);
  const [paymentDate, setPaymentDate] = useState(new Date().toISOString().slice(0, 10));
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
async function loadCredits() {
    setLoading(true);
    try {
      const { data } = await api.get("/creditos", { params: { pagado: paidFilter === "paid" } });
      setCredits(data);
      setError("");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible cargar los créditos.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadCredits(); }, [paidFilter]);

  async function confirmPayment() {
    if (!selectedCredit || !paymentDate) return;
    setSaving(true);
    try {
      await api.patch(`/creditos/${selectedCredit.id}/pago`, { fecha_pago: paymentDate });
      Swal.fire({ icon: "success", title: `Crédito del pedido ${selectedCredit.pedido.id.slice(0, 8).toUpperCase()} marcado como pagado.`, toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      setSelectedCredit(null);
      await loadCredits();
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible registrar el pago.");
      setSelectedCredit(null);
    } finally {
      setSaving(false);
    }
  }

  const dateFormatter = new Intl.DateTimeFormat("es-CL", { dateStyle: "short" });
  const customerName = (credit) => credit.cliente?.nombre || credit.cliente?.rut || credit.cliente?.celular || "Cliente";

  const getDueDaysCount = (credit) => {
    if (!credit?.fecha_vencimiento) return 0;
    const due = new Date(credit.fecha_vencimiento);
    const now = new Date();
    // Comparación basada en la fecha a medianoche (hora local)
    const dueDate = new Date(due.getFullYear(), due.getMonth(), due.getDate());
    const todayDate = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    return Math.round((dueDate - todayDate) / 86_400_000);
  };

  const renderDueDaysBadge = (credit) => {
    if (paidFilter !== "pending") return "-";
    const days = getDueDaysCount(credit);
    let badgeClass = "badge-due badge-due-green";
    let label = `${days} d`;

    if (days >= 1) {
      badgeClass = "badge-due badge-due-green";
      label = days === 1 ? "1 día" : `${days} días`;
    } else if (days === 0) {
      badgeClass = "badge-due badge-due-yellow";
      label = "Hoy (0 d)";
    } else {
      badgeClass = "badge-due badge-due-red";
      label = `${days} d`;
    }

    return <span className={badgeClass}>{label}</span>;
  };

  return <><header className="admin-topbar"><div className="topbar-title"><p className="eyebrow mb-1">COBRANZAS</p><h1>Créditos</h1></div><div className="topbar-actions"><span className="topbar-date d-none d-sm-inline">Seguimiento de cuentas por cobrar</span><StockAlertBell /></div></header><div className="admin-content"><section className="admin-summary"><div><p className="eyebrow">CRÉDITOS</p><h2>{paidFilter === "pending" ? "Créditos pendientes" : "Historial de créditos pagados"}</h2><p>Controla los plazos de pago registrados al entregar los pedidos.</p></div><div className="summary-metric"><span>{credits.length}</span><small>{paidFilter === "pending" ? "Pendientes de pago" : "Pagados"}</small></div></section><section className="content-panel view-loading-host"><div className="panel-heading"><div><h2>Listado de créditos</h2><p>Consulta vencimientos y registra pagos recibidos.</p></div><span className="panel-count">{credits.length} registros</span></div><div className="credit-filters"><label htmlFor="credit-status">Vista</label><select id="credit-status" className="form-select" value={paidFilter} onChange={(event) => setPaidFilter(event.target.value)}><option value="pending">Pendientes</option><option value="paid">Historial pagados</option></select></div>{error && <div className="alert alert-danger mt-3 mb-0">{error}</div>}<ViewLoading loading={loading} hasData={credits.length > 0} variant="table" title="Cargando créditos..." subtitle="Consultando cobranzas y vencimientos" />{(!loading || credits.length > 0) && <div className="credit-table mt-4"><div className="credit-table-head"><span>Cliente</span><span>Pedido</span><span>Días crédito</span><span>Entrega</span><span>Días al vencimiento</span><span>Vencimiento</span><span>{paidFilter === "paid" ? "Fecha pago" : "Acciones"}</span></div>{credits.length ? credits.map((credit) => <article className="credit-row" key={credit.id}><div><strong>{customerName(credit)}</strong><small>{credit.cliente?.rut || credit.cliente?.celular || "Sin identificador"}</small></div><strong>#{credit.pedido?.id?.slice(0, 8).toUpperCase()}</strong><span>{credit.dias_credito}</span><span>{dateFormatter.format(new Date(credit.fecha_entrega))}</span><div>{renderDueDaysBadge(credit)}</div><span>{dateFormatter.format(new Date(credit.fecha_vencimiento))}</span>{paidFilter === "paid" ? <span>{credit.fecha_pago ? dateFormatter.format(new Date(credit.fecha_pago)) : "-"}</span> : <button className="btn btn-outline-primary btn-sm" type="button" onClick={() => { setPaymentDate(new Date().toISOString().slice(0, 10)); setSelectedCredit(credit); }}>Marcar pagado</button>}</article>) : <p className="history-filter-empty">No hay créditos {paidFilter === "pending" ? "pendientes" : "pagados"}.</p>}</div>}</section></div>{selectedCredit && <div className="modal-backdrop-custom"><section className="category-modal confirmation-modal" role="dialog" aria-modal="true" aria-labelledby="credit-payment-title"><header><div><p className="eyebrow">REGISTRAR PAGO</p><h2 id="credit-payment-title">¿Confirmar pago del crédito?</h2></div><button className="icon-button" type="button" onClick={() => setSelectedCredit(null)} aria-label="Cerrar confirmación"><X size={19} /></button></header><div className="modal-body-custom"><p>El crédito del pedido <strong>#{selectedCredit.pedido?.id?.slice(0, 8).toUpperCase()}</strong> quedará marcado como pagado.</p><label className="form-label" htmlFor="credit-payment-date">Fecha de pago</label><input id="credit-payment-date" className="form-control" type="date" value={paymentDate} onChange={(event) => setPaymentDate(event.target.value)} required /></div><footer><button className="btn btn-light" type="button" disabled={saving} onClick={() => setSelectedCredit(null)}>No</button><button className="btn btn-primary" type="button" disabled={saving || !paymentDate} onClick={confirmPayment}>{saving ? "Guardando..." : "Sí, marcar pagado"}</button></footer></section></div>}</>;
}

function AdminSalesDashboard() {
  const today = new Date().toISOString().slice(0, 10);
  const monthStart = `${today.slice(0, 7)}-01`;
  const [resumen, setResumen] = useState(null);
  const [filters, setFilters] = useState({ desde: monthStart, hasta: today });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    api
      .get("/admin/dashboard/resumen", {
        params: {
          desde: filters.desde || undefined,
          hasta: filters.hasta || undefined,
        },
      })
      .then(({ data }) => {
        if (active) setResumen(data);
      })
      .catch((requestError) => {
        if (active) setError(requestError.response?.data?.detail ?? "No fue posible cargar los indicadores.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [filters.desde, filters.hasta]);

  const totalSales = Number(resumen?.ventas_totales || 0);
  const orderCount = Number(resumen?.cantidad_pedidos || 0);
  const totalUnits = Number(resumen?.unidades_vendidas || 0);
  const customerRanking = resumen?.ranking_clientes || [];
  const productRanking = resumen?.ranking_productos || [];
  const maxCustomerTotal = Number(customerRanking[0]?.total || 1);
  const maxProductUnits = Number(productRanking[0]?.units || 1);

  return <><header className="admin-topbar"><div className="topbar-title"><p className="eyebrow mb-1">ANALÍTICA</p><h1>Dashboard</h1></div><div className="topbar-actions"><span className="topbar-date d-none d-sm-inline">Resumen comercial</span><StockAlertBell /></div></header><div className="admin-content dashboard-content"><section className="dashboard-hero"><div><p className="eyebrow">VENTAS</p><h2>Visión comercial</h2><p>Ventas y comportamiento de compra durante el periodo seleccionado.</p></div><div className="dashboard-date-filters"><label>Desde<input className="form-control" type="date" value={filters.desde} max={filters.hasta || undefined} onChange={(event) => setFilters((current) => ({ ...current, desde: event.target.value }))} /></label><label>Hasta<input className="form-control" type="date" value={filters.hasta} min={filters.desde || undefined} max={today} onChange={(event) => setFilters((current) => ({ ...current, hasta: event.target.value }))} /></label></div></section>{error && <div className="alert alert-danger">{error}</div>}<div className="view-loading-host"><ViewLoading loading={loading} hasData={Boolean(resumen)} variant="dashboard" title="Calculando indicadores..." subtitle="Consolidando ventas y rankings desde la base de datos" />{resumen && <><section className="dashboard-metrics"><article><span>VENTAS TOTALES</span><strong>{money.format(totalSales)}</strong><small>{orderCount} pedidos no cancelados</small></article><article><span>CLIENTE PRINCIPAL</span><strong>{customerRanking[0]?.name || "Sin compras"}</strong><small>{customerRanking[0] ? money.format(Number(customerRanking[0].total || 0)) : "-"}</small></article><article><span>PRODUCTO LÍDER</span><strong>{productRanking[0]?.name || "Sin ventas"}</strong><small>{productRanking[0] ? `${productRanking[0].units} unidades vendidas` : "-"}</small></article><article><span>UNIDADES VENDIDAS</span><strong>{totalUnits}</strong><small>En el periodo seleccionado</small></article></section><section className="dashboard-grid"><section className="content-panel dashboard-ranking"><div className="panel-heading"><div><h2>Clientes con más compras</h2><p>Ordenados de mayor a menor monto comprado.</p></div><span className="panel-count">{customerRanking.length} clientes</span></div>{customerRanking.length ? <ol className="ranking-list">{customerRanking.map((customer, index) => <li key={customer.id}><span className="ranking-position">{index + 1}</span><div className="ranking-main"><strong>{customer.name}</strong><small>{customer.orders} pedido{customer.orders === 1 ? "" : "s"}</small><i><b style={{ width: `${(Number(customer.total || 0) / maxCustomerTotal) * 100}%` }} /></i></div><strong className="ranking-value">{money.format(Number(customer.total || 0))}</strong></li>)}</ol> : <p className="history-filter-empty">No hay compras en el periodo seleccionado.</p>}</section><section className="content-panel dashboard-ranking"><div className="panel-heading"><div><h2>Productos más vendidos</h2><p>Ordenados por cantidad de unidades vendidas.</p></div><span className="panel-count">{productRanking.length} productos</span></div>{productRanking.length ? <ol className="ranking-list">{productRanking.map((product, index) => <li key={product.id}><span className="ranking-position">{index + 1}</span><div className="ranking-main"><strong>{product.name}</strong><small>{product.units} unidades · {money.format(Number(product.total || 0))}</small><i><b style={{ width: `${(Number(product.units || 0) / maxProductUnits) * 100}%` }} /></i></div><strong className="ranking-value">{product.units}</strong></li>)}</ol> : <p className="history-filter-empty">No hay ventas de productos en el periodo seleccionado.</p>}</section></section></>}</div></div></>;
}

function AdminDashboard({ onLogout, onStartVendorSale, initialSection }) {
  const [categories, setCategories] = useState([]);
  const [name, setName] = useState("");
  const [createComision, setCreateComision] = useState("0");
  const [error, setError] = useState("");
const [loading, setLoading] = useState(true);
  const [menuOpen, setMenuOpen] = useState(false);
  const [editingCategory, setEditingCategory] = useState(null);
  const [editName, setEditName] = useState("");
  const [editOrden, setEditOrden] = useState(0);
  const [editActive, setEditActive] = useState(true);
  const [editUsesCustomerPercentage, setEditUsesCustomerPercentage] = useState(true);
  const [editPercentage, setEditPercentage] = useState("0");
  const [editComisionPorcentaje, setEditComisionPorcentaje] = useState("0");
  const [editEnCatalogoPublico, setEditEnCatalogoPublico] = useState(true);
  const [saving, setSaving] = useState(false);
  const storedSession = useMemo(() => getStoredSession(), []);
  const [adminProfile, setAdminProfile] = useState(() => getStoredAdminProfile());

  const storedRole = useMemo(() => {
    try {
      return (
        adminProfile?.rol?.nombre ||
        storedSession?.payload?.role ||
        storedSession?.role ||
        ""
      ).trim().toUpperCase();
    } catch {
      return "";
    }
  }, [adminProfile, storedSession]);

  const isColaborador =
    adminProfile?.rol?.nombre?.trim().toUpperCase() === "COLABORADOR" ||
    (!adminProfile && storedRole === "COLABORADOR");
  const isVendedor =
    adminProfile?.rol?.nombre?.trim().toUpperCase() === "VENDEDOR" ||
    (!adminProfile && storedRole === "VENDEDOR");
  const isAdmin = !isColaborador && !isVendedor;

  const allowedColaboradorKeys = ["categories", "products", "orders", "profile", "cotizador", "faq"];
  const allowedVendedorKeys = ["vendedor_ventas_realizadas", "products", "orders", "credits", "customers", "profile", "faq"];

  const initialDefaultSection = isVendedor
    ? (initialSection && allowedVendedorKeys.includes(initialSection)
        ? initialSection
        : "vendedor_ventas_realizadas")
    : isColaborador
    ? (initialSection && allowedColaboradorKeys.includes(initialSection)
        ? initialSection
        : "categories")
    : (initialSection === "vendedor_ventas_realizadas" ? "summary" : (initialSection || "summary"));

  const [section, setSection] = useState(initialDefaultSection);
  const [configurationOpen, setConfigurationOpen] = useState(false);
  const [ordersSubmenuOpen, setOrdersSubmenuOpen] = useState(false);
  const [ticketsSubmenuOpen, setTicketsSubmenuOpen] = useState(false);
  const [initialOpenCrearPedidoVoz, setInitialOpenCrearPedidoVoz] = useState(false);

  useEffect(() => {
    if (initialSection) {
      if (initialSection === "vendedor_ventas_realizadas" && !isVendedor) {
        setSection("summary");
      } else {
        setSection(initialSection);
      }
    }
  }, [initialSection, isVendedor]);

  // Estados para Mis Ventas (Vendedor)
  const [modalGenerarVentaOpen, setModalGenerarVentaOpen] = useState(false);
  const [vendedorClients, setVendedorClients] = useState([]);
  const [selectedClientId, setSelectedClientId] = useState("");
  const [clientFilter, setClientFilter] = useState("");
  const [startingSale, setStartingSale] = useState(false);

  const activeSection = isVendedor
    ? (allowedVendedorKeys.includes(section) ? section : "vendedor_ventas_realizadas")
    : isColaborador
    ? (allowedColaboradorKeys.includes(section) ? section : "categories")
    : (section === "vendedor_ventas_realizadas" ? "summary" : section);

  async function openGenerarVentaModal() {
    if (!isVendedor && !isAdmin) return;
    setModalGenerarVentaOpen(true);
    setSelectedClientId("");
    setClientFilter("");
    try {
      const res = await api.get("/admin/vendedor/clientes");
      setVendedorClients(res.data);
    } catch {
      Swal.fire("Error", "No fue posible cargar el listado de clientes.", "error");
    }
  }

  async function handleStartVendorSale(event) {
    event?.preventDefault();
    if (!selectedClientId) return;
    setStartingSale(true);
    try {
      const { data } = await api.post("/admin/vendedor/iniciar-venta", {
        cliente_id: selectedClientId,
      });

      const currentAdminToken =
        getStoredSession()?.token ||
        api.defaults.headers.common["Authorization"]?.replace("Bearer ", "");

      const clientProfileRes = await api.get("/cliente/perfil", {
        headers: { Authorization: `Bearer ${data.access_token}` },
      });

      setModalGenerarVentaOpen(false);
      if (onStartVendorSale) {
        onStartVendorSale({
          customer: clientProfileRes.data,
          token: data.access_token,
          adminToken: currentAdminToken,
          vendedor_id: data.vendedor_id,
          vendedor_nombre: data.vendedor_nombre,
          isAdmin: Boolean(isAdmin),
        });
      }
    } catch (err) {
      Swal.fire(
        "Error",
        err.response?.data?.detail || "No fue posible iniciar la venta para este cliente.",
        "error"
      );
    } finally {
      setStartingSale(false);
    }
  }

  const filteredVendedorClients = useMemo(() => {
    if (!clientFilter.trim()) return vendedorClients;
    const q = clientFilter.trim().toLowerCase();
    return vendedorClients.filter((c) => {
      const alias = (c.alias || "").toLowerCase();
      const nom = (c.nombre || "").toLowerCase();
      const rut = (c.rut || "").toLowerCase();
      return alias.includes(q) || nom.includes(q) || rut.includes(q);
    });
  }, [vendedorClients, clientFilter]);

  useEffect(() => {
    api.get("/admin/perfil")
      .then(({ data }) => {
        setAdminProfile(data);
        saveAdminProfileStorage(data);
        const role = data?.rol?.nombre?.trim().toUpperCase();
        if (role === "VENDEDOR") {
          const defaultSec = window.__vendedorDefaultSection || "vendedor_ventas_realizadas";
          delete window.__vendedorDefaultSection;
          setSection((current) => (allowedVendedorKeys.includes(current) ? current : defaultSec));
          if (window.__openVendedorGenerarVentaModal) {
            delete window.__openVendedorGenerarVentaModal;
            openGenerarVentaModal();
          }
        } else if (role === "COLABORADOR") {
          delete window.__vendedorDefaultSection;
          delete window.__openVendedorGenerarVentaModal;
          setSection((current) => (allowedColaboradorKeys.includes(current) ? current : "categories"));
        } else {
          delete window.__vendedorDefaultSection;
          delete window.__openVendedorGenerarVentaModal;
          setSection((current) => (current === "vendedor_ventas_realizadas" ? "summary" : current));
        }
      })
      .catch(() => {});
  }, []);

  async function loadCategories() {
    try {
      const { data } = await api.get("/categorias", { params: { active_only: false } });
      setCategories(data);
    } catch {
      setError("No fue posible cargar las categorías.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadCategories(); }, []);

  async function createCategory(event) {
    event.preventDefault();
    if (!name.trim()) return;
    try {
      await api.post("/categorias", {
        nombre: name.trim(),
        comision_porcentaje: Number(createComision) || 0,
        activo: true,
        en_catalogo_publico: true,
      });
      setName("");
      setCreateComision("0");
      setError("");
      await loadCategories();
      Swal.fire({ icon: "success", title: "Categoría agregada correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
    } catch {
      setError("No fue posible crear la categoría. Revisa que el nombre no esté repetido.");
    }
  }

  function openEdit(category) {
    setEditingCategory(category);
    setEditName(category.nombre);
    setEditOrden(category.orden ?? 0);
    setEditActive(category.activo);
    setEditUsesCustomerPercentage(category.usa_porcentaje_cliente);
    setEditPercentage(String(category.porcentaje ?? 0));
    setEditComisionPorcentaje(String(category.comision_porcentaje ?? 0));
    setEditEnCatalogoPublico(category.en_catalogo_publico ?? true);
    setError("");
  }

  async function updateCategory(event) {
    event.preventDefault();
    if (!editingCategory || !editName.trim()) return;
    setSaving(true);
    try {
      await api.put(`/categorias/${editingCategory.id}`, {
        nombre: editName.trim(),
        orden: Number(editOrden) || 0,
        usa_porcentaje_cliente: editUsesCustomerPercentage,
        porcentaje: editUsesCustomerPercentage ? 0 : Number(editPercentage),
        comision_porcentaje: Number(editComisionPorcentaje) || 0,
        activo: editActive,
        en_catalogo_publico: editEnCatalogoPublico,
      });
      setEditingCategory(null);
      setError("");
      await loadCategories();
      Swal.fire({ icon: "success", title: "Categoría actualizada correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
    } catch {
      setError("No fue posible actualizar la categoría. Revisa que el nombre no esté repetido.");
    } finally {
      setSaving(false);
    }
  }

  function logout() {
    clearSessionStorage();
    setAdminToken(null);
    delete window.__vendedorDefaultSection;
    delete window.__openVendedorGenerarVentaModal;
    onLogout();
  }

  const allNavigation = [
    [LayoutDashboard, "Dashboard", "summary", true],
    [TrendingUp, "Ventas", "admin_ventas", true],
    [Briefcase, "Cartera Cliente", "cartera", true],
    [FolderTree, "Categorías", "categories", true],
    [Package, "Productos", "products", true],
    [ClipboardList, "Pedidos", "orders", true],
    [DollarSign, "Créditos", "credits", true],
    [Megaphone, "Publicidad", "publicidad", true],
    [Calculator, "Cotizador", "cotizador", true],
    ...(isAdmin ? [[Ticket, "Ticketera", "ticketera", true]] : []),
    ...(isAdmin ? [[Bot, "Agente Tridente IA", "ia_agent", true]] : []),
    [HelpCircle, "Tutoriales y FAQ", "faq", true],
  ];

  const vendedorNavigation = [
    [ShoppingBag, "Mis Ventas", "vendedor_ventas_realizadas", true],
    [Package, "Productos", "products", true],
    [ClipboardList, "Pedidos", "orders", true],
    [DollarSign, "Créditos", "credits", true],
    [HelpCircle, "Tutoriales y FAQ", "faq", true],
  ];

  const navigation = isVendedor
    ? vendedorNavigation
    : isColaborador
    ? allNavigation.filter(([, , key]) => allowedColaboradorKeys.includes(key))
    : allNavigation;

  return (
    <main className="admin-app">
      <aside className={`admin-sidebar ${menuOpen ? "is-open" : ""}`}>
        <div className="sidebar-brand">
          <BrandMark />
          <span>Distribuidora Tridente</span>
          <button className="sidebar-close d-lg-none" onClick={() => setMenuOpen(false)} aria-label="Cerrar menú">
            <X size={20} />
          </button>
        </div>
        <p className="sidebar-label">OPERACION</p>
        <nav className="sidebar-nav">

          {navigation.map(([Icon, label, key, enabled]) => {
            if (key === "orders" && !isVendedor) {
              const isOrdersActive = activeSection === "orders";
              const isSubmenuOpen = ordersSubmenuOpen || isOrdersActive;
              return (
                <div key={label} className="sidebar-configuration">
                  <button
                    className={isOrdersActive ? "active" : ""}
                    onClick={() => {
                      setOrdersSubmenuOpen((current) => !current);
                      if (activeSection !== "orders") {
                        setSection("orders");
                      }
                      setConfigurationOpen(false);
                      setTicketsSubmenuOpen(false);
                    }}
                  >
                    <Icon size={19} />
                    <span>Pedidos</span>
                    <ChevronDown
                      size={15}
                      className="ms-auto"
                      style={{
                        transform: isSubmenuOpen ? "rotate(180deg)" : "none",
                        transition: "transform 0.2s ease",
                      }}
                    />
                  </button>
                  {isSubmenuOpen && (
                    <div className="sidebar-submenu">
                      <button
                        className={activeSection === "orders" && !initialOpenCrearPedidoVoz ? "active" : ""}
                        onClick={() => {
                          setSection("orders");
                          setInitialOpenCrearPedidoVoz(false);
                          setMenuOpen(false);
                        }}
                      >
                        <ClipboardList size={17} />
                        <span>Pedidos</span>
                      </button>
                      <button
                        className={activeSection === "orders" && initialOpenCrearPedidoVoz ? "active" : ""}
                        onClick={() => {
                          setSection("orders");
                          setInitialOpenCrearPedidoVoz(true);
                          setMenuOpen(false);
                        }}
                      >
                        <Plus size={17} />
                        <span>Realizar pedido</span>
                      </button>
                    </div>
                  )}
                </div>
              );
            }
            if (key === "ticketera") {
              const isTicketsActive =
                activeSection === "ticketera" ||
                activeSection === "tickets_mis_tickets" ||
                activeSection === "tickets_historial";
              const isSubmenuOpen = ticketsSubmenuOpen || isTicketsActive;
              return (
                <div key={label} className="sidebar-configuration">
                  <button
                    className={isTicketsActive ? "active" : ""}
                    onClick={() => {
                      setTicketsSubmenuOpen((current) => !current);
                      if (!isTicketsActive) {
                        setSection("tickets_mis_tickets");
                      }
                      setConfigurationOpen(false);
                      setOrdersSubmenuOpen(false);
                    }}
                  >
                    <Icon size={19} />
                    <span>Ticketera</span>
                    <ChevronDown
                      size={15}
                      className="ms-auto"
                      style={{
                        transform: isSubmenuOpen ? "rotate(180deg)" : "none",
                        transition: "transform 0.2s ease",
                      }}
                    />
                  </button>
                  {isSubmenuOpen && (
                    <div className="sidebar-submenu">
                      <button
                        className={
                          activeSection === "tickets_mis_tickets" || activeSection === "ticketera"
                            ? "active"
                            : ""
                        }
                        onClick={() => {
                          setSection("tickets_mis_tickets");
                          setMenuOpen(false);
                        }}
                      >
                        <Ticket size={17} />
                        <span>Mis Tickets</span>
                      </button>
                      <button
                        className={activeSection === "tickets_historial" ? "active" : ""}
                        onClick={() => {
                          setSection("tickets_historial");
                          setMenuOpen(false);
                        }}
                      >
                        <Clock size={17} />
                        <span>Historial de Tickets</span>
                      </button>
                    </div>
                  )}
                </div>
              );
            }
            return (
              <button
                key={label}
                className={activeSection === key ? "active" : ""}
                disabled={!enabled}
                onClick={() => {
                  setSection(key);
                  setConfigurationOpen(false);
                  setOrdersSubmenuOpen(false);
                  setTicketsSubmenuOpen(false);
                  setMenuOpen(false);
                }}
              >
                <Icon size={19} />
                <span>{label}</span>
                {!enabled && <small>Pronto</small>}
              </button>
            );
          })}

          {!isColaborador && (
            <div className="sidebar-configuration">
              <button
                className={
                  configurationOpen ||
                  activeSection === "users" ||
                  activeSection === "customers" ||
                  activeSection === "settings" ||
                  activeSection === "commercial_settings" ||
                  activeSection === "notification_logs" ||
                  activeSection === "session_logs" ||
                  activeSection === "camila_logs" ||
                  activeSection === "defontana_logs"
                    ? "active"
                    : ""
                }
                onClick={() => {
                  setConfigurationOpen((current) => !current);
                  setOrdersSubmenuOpen(false);
                  setTicketsSubmenuOpen(false);
                }}
              >
                <Settings size={19} />
                <span>Configuración</span>
              </button>
              {configurationOpen && (
                <div className="sidebar-submenu">
                  {!isVendedor && (
                    <button
                      className={activeSection === "users" ? "active" : ""}
                      onClick={() => {
                        setSection("users");
                        setMenuOpen(false);
                      }}
                    >
                      <Users size={17} />
                      <span>Usuarios</span>
                    </button>
                  )}
                  <button
                    className={activeSection === "customers" ? "active" : ""}
                    onClick={() => {
                      setSection("customers");
                      setMenuOpen(false);
                    }}
                  >
                    <Users size={17} />
                    <span>Clientes</span>
                  </button>
                  {!isVendedor && (
                    <>
                      <button
                        className={activeSection === "settings" ? "active" : ""}
                        onClick={() => {
                          setSection("settings");
                          setMenuOpen(false);
                        }}
                      >
                        <Settings size={17} />
                        <span>Sistema</span>
                      </button>
                      <button
                        className={activeSection === "commercial_settings" ? "active" : ""}
                        onClick={() => {
                          setSection("commercial_settings");
                          setMenuOpen(false);
                        }}
                      >
                        <SlidersHorizontal size={17} />
                        <span>Comerciales</span>
                      </button>
                      <button
                        className={activeSection === "notification_logs" ? "active" : ""}
                        onClick={() => {
                          setSection("notification_logs");
                          setMenuOpen(false);
                        }}
                      >
                        <Activity size={17} />
                        <span>Logs Envíos</span>
                      </button>
                      <button
                        className={activeSection === "session_logs" ? "active" : ""}
                        onClick={() => {
                          setSection("session_logs");
                          setMenuOpen(false);
                        }}
                      >
                        <KeyRound size={17} />
                        <span>Logs Sesiones</span>
                      </button>
                      <button
                        className={activeSection === "camila_logs" ? "active" : ""}
                        onClick={() => {
                          setSection("camila_logs");
                          setMenuOpen(false);
                        }}
                      >
                        <Bot size={17} />
                        <span>Log Camila</span>
                      </button>
                      <button
                        className={activeSection === "defontana_logs" ? "active" : ""}
                        onClick={() => {
                          setSection("defontana_logs");
                          setMenuOpen(false);
                        }}
                      >
                        <Database size={17} />
                        <span>Log Defontana</span>
                      </button>
                    </>
                  )}
                </div>
              )}
            </div>
          )}
        </nav>
        <div className="sidebar-bottom">
          <button
            type="button"
            className={`sidebar-user ${activeSection === "profile" ? "active" : ""}`}
            onClick={() => {
              setSection("profile");
              setConfigurationOpen(false);
              setMenuOpen(false);
            }}
            title="Mis datos"
          >
            <span>{(adminProfile?.nombre ? adminProfile.nombre.slice(0, 2) : "AD").toUpperCase()}</span>
            <div>
              <strong>{adminProfile?.nombre || "Administrador"}</strong>
              <small>{adminProfile?.rol?.nombre || "Sesión activa"}</small>
            </div>
          </button>
          <button className="logout-button" onClick={logout}>
            <LogOut size={18} />
            Cerrar sesión
          </button>
        </div>
      </aside>

      {menuOpen && <div className="sidebar-backdrop d-lg-none" onClick={() => setMenuOpen(false)} />}
      <button
        className="icon-button admin-mobile-menu d-lg-none"
        type="button"
        onClick={() => setMenuOpen(true)}
        aria-label="Abrir menú"
      >
        <Menu size={21} />
      </button>

      {isVendedor && activeSection === "vendedor_ventas_realizadas" ? (
        <section className="admin-workspace">
          <VendedorVentasRealizadas onOpenGenerarVenta={openGenerarVentaModal} isVendedor={isVendedor} />
        </section>
      ) : activeSection === "summary" ? (
        <section className="admin-workspace">
          <AdminSalesDashboard />
        </section>
      ) : activeSection === "admin_ventas" ? (
        <section className="admin-workspace">
          <AdminVentasManager onOpenGenerarVenta={openGenerarVentaModal} />
        </section>
      ) : activeSection === "cartera" ? (
        <section className="admin-workspace">
          <AdminCarteraManager />
        </section>
      ) : activeSection === "products" ? (
        <section className="admin-workspace">
          <ProductManager categories={categories} />
        </section>
      ) : activeSection === "orders" ? (
        <section className="admin-workspace">
          <AdminOrderManager
            initialOpenCrearPedidoVoz={initialOpenCrearPedidoVoz}
            onResetInitialOpenCrearPedidoVoz={() => setInitialOpenCrearPedidoVoz(false)}
          />
        </section>
      ) : activeSection === "credits" ? (
        <section className="admin-workspace">
          <CreditManager />
        </section>
      ) : activeSection === "publicidad" ? (
        <section className="admin-workspace">
          <PublicidadManager />
        </section>
      ) : activeSection === "cotizador" ? (
        <section className="admin-workspace">
          <CotizadorManager />
        </section>
      ) : (isAdmin && (activeSection === "ticketera" || activeSection === "tickets_mis_tickets" || activeSection === "tickets_historial")) ? (
        <section className="admin-workspace">
          <TicketeraManager
            activeSection={activeSection}
            onNavigate={setSection}
            currentAdmin={adminProfile}
          />
        </section>
      ) : activeSection === "ia_agent" ? (
        <section className="admin-workspace">
          <AgenteTridenteIA />
        </section>
      ) : activeSection === "faq" ? (
        <section className="admin-workspace">
          <FaqTutorials isAdminOrVendor={true} />
        </section>
      ) : activeSection === "profile" ? (
        <section className="admin-workspace">
          <AdminAccount onProfileUpdated={(p) => { setAdminProfile(p); saveAdminProfileStorage(p); }} />
        </section>
      ) : activeSection === "notification_logs" ? (
        <section className="admin-workspace">
          <NotificationLogs />
        </section>
      ) : activeSection === "session_logs" ? (
        <section className="admin-workspace">
          <SessionLogs />
        </section>
      ) : activeSection === "camila_logs" ? (
        <section className="admin-workspace">
          <CamilaLogs />
        </section>
      ) : activeSection === "defontana_logs" ? (
        <section className="admin-workspace">
          <DefontanaLogs />
        </section>
      ) : activeSection === "users" ? (
        <section className="admin-workspace">
          <UserManager />
        </section>
      ) : activeSection === "customers" ? (
        <section className="admin-workspace">
          <CustomerManager />
        </section>
      ) : activeSection === "settings" ? (
        <section className="admin-workspace">
          <SystemSettings />
        </section>
      ) : activeSection === "commercial_settings" ? (
        <section className="admin-workspace">
          <CommercialSettings />
        </section>
      ) : (
        <>
          <section className="admin-workspace">
            <header className="admin-topbar">
              <div className="topbar-title">
                <p className="eyebrow mb-1">CATALOGO</p>
                <h1>Categorías</h1>
              </div>
              <div className="topbar-actions">
                <span className="topbar-date d-none d-sm-inline">Gestión de Categoría</span>
                <button
                  className="btn btn-primary"
                  onClick={() => document.getElementById("category-name")?.focus()}
                >
                  <Plus size={18} />
                  Nueva categoría
                </button>
                <StockAlertBell />
              </div>
            </header>
            <div className="admin-content">
              <section className="admin-summary">
                <div>
                  <p className="eyebrow">INVENTARIO</p>
                  <h2>Organiza tu Categoría</h2>
                  <p>Las categorías agrupan los productos visibles para tus clientes.</p>
                </div>
                <div className="summary-metric">
                  <span>{categories.length}</span>
                  <small>Categorías registradas</small>
                </div>
              </section>
              <section className="content-panel">
                <div className="panel-heading">
                  <div>
                    <h2>Listado de categorías</h2>
                    <p>Administra la clasificación de tu catálogo.</p>
                  </div>
                  <span className="panel-count">{categories.length} registros</span>
                </div>
                <form className="category-form" onSubmit={createCategory}>
                  <div>
                    <label htmlFor="category-name" className="visually-hidden">
                      Nombre de categoría
                    </label>
                    <input
                      id="category-name"
                      className="form-control"
                      placeholder="Escribe una nueva categoría"
                      value={name}
                      onChange={(event) => setName(event.target.value)}
                      maxLength="120"
                      required
                    />
                  </div>
                  <div>
                    <label htmlFor="category-create-comision" className="visually-hidden">
                      % Comisión Vendedor
                    </label>
                    <div className="input-group">
                      <input
                        id="category-create-comision"
                        className="form-control"
                        type="number"
                        min="0"
                        max="100"
                        step="0.01"
                        placeholder="% Comis."
                        value={createComision}
                        onChange={(event) => setCreateComision(event.target.value)}
                        title="% Comisión Vendedor"
                      />
                      <span className="input-group-text">%</span>
                    </div>
                  </div>
                  <button className="btn btn-primary">
                    <Plus size={18} />
                    Agregar
                  </button>
                </form>
                {error && <div className="alert alert-danger mt-3 mb-0">{error}</div>}
                {loading ? (
                  <p className="mt-4 text-secondary">Cargando categorías...</p>
                ) : (
                  <div className="category-table mt-4">
                    <div className="category-table-head">
                      <span>Orden</span>
                      <span>Categoría</span>
                      <span>Porcentaje</span>
                      <span>% Com. Vendedor</span>
                      <span>Catálogo Público</span>
                      <span>Estado</span>
                      <span>Acciones</span>
                    </div>
                    {categories.length ? (
                      categories.map((category) => (
                        <div className="category-row" key={category.id}>
                          <span className="category-order-badge">{category.orden ?? 0}</span>
                          <div className="category-name">
                            <span className="category-icon">
                              <Boxes size={18} />
                            </span>
                            <strong>{category.nombre}</strong>
                          </div>
                          <span className="category-percentage">
                            {category.usa_porcentaje_cliente ? "Cliente" : `${Number(category.porcentaje)}%`}
                          </span>
                          <span className="category-commission">{Number(category.comision_porcentaje ?? 0)}%</span>
                          <span className={category.en_catalogo_publico ? "status-active" : "status-inactive"}>
                            {category.en_catalogo_publico ? "Sí" : "No"}
                          </span>
                          <span className={category.activo ? "status-active" : "status-inactive"}>
                            {category.activo ? "Activa" : "Inactiva"}
                          </span>
                          <button
                            className="icon-button category-edit"
                            onClick={() => openEdit(category)}
                            aria-label={`Editar ${category.nombre}`}
                          >
                            <Pencil size={16} />
                          </button>
                        </div>
                      ))
                    ) : (
                      <p className="text-secondary p-4 mb-0">
                        Aún no hay categorías. Agrega la primera para comenzar.
                      </p>
                    )}
                  </div>
                )}
              </section>
            </div>
          </section>
          {editingCategory && (
            <div className="modal-backdrop-custom" role="presentation">
              <form
                className="category-modal"
                onSubmit={updateCategory}
                role="dialog"
                aria-modal="true"
                aria-labelledby="edit-category-title"
              >
                <header>
                  <div>
                    <p className="eyebrow">CATEGORIA</p>
                    <h2 id="edit-category-title">Editar categoría</h2>
                  </div>
                  <button
                    type="button"
                    className="icon-button"
                    onClick={() => setEditingCategory(null)}
                    aria-label="Cerrar edición"
                  >
                    <X size={19} />
                  </button>
                </header>
                <div className="modal-body-custom">
                  <label htmlFor="edit-category-name" className="form-label">
                    Nombre
                  </label>
                  <input
                    id="edit-category-name"
                    className="form-control"
                    value={editName}
                    onChange={(event) => setEditName(event.target.value)}
                    maxLength="120"
                    required
                    autoFocus
                  />
                  <div className="mt-3">
                    <label htmlFor="edit-category-order" className="form-label">
                      Orden
                    </label>
                    <input
                      id="edit-category-order"
                      className="form-control"
                      type="number"
                      step="1"
                      value={editOrden}
                      onChange={(event) => setEditOrden(event.target.value)}
                      required
                    />
                    <small className="form-text">
                      Número para definir la posición de la categoría en los listados y catálogo.
                    </small>
                  </div>
                  <div className="mt-3">
                    <label htmlFor="edit-category-comision" className="form-label">
                      % Comisión Vendedor
                    </label>
                    <div className="input-group">
                      <input
                        id="edit-category-comision"
                        className="form-control"
                        type="number"
                        min="0"
                        max="100"
                        step="0.01"
                        value={editComisionPorcentaje}
                        onChange={(event) => setEditComisionPorcentaje(event.target.value)}
                        required
                      />
                      <span className="input-group-text">%</span>
                    </div>
                    <small className="form-text">
                      Porcentaje de comisión para el vendedor en los productos de esta categoría.
                    </small>
                  </div>
                  <div className="status-toggle">
                    <div>
                      <strong>Usar porcentaje del cliente</strong>
                      <small>Aplica el porcentaje configurado para el cliente.</small>
                    </div>
                    <label className="switch">
                      <input
                        type="checkbox"
                        checked={editUsesCustomerPercentage}
                        onChange={(event) => setEditUsesCustomerPercentage(event.target.checked)}
                      />
                      <span />
                    </label>
                  </div>
                  {!editUsesCustomerPercentage && (
                    <div className="mt-3">
                      <label htmlFor="edit-category-percentage" className="form-label">
                        Porcentaje de la categoría
                      </label>
                      <input
                        id="edit-category-percentage"
                        className="form-control"
                        type="number"
                        min="0"
                        max="100"
                        step="0.01"
                        value={editPercentage}
                        onChange={(event) => setEditPercentage(event.target.value)}
                        required
                      />
                      <small className="form-text">
                        Se suma al precio base de los productos de esta categoría.
                      </small>
                    </div>
                  )}
                  <div className="status-toggle">
                    <div>
                      <strong>Mostrar en catálogo público</strong>
                      <small>Determina si la categoría es visible para los clientes.</small>
                    </div>
                    <label className="switch">
                      <input
                        type="checkbox"
                        checked={editEnCatalogoPublico}
                        onChange={(event) => setEditEnCatalogoPublico(event.target.checked)}
                      />
                      <span />
                    </label>
                  </div>
                  <div className="status-toggle">
                    <div>
                      <strong>Estado de la categoría</strong>
                      <small>Las categorías inactivas no aparecen al cliente.</small>
                    </div>
                    <label className="switch">
                      <input
                        type="checkbox"
                        checked={editActive}
                        onChange={(event) => setEditActive(event.target.checked)}
                      />
                      <span />
                    </label>
                  </div>
                </div>
                <footer>
                  <button
                    type="button"
                    className="btn btn-light"
                    onClick={() => setEditingCategory(null)}
                  >
                    Cancelar
                  </button>
                  <button className="btn btn-primary" disabled={saving}>
                    {saving ? "Guardando..." : <><Save size={17} />Guardar cambios</>}
                  </button>
                </footer>
              </form>
            </div>
          )}
        </>
      )}

      {/* Modal ¿A qué cliente se generará la venta? */}
      {(isVendedor || isAdmin) && modalGenerarVentaOpen && (
        <div className="modal-backdrop-custom" role="presentation">
          <form
            className="category-modal vendor-sale-modal"
            onSubmit={handleStartVendorSale}
            role="dialog"
            aria-modal="true"
            aria-labelledby="modal-generar-venta-title"
          >
            <header>
              <div>
                <p className="eyebrow">{isAdmin ? "GESTION COMERCIAL" : "MIS VENTAS"}</p>
                <h2 id="modal-generar-venta-title">¿A qué cliente se generará la venta?</h2>
              </div>
              <button
                type="button"
                className="icon-button"
                onClick={() => setModalGenerarVentaOpen(false)}
                aria-label="Cerrar modal"
              >
                <X size={19} />
              </button>
            </header>

            <div className="modal-body-custom">
              <p className="vendor-sale-modal-desc">
                {isAdmin
                  ? "Comprarás como si fueras este cliente registrado, aplicando sus precios, descuentos y condiciones comerciales. El pedido quedará registrado en el sistema."
                  : "Comprarás como si fueras este cliente registrado, aplicando sus descuentos y condiciones comerciales. La venta y su comisión quedarán registradas a tu cuenta de vendedor."}
              </p>

              <div className="mb-3">
                <label htmlFor="client-search-filter" className="form-label">
                  Filtrar por alias (fantasía), nombre o RUT
                </label>
                <div className="search-field w-100">
                  <Search size={16} />
                  <input
                    id="client-search-filter"
                    type="search"
                    className="form-control"
                    placeholder="Buscar por alias, nombre o RUT..."
                    value={clientFilter}
                    onChange={(e) => setClientFilter(e.target.value)}
                    autoFocus
                  />
                </div>
              </div>

              <div className="mb-2">
                <label htmlFor="select-cliente-venta" className="form-label">
                  Cliente (Alias · Razón Social · RUT)
                </label>
                <select
                  id="select-cliente-venta"
                  className="form-select"
                  value={selectedClientId}
                  onChange={(e) => setSelectedClientId(e.target.value)}
                  required
                >
                  <option value="">-- Selecciona un cliente --</option>
                  {filteredVendedorClients.map((cli) => (
                    <option key={cli.id} value={cli.id}>
                      {cli.alias ? `[${cli.alias}] ` : ""}{cli.nombre || "Sin razón social"} ({cli.rut || "Sin RUT"})
                    </option>
                  ))}
                </select>
                <small className="form-text text-muted mt-1 d-block">
                  Mostrando {filteredVendedorClients.length} de {vendedorClients.length} clientes activos.
                </small>
              </div>
            </div>

            <footer>
              <button
                type="button"
                className="btn btn-light"
                onClick={() => setModalGenerarVentaOpen(false)}
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={!selectedClientId || startingSale}
              >
                {startingSale ? (
                  "Cargando tienda..."
                ) : (
                  <>
                    <ShoppingBag size={17} />
                    Ingresar a Comprar
                  </>
                )}
              </button>
            </footer>
          </form>
        </div>
      )}
    </main>
  );
}

function ShopLegacy({ customer }) {
  const [products, setProducts] = useState([]);
  const [query, setQuery] = useState("");
  const [cart, setCart] = useState([]);
  const [orders, setOrders] = useState([]);
  const [view, setView] = useState("shop");
useEffect(() => {
    const timer = setTimeout(async () => {
      const { data } = await api.get("/productos", { params: { search: query || undefined, customer_id: customer.id } });
      setProducts(data);
    }, 200);
    return () => clearTimeout(timer);
  }, [query, customer.id]);

  async function loadOrders() {
    const { data } = await api.get(`/clientes/${customer.id}/pedidos`);
    setOrders(data);
    setView("orders");
  }

  function add(product) {
    setCart((current) => {
      const previous = current.find((item) => item.id === product.id);
      return previous ? current.map((item) => item.id === product.id ? { ...item, quantity: item.quantity + 1 } : item) : [...current, { ...product, quantity: 1 }];
    });
    Swal.fire({ icon: "success", title: "Producto agregado al carrito.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
  }

  const total = cart.reduce((sum, item) => sum + Number(item.precio_cliente ?? item.precio) * item.quantity, 0);
  return <main className="customer-app"><header className="customer-topbar"><div className="container d-flex align-items-center justify-content-between"><div className="customer-brand"><BrandMark /><strong>Distribuidora Tridente</strong></div><button className="btn btn-light btn-sm" onClick={loadOrders}><ClipboardList size={17} />Mis pedidos</button></div></header><div className="container py-4 py-lg-5"><header className="customer-heading"><p className="eyebrow">PORTAL DE PEDIDOS</p><h1>Hola, {customer.nombre}</h1><p>Selecciona los productos que necesitas para tu próximo despacho.</p></header>
    {view === "orders" ? <section className="content-panel"><button className="btn btn-link px-0 mb-3" onClick={() => setView("shop")}>Volver al catálogo</button><h2>Pedidos pendientes</h2>{orders.length ? orders.map((order) => <article className="order-row" key={order.id}><strong>{order.estado}</strong><span>{money.format(order.total)}</span><span>{order.detalles.length} productos</span></article>) : <p className="text-secondary mb-0">No hay pedidos pendientes.</p>}</section> : <div className="row g-4"><section className="col-lg-8"><div className="search-field"><Search size={20} /><label htmlFor="search" className="visually-hidden">Buscar producto</label><input id="search" className="form-control form-control-lg" placeholder="Buscar por producto o código" value={query} onChange={(event) => setQuery(event.target.value)} /></div>
      <div className="product-grid mt-4">{products.map((product) => <article className="product" key={product.id}><div className={`product-image ${((product.categoria?.nombre || (typeof categoryName === 'function' ? categoryName(product.categoria_id) : '') || "").toUpperCase().trim() === "DESECHABLES") ? "product-image-desechables" : ""}`}>{product.imagen_url ? <img src={product.imagen_url} alt="" /> : <Package size={30} />}</div><div className="product-meta"><small>{product.codigo}</small>{product.tiene_caja && product.cantidad_caja ? <small className="product-caja-badge">Caja x{product.cantidad_caja}</small> : null}</div><h2>{product.nombre}</h2><strong>{money.format(product.precio_cliente ?? product.precio)}</strong><button className="btn btn-outline-primary mt-3" onClick={() => add(product)}><Plus size={17} />Agregar</button></article>)}</div></section>
      <aside className="col-lg-4">
        <div className="cart">
          <div className="cart-title">
            <ShoppingBag size={20} />
            <h2>Tu carrito</h2>
          </div>
          {cart.length === 0 ? (
            <p className="text-secondary mb-0">Aún no agregas productos.</p>
          ) : (
            <>
              <div className="cart-items">
                {cart.map((item) => {
                  const itemPrice = Number(item.precio_cliente ?? item.precio);
                  const itemSubtotal = itemPrice * item.quantity;
                  return (
                    <div className="cart-line" key={item.id}>
                      <div className="cart-item-info">
                        <span className="cart-item-name" title={item.nombre}>{item.nombre}</span>
                        <small className="cart-item-price">
                          {money.format(itemPrice)} c/u · <strong className="text-primary">{money.format(itemSubtotal)}</strong>
                        </small>
                      </div>
                      <div className="cart-stepper">
                        <button
                          type="button"
                          className={`cart-stepper-btn minus ${item.quantity === 1 ? "is-trash" : ""}`}
                          onClick={() =>
                            setCart((current) =>
                              current
                                .map((line) => (line.id === item.id ? { ...line, quantity: line.quantity - 1 } : line))
                                .filter((line) => line.quantity > 0)
                            )
                          }
                          title={item.quantity === 1 ? "Eliminar del pedido" : "Restar 1"}
                          aria-label="Restar unidad"
                        >
                          {item.quantity === 1 ? <Trash2 size={14} strokeWidth={2.2} /> : <Minus size={14} strokeWidth={2.5} />}
                        </button>
                        <span className="cart-stepper-val">{item.quantity}</span>
                        <button
                          type="button"
                          className="cart-stepper-btn plus"
                          onClick={() =>
                            setCart((current) =>
                              current.map((line) => (line.id === item.id ? { ...line, quantity: line.quantity + 1 } : line))
                            )
                          }
                          title="Sumar 1"
                          aria-label="Sumar unidad"
                        >
                          <Plus size={14} strokeWidth={2.5} />
                        </button>

                      </div>
                    </div>
                  );
                })}
              </div>
              <hr />
              <div className="d-flex justify-content-between">
                <strong>Total</strong>
                <strong>{money.format(total)}</strong>
              </div>
              <button className="btn btn-primary w-100 mt-3" disabled>
                Selecciona dirección para finalizar
              </button>
            </>
          )}
        </div>
      </aside>
    </div>
    }
  </div>
</main>;
}



function CustomerProfile({ customer, onProfileUpdated }) {
  const [profile, setProfile] = useState(customer);
  const [form, setForm] = useState({ nombre: customer.nombre ?? "", celular: customer.celular ?? "" });
  const [address, setAddress] = useState({ direccion: "", comuna: "", principal: false, activo: true });
  const [password, setPassword] = useState({ current_password: "", new_password: "" });
  const [error, setError] = useState("");

  useEffect(() => {
    setProfile(customer);
    setForm({ nombre: customer.nombre ?? "", celular: customer.celular ?? "" });
  }, [customer]);

  async function refreshProfile() {
    const { data } = await api.get("/cliente/perfil");
    setProfile(data);
    onProfileUpdated(data);
  }

  async function saveProfile(event) {
    event.preventDefault();
    try {
      const { data } = await api.put("/cliente/perfil", form);
      setProfile(data);
      onProfileUpdated(data);
      Swal.fire({ icon: "success", title: "Tus datos fueron actualizados.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      setError("");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible actualizar tus datos.");
    }
  }

  async function saveAddress(event) {
    event.preventDefault();
    try {
      await api.post("/cliente/perfil/direcciones", address);
      await refreshProfile();
      setAddress({ direccion: "", comuna: "", principal: false, activo: true });
      Swal.fire({ icon: "success", title: "Dirección agregada correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      setError("");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible guardar la dirección.");
    }
  }

  async function updateAddress(item, updates) {
    try {
      await api.put(`/cliente/perfil/direcciones/${item.id}`, { ...item, ...updates });
      await refreshProfile();
      Swal.fire({ icon: "success", title: "Dirección actualizada correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      setError("");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible actualizar la dirección.");
    }
  }

  async function changePassword(event) {
    event.preventDefault();
    try {
      await api.put("/cliente/perfil/clave", password);
      setPassword({ current_password: "", new_password: "" });
      Swal.fire({ icon: "success", title: "Contraseña actualizada correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      setError("");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible cambiar la contraseña.");
    }
  }

  return (
    <>
      {error && <div className="alert alert-danger">{error}</div>}
      <div className="row g-4">
        <section className="col-xl-7">
          <form className="content-panel" onSubmit={saveProfile}>
            <div className="panel-heading">
              <div>
                <h2>Datos personales</h2>
                <p>El RUT y correo no se pueden modificar.</p>
              </div>
            </div>
            <div className="row g-3">
              <label className="col-md-6">
                RUT
                <input className="form-control" value={profile.rut ?? ""} disabled />
              </label>
              <label className="col-md-6">
                Correo electrónico
                <input className="form-control" value={profile.correo ?? ""} disabled />
              </label>
              <label className="col-md-6">
                Nombre
                <input
                  className="form-control"
                  value={form.nombre}
                  onChange={(event) => setForm({ ...form, nombre: event.target.value })}
                />
              </label>
              <label className="col-md-6">
                Celular
                <input
                  className="form-control"
                  value={form.celular}
                  onChange={(event) => setForm({ ...form, celular: event.target.value })}
                />
              </label>
            </div>
            <button className="btn btn-primary mt-4">Guardar datos</button>
          </form>
          <form className="content-panel mt-4" onSubmit={changePassword}>
            <div className="panel-heading">
              <div>
                <h2>Cambiar contraseña</h2>
                <p>Usa al menos 8 caracteres.</p>
              </div>
            </div>
            <label className="form-label">Contraseña actual</label>
            <input
              className="form-control"
              type="password"
              value={password.current_password}
              onChange={(event) => setPassword({ ...password, current_password: event.target.value })}
              required
            />
            <label className="form-label mt-3">Nueva contraseña</label>
            <input
              className="form-control"
              type="password"
              minLength="8"
              value={password.new_password}
              onChange={(event) => setPassword({ ...password, new_password: event.target.value })}
              required
            />
            <button className="btn btn-primary mt-4">Cambiar contraseña</button>
          </form>
        </section>
        <section className="col-xl-5">
          <div className="content-panel">
            <div className="panel-heading">
              <div>
                <h2>Direcciones</h2>
                <p>Debe existir una dirección principal activa.</p>
              </div>
            </div>
            {profile.direcciones?.map((item) => (
              <div className="border rounded p-3 mb-2" key={item.id}>
                <strong>{item.direccion}</strong>
                <small className="d-block text-secondary">{item.comuna || "Sin comuna"}</small>
                <button
                  className="btn btn-outline-primary btn-sm mt-2 me-2"
                  type="button"
                  disabled={item.principal}
                  onClick={() => updateAddress(item, { principal: true })}
                >
                  {item.principal ? "Principal" : "Marcar principal"}
                </button>
                <button
                  className="btn btn-outline-secondary btn-sm mt-2"
                  type="button"
                  disabled={item.principal && item.activo}
                  onClick={() => updateAddress(item, { activo: !item.activo })}
                >
                  {item.activo ? "Desactivar" : "Activar"}
                </button>
              </div>
            ))}
            <hr />
            <form onSubmit={saveAddress}>
              <label className="form-label">Nueva dirección</label>
              <input
                className="form-control"
                value={address.direccion}
                onChange={(event) => setAddress({ ...address, direccion: event.target.value })}
                required
              />
              <label className="form-label mt-3">Comuna</label>
              <input
                className="form-control"
                value={address.comuna}
                onChange={(event) => setAddress({ ...address, comuna: event.target.value })}
              />
              <label className="form-check mt-3">
                <input
                  className="form-check-input"
                  type="checkbox"
                  checked={address.principal}
                  onChange={(event) => setAddress({ ...address, principal: event.target.checked })}
                />
                <span className="ms-2">Usar como principal</span>
              </label>
              <button className="btn btn-primary mt-3">Agregar dirección</button>
            </form>
          </div>
        </section>
      </div>
    </>
  );
}

function CustomerAccount({ customer, tab, onTabChange, onProfileUpdated, onLogout }) {
  const [profile, setProfile] = useState(customer);
  const [form, setForm] = useState({ nombre: customer.nombre ?? "", celular: customer.celular ?? "" });
  const [address, setAddress] = useState({ direccion: "", comuna: "", principal: false, activo: true });
  const [password, setPassword] = useState({ current_password: "", new_password: "" });
const [error, setError] = useState("");

  async function refreshProfile() {
    const { data } = await api.get("/cliente/perfil");
    setProfile(data);
    setForm({ nombre: data.nombre ?? "", celular: data.celular ?? "" });
    onProfileUpdated(data);
  }

  async function savePersonal(event) {
    event.preventDefault();
    try {
      const { data } = await api.put("/cliente/perfil", form);
      setProfile(data);
      onProfileUpdated(data);
      Swal.fire({ icon: "success", title: "Tus datos personales fueron actualizados.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      setError("");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible actualizar tus datos.");
    }
  }

  async function saveAddress(event) {
    event.preventDefault();
    try {
      await api.post("/cliente/perfil/direcciones", address);
      await refreshProfile();
      setAddress({ direccion: "", comuna: "", principal: false, activo: true });
      Swal.fire({ icon: "success", title: "Dirección agregada correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      setError("");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible guardar la dirección.");
    }
  }

  async function updateAddress(item, updates) {
    try {
      await api.put(`/cliente/perfil/direcciones/${item.id}`, { ...item, ...updates });
      await refreshProfile();
      Swal.fire({ icon: "success", title: "Dirección actualizada correctamente.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      setError("");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible actualizar la dirección.");
    }
  }

  async function changePassword(event) {
    event.preventDefault();
    try {
      await api.put("/cliente/perfil/clave", password);
      setPassword({ current_password: "", new_password: "" });
      Swal.fire({ icon: "success", title: "Contraseña actualizada. Enviamos un acuse a tu correo electrónico.", toast: true, position: "top-end", showConfirmButton: false, timer: 2500, timerProgressBar: true });
      setError("");
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible cambiar la contraseña.");
    }
  }

  const content = tab === "personal" ? <form className="content-panel account-panel" onSubmit={savePersonal}><div className="panel-heading"><div><h2>Datos personales</h2><p>El RUT y correo electrónico son datos de acceso y no se pueden modificar.</p></div></div><div className="row g-3"><label className="col-md-6">RUT<input className="form-control" value={profile.rut ?? ""} disabled /></label><label className="col-md-6">Correo electrónico<input className="form-control" value={profile.correo ?? ""} disabled /></label><label className="col-md-6">Nombre<input className="form-control" value={form.nombre} onChange={(event) => setForm({ ...form, nombre: event.target.value })} /></label><label className="col-md-6">Celular<input className="form-control" value={form.celular} onChange={(event) => setForm({ ...form, celular: event.target.value })} /></label></div><button className="btn btn-primary mt-4">Guardar datos</button></form> : tab === "addresses" ? <section className="content-panel account-panel"><div className="panel-heading"><div><h2>Direcciones</h2><p>Mantén una dirección principal activa para realizar pedidos.</p></div></div><div className="account-addresses">{profile.direcciones?.length ? profile.direcciones.map((item) => <article className="account-address" key={item.id}><div><strong>{item.direccion}</strong><small>{item.comuna || "Sin comuna"}</small></div><div className="account-address-actions"><button className="btn btn-outline-primary btn-sm" type="button" disabled={item.principal} onClick={() => updateAddress(item, { principal: true })}>{item.principal ? "Principal" : "Marcar principal"}</button><button className="btn btn-outline-secondary btn-sm" type="button" disabled={item.principal && item.activo} onClick={() => updateAddress(item, { activo: !item.activo })}>{item.activo ? "Desactivar" : "Activar"}</button></div></article>) : <p className="text-secondary mb-4">Aún no tienes direcciones registradas.</p>}</div><form className="account-address-form" onSubmit={saveAddress}><h3>Agregar dirección</h3><div className="row g-3"><label className="col-md-7">Dirección<input className="form-control" value={address.direccion} onChange={(event) => setAddress({ ...address, direccion: event.target.value })} required /></label><label className="col-md-5">Comuna<input className="form-control" value={address.comuna} onChange={(event) => setAddress({ ...address, comuna: event.target.value })} /></label></div><label className="form-check mt-3"><input className="form-check-input" type="checkbox" checked={address.principal} onChange={(event) => setAddress({ ...address, principal: event.target.checked })} /><span className="ms-2">Usar como dirección principal</span></label><button className="btn btn-primary mt-3">Agregar dirección</button></form></section> : <form className="content-panel account-panel account-password-panel" onSubmit={changePassword}><div className="panel-heading"><div><h2>Cambiar contraseña</h2><p>Al confirmar el cambio se enviará un acuse a {profile.correo}.</p></div></div><label className="form-label">Contraseña actual</label><input className="form-control" type="password" value={password.current_password} onChange={(event) => setPassword({ ...password, current_password: event.target.value })} required /><label className="form-label mt-3">Nueva contraseña</label><input className="form-control" type="password" minLength="8" value={password.new_password} onChange={(event) => setPassword({ ...password, new_password: event.target.value })} required /><button className="btn btn-primary mt-4">Cambiar contraseña</button></form>;

  return <main className="customer-portal"><aside className="customer-sidebar"><div className="customer-brand"><BrandMark /><strong>Distribuidora Tridente</strong></div><p className="sidebar-label">MENU PRINCIPAL</p><nav className="customer-nav"><span className="customer-nav-title"><ClipboardList size={19} />Pedidos</span><button type="button" onClick={() => onTabChange("orders")}><ShoppingBag size={17} />Volver a pedidos</button><span className="customer-nav-title account-nav-title"><Users size={19} />Mis datos</span><div className="customer-submenu"><button className={tab === "personal" ? "active" : ""} type="button" onClick={() => onTabChange("personal")}><Users size={16} />Personal</button><button className={tab === "addresses" ? "active" : ""} type="button" onClick={() => onTabChange("addresses")}><MapPin size={16} />Direcciones</button><button className={tab === "password" ? "active" : ""} type="button" onClick={() => onTabChange("password")}><Settings size={16} />Cambiar contraseña</button></div></nav><div className="customer-profile"><span>{(profile.nombre || profile.rut || "CL").slice(0, 2).toUpperCase()}</span><div><strong>{profile.nombre || "Cliente"}</strong><small>Sesión activa</small></div></div><button className="logout-button" onClick={onLogout}><LogOut size={18} />Cerrar sesión</button></aside><section className="customer-workspace"><header className="customer-portal-header"><div><p className="eyebrow">MIS DATOS</p><h1>{tab === "personal" ? "Personal" : tab === "addresses" ? "Direcciones" : "Cambiar contraseña"}</h1></div></header><div className="customer-content">{error && <div className="alert alert-danger">{error}</div>}{content}</div></section></main>;
}

function FocusGroupButton({ onClick, className = "" }) {
  return (
    <button
      type="button"
      className={`btn-focus-group ${className}`}
      onClick={onClick}
      title="¿Qué producto quisieras que vendiéramos? - Participa en nuestro Focus Group"
      aria-label="¿Qué producto quisieras que vendiéramos?"
    >
      <span className="focus-group-sparkle-pill">
        <Sparkles size={15} />
      </span>
      <span className="focus-group-tag">Focus Group</span>
      <span className="focus-group-text">¿Qué producto quisieras que vendiéramos?</span>
    </button>
  );
}

const FOCUS_GROUP_SURVEY_OPTIONS = [
  "Vasos de plástico, bolsas de papel y otros desechables",
  "Snacks y comida húmeda para perros, comida para perros y gatos",
  "Comida mexicana (tortillas de tacos, burritos, sazonador)",
  "Salsa de tomates y pastas",
  "Aderezos",
  "Artículos de aseo e higiene",
  "Alimentos enlatados (atún, champiñones u otros)",
];

function FocusGroupModal({ isOpen, onClose, customer }) {
  const [selectedOptions, setSelectedOptions] = useState([]);
  const [otherChecked, setOtherChecked] = useState(false);
  const [otherText, setOtherText] = useState("");
  const [comments, setComments] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!isOpen) {
      setSelectedOptions([]);
      setOtherChecked(false);
      setOtherText("");
      setComments("");
      setSubmitting(false);
      return;
    }
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prevOverflow;
    };
  }, [isOpen]);

  if (!isOpen) return null;

  function toggleOption(opt) {
    setSelectedOptions((prev) =>
      prev.includes(opt) ? prev.filter((item) => item !== opt) : [...prev, opt]
    );
  }

  function handleOtherCheckboxToggle() {
    setOtherChecked((prev) => !prev);
  }

  function handleOtherTextChange(val) {
    setOtherText(val);
    if (val.trim() && !otherChecked) {
      setOtherChecked(true);
    }
  }

  const isOtherActive = otherChecked || Boolean(otherText.trim());
  const hasSelections = selectedOptions.length > 0 || Boolean(otherText.trim());

  async function handleSubmit(e) {
    e.preventDefault();
    const cleanOther = otherText.trim();
    if (!hasSelections) {
      Swal.fire({
        icon: "warning",
        title: "Selecciona una opción",
        text: "Por favor marca al menos una de las opciones o escribe tu sugerencia en 'Otro'.",
        confirmButtonColor: "#146cce",
      });
      return;
    }

    setSubmitting(true);
    try {
      await api.post("/cliente/sugerencia-producto", {
        opciones: selectedOptions,
        otro: cleanOther || null,
        comentarios: comments.trim() || null,
      });

      onClose();
      const count = selectedOptions.length + (cleanOther ? 1 : 0);
      Swal.fire({
        icon: "success",
        title: "¡Muchas gracias por tus respuestas!",
        html: `Hemos registrado tu selección (${count} producto${count > 1 ? "s" : ""}).<br/><br/>Se ha notificado al equipo de administración para evaluar su pronta incorporación al catálogo de <b>Distribuidora Tridente</b>.`,
        confirmButtonColor: "#146cce",
        confirmButtonText: "Entendido",
      });
    } catch (err) {
      const detail = err.response?.data?.detail || "No fue posible registrar tu sugerencia. Inténtalo nuevamente.";
      Swal.fire({
        icon: "error",
        title: "Error al enviar",
        text: detail,
        confirmButtonColor: "#146cce",
      });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="modal-backdrop-custom" onClick={() => !submitting && onClose()}>
      <form
        className="category-modal product-modal focus-group-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="focus-group-title"
        onClick={(e) => e.stopPropagation()}
        onSubmit={handleSubmit}
      >
        <header className="focus-group-header">
          <div className="focus-group-title-group">
            <span className="eyebrow d-flex align-items-center gap-1">
              <Sparkles size={14} /> FOCUS GROUP • DISTRIBUIDORA TRIDENTE
            </span>
            <h2 id="focus-group-title">¿Qué producto quisieras que vendiéramos?</h2>
          </div>
          <button
            className="icon-button"
            type="button"
            onClick={onClose}
            disabled={submitting}
            aria-label="Cerrar ventana"
          >
            <X size={19} />
          </button>
        </header>

        <div className="modal-body-custom">
          <div className="focus-group-survey-card">
            <div className="focus-group-survey-header">
              <h3 className="focus-group-survey-title">
                ¿Qué productos te gustaría que incorporáramos a nuestro catálogo?{" "}
                <span className="focus-group-survey-sub">Marca todos los que te interesen.</span>
              </h3>
            </div>

              <div className="focus-group-options-list" role="group" aria-label="Opciones de catálogo">
                {FOCUS_GROUP_SURVEY_OPTIONS.map((opt, index) => {
                  const isChecked = selectedOptions.includes(opt);
                  return (
                    <label
                      key={index}
                      className={`focus-group-option-row ${isChecked ? "is-selected" : ""}`}
                    >
                      <input
                        type="checkbox"
                        className="focus-group-native-checkbox"
                        checked={isChecked}
                        onChange={() => toggleOption(opt)}
                        disabled={submitting}
                      />
                      <span className="focus-group-custom-box" aria-hidden="true">
                        {isChecked && <Check size={14} strokeWidth={3.2} />}
                      </span>
                      <span className="focus-group-option-label">{opt}</span>
                    </label>
                  );
                })}

                {/* Opción Otro: */}
                <div className={`focus-group-option-row focus-group-other-row ${isOtherActive ? "is-selected" : ""}`}>
                  <label className="focus-group-other-check-label">
                    <input
                      type="checkbox"
                      className="focus-group-native-checkbox"
                      checked={isOtherActive}
                      onChange={handleOtherCheckboxToggle}
                      disabled={submitting}
                    />
                    <span className="focus-group-custom-box" aria-hidden="true">
                      {isOtherActive && <Check size={14} strokeWidth={3.2} />}
                    </span>
                    <span className="focus-group-option-label focus-group-other-text-label">Otro:</span>
                  </label>
                  <div className="focus-group-other-input-wrap">
                    <input
                      type="text"
                      className="focus-group-other-input"
                      value={otherText}
                      onChange={(e) => handleOtherTextChange(e.target.value)}
                      placeholder="Escribe aquí otro producto..."
                      maxLength={255}
                      disabled={submitting}
                      onFocus={() => {
                        if (!otherChecked) setOtherChecked(true);
                      }}
                    />
                  </div>
                </div>
              </div>
            </div>

            {/* Comentarios o sugerencias adicionales */}
            <div className="mt-3">
              <label htmlFor="focus-comments-input" className="form-label text-muted small fw-semibold">
                Comentarios, formatos o marcas preferidas <span className="fw-normal">(Opcional)</span>:
              </label>
              <textarea
                id="focus-comments-input"
                className="form-control form-control-sm"
                rows={2}
                placeholder="Ej: Formato familiar, cajas de 24 un., marcas específicas, etc."
                value={comments}
                onChange={(e) => setComments(e.target.value)}
                maxLength={1000}
                disabled={submitting}
              />
            </div>

            <div className="focus-group-client-info mt-3">
              <div className="d-flex align-items-center gap-2">
                <User size={15} className="text-primary flex-shrink-0" />
                <span className="small text-muted">
                  Respuesta emitida por: <strong className="text-dark">{customer?.nombre || customer?.rut || "Cliente"}</strong>
                  {customer?.correo ? ` (${customer.correo})` : ""}
                </span>
              </div>
            </div>
          </div>

          <footer className="focus-group-footer">
            <button
              className="btn btn-light"
              type="button"
              onClick={onClose}
              disabled={submitting}
            >
              Cancelar
            </button>
            <button
              className="btn btn-primary d-inline-flex align-items-center gap-2"
              type="submit"
              disabled={submitting || !hasSelections}
            >
              {submitting ? (
                <>
                  <span className="spinner-border spinner-border-sm" role="status" aria-hidden="true" />
                  Enviando respuestas...
                </>
              ) : (
                <>
                  <Send size={15} />
                  Enviar respuestas
                </>
              )}
            </button>
          </footer>
      </form>
    </div>
  );
}

function StockNoticeModal({ product, customer, onClose, onConfirm }) {
  const [notifyCheck, setNotifyCheck] = useState(true);
  const [email, setEmail] = useState(customer?.correo || "");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!product) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prevOverflow;
    };
  }, [product]);

  if (!product) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!notifyCheck) {
      Swal.fire({
        icon: "info",
        title: "Aviso de stock",
        text: "Debes marcar la casilla para que podamos avisarte por correo cuando exista stock.",
        confirmButtonColor: "#146cce",
      });
      return;
    }
    const cleanEmail = email.trim();
    if (!cleanEmail || !cleanEmail.includes("@")) {
      Swal.fire({
        icon: "warning",
        title: "Correo requerido",
        text: "Por favor ingresa un correo electrónico válido para enviarte el aviso.",
        confirmButtonColor: "#146cce",
      });
      return;
    }
    setSubmitting(true);
    try {
      await onConfirm(product.id, cleanEmail);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-backdrop-custom" onClick={() => !submitting && onClose()}>
      <form
        className="category-modal product-modal stock-notice-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="stock-notice-title"
        onClick={(e) => e.stopPropagation()}
        onSubmit={handleSubmit}
      >
        <header className="stock-notice-header">
          <div className="stock-notice-title-group">
            <span className="eyebrow d-flex align-items-center gap-1 text-warning-emphasis">
              <AlertCircle size={15} className="text-warning" /> AVISO DE STOCK
            </span>
            <h2 id="stock-notice-title">
              En este momento no tenemos stock, ¿quieres que te avisemos cuando exista stock?
            </h2>
          </div>
          <button
            className="icon-button"
            type="button"
            onClick={onClose}
            disabled={submitting}
            aria-label="Cerrar ventana"
          >
            <X size={19} />
          </button>
        </header>

        <div className="modal-body-custom">
            {/* Tarjeta del producto seleccionado */}
            <div className="stock-notice-product-card d-flex align-items-center gap-3 p-3 mb-3 rounded-3" style={{ background: "#f8fafc", border: "1px solid #e2e8f0" }}>
              <div
                className="stock-notice-img-box d-flex align-items-center justify-content-center rounded-2 overflow-hidden flex-shrink-0"
                style={{ width: "64px", height: "64px", background: "#ffffff", border: "1px solid #cbd5e1" }}
              >
                {productImageSource(product.imagen_url) ? (
                  <img src={productImageSource(product.imagen_url)} alt={product.nombre} style={{ width: "100%", height: "100%", objectFit: "contain" }} />
                ) : (
                  <Package size={28} className="text-muted" />
                )}
              </div>
              <div className="flex-grow-1 min-w-0">
                <span className="badge bg-danger-subtle text-danger border border-danger-subtle mb-1" style={{ fontSize: "0.75rem" }}>
                  Sin stock disponible
                </span>
                <h4 className="text-truncate mb-1" style={{ fontSize: "1rem", fontWeight: 700, color: "#0f172a" }}>
                  {product.nombre}
                </h4>
                <small className="text-muted" style={{ fontSize: "0.82rem" }}>
                  Código: <span className="font-monospace fw-semibold">{product.codigo}</span>
                </small>
              </div>
            </div>

            {/* Checkbox solicitado por el usuario */}
            <div className="stock-notice-check-card p-3 rounded-3 mb-3" style={{ background: "#eff6ff", border: "1px solid #bfdbfe" }}>
              <label className="d-flex align-items-start gap-2 mb-0" style={{ cursor: "pointer", userSelect: "none" }}>
                <input
                  type="checkbox"
                  className="form-check-input mt-1"
                  style={{ width: "1.25rem", height: "1.25rem", cursor: "pointer", flexShrink: 0 }}
                  checked={notifyCheck}
                  onChange={(e) => setNotifyCheck(e.target.checked)}
                  disabled={submitting}
                />
                <div>
                  <span style={{ fontSize: "0.94rem", fontWeight: 650, color: "#1e3a8a", display: "block", lineHeight: 1.35 }}>
                    Sí, deseo que me avisen automáticamente por correo cuando el producto vuelva a tener más de 1 en stock.
                  </span>
                  <small style={{ color: "#3b82f6", display: "block", marginTop: "4px", fontSize: "0.8rem" }}>
                    Nuestro sistema te enviará una notificación instantánea al momento en que haya reposición disponible.
                  </small>
                </div>
              </label>
            </div>

            {/* Campo de Correo Electrónico del cliente */}
            {notifyCheck && (
              <div className="mb-2">
                <label className="form-label fw-semibold" style={{ fontSize: "0.88rem", color: "#334155" }} htmlFor="stock-notice-email">
                  Correo electrónico para la notificación:
                </label>
                <div className="input-group">
                  <span className="input-group-text bg-white text-muted">
                    <Mail size={16} />
                  </span>
                  <input
                    id="stock-notice-email"
                    type="email"
                    className="form-control"
                    placeholder="ejemplo@correo.cl"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                    disabled={submitting}
                  />
                </div>
                <small className="text-muted" style={{ fontSize: "0.78rem" }}>
                  Recibirás el aviso en esta casilla cuando el stock supere 1 unidad.
                </small>
              </div>
            )}
          </div>

          <footer className="d-flex justify-content-end gap-2 p-3 border-top" style={{ background: "#ffffff" }}>
            <button
              type="button"
              className="btn btn-light"
              onClick={onClose}
              disabled={submitting}
            >
              Cancelar
            </button>
            <button
              type="submit"
              className="btn btn-primary d-flex align-items-center gap-2"
              disabled={submitting || !notifyCheck}
            >
              {submitting ? (
                <>
                  <span className="spinner-border spinner-border-sm" role="status" aria-hidden="true" />
                  Guardando...
                </>
              ) : (
                <>
                  <Bell size={16} />
                  Avisarme cuando exista stock
                </>
              )}
            </button>
          </footer>
      </form>
    </div>
  );
}

function Shop({ customer, onLogout, onProfileUpdated, vendorSession, onExitVendorMode }) {
  const [products, setProducts] = useState([]);
  const [loadingProducts, setLoadingProducts] = useState(true);
  const [totalProducts, setTotalProducts] = useState(0);
  const [categories, setCategories] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState("");
  const [publicidades, setPublicidades] = useState([]);
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [cart, setCart] = useState([]);
  const [selectedAddress, setSelectedAddress] = useState(() => customer.direcciones?.find((address) => address.principal && address.activo)?.id ?? customer.direcciones?.find((address) => address.activo)?.id ?? "");
  const [section, setSection] = useState("create");
  const [orders, setOrders] = useState([]);
  const [historyFilters, setHistoryFilters] = useState({ estado: "Pedido", codigo: "", desde: "", hasta: "" });
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [suggestionModalOpen, setSuggestionModalOpen] = useState(false);
  const [stockNoticeProduct, setStockNoticeProduct] = useState(null);
  const [pendingStockNotices, setPendingStockNotices] = useState([]);
  const [lightboxProduct, setLightboxProduct] = useState(null);
  const [isListening, setIsListening] = useState(false);
  const [cartDrawerOpen, setCartDrawerOpen] = useState(false);
  const recognitionRef = useRef(null);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort();
        } catch {
          // Ignorar
        }
      }
    };
  }, []);

  const toggleVoiceSearch = () => {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      Swal.fire({
        icon: "info",
        title: "Navegador no compatible",
        text: "Tu navegador no cuenta con soporte nativo para reconocimiento de voz Web Speech API. Te sugerimos usar Google Chrome, Microsoft Edge o Safari.",
        confirmButtonColor: "#0284c7",
      });
      return;
    }

    if (isListening) {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // Ignorar
        }
      }
      setIsListening(false);
      return;
    }

    try {
      const recognition = new SpeechRecognition();
      recognition.lang = "es-CL";
      recognition.continuous = false;
      recognition.interimResults = true;
      recognitionRef.current = recognition;

      recognition.onstart = () => {
        setIsListening(true);
      };

      recognition.onresult = (event) => {
        let interim = "";
        let final = "";
        for (let i = 0; i < event.results.length; ++i) {
          const item = event.results[i];
          if (item.isFinal) {
            final += item[0].transcript;
          } else {
            interim += item[0].transcript;
          }
        }
        const spoken = (final || interim).trim().replace(/\.$/, "");
        if (spoken) {
          setQuery(spoken);
        }
      };

      recognition.onerror = (event) => {
        console.warn("Reconocimiento de voz:", event.error);
        if (event.error === "not-allowed" || event.error === "service-not-allowed") {
          Swal.fire({
            icon: "warning",
            title: "Permiso de micrófono requerido",
            text: "Por favor permite el acceso al micrófono en tu navegador para dictar el nombre del producto.",
            confirmButtonColor: "#0284c7",
          });
        }
        setIsListening(false);
      };

      recognition.onend = () => {
        setIsListening(false);
      };

      recognition.start();
    } catch (err) {
      console.error("Error al iniciar dictado de voz:", err);
      setIsListening(false);
    }
  };

  // Cargar avisos de stock pendientes de este cliente
  useEffect(() => {
    async function loadPendingStockNotices() {
      try {
        const { data } = await api.get("/cliente/avisos-stock/pendientes");
        if (Array.isArray(data)) {
          setPendingStockNotices(data);
        }
      } catch {
        // Silencioso
      }
    }
    if (customer?.id) {
      loadPendingStockNotices();
    }
  }, [customer?.id]);

  function handleOpenStockNotice(product) {
    setStockNoticeProduct(product);
  }

  async function handleConfirmStockNotice(productId, email) {
    try {
      await api.post("/cliente/avisos-stock", {
        producto_id: productId,
        correo: email,
      });
      setPendingStockNotices((prev) => [...new Set([...prev, productId])]);
      setStockNoticeProduct(null);
      Swal.fire({
        icon: "success",
        title: "¡Aviso programado!",
        html: `Te notificaremos automáticamente a <b>${email}</b> apenas el producto vuelva a tener más de 1 unidad en stock.`,
        confirmButtonColor: "#146cce",
        confirmButtonText: "Entendido",
      });
    } catch (err) {
      const detail = err.response?.data?.detail || "No fue posible registrar la solicitud de aviso.";
      Swal.fire({
        icon: "error",
        title: "Error al registrar aviso",
        text: detail,
        confirmButtonColor: "#146cce",
      });
    }
  }

  async function loadPublicidades() {
    try {
      const { data } = await api.get("/publicidades", { params: { customer_id: customer.id } });
      setPublicidades(data);
    } catch {
      // Ignorar si falla la publicidad
    }
  }

  const PAGE_SIZE = 15;
  const isInitialShopLoad = useRef(true);
  const prevCategory = useRef(selectedCategory);
  const prevPage = useRef(page);

  async function loadProducts() {
    setLoadingProducts(true);
    try {
      const { data } = await api.get("/productos", { params: { category_id: selectedCategory || undefined, search: query || undefined, customer_id: customer.id, page, page_size: PAGE_SIZE } });
      setProducts(data.items);
      setTotalProducts(data.total);
    } catch {
      setError("No fue posible cargar los productos.");
    } finally {
      setLoadingProducts(false);
      isInitialShopLoad.current = false;
      prevCategory.current = selectedCategory;
      prevPage.current = page;
    }
  }

  useEffect(() => { setPage(1); }, [query, selectedCategory]);

  useEffect(() => {
    if (isInitialShopLoad.current) {
      loadProducts();
    } else {
      const timer = setTimeout(loadProducts, 200);
      return () => clearTimeout(timer);
    }
  }, [query, selectedCategory, customer.id, page]);

  useEffect(() => {
    loadPublicidades();
  }, [customer.id]);

  useEffect(() => {
    api.get("/categorias").then(({ data }) => setCategories(data)).catch(() => setError("No fue posible cargar las categorías."));
  }, []);

  useEffect(() => {
    const activeAddressId = customer.direcciones?.find((address) => address.principal && address.activo)?.id ?? customer.direcciones?.find((address) => address.activo)?.id ?? "";
    setSelectedAddress((current) => (current && customer.direcciones?.some((address) => address.id === current && address.activo)) ? current : activeAddressId);
  }, [customer.direcciones]);

  // Cargar carrito persistido desde la base de datos al ingresar al portal
  useEffect(() => {
    async function loadSavedCart() {
      try {
        const { data } = await api.get("/cliente/carrito");
        if (data && Array.isArray(data.items)) {
          setCart(
            data.items.map((it) => ({
              id: it.producto_id,
              cart_item_id: it.id,
              cart_key: `${it.producto_id}_${it.tipo_empaque}`,
              codigo: it.codigo_producto,
              nombre: it.nombre_producto,
              imagen_url: it.imagen_url,
              quantity: it.cantidad,
              tipo_empaque: it.tipo_empaque,
              cantidad_caja: it.cantidad_caja,
              unit_price: Number(it.precio_unitario),
            }))
          );
        }
      } catch {
        // Si no está autenticado o falla, mantener estado local
      }
    }
    loadSavedCart();
  }, [customer.id]);



  async function loadHistory() {
    try {
      const { data } = await api.get(`/clientes/${customer.id}/pedidos/historicos`);
      setOrders(data.map((order) => ({ ...order, estado: order.estado.nombre })));
    } catch {
      setError("No fue posible cargar el historial de pedidos.");
    }
  }

  useEffect(() => {
    if (section !== "history" || !orders.length) return undefined;
    const history = document.querySelector(".customer-workspace .order-history");
    if (!history) return undefined;
    history.querySelector(".order-history-head")?.remove();
    history.querySelectorAll(".order-date, .order-history-action").forEach((element) => element.remove());
    const header = document.createElement("div");
    header.className = "order-history-head";
    header.innerHTML = "<span>Pedido</span><span>Fecha</span><span>Estado</span><span>Total</span><span>Acciones</span>";
    history.prepend(header);
    const cleanup = [];
    [...history.querySelectorAll(".order-history-row")].forEach((row, index) => {
      const order = orders[index];
      const date = document.createElement("span");
      date.className = "order-date";
      date.textContent = order.created_at ? formatDateTime(order.created_at) : "-";
      const action = document.createElement("button");
      action.className = "btn btn-outline-primary btn-sm order-history-action";
      action.type = "button";
      action.setAttribute("aria-label", "Ver detalle del pedido");
      action.textContent = "Ver";
      const showDetail = () => setSelectedOrder(order);
      action.addEventListener("click", showDetail);
      row.children[1]?.before(date);
      row.append(action);
      cleanup.push(() => action.removeEventListener("click", showDetail));
    });
    return () => {
      cleanup.forEach((dispose) => dispose());
      header.remove();
      history.querySelectorAll(".order-date, .order-history-action").forEach((element) => element.remove());
    };
  }, [section, orders]);

  useEffect(() => {
    if (section !== "history") return undefined;
    const history = document.querySelector(".customer-workspace .order-history");
    if (!history || history.querySelector(".order-history-filters")) return undefined;
    const filters = document.createElement("div");
    filters.className = "order-history-filters";
    filters.innerHTML = '<label>Estado<select class="form-select"><option value="Pedido">Pedido</option><option value="Despachado">Despachado</option><option value="Entregado">Entregado</option><option value="Cancelado">Cancelado</option></select></label><label>Pedido<input class="form-control" type="search" placeholder="Ej. 4CB969B1" /></label><label>Desde<input class="form-control" type="date" /></label><label>Hasta<input class="form-control" type="date" /></label>';
    const [stateSelect, orderInput, fromInput, toInput] = filters.querySelectorAll("select, input");
    stateSelect.value = historyFilters.estado;
    orderInput.value = historyFilters.codigo;
    fromInput.value = historyFilters.desde;
    toInput.value = historyFilters.hasta;
    const updateFilters = () => setHistoryFilters({ estado: stateSelect.value, codigo: orderInput.value, desde: fromInput.value, hasta: toInput.value });
    [stateSelect, orderInput, fromInput, toInput].forEach((input) => input.addEventListener("input", updateFilters));
    history.before(filters);
    return () => {
      [stateSelect, orderInput, fromInput, toInput].forEach((input) => input.removeEventListener("input", updateFilters));
      filters.remove();
    };
  }, [section]);

  useEffect(() => {
    if (section !== "history") return;
    const history = document.querySelector(".customer-workspace .order-history");
    if (!history) return;
    const code = historyFilters.codigo.trim().toUpperCase();
    const from = historyFilters.desde ? new Date(`${historyFilters.desde}T00:00:00`) : null;
    const to = historyFilters.hasta ? new Date(`${historyFilters.hasta}T23:59:59.999`) : null;
    const visible = orders.map((order) => {
      const createdAt = order.created_at ? new Date(order.created_at) : null;
      return (!historyFilters.estado || order.estado === historyFilters.estado)
        && (!code || order.id.slice(0, 8).toUpperCase().includes(code))
        && (!from || (createdAt && createdAt >= from))
        && (!to || (createdAt && createdAt <= to));
    });
    [...history.querySelectorAll(".order-history-row")].forEach((row, index) => { row.hidden = !visible[index]; });
    const count = document.querySelector(".customer-workspace .panel-count");
    if (count) count.textContent = `${visible.filter(Boolean).length} pedidos`;
    let empty = history.parentElement?.querySelector(".history-filter-empty");
    if (!visible.some(Boolean)) {
      if (!empty) {
        empty = document.createElement("p");
        empty.className = "history-filter-empty";
        history.after(empty);
      }
      empty.textContent = "No hay pedidos que coincidan con los filtros.";
    } else {
      empty?.remove();
    }
  }, [section, orders, historyFilters]);

  useEffect(() => {
    if (!selectedOrder) return undefined;
    const container = document.createElement("div");
    document.body.append(container);
    const root = createRoot(container);
    root.render(<div className="modal-backdrop-custom"><section className="category-modal product-modal order-detail-modal" role="dialog" aria-modal="true"><header><div><p className="eyebrow">PEDIDO</p><h2>Detalle del pedido</h2></div><button className="icon-button" type="button" onClick={() => setSelectedOrder(null)} aria-label="Cerrar detalle"><X size={19} /></button></header><div className="modal-body-custom"><div className="order-detail-meta"><span>Pedido {selectedOrder.id.slice(0, 8).toUpperCase()}</span><span>{formatDateTime(selectedOrder.created_at, { dateStyle: "medium" })}</span></div><div className="order-detail-lines"><div><span>Producto</span><span>Cantidad</span><span>IVA</span><span>Precio</span><span>Subtotal</span></div>{(selectedOrder.detalles || []).map((line) => <div key={line.producto_id || line.id || Math.random()}><span>{line.nombre_producto}{line.tipo_empaque === "caja" ? <span className="badge bg-secondary ms-1" style={{ fontSize: "0.75rem" }}>Caja{line.cantidad_caja ? ` x${line.cantidad_caja}` : ""}</span> : null}</span><span>{line.cantidad} {line.tipo_empaque === "caja" ? (line.cantidad === 1 ? "cj." : "cjs.") : "un."}</span><span className={line.afecto ? "status-active" : "status-inactive"}>{line.afecto ? "Afecto" : "Exento"}</span><span>{money.format(line.precio_unitario)}</span><strong>{money.format(line.subtotal)}</strong></div>)}</div><div className="order-detail-total"><strong>Total</strong><strong>{money.format(selectedOrder.total)}</strong></div></div><footer><button className="btn btn-light" type="button" onClick={() => setSelectedOrder(null)}>Cerrar</button></footer></section></div>);
    return () => { root.unmount(); container.remove(); };
  }, [selectedOrder]);

  function openHistory() {
    setHistoryFilters({ estado: "Pedido", codigo: "", desde: "", hasta: "" });
    setSection("history");
    setError("");
    loadHistory();
  }

  async function promptProductPackaging(product) {
    const hasBox = Boolean(product.tiene_caja && Number(product.cantidad_caja) >= 1);
    const unitPrice = Number(product.precio_cliente ?? product.precio);
    const boxPrice = hasBox
      ? Number(product.precio_caja_cliente ?? product.precio_caja ?? (unitPrice * Number(product.cantidad_caja)))
      : null;

    let selectedType = "unidad";

    // Paso 1: Si tiene opción de caja, preguntar primero si desea Unidad o Caja
    if (hasBox) {
      let resolveChoice;
      const choicePromise = new Promise((resolve) => {
        resolveChoice = resolve;
      });

      const choiceModal = await Swal.fire({
        title: `<span style="font-size: 1.25rem;">Agregar al Pedido</span>`,
        html: `
          <div style="text-align: center; font-family: inherit;">
            <p style="margin-bottom: 16px; color: #475569; font-size: 1rem;">
              ¿Quieres agregar <strong>${product.nombre}</strong> por <strong>Caja</strong> o por <strong>Unidad</strong>?
            </p>
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 10px;">
              <button type="button" id="btn-choose-unidad" style="border: 2px solid #0d6efd; background: #f0f7ff; border-radius: 10px; padding: 16px 8px; cursor: pointer; text-align: center; transition: all 0.2s;">
                <div style="font-weight: 700; color: #0d6efd; font-size: 1.05rem; margin-bottom: 4px;">Por Unidad</div>
                <div style="font-size: 1.2rem; color: #1e293b; font-weight: 700;">${money.format(unitPrice)}</div>
                <div style="font-size: 0.8rem; color: #64748b; margin-top: 4px;">c/u individual</div>
              </button>

              <button type="button" id="btn-choose-caja" style="border: 2px solid #198754; background: #f0fdf4; border-radius: 10px; padding: 16px 8px; cursor: pointer; text-align: center; transition: all 0.2s;">
                <div style="font-weight: 700; color: #198754; font-size: 1.05rem; margin-bottom: 4px;">Por Caja</div>
                <div style="font-size: 1.2rem; color: #1e293b; font-weight: 700;">${money.format(boxPrice)}</div>
                <div style="font-size: 0.8rem; color: #64748b; margin-top: 4px;">Caja x${product.cantidad_caja} un.</div>
              </button>
            </div>
          </div>
        `,
        showCancelButton: true,
        showConfirmButton: false,
        cancelButtonText: "Cancelar",
        cancelButtonColor: "#6c757d",
        didOpen: () => {
          document.getElementById("btn-choose-unidad")?.addEventListener("click", () => {
            resolveChoice("unidad");
            Swal.close();
          });
          document.getElementById("btn-choose-caja")?.addEventListener("click", () => {
            resolveChoice("caja");
            Swal.close();
          });
        },
      });

      const choice = await Promise.race([
        choicePromise,
        Promise.resolve(choiceModal.isDismissed ? null : null),
      ]);

      if (!choice) {
        return null;
      }
      selectedType = choice;
    }

    // Paso 2: Preguntar la cantidad según el tipo seleccionado (Unidad o Caja)
    const isCaja = selectedType === "caja";
    const appliedPrice = isCaja ? boxPrice : unitPrice;

    const htmlContent = isCaja
      ? `
        <div style="text-align: left; font-family: inherit;">
          <p style="margin-bottom: 12px; color: #475569; font-size: 0.95rem;">
            Ingresa la cantidad de <strong>cajas</strong> para <strong>${product.nombre}</strong>:
          </p>

          <div style="background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 10px 14px; margin-bottom: 14px; display: flex; justify-content: space-between; align-items: center;">
            <div>
              <span style="font-weight: 600; color: #166534; font-size: 0.9rem; display: block;">Precio por caja:</span>
              <span style="font-size: 0.75rem; color: #4ade80;">(Contiene ${product.cantidad_caja} un. c/u)</span>
            </div>
            <span style="font-size: 1.2rem; font-weight: 700; color: #15803d;">${money.format(boxPrice)}</span>
          </div>

          <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; margin-bottom: 8px;">
            <label style="display: block; font-weight: 600; font-size: 0.85rem; color: #334155; margin-bottom: 6px; text-align: center;">
              Cantidad de cajas:
            </label>
            <div style="display: flex; align-items: center; justify-content: center; gap: 8px;">
              <button type="button" id="swal-qty-minus" style="width: 38px; height: 38px; border-radius: 6px; border: 1px solid #cbd5e1; background: #fff; font-size: 1.2rem; font-weight: bold; cursor: pointer; display: flex; align-items: center; justify-content: center;">-</button>
              <input id="swal-qty-input" class="no-number-spinners qty-stepper-input" type="number" min="1" max="999" inputmode="numeric" value="1" style="width: 84px; height: 38px; text-align: center; font-size: 1.1rem; font-weight: bold; border: 1px solid #cbd5e1; border-radius: 6px;" />
              <button type="button" id="swal-qty-plus" style="width: 38px; height: 38px; border-radius: 6px; border: 1px solid #cbd5e1; background: #fff; font-size: 1.2rem; font-weight: bold; cursor: pointer; display: flex; align-items: center; justify-content: center;">+</button>
            </div>
          </div>

          <div id="swal-subtotal-preview" style="text-align: right; font-weight: 700; color: #1e293b; font-size: 1.05rem; margin-top: 8px;">
            Subtotal: ${money.format(boxPrice)}
          </div>
        </div>
      `
      : `
        <div style="text-align: left; font-family: inherit;">
          <p style="margin-bottom: 12px; color: #475569; font-size: 0.95rem;">
            Ingresa la cantidad de <strong>unidades</strong> para <strong>${product.nombre}</strong>:
          </p>

          <div style="background: #f0f7ff; border: 1px solid #bae6fd; border-radius: 8px; padding: 10px 14px; margin-bottom: 14px; display: flex; justify-content: space-between; align-items: center;">
            <span style="font-weight: 600; color: #0369a1; font-size: 0.9rem;">Precio por unidad:</span>
            <span style="font-size: 1.2rem; font-weight: 700; color: #0284c7;">${money.format(unitPrice)}</span>
          </div>

          <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; margin-bottom: 8px;">
            <label style="display: block; font-weight: 600; font-size: 0.85rem; color: #334155; margin-bottom: 6px; text-align: center;">
              Cantidad de unidades:
            </label>
            <div style="display: flex; align-items: center; justify-content: center; gap: 8px;">
              <button type="button" id="swal-qty-minus" style="width: 38px; height: 38px; border-radius: 6px; border: 1px solid #cbd5e1; background: #fff; font-size: 1.2rem; font-weight: bold; cursor: pointer; display: flex; align-items: center; justify-content: center;">-</button>
              <input id="swal-qty-input" class="no-number-spinners qty-stepper-input" type="number" min="1" max="999" inputmode="numeric" value="1" style="width: 84px; height: 38px; text-align: center; font-size: 1.1rem; font-weight: bold; border: 1px solid #cbd5e1; border-radius: 6px;" />
              <button type="button" id="swal-qty-plus" style="width: 38px; height: 38px; border-radius: 6px; border: 1px solid #cbd5e1; background: #fff; font-size: 1.2rem; font-weight: bold; cursor: pointer; display: flex; align-items: center; justify-content: center;">+</button>
            </div>
          </div>

          <div id="swal-subtotal-preview" style="text-align: right; font-weight: 700; color: #1e293b; font-size: 1.05rem; margin-top: 8px;">
            Subtotal: ${money.format(unitPrice)}
          </div>
        </div>
      `;

    const qtyResult = await Swal.fire({
      title: `<span style="font-size: 1.2rem;">${isCaja ? "Agregar Cajas" : "Agregar Unidades"}</span>`,
      html: htmlContent,
      showCancelButton: true,
      confirmButtonText: "Agregar al pedido",
      cancelButtonText: "Cancelar",
      confirmButtonColor: isCaja ? "#198754" : "#0d6efd",
      cancelButtonColor: "#6c757d",
      focusConfirm: false,
      didOpen: () => {
        const qtyInput = document.getElementById("swal-qty-input");
        const minusBtn = document.getElementById("swal-qty-minus");
        const plusBtn = document.getElementById("swal-qty-plus");
        const preview = document.getElementById("swal-subtotal-preview");

        const updateUI = () => {
          const qty = Math.max(1, parseInt(qtyInput.value, 10) || 1);
          qtyInput.value = qty;
          const subtotal = appliedPrice * qty;
          preview.textContent = `Subtotal: ${money.format(subtotal)}`;
        };

        minusBtn?.addEventListener("click", () => {
          qtyInput.value = Math.max(1, (parseInt(qtyInput.value, 10) || 1) - 1);
          updateUI();
        });

        plusBtn?.addEventListener("click", () => {
          qtyInput.value = (parseInt(qtyInput.value, 10) || 1) + 1;
          updateUI();
        });

        qtyInput?.addEventListener("input", updateUI);
      },
      preConfirm: () => {
        const qty = Math.max(1, parseInt(document.getElementById("swal-qty-input")?.value, 10) || 1);
        return {
          tipo_empaque: selectedType,
          cantidad: qty,
          applied_price: appliedPrice,
        };
      },
    });

    if (!qtyResult.isConfirmed || !qtyResult.value) {
      return null;
    }

    return qtyResult.value;
  }

  async function add(product) {
    if (Number(product.cantidad) <= 0) {
      handleOpenStockNotice(product);
      return;
    }

    const selection = await promptProductPackaging(product);
    if (!selection) return;

    const { tipo_empaque, cantidad, applied_price } = selection;
    const isCaja = tipo_empaque === "caja";
    const cartKey = `${product.id}_${tipo_empaque}`;

    // Calcular la cantidad total requerida si ya existe en el carrito
    const existing = cart.find((item) => (item.cart_key || item.id) === cartKey);
    const targetQty = (existing?.quantity || 0) + cantidad;

    try {
      const { data } = await api.post("/cliente/carrito/items", {
        producto_id: product.id,
        cantidad: targetQty,
        tipo_empaque,
        cantidad_caja: isCaja ? product.cantidad_caja : null,
      });

      if (data && Array.isArray(data.items)) {
        setCart(
          data.items.map((it) => ({
            id: it.producto_id,
            cart_item_id: it.id,
            cart_key: `${it.producto_id}_${it.tipo_empaque}`,
            codigo: it.codigo_producto,
            nombre: it.nombre_producto,
            imagen_url: it.imagen_url,
            quantity: it.cantidad,
            tipo_empaque: it.tipo_empaque,
            cantidad_caja: it.cantidad_caja,
            unit_price: Number(it.precio_unitario),
          }))
        );
      }

      // Actualizar stock localmente en la lista de productos
      loadProducts();

      const msg = `${cantidad} ${isCaja ? (cantidad === 1 ? "caja" : "cajas") : (cantidad === 1 ? "unidad" : "unidades")} de ${product.nombre} agregada(s) al pedido.`;
      Swal.fire({
        icon: "success",
        title: "¡Agregado al pedido!",
        text: msg,
        timer: 1800,
        showConfirmButton: false,
        position: "center",
      });
    } catch (err) {
      const detail = err.response?.data?.detail || "No fue posible agregar el producto al carro.";
      if (detail.toLowerCase().includes("stock")) {
        Swal.fire({
          icon: "warning",
          title: "Stock no disponible",
          text: detail,
          showCancelButton: true,
          confirmButtonText: "Avisarme cuando exista stock",
          cancelButtonText: "Cerrar",
          confirmButtonColor: "#146cce",
        }).then((res) => {
          if (res.isConfirmed) {
            handleOpenStockNotice(product);
          }
        });
      } else {
        Swal.fire("Stock no disponible", detail, "warning");
      }
    }
  }

  async function handleAddFromBanner(product, qty = 1) {
    if (Number(product.cantidad) <= 0) {
      handleOpenStockNotice(product);
      return;
    }
    await add(product);
  }

  async function updateQuantity(cartKey, quantity) {
    const item = cart.find((i) => (i.cart_key || i.id) === cartKey);
    if (!item) return;

    try {
      if (quantity < 1) {
        // Eliminar ítem y devolver stock
        if (item.cart_item_id) {
          const { data } = await api.delete(`/cliente/carrito/items/${item.cart_item_id}`);
          if (data && Array.isArray(data.items)) {
            setCart(
              data.items.map((it) => ({
                id: it.producto_id,
                cart_item_id: it.id,
                cart_key: `${it.producto_id}_${it.tipo_empaque}`,
                codigo: it.codigo_producto,
                nombre: it.nombre_producto,
                imagen_url: it.imagen_url,
                quantity: it.cantidad,
                tipo_empaque: it.tipo_empaque,
                cantidad_caja: it.cantidad_caja,
                unit_price: Number(it.precio_unitario),
              }))
            );
          } else {
            setCart((curr) => curr.filter((i) => (i.cart_key || i.id) !== cartKey));
          }
        } else {
          setCart((curr) => curr.filter((i) => (i.cart_key || i.id) !== cartKey));
        }
      } else {
        // Actualizar cantidad en backend
        const { data } = await api.post("/cliente/carrito/items", {
          producto_id: item.id,
          cantidad: quantity,
          tipo_empaque: item.tipo_empaque || "unidad",
          cantidad_caja: item.cantidad_caja || null,
        });
        if (data && Array.isArray(data.items)) {
          setCart(
            data.items.map((it) => ({
              id: it.producto_id,
              cart_item_id: it.id,
              cart_key: `${it.producto_id}_${it.tipo_empaque}`,
              codigo: it.codigo_producto,
              nombre: it.nombre_producto,
              imagen_url: it.imagen_url,
              quantity: it.cantidad,
              tipo_empaque: it.tipo_empaque,
              cantidad_caja: it.cantidad_caja,
              unit_price: Number(it.precio_unitario),
            }))
          );
        }
      }
      loadProducts();
    } catch (err) {
      const detail = err.response?.data?.detail || "No fue posible actualizar la cantidad.";
      Swal.fire("Aviso", detail, "warning");
    }
  }

  async function createOrder() {
    if (!selectedAddress) {
      setError("Selecciona una dirección de despacho activa.");
      return;
    }
    if (!cart.length) return;

    const confirmation = await Swal.fire({
      title: "¿Estás seguro de enviar el pedido?",
      text: "Una vez enviado, se registrará y podrás verlo en tus pedidos.",
      icon: "question",
      showCancelButton: true,
      confirmButtonText: "Sí, enviar",
      cancelButtonText: "Cancelar",
      confirmButtonColor: "#0d6efd",
      cancelButtonColor: "#6c757d",
    });

    if (!confirmation.isConfirmed) {
      setSection("create");
      return;
    }

    setSubmitting(true);
    Swal.fire({
      title: "Estamos procesando su pedido",
      text: "Por favor espere un momento mientras lo registramos.",
      icon: "info",
      allowOutsideClick: false,
      showConfirmButton: false,
      didOpen: () => Swal.showLoading(),
    });
    try {
      const response = await api.post(`/clientes/${customer.id}/pedidos`, {
        direccion_id: selectedAddress,
        productos: cart.map((item) => ({
          producto_id: item.id,
          cantidad: item.quantity,
          tipo_empaque: item.tipo_empaque || "unidad",
          cantidad_caja: item.tipo_empaque === "caja" ? item.cantidad_caja : null,
        })),
      });
      const orderCode = response?.data?.id?.slice(0, 8).toUpperCase() ?? "N/D";
      setCart([]);
      setCartDrawerOpen(false);
      setError("");
      setSection("history");
      window.dispatchEvent(new CustomEvent("stock-alert-refresh"));
      await Promise.all([loadHistory(), loadProducts()]);
      Swal.close();
      if (vendorSession) {
        const isUserAdmin = Boolean(vendorSession.isAdmin);
        Swal.fire({
          icon: "success",
          title: "Venta registrada con éxito",
          html: `<p>El pedido fue generado correctamente para <strong>${customer.nombre || customer.rut || "el cliente"}</strong>.</p><p class="text-muted">Código de pedido: <strong>${orderCode}</strong></p><p class="mt-2 text-success fw-bold">${isUserAdmin ? "Pedido registrado correctamente en el sistema." : "Comisión calculada y registrada en Mis Ventas."}</p>`,
          showCancelButton: true,
          confirmButtonText: isUserAdmin ? "Ver Ventas" : "Ver Mis Ventas",
          cancelButtonText: "Seguir comprando",
          confirmButtonColor: "#0d6efd",
          cancelButtonColor: "#6c757d",
        }).then((result) => {
          if (result.isConfirmed && onExitVendorMode) {
            onExitVendorMode(isUserAdmin ? "admin_ventas" : "vendedor_ventas_realizadas");
          }
        });
      } else {
        Swal.fire({
          icon: "success",
          title: "Pedido enviado",
          text: `Tu pedido fue registrado correctamente. Código: ${orderCode}`,
          confirmButtonText: "Aceptar",
        });
      }
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "No fue posible enviar el pedido.");
      Swal.close();
      Swal.fire({
        icon: "error",
        title: "No se pudo enviar",
        text: requestError.response?.data?.detail ?? "No fue posible enviar el pedido.",
        confirmButtonText: "Aceptar",
      });
    } finally {
      setSubmitting(false);
    }
  }


  const total = cart.reduce((sum, item) => sum + Number(item.unit_price ?? item.precio_cliente ?? item.precio) * item.quantity, 0);
  const totalItems = cart.reduce((sum, item) => sum + item.quantity, 0);
  const activeAddresses = customer.direcciones?.filter((address) => address.activo) ?? [];
  return (
    <>
      {vendorSession && (
        <div className="vendor-mode-banner">
          <div className="vendor-mode-banner-info">
            <span className="badge bg-warning text-dark fw-bold">
              {vendorSession.isAdmin ? "MODO ADMINISTRADOR" : "MODO VENDEDOR"}
            </span>
            <span>
              Generando venta para: <strong>{customer.nombre || customer.rut || "Cliente"}</strong>
              {customer.rut ? ` (${customer.rut})` : ""}
            </span>
          </div>
          <div className="d-flex align-items-center gap-2">
            <button
              type="button"
              className="btn btn-sm btn-light d-inline-flex align-items-center gap-1 shadow-sm fw-semibold"
              onClick={() => onExitVendorMode && onExitVendorMode()}
            >
              <LogOut size={15} />
              {vendorSession.isAdmin ? "Volver a Panel Administrador" : "Volver a Panel Vendedor"}
            </button>
          </div>
        </div>
      )}
      <main className="customer-portal">
        <aside className="customer-sidebar">
          <div className="customer-brand">
            <span className="brand-mark">
              <img src="/logo_tridente.png" alt="Distribuidora Tridente" />
            </span>
            <strong>Distribuidora Tridente</strong>
          </div>
          <p className="sidebar-label">MENU PRINCIPAL</p>
          <nav className="customer-nav">
            <button
              className={section === "create" ? "active" : ""}
              onClick={() => {
                setSection("create");
                setError("");
              }}
            >
              <ShoppingBag size={17} />
              Realizar pedido
            </button>
            <button
              className={section === "history" ? "active" : ""}
              onClick={openHistory}
            >
              <ClipboardList size={17} />
              Pedidos
            </button>
            <button
              className={`customer-account-button ${section === "profile" ? "active" : ""}`}
              onClick={() => {
                setSection("profile");
                setError("");
              }}
            >
              <User size={17} />
              Mis datos
            </button>
            <button
              className={section === "faq" ? "active" : ""}
              onClick={() => {
                setSection("faq");
                setError("");
              }}
            >
              <HelpCircle size={17} />
              Tutoriales y FAQ
            </button>
          </nav>
          <div className="customer-profile">
            <span>{(customer.nombre || customer.rut || customer.celular || "CL").slice(0, 2).toUpperCase()}</span>
            <div>
              <strong>{customer.nombre || "Cliente"}</strong>
              <small>Sesión activa</small>
            </div>
          </div>
          <button
            className="logout-button"
            onClick={vendorSession ? () => onExitVendorMode && onExitVendorMode() : onLogout}
          >
            <LogOut size={18} />
            {vendorSession ? "Volver a Panel" : "Cerrar sesión"}
          </button>
        </aside>
      <section className="customer-workspace">
        <header className="customer-portal-header">
          <div className="customer-header-left">
            <div className="customer-mobile-brand d-lg-none">
              <span className="brand-mark">
                <img src="/logo_tridente.png" alt="Tridente" />
              </span>
              <strong>Tridente</strong>
            </div>
            <div>
              <p className="eyebrow d-none d-sm-block">{section === "profile" ? "CUENTA" : section === "history" ? "HISTORIAL" : "PEDIDOS"}</p>
              <h1>
                {section === "create"
                  ? "Realizar pedido"
                  : section === "history"
                  ? "Pedidos"
                  : section === "profile"
                  ? "Mis datos"
                  : "Tutoriales y FAQ"}
              </h1>
            </div>
          </div>
          <div className="customer-header-right">
            {section === "profile" && (
              <button
                className="btn btn-light btn-sm me-2 d-none d-md-inline-flex"
                type="button"
                onClick={() => {
                  setSection("create");
                  setError("");
                }}
              >
                Volver a pedidos
              </button>
            )}
            <span className="customer-welcome d-none d-md-inline">Hola, {customer.nombre || customer.rut || customer.celular}</span>
            <button
              type="button"
              className="customer-header-logout-btn d-lg-none"
              onClick={vendorSession ? () => onExitVendorMode && onExitVendorMode() : onLogout}
              title={vendorSession ? "Volver a Panel" : "Cerrar sesión"}
              aria-label="Cerrar sesión"
            >
              <LogOut size={17} />
            </button>
          </div>
        </header>

        {/* Botón flotante de carrito fijo arriba a la derecha, inamovible al hacer scroll */}
        {section === "create" && (
          <button
            type="button"
            className={`floating-cart-trigger ${cartDrawerOpen ? "is-active" : ""} ${totalItems > 0 ? "has-items" : ""}`}
            onClick={() => setCartDrawerOpen((prev) => !prev)}
            title="Ver tu pedido y finalizar compra"
            aria-label={`Ver carrito con ${totalItems} productos`}
          >
            <div className="floating-cart-icon-box">
              <ShoppingBag size={21} />
              {totalItems > 0 && (
                <span className="floating-cart-badge">{totalItems}</span>
              )}
            </div>
            <div className="floating-cart-label d-none d-sm-flex">
              <span className="floating-cart-title">Mi Pedido</span>
              <span className="floating-cart-total">{money.format(total)}</span>
            </div>
          </button>
        )}
        <div className="customer-content">
          {error && <div className="alert alert-danger">{error}</div>}
          {section === "profile" ? (
            <CustomerProfile
              customer={customer}
              onProfileUpdated={onProfileUpdated}
            />
          ) : section === "faq" ? (
            <FaqTutorials onGoToShop={() => setSection("create")} />
          ) : section === "create" ? (
            <>
              {publicidades.length > 0 && (
                <div className="mb-4">
                  <PromoBannerCarousel
                    banners={publicidades}
                    onAddToCart={handleAddFromBanner}
                  />
                </div>
              )}
              <div
                className="focus-group-banner mb-3"
                onClick={() => setSuggestionModalOpen(true)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") setSuggestionModalOpen(true); }}
              >
                <div className="focus-group-banner-content">
                  <div className="focus-group-banner-icon">
                    <Sparkles size={18} />
                  </div>
                  <div className="focus-group-banner-text">
                    <span className="focus-group-banner-badge">Focus Group</span>
                    <strong>¿No encuentras lo que buscas?</strong>
                    <span className="text-secondary">¿Qué producto quisieras que vendiéramos? Haz clic aquí y cuéntanos.</span>
                  </div>
                </div>
                <button type="button" className="btn btn-sm btn-outline-primary focus-group-banner-btn">
                  Sugerir producto →
                </button>
              </div>
              <div className="catalog-full-layout">
                <section className="catalog-products-full view-loading-host">
                  <div className="row g-2 align-items-center mb-3">
                    <div className="col-12 col-md-5 col-lg-4">
                      <select
                        className="form-select"
                        aria-label="Filtrar productos por categoría"
                        value={selectedCategory}
                        onChange={(event) => {
                          setSelectedCategory(event.target.value);
                          setPage(1);
                        }}
                      >
                        <option value="">Todas las categorías</option>
                        {categories.map((category) => (
                          <option key={category.id} value={category.id}>
                            {category.nombre}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="col-12 col-md-7 col-lg-8">
                      <div className={`search-field ${isListening ? "is-listening" : ""}`}>
                        <Search size={18} />
                        <input
                          className="form-control"
                          placeholder={isListening ? "🎙️ Escuchando... di el nombre o código del producto" : "Buscar por producto o código..."}
                          value={query}
                          onChange={(event) => setQuery(event.target.value)}
                        />
                        {query && (
                          <button
                            type="button"
                            className="btn btn-sm btn-link text-muted pe-2 py-0 border-0"
                            onClick={() => setQuery("")}
                            title="Limpiar búsqueda"
                          >
                            <X size={16} />
                          </button>
                        )}
                        <button
                          type="button"
                          className={`voice-search-btn ${isListening ? "active" : ""}`}
                          onClick={toggleVoiceSearch}
                          title={isListening ? "Detener dictado por voz" : "Buscar por voz (dictar nombre)"}
                          aria-label={isListening ? "Detener dictado por voz" : "Buscar por voz"}
                        >
                          {isListening ? <MicOff size={18} /> : <Mic size={18} />}
                        </button>
                      </div>
                    </div>
                  </div>

                  <ViewLoading loading={loadingProducts} hasData={products.length > 0} variant="cards" title="Cargando catálogo..." subtitle="Obteniendo productos y precios actualizados" />
                  <div className="product-grid">
                    {products.map((product) => {
                      const isOutOfStock = Number(product.cantidad) <= 0;
                      const isNoticePending = pendingStockNotices.includes(product.id);
                      const isDesechable = ((product.categoria?.nombre || (typeof categoryName === 'function' ? categoryName(product.categoria_id) : '') || "").toUpperCase().trim() === "DESECHABLES");

                      return (
                        <article className={`product ${isOutOfStock ? "product-out-of-stock" : ""}`} key={product.id}>
                          <div
                            className={`product-image position-relative ${isDesechable ? "product-image-desechables" : ""} ${productImageSource(product.imagen_url) ? "product-image-clickable" : ""}`}
                            onClick={() => {
                              if (productImageSource(product.imagen_url)) {
                                setLightboxProduct(product);
                              }
                            }}
                            role={productImageSource(product.imagen_url) ? "button" : undefined}
                            tabIndex={productImageSource(product.imagen_url) ? 0 : undefined}
                            onKeyDown={(e) => {
                              if ((e.key === "Enter" || e.key === " ") && productImageSource(product.imagen_url)) {
                                e.preventDefault();
                                setLightboxProduct(product);
                              }
                            }}
                            title={productImageSource(product.imagen_url) ? "Ver imagen en grande" : undefined}
                          >
                            {productImageSource(product.imagen_url) ? (
                              <>
                                <img src={productImageSource(product.imagen_url)} alt={product.nombre} />
                                <span className="product-image-zoom-hint" aria-hidden="true" title="Ampliar imagen">
                                  <Eye size={15} />
                                </span>
                              </>
                            ) : (
                              <Package size={30} />
                            )}
                            {isOutOfStock && (
                              <span className="stock-depleted-overlay-badge">
                                Sin stock
                              </span>
                            )}
                          </div>
                          <div className="product-meta">
                            {product.categoria?.nombre ? (
                              <span className="product-category-badge" title={product.categoria.nombre}>
                                {product.categoria.nombre}
                              </span>
                            ) : (
                              <span />
                            )}
                            <small className="product-code">
                              {product.codigo}
                              {product.tiene_caja && product.cantidad_caja ? ` · Caja x${product.cantidad_caja}` : ""}
                            </small>
                          </div>
                          <h2>{product.nombre}</h2>
                          <div className="mt-auto d-flex flex-column">
                            <strong>{money.format(product.precio_cliente ?? product.precio)} <span style={{ fontSize: "0.8rem", fontWeight: "normal", color: "#64748b" }}>/ un.</span></strong>
                            {product.tiene_caja && product.cantidad_caja ? (
                              <small className="product-caja-badge">
                                Caja x{product.cantidad_caja}: {money.format(product.precio_caja_cliente ?? product.precio_caja ?? ((product.precio_cliente ?? product.precio) * product.cantidad_caja))}
                              </small>
                            ) : null}
                          </div>
                          {isOutOfStock ? (
                            <button
                              className={`btn ${isNoticePending ? "btn-outline-success" : "btn-outline-warning"} mt-3 d-flex align-items-center justify-content-center gap-1`}
                              type="button"
                              onClick={() => handleOpenStockNotice(product)}
                              title={isNoticePending ? "Aviso programado. Te avisaremos cuando haya stock." : "¿Quieres que te avisemos cuando exista stock?"}
                            >
                              {isNoticePending ? (
                                <>
                                  <Check size={16} />
                                  Aviso registrado
                                </>
                              ) : (
                                <>
                                  <Bell size={16} />
                                  Avisarme stock
                                </>
                              )}
                            </button>
                          ) : (
                            <button className="btn btn-outline-primary mt-3" onClick={() => add(product)}>
                              <Plus size={17} />
                              Agregar
                            </button>
                          )}
                        </article>
                      );
                    })}
                  </div>

                  {totalProducts > PAGE_SIZE && (
                    <nav className="product-pagination customer-product-pagination mt-4" aria-label="Paginación del catálogo">
                      <small>
                        Página {page} de {Math.ceil(totalProducts / PAGE_SIZE)} · {totalProducts} productos
                      </small>
                      <button
                        className="btn btn-outline-primary btn-sm"
                        type="button"
                        disabled={page === 1}
                        onClick={() => setPage((current) => Math.max(1, current - 1))}
                      >
                        Anterior
                      </button>
                      <button
                        className="btn btn-primary btn-sm"
                        type="button"
                        disabled={page === Math.ceil(totalProducts / PAGE_SIZE)}
                        onClick={() => setPage((current) => Math.min(Math.ceil(totalProducts / PAGE_SIZE), current + 1))}
                      >
                        Siguiente
                      </button>
                    </nav>
                  )}

                  {!products.length && <p className="text-secondary mt-4">No se encontraron productos.</p>}
                </section>
              </div>

              {/* Cart Drawer Backdrop */}
              <div
                className={`cart-drawer-backdrop ${cartDrawerOpen ? "is-open" : ""}`}
                onClick={() => setCartDrawerOpen(false)}
                aria-hidden="true"
              />

              {/* Cart Drawer Lateral Desplegable */}
              <aside
                className={`cart-drawer ${cartDrawerOpen ? "is-open" : ""}`}
                aria-label="Panel de pedido y carrito"
              >
                <div className="cart-drawer-header">
                  <div className="d-flex align-items-center gap-2">
                    <div className="cart-drawer-icon-wrap">
                      <ShoppingBag size={20} />
                    </div>
                    <div>
                      <h2 className="cart-drawer-title mb-0">Tu Pedido</h2>
                      <span className="cart-drawer-subtitle">{totalItems} {totalItems === 1 ? "ítem" : "ítems"} seleccionados</span>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="cart-drawer-close-btn"
                    onClick={() => setCartDrawerOpen(false)}
                    aria-label="Cerrar panel de pedido"
                  >
                    <X size={20} />
                  </button>
                </div>

                <div className="cart-drawer-body">
                  <div className="cart-drawer-section">
                    <label className="form-label fw-bold mb-1" htmlFor="delivery-address">
                      Dirección de despacho
                    </label>
                    <select
                      id="delivery-address"
                      className="form-select"
                      value={selectedAddress}
                      onChange={(event) => setSelectedAddress(event.target.value)}
                    >
                      <option value="">Selecciona una dirección</option>
                      {activeAddresses.map((address) => (
                        <option value={address.id} key={address.id}>
                          {address.direccion}
                          {address.comuna ? `, ${address.comuna}` : ""}
                          {address.principal ? " (Principal)" : ""}
                        </option>
                      ))}
                    </select>
                    {!activeAddresses.length && (
                      <small className="form-text text-danger">No tienes direcciones activas registradas.</small>
                    )}
                  </div>

                  {cart.length ? (
                    <div className="cart-items mt-3">
                      {cart.map((item) => {
                        const itemPrice = Number(item.unit_price ?? item.precio_cliente ?? item.precio);
                        const itemSubtotal = itemPrice * item.quantity;
                        const key = item.cart_key || item.id;
                        const isCaja = item.tipo_empaque === "caja";
                        return (
                          <div className="cart-line" key={key}>
                            {item.imagen_url && (
                              <div className="cart-item-thumb">
                                <img src={item.imagen_url} alt="" />
                              </div>
                            )}
                            <div className="cart-item-info">
                              <span className="cart-item-name" title={item.nombre}>
                                {item.nombre}
                                {isCaja ? (
                                  <span className="badge product-caja-badge ms-1">
                                    Caja{item.cantidad_caja ? ` x${item.cantidad_caja}` : ""}
                                  </span>
                                ) : null}
                              </span>
                              <small className="cart-item-price">
                                {money.format(itemPrice)} {isCaja ? "c/caja" : "c/u"} · <strong className="text-primary">{money.format(itemSubtotal)}</strong>
                              </small>
                            </div>
                            <div className="cart-stepper">
                              <button
                                type="button"
                                className={`cart-stepper-btn minus ${item.quantity === 1 ? "is-trash" : ""}`}
                                onClick={() => updateQuantity(key, item.quantity - 1)}
                                title={item.quantity === 1 ? "Eliminar del pedido" : "Restar 1"}
                                aria-label="Quitar unidad"
                              >
                                {item.quantity === 1 ? <Trash2 size={14} strokeWidth={2.2} /> : <Minus size={14} strokeWidth={2.5} />}
                              </button>
                              <span className="cart-stepper-val">{item.quantity}</span>
                              <button
                                type="button"
                                className="cart-stepper-btn plus"
                                onClick={() => updateQuantity(key, item.quantity + 1)}
                                title="Sumar 1"
                                aria-label="Agregar unidad"
                              >
                                <Plus size={14} strokeWidth={2.5} />
                              </button>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="cart-empty-state">
                      <div className="cart-empty-icon">
                        <ShoppingBag size={38} />
                      </div>
                      <h5>Tu pedido está vacío</h5>
                      <p className="text-secondary small mb-0">Agrega productos desde el catálogo para realizar tu pedido mayorista.</p>
                    </div>
                  )}
                </div>

                {cart.length > 0 && (
                  <div className="cart-drawer-footer">
                    <div className="cart-summary-breakdown">
                      <div className="cart-summary-line">
                        <span>Neto estimado</span>
                        <span>{money.format(Math.round(total / 1.19))}</span>
                      </div>
                      <div className="cart-summary-line">
                        <span>IVA (19%)</span>
                        <span>{money.format(total - Math.round(total / 1.19))}</span>
                      </div>
                      <div className="cart-summary-total">
                        <strong>Total a pagar</strong>
                        <strong className="cart-total-amount">{money.format(total)}</strong>
                      </div>
                    </div>
                    <button
                      className="btn btn-primary w-100 cart-checkout-btn"
                      onClick={createOrder}
                      disabled={submitting || !selectedAddress}
                    >
                      {submitting ? "Enviando..." : "Enviar pedido"}
                    </button>
                    {!selectedAddress && (
                      <small className="text-danger text-center d-block mt-2" style={{ fontSize: "0.78rem" }}>
                        Selecciona una dirección de despacho para enviar el pedido.
                      </small>
                    )}
                  </div>
                )}
              </aside>
            </>
          ) : (
            <section className="content-panel">
              <div className="panel-heading">
                <div>
                  <h2>Todos tus pedidos</h2>
                  <p>Revisa el estado e importe de cada solicitud.</p>
                </div>
                <span className="panel-count">{orders.length} pedidos</span>
              </div>
              <div className="order-history mt-4">
                {orders.length ? (
                  orders.map((order) => (
                    <article className="order-history-row" key={order.id}>
                      <div>
                        <strong>Pedido {order.id.slice(0, 8).toUpperCase()}</strong>
                        <small>{order.detalles.length} productos</small>
                      </div>
                      <span className={`order-status order-${order.estado.toLowerCase()}`}>
                        {order.estado.replace("_", " ")}
                      </span>
                      <strong>{money.format(order.total)}</strong>
                    </article>
                  ))
                ) : (
                  <p className="text-secondary mb-0">Aún no registras pedidos.</p>
                )}
              </div>
            </section>
          )}
        </div>
      </section>
      <nav className="customer-bottom-bar" aria-label="Navegación móvil">
        <button
          type="button"
          className={`customer-bottom-tab ${section === "create" && !cartDrawerOpen ? "active" : ""}`}
          onClick={() => {
            setSection("create");
            setCartDrawerOpen(false);
            setError("");
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
        >
          <ShoppingBag size={20} />
          <span>Comprar</span>
        </button>
        <button
          type="button"
          className={`customer-bottom-tab ${section === "history" ? "active" : ""}`}
          onClick={() => {
            openHistory();
            setCartDrawerOpen(false);
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
        >
          <ClipboardList size={20} />
          <span>Pedidos</span>
        </button>
        <button
          type="button"
          className={`customer-bottom-tab cart-tab ${cartDrawerOpen ? "active" : ""}`}
          onClick={() => setCartDrawerOpen((prev) => !prev)}
          aria-label={`Ver pedido actual con ${totalItems} productos`}
        >
          <div className="bottom-cart-icon-wrap">
            <ShoppingBag size={21} />
            {totalItems > 0 && <span className="bottom-cart-badge">{totalItems}</span>}
          </div>
          <span>Mi Pedido</span>
        </button>
        <button
          type="button"
          className={`customer-bottom-tab ${section === "profile" ? "active" : ""}`}
          onClick={() => {
            setSection("profile");
            setCartDrawerOpen(false);
            setError("");
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
        >
          <User size={20} />
          <span>Mi Cuenta</span>
        </button>
        <button
          type="button"
          className={`customer-bottom-tab ${section === "faq" ? "active" : ""}`}
          onClick={() => {
            setSection("faq");
            setCartDrawerOpen(false);
            setError("");
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
        >
          <HelpCircle size={20} />
          <span>Ayuda</span>
        </button>
      </nav>
    </main>
    {suggestionModalOpen && (
      <FocusGroupModal
        isOpen={suggestionModalOpen}
        onClose={() => setSuggestionModalOpen(false)}
        customer={customer}
      />
    )}
    {stockNoticeProduct && (
      <StockNoticeModal
        product={stockNoticeProduct}
        customer={customer}
        onClose={() => setStockNoticeProduct(null)}
        onConfirm={handleConfirmStockNotice}
      />
    )}
    {lightboxProduct && (
      <ProductImageLightbox
        product={lightboxProduct}
        onClose={() => setLightboxProduct(null)}
      />
    )}
    </>
  );

}

function PublicCatalog() {
  const [pdfObjectUrl, setPdfObjectUrl] = useState(null);
  const startedRef = useRef(false);

  useEffect(() => {
    if (startedRef.current) return undefined;
    startedRef.current = true;
    let objectUrl;
    Swal.fire({
      title: "Generando catálogo...",
      html: '<div style="background:#e5e9f0;border-radius:999px;height:10px;overflow:hidden;margin-top:6px"><div id="catalog-progress-bar" style="background:#146cce;height:100%;width:0%;transition:width .15s"></div></div><p id="catalog-progress-text" style="margin:10px 0 0;font-weight:700;color:#146cce">0%</p>',
      allowOutsideClick: false,
      allowEscapeKey: false,
      showConfirmButton: false,
      animation: false,
    });
    api
      .get("/catalogo-publico", {
        responseType: "blob",
        onDownloadProgress: (event) => {
          const percent = event.total ? Math.round((event.loaded / event.total) * 100) : 0;
          const bar = document.getElementById("catalog-progress-bar");
          const text = document.getElementById("catalog-progress-text");
          if (bar) bar.style.width = `${percent}%`;
          if (text) text.textContent = `${percent}%`;
        },
      })
      .then(({ data }) => {
        objectUrl = URL.createObjectURL(data);
        setPdfObjectUrl(objectUrl);
        Swal.close();
      })
      .catch(() => {
        Swal.fire({ icon: "error", title: "No fue posible generar el catálogo", text: "Intenta nuevamente en unos minutos." });
      });
    return () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, []);

  if (!pdfObjectUrl) return null;

  return <iframe title="Catálogo Público Distribuidora Tridente" src={pdfObjectUrl} style={{ position: "fixed", inset: 0, width: "100%", height: "100%", border: "none" }} />;
}

function App() {
  const initialSession = getStoredSession();
  const [resetToken, setResetToken] = useState(() => {
    return new URLSearchParams(window.location.search).get("reset_token");
  });
  const [customer, setCustomer] = useState(
    initialSession?.role === "customer" ? initialSession.customer : null
  );
  const [view, setView] = useState(
    initialSession?.role === "admin" ? "admin-dashboard" : "customer-access"
  );
  const [vendorSaleSession, setVendorSaleSession] = useState(null);
  const [adminInitialSection, setAdminInitialSection] = useState(null);

  useEffect(() => {
    if (initialSession?.role === "customer" && initialSession.token) {
      api.get("/cliente/perfil")
        .then(({ data }) => {
          setCustomer(data);
          saveSessionStorage(initialSession.token, "customer", data);
        })
        .catch(() => {
          // Si el token es inválido, el interceptor 401 limpiará la sesión
        });
    } else if (initialSession?.role === "admin" && initialSession.token) {
      api.get("/admin/perfil")
        .catch(() => {
          // Si el token administrativo es inválido, pertenece a un cliente purgado o no existe en usuarios,
          // el interceptor 401/403 limpiará automáticamente el localStorage y redirigirá al login
        });
    }
  }, []);

  const handleInactivityLogout = useCallback(() => {
    clearSessionStorage();
    setAdminToken(null);
    setCustomerToken(null);
    setCustomer(null);
    setVendorSaleSession(null);
    setView("customer-access");
  }, []);

  useSessionInactivity({
    active: Boolean(customer) || Boolean(vendorSaleSession) || view === "admin-dashboard",
    onLogout: handleInactivityLogout,
  });

  const handleStartVendorSale = (saleData) => {
    setCustomerToken(saleData.token);
    setVendorSaleSession(saleData);
  };

  const handleExitVendorMode = (targetSection) => {
    const defaultSection = vendorSaleSession?.isAdmin ? "admin_ventas" : "vendedor_ventas_realizadas";
    const finalSection = targetSection || defaultSection;
    const adminToken = vendorSaleSession?.adminToken || getStoredSession()?.token;
    if (adminToken) {
      setAdminToken(adminToken);
      saveSessionStorage(adminToken, "admin");
    }
    setVendorSaleSession(null);
    setAdminInitialSection(finalSection);
    setView("admin-dashboard");
  };

  const handleClearResetToken = () => {
    window.history.replaceState({}, document.title, window.location.pathname);
    setResetToken(null);
    setView("customer-access");
  };

  const cleanPath = window.location.pathname.toLowerCase().replace(/\/+$/, "") || "/";
  const isPublicCatalogRoute = cleanPath === "/public/catalogo";
  const isPublicPublicidadesRoute =
    cleanPath === "/publicidades" ||
    cleanPath === "/publicidad" ||
    cleanPath === "/public/publicidades" ||
    cleanPath === "/public/publicidad";

  let content = null;
  if (isPublicCatalogRoute) {
    content = <PublicCatalog />;
  } else if (isPublicPublicidadesRoute) {
    content = <PublicPublicidades />;
  } else if (vendorSaleSession) {
    content = (
      <Shop
        customer={vendorSaleSession.customer}
        vendorSession={vendorSaleSession}
        onProfileUpdated={(updatedCustomer) =>
          setVendorSaleSession((prev) => ({ ...prev, customer: updatedCustomer }))
        }
        onLogout={() => handleExitVendorMode()}
        onExitVendorMode={handleExitVendorMode}
      />
    );
  } else if (customer) {
    content = (
      <Shop
        customer={customer}
        onProfileUpdated={setCustomer}
        onLogout={() => {
          clearSessionStorage();
          setCustomerToken(null);
          setCustomer(null);
        }}
      />
    );
  } else if (view === "admin-dashboard") {
    content = (
      <AdminDashboard
        initialSection={adminInitialSection}
        onLogout={() => {
          clearSessionStorage();
          setAdminToken(null);
          setAdminInitialSection(null);
          delete window.__vendedorDefaultSection;
          delete window.__openVendedorGenerarVentaModal;
          setView("customer-access");
        }}
        onStartVendorSale={handleStartVendorSale}
      />
    );
  } else if (resetToken) {
    content = (
      <ResetPasswordView
        token={resetToken}
        onCompleted={handleClearResetToken}
        onCancel={handleClearResetToken}
      />
    );
  } else if (view === "admin-access") {
    content = (
      <AdminAccess
        onLogin={() => {
          setAdminInitialSection(null);
          setView("admin-dashboard");
        }}
        onCustomerAccess={() => setView("customer-access")}
      />
    );
  } else {
    content = (
      <Access
        onCustomerLogin={setCustomer}
        onAdminLogin={() => {
          setAdminInitialSection(null);
          setView("admin-dashboard");
        }}
      />
    );
  }

  return (
    <>
      {content}
    </>
  );
}

class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }
  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }
  componentDidCatch(error, errorInfo) {
    console.error("ErrorBoundary caught:", error, errorInfo);
  }
  render() {
    if (this.state.hasError) {
      return (
        <div className="d-flex flex-column align-items-center justify-content-center min-vh-100 p-4 text-center">
          <h2 className="mb-2 text-danger fw-bold">Ocurrió un problema inesperado</h2>
          <p className="text-secondary mb-4">
            {this.state.error?.message || "La aplicación encontró un error al procesar la vista."}
          </p>
          <button
            className="btn btn-primary"
            onClick={() => window.location.reload()}
          >
            Recargar aplicación
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

const rootContainer = document.getElementById("root");
if (!window.__tridenteRoot) {
  window.__tridenteRoot = createRoot(rootContainer);
}
window.__tridenteRoot.render(
  <StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </StrictMode>
);
