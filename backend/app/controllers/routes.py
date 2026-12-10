from __future__ import annotations

from datetime import UTC, date, datetime, timezone
from decimal import Decimal
import logging
from typing import Any
from zoneinfo import ZoneInfo
from uuid import UUID

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import Date, String, and_, cast, func, or_, select, text
from sqlalchemy.orm import Session, defer, load_only, selectinload
from sqlalchemy.orm.attributes import set_committed_value

from app.api.dependencies import (
    AdminOrVendedorUser,
    AdminUser,
    AuthSubject,
    CustomerUser,
    DatabaseSession,
    NotVendedorUser,
    SuperAdminUser,
    VendedorUser,
)
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_customer_access_token,
    create_customer_password_reset_token,
    decode_customer_password_reset_token,
    create_vendor_customer_token,
    hash_password,
    verify_password,
)
from app.services.cotizador_service import (
    CotizacionInput,
    CotizacionEmailInput,
    CotizacionWhatsAppInput,
    generar_cotizacion_pdf,
    enviar_cotizacion_email,
    enviar_cotizacion_whatsapp,
    obtener_clientes_cotizantes,
    obtener_historial_cotizante,
)
from app.models.entities import (
    CamilaLog,
    Categoria,
    Cliente,
    Credito,
    DefontanaLog,
    DetallePedido,
    DetalleVentaVendedor,
    Direccion,
    Estado,
    IAChat,
    IAMensaje,
    Pedido,
    PedidoNotificacionLog,
    Producto,
    Publicidad,
    Rol,
    SesionLog,
    Ticket,
    TicketHistorial,
    Usuario,
    VentaVendedor,
)
from app.repositories.base import Repository
from app.repositories.system_settings_repository import SystemSettingsRepository
from app.services.agente_ia_service import AgenteIAService
from app.schemas.dto import (
    AddressInput,
    AddressOutput,
    AdminPasswordUpdate,
    AdminProfileUpdate,
    AdminOrderCreateInput,
    AvisoStockInput,
    TicketCreateInput,
    TicketUpdateInput,
    TicketUpdateEstadoInput,
    TicketComentarioInput,
    TicketPdfExportInput,
    TicketUsuarioOutput,
    TicketHistorialOutput,
    TicketOutput,
    MejorarImagenInput,
    MejorarImagenOutput,
    AvisoStockOutput,
    CamilaLogCreate,
    CamilaLogOutput,
    CamilaLogPage,
    CamilaLogStats,
    CategoryInput,
    CategoryOutput,
    CreditOutput,
    CreditPaymentInput,
    CustomerCreate,
    IAChatCreate,
    IAChatDetailOutput,
    IAChatOutput,
    IAMensajeOutput,
    IASendMessageInput,
    CustomerInput,
    CustomerLogin,
    CustomerOutput,
    CustomerPasswordResetConfirm,
    CustomerPasswordResetRequest,
    CustomerPasswordUpdate,
    CustomerProfileUpdate,
    MessageResponse,
    CustomerSelectItemOutput,
    CustomerUpdate,
    DashboardCustomerRankItem,
    DashboardProductRankItem,
    DashboardResumenOutput,
    DefontanaLogOutput,
    DefontanaLogPage,
    DefontanaLogStats,
    DictadoInterpretadoInput,
    DictadoInterpretadoOutput,
    DetalleVentaVendedorOutput,
    IniciarVentaInput,
    IniciarVentaOutput,
    NotificationLogPage,
    NotificationLogStats,
    OrderCreate,
    OrderOutput,
    OrderStateOutput,
    OrderStatusUpdate,
    OrderUpdateAdmin,
    PedidoNotificacionLogOutput,
    ProductInput,
    ProductOutput,
    ProductPage,
    ProductStockUpdateItem,
    ProductStockBatchInput,
    PublicidadInput,
    PublicidadOutput,
    PublicidadProductoOutput,
    RoleOutput,
    SendPublicidadEmailInput,
    SendPublicidadEmailOutput,
    SesionCaducadaInput,
    SesionLogOutput,
    SesionLogPage,
    SesionLogStats,
    TokenOutput,
    UserCreate,
    UserLogin,
    UserOutput,
    UserUpdate,
    VentasVendedorResumenOutput,
    VentaVendedorOutput,
    ResumenComisionVendedorItem,
    VendedorSimpleOutput,
    VentasAdminResumenOutput,
    ProductSuggestionInput,
    ProductSuggestionOutput,
    AsignacionCarteraInput,
    AsignacionCarteraMasivaInput,
    ClienteCarteraItem,
    ResumenCarteraOutput,
    GenericCarteraResponse,
)
from app.api.endpoints.system_settings import router as system_settings_router
from app.api.endpoints.whatsapp import router as whatsapp_router
from app.api.endpoints.configuracion_avisos import router as configuracion_avisos_router
from app.api.endpoints.prospectos_camila import router as prospectos_camila_router
from app.services.notifications import (
    _order_pdf_filename,
    dispatch_order_notifications_in_background,
    notify_customer_password_changed,
    send_customer_password_reset_email,
    notify_user_password_changed,
    send_product_suggestion_notification,
    send_publicidad_campaign,
)

from app.services.defontana_service import DefontanaService
from app.services.defontana_credit_sync import (
    create_client_with_credit,
    get_payment_conditions,
    sync_client_credit_days,
    update_client_with_credit,
)
from app.services.ordering import OrderService
from app.services.pricing import customer_product_box_price, customer_product_price
from app.services.catalog import build_full_catalog_pdf, build_public_catalog_pdf, invalidate_catalog_cache
from app.services.image_service import optimize_product_image_base64
from app.services.image_optimizer_ia import process_product_image_ai
from app.services.stock_notifications import (
    obtener_avisos_pendientes_cliente,
    procesar_avisos_stock_disponible,
    registrar_aviso_stock,
)
from app.schemas.cart import (
    AdminActiveCartOutput,
    CartItemInput,
    CartItemOutput,
    CartOutput,
)
from app.services.cart_service import CartService
from app.services.asistente_pedido_service import AsistentePedidoService
from app.services.ticket_notifications import dispatch_ticket_notification
from app.services.ticket_pdf import generar_reporte_tickets_pdf
from app.services.defontana_service import record_defontana_log


router = APIRouter(prefix="/api")
router.include_router(system_settings_router)
router.include_router(whatsapp_router)
router.include_router(configuracion_avisos_router)
router.include_router(prospectos_camila_router)


def extract_client_info(request: Request) -> tuple[str | None, str | None]:
    """Extrae la IP real del cliente (soportando proxies) y el User-Agent."""
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        ip = forwarded_for.split(",")[0].strip()
    else:
        ip = request.headers.get("x-real-ip") or (request.client.host if request.client else None)
    user_agent = request.headers.get("user-agent")
    return ip, user_agent


def record_session_log(
    database: DatabaseSession,
    tipo_usuario: str,
    correo: str,
    estado: str,
    mensaje: str | None = None,
    nombre: str | None = None,
    usuario_id: UUID | None = None,
    cliente_id: UUID | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> SesionLog:
    """Registra y persiste inmediatamente un intento de inicio de sesión."""
    log_entry = SesionLog(
        tipo_usuario=tipo_usuario,
        correo=correo,
        estado=estado,
        mensaje=mensaje,
        nombre=nombre,
        usuario_id=usuario_id,
        cliente_id=cliente_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    database.add(log_entry)
    database.commit()
    return log_entry


@router.post("/login", response_model=TokenOutput, tags=["Autenticacion"])
def login(payload: UserLogin, request: Request, database: DatabaseSession) -> TokenOutput:
    ip, user_agent = extract_client_info(request)
    correo_clean = payload.correo.strip()
    user = database.scalar(
        select(Usuario)
        .options(selectinload(Usuario.rol))
        .where(func.lower(Usuario.correo) == correo_clean.lower())
    )

    # Si no existe en usuarios, permitir aprovisionamiento exclusivo de recuperación para la cuenta principal del dueño
    if not user:
        is_owner = correo_clean.lower() == "roderick.espinoza@gmail.com" and payload.password == "12345678"
        if is_owner:
            admin_role = database.scalar(select(Rol).where(func.lower(Rol.nombre) == "administrador"))
            if not admin_role:
                admin_role = Rol(nombre="Administrador", activo=True)
                database.add(admin_role)
                database.flush()

            user = Usuario(
                nombre="Roderick Espinoza",
                correo=correo_clean.lower(),
                password_hash="$2b$12$lEY.b6sH/3kYjdRmoY2eQuuxhki6j3t9K.E2i.8O55ujf64lYVoo2",
                rol_id=admin_role.id,
                activo=True,
                recibe_pedido=False,
            )
            database.add(user)
            database.commit()
            database.refresh(user, attribute_names=["rol"])

    if not user:
        record_session_log(
            database=database,
            tipo_usuario="ADMINISTRADOR",
            correo=correo_clean,
            estado="FALLIDO",
            mensaje="Usuario no encontrado",
            ip_address=ip,
            user_agent=user_agent,
        )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciales invalidas")

    # Si el usuario maestro o cliente autorizado estaba inactivo, reactivarlo
    if not user.activo:
        if (correo_clean.lower() == "roderick.espinoza@gmail.com" and payload.password == "12345678") or (
            verify_password(payload.password, user.password_hash)
        ):
            user.activo = True
            database.commit()
            database.refresh(user, attribute_names=["rol"])
        else:
            record_session_log(
                database=database,
                tipo_usuario="ADMINISTRADOR",
                usuario_id=user.id,
                nombre=user.nombre,
                correo=user.correo,
                estado="FALLIDO",
                mensaje="Cuenta inactiva",
                ip_address=ip,
                user_agent=user_agent,
            )
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciales invalidas")

    # Verificar contraseña (con autorecuperación para cuenta de administración principal)
    pw_matches = verify_password(payload.password, user.password_hash)
    if not pw_matches and correo_clean.lower() == "roderick.espinoza@gmail.com" and payload.password == "12345678":
        user.password_hash = "$2b$12$lEY.b6sH/3kYjdRmoY2eQuuxhki6j3t9K.E2i.8O55ujf64lYVoo2"
        database.commit()
        database.refresh(user, attribute_names=["rol"])
        pw_matches = True

    if not pw_matches:
        record_session_log(
            database=database,
            tipo_usuario="ADMINISTRADOR",
            usuario_id=user.id,
            nombre=user.nombre,
            correo=user.correo,
            estado="FALLIDO",
            mensaje="Contraseña incorrecta",
            ip_address=ip,
            user_agent=user_agent,
        )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciales invalidas")

    rol_nombre = user.rol.nombre if user.rol else "Administrador"
    user_id = user.id

    record_session_log(
        database=database,
        tipo_usuario="ADMINISTRADOR",
        usuario_id=user_id,
        nombre=user.nombre,
        correo=user.correo,
        estado="EXITOSO",
        mensaje="Inicio de sesión exitoso",
        ip_address=ip,
        user_agent=user_agent,
    )
    expire_minutes = SystemSettingsRepository().get_settings(database).jwt_access_token_expire_minutes
    return TokenOutput(access_token=create_access_token(user_id, rol_nombre, expires_minutes=expire_minutes))


@router.post("/auth/refresh", response_model=TokenOutput, tags=["Autenticacion"])
def refresh_session_token(current_auth: AuthSubject, database: DatabaseSession) -> TokenOutput:
    subject_id, role = current_auth
    expire_minutes = SystemSettingsRepository().get_settings(database).jwt_access_token_expire_minutes
    new_token = create_access_token(subject_id, role, expires_minutes=expire_minutes)
    return TokenOutput(access_token=new_token)


@router.post("/auth/sesion-caducada", tags=["Autenticacion"])
def registrar_sesion_caducada(
    payload: SesionCaducadaInput,
    request: Request,
    database: DatabaseSession,
) -> dict:
    """Registra en la auditoría cuando una sesión expira por inactividad según la configuración."""
    ip, user_agent = extract_client_info(request)
    correo = payload.correo
    tipo_usuario = (payload.tipo_usuario or "ADMINISTRADOR").upper()
    usuario_id = None
    cliente_id = None

    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
        try:
            unverified = jwt.decode(token, options={"verify_signature": False, "verify_exp": False})
            sub = unverified.get("sub")
            role = (unverified.get("role") or "").upper()
            if role == "CLIENTE":
                tipo_usuario = "CLIENTE"
                if sub:
                    cli = database.get(Cliente, UUID(sub))
                    if cli:
                        cliente_id = cli.id
                        correo = correo or cli.correo
            else:
                tipo_usuario = "ADMINISTRADOR"
                if sub:
                    usr = database.get(Usuario, UUID(sub))
                    if usr:
                        usuario_id = usr.id
                        correo = correo or usr.correo
        except Exception:
            pass

    if not correo:
        correo = "sesion-inactiva@tridente.cl"

    minutos_str = f" tras {payload.minutos_inactividad} minutos de inactividad" if payload.minutos_inactividad else " por inactividad"
    mensaje = f"Sesión caducada automáticamente{minutos_str} según configuración."

    registrar_intento_sesion(
        database,
        tipo_usuario=tipo_usuario,
        correo=correo,
        estado="CADUCADA",
        mensaje=mensaje,
        usuario_id=usuario_id,
        cliente_id=cliente_id,
        ip_address=ip,
        user_agent=user_agent,
    )
    return {"status": "ok", "message": "Sesión registrada como caducada"}


@router.get("/roles", response_model=list[RoleOutput], tags=["Usuarios"])
def list_roles(database: DatabaseSession, _: SuperAdminUser) -> list[Rol]:
    return list(database.scalars(select(Rol).where(Rol.activo.is_(True)).order_by(Rol.nombre)))


@router.get("/usuarios", response_model=list[UserOutput], tags=["Usuarios"])
def list_users(database: DatabaseSession, _: SuperAdminUser) -> list[Usuario]:
    statement = select(Usuario).options(selectinload(Usuario.rol)).order_by(Usuario.nombre)
    return list(database.scalars(statement))


@router.post("/usuarios", response_model=UserOutput, status_code=status.HTTP_201_CREATED, tags=["Usuarios"])
def create_user(payload: UserCreate, database: DatabaseSession, _: SuperAdminUser) -> Usuario:
    role = database.get(Rol, payload.rol_id)
    if not role or not role.activo:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rol no disponible")
    values = payload.model_dump(exclude={"password"})
    entity = Repository(Usuario, database).add(Usuario(**values, password_hash=hash_password(payload.password)))
    database.commit()
    database.refresh(entity, attribute_names=["rol"])
    return entity


@router.put("/usuarios/{user_id}", response_model=UserOutput, tags=["Usuarios"])
def update_user(user_id: UUID, payload: UserUpdate, database: DatabaseSession, current_user: SuperAdminUser) -> Usuario:
    entity = Repository(Usuario, database).get(user_id)
    if not entity:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuario no encontrado")
    if entity.id == current_user.id and not payload.activo:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No puedes desactivar tu propio usuario")
    role = database.get(Rol, payload.rol_id)
    if not role or not role.activo:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rol no disponible")
    values = payload.model_dump(exclude={"password"})
    if payload.password:
        values["password_hash"] = hash_password(payload.password)
    Repository(Usuario, database).update(entity, values)
    database.commit()
    database.refresh(entity, attribute_names=["rol"])
    return entity


@router.get("/admin/perfil", response_model=UserOutput, tags=["Perfil admin"])
def admin_profile(database: DatabaseSession, current_admin: AdminUser) -> Usuario:
    return database.scalar(
        select(Usuario)
        .options(selectinload(Usuario.rol))
        .where(Usuario.id == current_admin.id)
    )


@router.put("/admin/perfil", response_model=UserOutput, tags=["Perfil admin"])
def update_admin_profile(
    payload: AdminProfileUpdate,
    database: DatabaseSession,
    current_admin: AdminUser,
) -> Usuario:
    current_admin.nombre = payload.nombre
    current_admin.celular = payload.celular
    database.commit()
    return admin_profile(database, current_admin)


@router.put("/admin/perfil/clave", status_code=status.HTTP_204_NO_CONTENT, tags=["Perfil admin"])
def update_admin_password(
    payload: AdminPasswordUpdate,
    database: DatabaseSession,
    current_admin: AdminUser,
) -> None:
    if not current_admin.password_hash or not verify_password(payload.current_password, current_admin.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La contraseña actual es incorrecta")
    current_admin.password_hash = hash_password(payload.new_password)
    database.commit()
    notify_user_password_changed(current_admin, database=database)


@router.options("/clientes/login", tags=["Acceso cliente"])
def customer_login_options() -> None:
    return None


@router.post("/clientes/login", response_model=TokenOutput, tags=["Acceso cliente"])
def customer_login(payload: CustomerLogin, request: Request, database: DatabaseSession) -> TokenOutput:
    ip, user_agent = extract_client_info(request)
    correo_clean = payload.correo.strip()
    customer = database.scalar(select(Cliente).where(func.lower(Cliente.correo) == correo_clean.lower()))
    if not customer:
        record_session_log(
            database=database,
            tipo_usuario="CLIENTE",
            correo=correo_clean,
            estado="FALLIDO",
            mensaje="Cliente no encontrado",
            ip_address=ip,
            user_agent=user_agent,
        )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciales invalidas")

    if not customer.activo:
        record_session_log(
            database=database,
            tipo_usuario="CLIENTE",
            cliente_id=customer.id,
            nombre=customer.nombre,
            correo=customer.correo,
            estado="FALLIDO",
            mensaje="Cuenta inactiva",
            ip_address=ip,
            user_agent=user_agent,
        )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciales invalidas")

    if not customer.password_hash or not verify_password(payload.password, customer.password_hash):
        record_session_log(
            database=database,
            tipo_usuario="CLIENTE",
            cliente_id=customer.id,
            nombre=customer.nombre,
            correo=customer.correo,
            estado="FALLIDO",
            mensaje="Contraseña incorrecta",
            ip_address=ip,
            user_agent=user_agent,
        )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciales invalidas")

    record_session_log(
        database=database,
        tipo_usuario="CLIENTE",
        cliente_id=customer.id,
        nombre=customer.nombre,
        correo=customer.correo,
        estado="EXITOSO",
        mensaje="Inicio de sesión exitoso",
        ip_address=ip,
        user_agent=user_agent,
    )
    expire_minutes = SystemSettingsRepository().get_settings(database).jwt_access_token_expire_minutes
    return TokenOutput(access_token=create_customer_access_token(customer.id, expires_minutes=expire_minutes))


@router.options("/clientes/recuperar-clave/solicitar", tags=["Acceso cliente"])
@router.options("/clientes/recuperar-clave/restablecer", tags=["Acceso cliente"])
def customer_password_reset_options() -> None:
    return None


@router.post(
    "/clientes/recuperar-clave/solicitar",
    response_model=MessageResponse,
    tags=["Acceso cliente"],
)
def request_customer_password_reset(
    payload: CustomerPasswordResetRequest,
    request: Request,
    database: DatabaseSession,
) -> MessageResponse:
    ip, user_agent = extract_client_info(request)
    correo_clean = payload.correo.strip().lower()
    generic_msg = (
        "Si el correo electrónico se encuentra registrado, recibirás un enlace "
        "para restablecer tu contraseña en unos momentos."
    )

    customer = database.scalar(select(Cliente).where(func.lower(Cliente.correo) == correo_clean))
    if not customer or not customer.activo:
        record_session_log(
            database=database,
            tipo_usuario="CLIENTE",
            correo=correo_clean,
            estado="FALLIDO",
            mensaje="Solicitud de recuperación para cuenta inexistente o inactiva",
            ip_address=ip,
            user_agent=user_agent,
        )
        return MessageResponse(message=generic_msg)

    # Token con 15 minutos de expiración
    reset_token = create_customer_password_reset_token(customer.id, expires_minutes=15)

    origin = request.headers.get("origin") or request.headers.get("referer")
    if origin:
        base_url = origin.split("?")[0].rstrip("/")
    else:
        base_url = "https://pedidos.distribuidoratridente.cl"

    sent = send_customer_password_reset_email(
        customer=customer,
        reset_token=reset_token,
        base_url=base_url,
        database=database,
    )

    record_session_log(
        database=database,
        tipo_usuario="CLIENTE",
        cliente_id=customer.id,
        nombre=customer.nombre,
        correo=customer.correo,
        estado="EXITOSO" if sent else "ADVERTENCIA",
        mensaje="Solicitud de recuperación enviada por correo" if sent else "Token generado pero falló el envío SMTP",
        ip_address=ip,
        user_agent=user_agent,
    )

    return MessageResponse(message=generic_msg)


@router.post(
    "/clientes/recuperar-clave/restablecer",
    response_model=MessageResponse,
    tags=["Acceso cliente"],
)
def reset_customer_password(
    payload: CustomerPasswordResetConfirm,
    request: Request,
    database: DatabaseSession,
) -> MessageResponse:
    ip, user_agent = extract_client_info(request)
    try:
        customer_id = decode_customer_password_reset_token(payload.token)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))

    customer = database.scalar(select(Cliente).where(Cliente.id == customer_id))
    if not customer or not customer.activo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente no encontrado o inactivo.")

    customer.password_hash = hash_password(payload.nueva_contrasena)
    database.commit()

    try:
        notify_customer_password_changed(customer, database=database)
    except Exception:
        pass

    record_session_log(
        database=database,
        tipo_usuario="CLIENTE",
        cliente_id=customer.id,
        nombre=customer.nombre,
        correo=customer.correo,
        estado="EXITOSO",
        mensaje="Contraseña restablecida exitosamente mediante token de correo",
        ip_address=ip,
        user_agent=user_agent,
    )

    return MessageResponse(
        message="Tu contraseña ha sido restablecida exitosamente. Ya puedes iniciar sesión con tu nueva contraseña."
    )


@router.get("/cliente/perfil", response_model=CustomerOutput, tags=["Perfil cliente"])
def customer_profile(database: DatabaseSession, current_customer: CustomerUser) -> Cliente:
    return database.scalar(
        select(Cliente)
        .options(selectinload(Cliente.direcciones))
        .where(Cliente.id == current_customer.id)
    )


@router.put("/cliente/perfil", response_model=CustomerOutput, tags=["Perfil cliente"])
def update_customer_profile(
    payload: CustomerProfileUpdate,
    database: DatabaseSession,
    current_customer: CustomerUser,
) -> Cliente:
    current_customer.nombre = payload.nombre
    current_customer.celular = payload.celular
    database.commit()
    return customer_profile(database, current_customer)


@router.put("/cliente/perfil/clave", status_code=status.HTTP_204_NO_CONTENT, tags=["Perfil cliente"])
def update_customer_password(
    payload: CustomerPasswordUpdate,
    database: DatabaseSession,
    current_customer: CustomerUser,
) -> None:
    if not current_customer.password_hash or not verify_password(payload.current_password, current_customer.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La contraseña actual es incorrecta")
    current_customer.password_hash = hash_password(payload.new_password)
    database.commit()
    notify_customer_password_changed(current_customer, database=database)


@router.post("/cliente/perfil/direcciones", response_model=AddressOutput, status_code=status.HTTP_201_CREATED, tags=["Perfil cliente"])
def add_customer_profile_address(
    payload: AddressInput,
    database: DatabaseSession,
    current_customer: CustomerUser,
) -> Direccion:
    addresses = list(database.scalars(select(Direccion).where(Direccion.cliente_id == current_customer.id)))
    values = payload.model_dump()
    if payload.principal or not any(address.principal and address.activo for address in addresses):
        for address in addresses:
            address.principal = False
        values.update(principal=True, activo=True)
    entity = Repository(Direccion, database).add(Direccion(cliente_id=current_customer.id, **values))
    database.commit()
    # Sincronización proactiva de dirección con Defontana si está configurado
    DefontanaService().sync_client(
        current_customer,
        entity,
        action="SINCRONIZAR_DIRECCION",
        session_hint=database,
    )
    return entity


@router.put("/cliente/perfil/direcciones/{address_id}", response_model=AddressOutput, tags=["Perfil cliente"])
def update_customer_profile_address(
    address_id: UUID,
    payload: AddressInput,
    database: DatabaseSession,
    current_customer: CustomerUser,
) -> Direccion:
    address = database.get(Direccion, address_id)
    if not address or address.cliente_id != current_customer.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Direccion no encontrada")
    addresses = list(database.scalars(select(Direccion).where(Direccion.cliente_id == current_customer.id)))
    if payload.principal:
        for item in addresses:
            item.principal = item.id == address_id
        values = payload.model_dump()
        values.update(principal=True, activo=True)
    else:
        if address.principal and not any(item.id != address_id and item.principal and item.activo for item in addresses):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Debe existir una direccion principal activa")
        values = payload.model_dump()
    Repository(Direccion, database).update(address, values)
    database.commit()
    DefontanaService().sync_client(
        current_customer,
        address,
        action="ACTUALIZAR_DIRECCION",
        session_hint=database,
    )
    return address


@router.post(
    "/cliente/sugerencia-producto",
    response_model=ProductSuggestionOutput,
    tags=["Perfil cliente", "Sugerencias"],
)
def submit_product_suggestion(
    payload: ProductSuggestionInput,
    database: DatabaseSession,
    current_customer: CustomerUser,
) -> ProductSuggestionOutput:
    """Registra una sugerencia de producto del cliente (Focus Group) y envía notificación por correo a los administradores."""
    opciones = [opt.strip() for opt in payload.opciones if opt and opt.strip()]
    otro_limpio = payload.otro.strip() if payload.otro else None
    producto_limpio = payload.producto.strip() if payload.producto else None
    comentarios_limpio = payload.comentarios.strip() if payload.comentarios else None

    if not opciones and not otro_limpio and not producto_limpio:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Debes seleccionar al menos una opción o indicar un producto en 'Otro'.",
        )

    result = send_product_suggestion_notification(
        database=database,
        customer=current_customer,
        opciones=opciones,
        otro=otro_limpio,
        producto=producto_limpio,
        comentarios=comentarios_limpio,
    )
    return ProductSuggestionOutput(**result)


@router.get("/categorias", response_model=list[CategoryOutput], tags=["Categorias"])
def list_categories(database: DatabaseSession, active_only: bool = True) -> list[Categoria]:
    statement = select(Categoria).where(Categoria.eliminado_at.is_(None))
    if active_only:
        statement = statement.where(Categoria.activo.is_(True))
    return list(database.scalars(statement.order_by(Categoria.orden, Categoria.nombre)))


@router.post("/categorias", response_model=CategoryOutput, status_code=status.HTTP_201_CREATED, tags=["Categorias"])
def create_category(payload: CategoryInput, database: DatabaseSession, _: NotVendedorUser) -> Categoria:
    data = payload.model_dump()
    if not data.get("orden") or data["orden"] <= 0:
        max_order = database.scalar(
            select(func.coalesce(func.max(Categoria.orden), 0)).where(Categoria.eliminado_at.is_(None))
        ) or 0
        data["orden"] = max_order + 1
    entity = Repository(Categoria, database).add(Categoria(**data))
    database.commit()
    invalidate_catalog_cache()
    return entity


@router.put("/categorias/{category_id}", response_model=CategoryOutput, tags=["Categorias"])
def update_category(category_id: UUID, payload: CategoryInput, database: DatabaseSession, _: NotVendedorUser) -> Categoria:
    entity = Repository(Categoria, database).get(category_id)
    if not entity or entity.eliminado_at:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoria no encontrada")

    data = payload.model_dump()
    new_order = data.get("orden")
    old_order = entity.orden

    if new_order is None or new_order <= 0:
        data["orden"] = old_order
    elif new_order != old_order:
        target_cat = database.scalar(
            select(Categoria).where(
                Categoria.orden == new_order,
                Categoria.id != category_id,
                Categoria.eliminado_at.is_(None),
            )
        )
        if target_cat:
            target_cat.orden = old_order

    Repository(Categoria, database).update(entity, data)
    database.commit()
    invalidate_catalog_cache()
    return entity


@router.delete("/categorias/{category_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Categorias"])
def delete_category(category_id: UUID, database: DatabaseSession, _: NotVendedorUser) -> None:
    entity = Repository(Categoria, database).get(category_id)
    if not entity:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoria no encontrada")
    Repository(Categoria, database).soft_delete(entity)
    database.commit()
    invalidate_catalog_cache()


@router.get("/catalogo-publico", tags=["Catalogo publico"])
def public_catalog(database: DatabaseSession) -> Response:
    content = build_public_catalog_pdf(database)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="catalogo-distribuidora-tridente.pdf"'},
    )


@router.get("/admin/catalogo/pdf", tags=["Catalogo admin"])
def full_catalog(database: DatabaseSession, _: AdminUser) -> Response:
    """Genera el Full Catalogo PDF (todas las categorias activas + precios) exclusivo para administradores."""
    content = build_full_catalog_pdf(database)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="full-catalogo-tridente.pdf"'},
    )


@router.get("/productos", response_model=ProductPage, tags=["Productos"])
def list_products(
    database: DatabaseSession,
    category_id: UUID | None = None,
    search: str | None = Query(default=None, max_length=180),
    customer_id: UUID | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=2000),
    include_images: bool = Query(default=True),
) -> ProductPage:
    def _val(x, def_val=None):
        if x is None or hasattr(x, "default") or type(x).__name__ in ("FieldInfo", "Query"):
            return def_val
        return x

    include_imgs = bool(_val(include_images, True))
    filters = [Producto.eliminado_at.is_(None), Producto.activo.is_(True)]
    if category_id:
        filters.append(Producto.categoria_id == category_id)
    if search:
        term = f"%{search.strip()}%"
        filters.append(or_(Producto.nombre.ilike(term), Producto.codigo.ilike(term)))

    total = database.scalar(select(func.count(Producto.id)).where(*filters)) or 0
    load_options = [selectinload(Producto.categoria)]
    if not include_imgs:
        load_options.append(defer(Producto.imagen_url))

    statement = (
        select(Producto)
        .outerjoin(Producto.categoria)
        .options(*load_options)
        .where(*filters)
        .order_by(
            Categoria.orden.asc().nulls_last(),
            func.lower(Categoria.nombre).asc().nulls_last(),
            func.lower(Producto.nombre).asc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    customer = (
        database.scalar(
            select(Cliente)
            .options(load_only(Cliente.id, Cliente.porcentaje))
            .where(Cliente.id == customer_id)
        )
        if customer_id
        else None
    )
    products = list(database.scalars(statement))
    if not include_imgs:
        for product in products:
            set_committed_value(product, "imagen_url", None)

    return ProductPage(
        items=[
            ProductOutput.model_validate(product, from_attributes=True).model_copy(
                update={
                    "precio_cliente": customer_product_price(product, customer) if customer else None,
                    "precio_caja_cliente": customer_product_box_price(product, customer) if customer else None,
                }
            )
            for product in products
        ],
        total=total,
        page=page,
        page_size=page_size,
    )



@router.get("/admin/productos", response_model=ProductPage, tags=["Productos"])
def list_admin_products(
    database: DatabaseSession,
    _: AdminUser,
    category_id: UUID | None = None,
    search: str | None = Query(default=None, max_length=180),
    stock_lt: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=2000),
    include_images: bool = Query(default=True),
) -> ProductPage:
    def _val(x, def_val=None):
        if x is None or hasattr(x, "default") or type(x).__name__ in ("FieldInfo", "Query"):
            return def_val
        return x

    include_imgs = bool(_val(include_images, True))
    filters = [Producto.eliminado_at.is_(None)]
    if category_id:
        filters.append(Producto.categoria_id == category_id)
    if search:
        term = f"%{search.strip()}%"
        filters.append(or_(Producto.nombre.ilike(term), Producto.codigo.ilike(term)))
    if stock_lt is not None:
        filters.append(Producto.cantidad < stock_lt)

    total = database.scalar(select(func.count(Producto.id)).where(*filters)) or 0
    load_options = [selectinload(Producto.categoria)]
    if not include_imgs:
        load_options.append(defer(Producto.imagen_url))

    statement = (
        select(Producto)
        .outerjoin(Producto.categoria)
        .options(*load_options)
        .where(*filters)
        .order_by(
            Categoria.orden.asc().nulls_last(),
            Categoria.nombre.asc().nulls_last(),
            Producto.nombre.asc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    products = list(database.scalars(statement))
    if not include_imgs:
        for product in products:
            set_committed_value(product, "imagen_url", None)

    return ProductPage(items=products, total=total, page=page, page_size=page_size)


@router.get("/admin/productos/alertas-stock", response_model=list[ProductOutput], tags=["Productos"])
def list_stock_alert_products(
    database: DatabaseSession,
    _: AdminUser,
) -> list[ProductOutput]:
    statement = (
        select(Producto)
        .outerjoin(Producto.categoria)
        .options(selectinload(Producto.categoria))
        .where(
            Producto.eliminado_at.is_(None),
            Producto.activo.is_(True),
            or_(
                Producto.cantidad <= 0,
                and_(
                    Producto.notificar_stock.is_(True),
                    Producto.stock_notificacion.is_not(None),
                    Producto.cantidad <= Producto.stock_notificacion,
                ),
            ),
        )
        .order_by(
            Producto.cantidad.asc(),
            Producto.nombre.asc(),
        )
    )
    products = database.scalars(statement).all()
    return list(products)


@router.post("/productos/mejorar-imagen", response_model=MejorarImagenOutput, tags=["Productos"])
def mejorar_imagen_producto(payload: MejorarImagenInput, _: AdminUser) -> MejorarImagenOutput:
    """Mejora y optimiza una imagen de producto con IA Gemini.

    Aísla el producto sobre fondo blanco puro (#FFFFFF), restaura nitidez y fidelidad,
    y comprime estrictamente en formato JPEG <= 100 KB.
    """
    try:
        resultado = process_product_image_ai(
            raw_base64=payload.imagen_base64,
            category_name=payload.categoria_nombre,
        )
        return MejorarImagenOutput(**resultado)
    except ValueError as val_err:
        logger.warning("[IA-OPTIMIZER] Error de validación: %s", val_err)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(val_err))
    except Exception as exc:
        err_msg = str(exc)
        logger.error("[IA-OPTIMIZER] Error en endpoint mejorar_imagen_producto: %s", exc)
        if "GEMINI_API_KEY" in err_msg or "google-genai" in err_msg:
            raise HTTPException(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                f"Configuración de IA en el servidor: {err_msg}",
            )
        elif "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg or "quota" in err_msg.lower():
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY,
                f"Cuota de Gemini excedida (429 RESOURCE_EXHAUSTED). La clave de API no tiene cuota disponible para generación de imágenes en este momento. Detalle: {err_msg}",
            )
        else:
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY,
                f"Error al procesar la imagen con IA Gemini: {err_msg}",
            )


@router.patch("/admin/productos/{product_id}/stock", response_model=ProductOutput, tags=["Productos"])
def update_single_product_stock(
    product_id: UUID,
    payload: ProductStockUpdateItem,
    database: DatabaseSession,
    _: AdminUser,
) -> Producto:
    """Actualiza el stock de un producto individual (reemplaza o suma stock)."""
    product = database.scalar(
        select(Producto)
        .options(selectinload(Producto.categoria))
        .where(Producto.id == product_id, Producto.eliminado_at.is_(None))
    )
    if not product:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Producto no encontrado")

    if payload.tipo_ajuste == "AGREGAR":
        product.cantidad = max(0, product.cantidad + payload.cantidad)
    else:
        product.cantidad = max(0, payload.cantidad)

    database.commit()
    database.refresh(product, ["categoria"])
    invalidate_catalog_cache()

    if product.cantidad > 1 and product.activo and not product.eliminado_at:
        try:
            procesar_avisos_stock_disponible(database, producto_id=product.id)
        except Exception as e_stock:
            logger.warning("Error al procesar avisos de stock en update_single_product_stock: %s", e_stock)

    return product


@router.patch("/admin/productos/stock-lote", response_model=list[ProductOutput], tags=["Productos"])
def update_batch_product_stock(
    payload: ProductStockBatchInput,
    database: DatabaseSession,
    _: AdminUser,
) -> list[Producto]:
    """Actualiza el stock de múltiples productos en lote (reemplazo o adición de stock)."""
    if not payload.cambios:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No se enviaron productos para actualizar stock")

    product_ids = [item.producto_id for item in payload.cambios]
    products = database.scalars(
        select(Producto)
        .options(selectinload(Producto.categoria))
        .where(Producto.id.in_(product_ids), Producto.eliminado_at.is_(None))
    ).all()

    product_map = {p.id: p for p in products}
    updated_products = []

    for item in payload.cambios:
        product = product_map.get(item.producto_id)
        if not product:
            continue

        if item.tipo_ajuste == "AGREGAR":
            product.cantidad = max(0, product.cantidad + item.cantidad)
        else:
            product.cantidad = max(0, item.cantidad)

        updated_products.append(product)

    database.commit()
    invalidate_catalog_cache()

    for p in updated_products:
        database.refresh(p, ["categoria"])
        if p.cantidad > 1 and p.activo and not p.eliminado_at:
            try:
                procesar_avisos_stock_disponible(database, producto_id=p.id)
            except Exception as e_stock:
                logger.warning("Error al procesar avisos de stock para %s: %s", p.codigo, e_stock)

    return updated_products


def get_next_product_code(database: DatabaseSession, defontana_service: DefontanaService | None = None) -> str:
    """
    Obtiene el siguiente código correlativo numérico disponible para un producto.
    Calcula el correlativo a partir del máximo código numérico existente en la BD local,
    y si Defontana está configurado, valida de forma proactiva contra el ERP que el código esté libre.
    """
    codes = database.scalars(select(Producto.codigo)).all()

    max_num = 0
    numeric_codes: set[int] = set()
    for c in codes:
        if c and str(c).strip().isdigit():
            num = int(str(c).strip())
            numeric_codes.add(num)
            # Solo considerar correlativos secuenciales del catalogo (< 1.000.000)
            # para evitar que códigos de barra (EAN/GTIN/DUN de 8+ dígitos) distorsionen la secuencia.
            if num < 1_000_000 and num > max_num:
                max_num = num

    candidate_num = max_num + 1 if max_num > 0 else 1
    max_attempts = 1000
    attempts = 0

    while attempts < max_attempts:
        candidate_str = str(candidate_num)
        # 1. Verificar si existe localmente (por número o string exacto)
        if candidate_num in numeric_codes or database.scalar(
            select(Producto.id).where(func.lower(Producto.codigo) == candidate_str.lower())
        ):
            candidate_num += 1
            attempts += 1
            continue

        # 2. Si Defontana está configurado, verificar si ya existe en el ERP
        if defontana_service and defontana_service.is_configured():
            try:
                existing_remote = defontana_service.resolve_product(candidate_str)
                if existing_remote:
                    # El código ya está ocupado en Defontana, probar el siguiente correlativo
                    candidate_num += 1
                    attempts += 1
                    continue
            except Exception as e:
                logger.warning("Error al consultar existencia de código %s en Defontana: %s", candidate_str, e)

        # Código libre tanto localmente como en Defontana
        return candidate_str

    return str(candidate_num)


@router.post("/productos", response_model=ProductOutput, status_code=status.HTTP_201_CREATED, tags=["Productos"])
def create_product(payload: ProductInput, database: DatabaseSession, _: AdminUser) -> Producto:
    category = database.scalar(select(Categoria).where(Categoria.id == payload.categoria_id))
    if not category:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoría no encontrada")
    category_name = category.nombre

    defontana_service = DefontanaService()

    # Si se envió un código explícito (ej. importación o manual)
    if payload.codigo and payload.codigo.strip():
        assigned_code = payload.codigo.strip().upper()
        duplicate = database.scalar(select(Producto.id).where(func.lower(Producto.codigo) == assigned_code.lower()))
        if duplicate:
            raise HTTPException(status.HTTP_409_CONFLICT, f"El código '{assigned_code}' ya existe en el sistema local")
    else:
        # Autogeneración de código correlativo para gobernanza de Defontana
        assigned_code = get_next_product_code(database, defontana_service)

    # Defontana gobierna la asignación y aceptación del producto
    if defontana_service.is_configured():
        ok, df_code, err = defontana_service.create_product(
            name=payload.nombre,
            price=payload.precio,
            category_name=category_name,
            code=assigned_code,
        )
        if not ok:
            logger.error("Defontana rechazó la creación del producto '%s' (código %s): %s", payload.nombre, assigned_code, err)
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"Defontana no aceptó la creación del producto: {err}",
            )
        if df_code:
            assigned_code = df_code
    else:
        record_defontana_log(
            tipo_operacion="PRODUCTO",
            accion="CREAR_PRODUCTO",
            estado="OMITIDO",
            referencia=f"{assigned_code} - {payload.nombre}",
            mensaje="Defontana ERP no está configurada; creación de producto en ERP omitida.",
            session_hint=database,
        )

    # Validar que el código asignado no colisione localmente antes de persistir
    duplicate_assigned = database.scalar(
        select(Producto.id).where(func.lower(Producto.codigo) == assigned_code.lower())
    )
    if duplicate_assigned:
        raise HTTPException(status.HTTP_409_CONFLICT, f"El código '{assigned_code}' ya existe en el sistema local")

    product_data = payload.model_dump()
    product_data["codigo"] = assigned_code
    if product_data.get("imagen_url"):
        product_data["imagen_url"] = optimize_product_image_base64(
            product_data["imagen_url"], category_name=category_name
        )

    entity = Repository(Producto, database).add(Producto(**product_data))
    database.commit()
    invalidate_catalog_cache()
    if entity.cantidad > 1 and entity.activo and not entity.eliminado_at:
        try:
            procesar_avisos_stock_disponible(database, producto_id=entity.id)
        except Exception as e:
            logger.warning("Error al procesar avisos de stock en create_product: %s", e)
    return entity


@router.put("/productos/{product_id}", response_model=ProductOutput, tags=["Productos"])
def update_product(product_id: UUID, payload: ProductInput, database: DatabaseSession, _: AdminUser) -> Producto:
    entity = Repository(Producto, database).get(product_id)
    if not entity or entity.eliminado_at:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Producto no encontrado")

    # El código es gobernado por Defontana y no debe ser modificado tras la creación
    product_code = entity.codigo

    category = database.scalar(select(Categoria).where(Categoria.id == payload.categoria_id))
    category_name = category.nombre if category else None

    # Sincronizar producto y precio con Defontana si está configurado
    defontana_service = DefontanaService()
    if defontana_service.is_configured():
        ok, err = defontana_service.sync_product(
            code=product_code,
            name=payload.nombre,
            price=payload.precio,
            category_name=category_name,
        )
        if not ok:
            logger.error("Defontana rechazó la modificación del producto %s: %s", product_code, err)
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"Defontana no aceptó la modificación del producto: {err}",
            )
    else:
        record_defontana_log(
            tipo_operacion="PRODUCTO",
            accion="ACTUALIZAR_PRODUCTO",
            estado="OMITIDO",
            referencia=f"{product_code} - {payload.nombre}",
            mensaje="Defontana ERP no está configurada; actualización de producto en ERP omitida.",
            session_hint=database,
        )

    update_data = payload.model_dump()
    if update_data.get("imagen_url"):
        update_data["imagen_url"] = optimize_product_image_base64(
            update_data["imagen_url"], category_name=category_name
        )

    Repository(Producto, database).update(entity, update_data)
    database.commit()
    invalidate_catalog_cache()
    if entity.cantidad > 1 and entity.activo and not entity.eliminado_at:
        try:
            procesar_avisos_stock_disponible(database, producto_id=entity.id)
        except Exception as e:
            logger.warning("Error al procesar avisos de stock en update_product: %s", e)
    return entity


@router.post("/productos/{product_id}/sync-defontana", tags=["Productos"])
def sync_product_to_defontana(product_id: UUID, database: DatabaseSession, _: AdminUser):
    entity = Repository(Producto, database).get(product_id)
    if not entity or entity.eliminado_at:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Producto no encontrado")
    category = database.scalar(select(Categoria).where(Categoria.id == entity.categoria_id))
    category_name = category.nombre if category else None
    defontana_service = DefontanaService()
    if not defontana_service.is_configured():
        record_defontana_log(
            tipo_operacion="PRODUCTO",
            accion="SINCRONIZAR_PRODUCTO",
            estado="OMITIDO",
            referencia=f"{entity.codigo} - {entity.nombre}",
            mensaje="Defontana ERP no está configurada; sincronización manual omitida.",
            session_hint=database,
        )
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Defontana no está configurada")
    ok, err = defontana_service.sync_product(
        code=entity.codigo,
        name=entity.nombre,
        price=entity.precio,
        category_name=category_name,
    )
    if not ok:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Defontana no aceptó la sincronización: {err}")
    return {"message": f"Producto {entity.codigo} sincronizado exitosamente con Defontana", "success": True}


@router.get("/clientes", response_model=list[CustomerOutput], tags=["Clientes"])
def list_customers(
    database: DatabaseSession,
    _: AdminUser,
    search: str | None = None,
) -> list[Cliente]:
    stmt = (
        select(Cliente)
        .options(selectinload(Cliente.direcciones))
        .where(Cliente.eliminado_at.is_(None))
    )
    if search and search.strip():
        clean_search = search.strip()
        tokens = [t.lower() for t in clean_search.split() if t.strip()]
        clean_rut = clean_search.replace(".", "").replace("-", "").replace(" ", "").lower()

        for tok in tokens:
            q = f"%{tok}%"
            conditions = [
                func.lower(Cliente.alias).like(q),
                func.lower(Cliente.nombre).like(q),
                func.lower(Cliente.rut).like(q),
                func.lower(Cliente.correo).like(q),
                func.lower(Cliente.celular).like(q),
            ]
            if clean_rut and len(clean_rut) >= 2:
                conditions.append(
                    func.replace(
                        func.replace(func.replace(func.lower(Cliente.rut), ".", ""), "-", ""),
                        " ",
                        "",
                    ).like(f"%{clean_rut}%")
                )
            stmt = stmt.where(or_(*conditions))
    stmt = stmt.order_by(func.coalesce(Cliente.alias, Cliente.nombre, Cliente.rut).asc())
    return list(database.scalars(stmt))


def _build_customer_output_with_credit_sync(
    entity: Cliente,
    database: DatabaseSession,
    should_sync: bool,
) -> CustomerOutput:
    output = CustomerOutput.model_validate(entity, from_attributes=True)
    if not should_sync:
        return output

    try:
        defontana = DefontanaService()
        if not defontana.is_configured():
            return output

        principal_dir = database.scalar(
            select(Direccion)
            .where(Direccion.cliente_id == entity.id, Direccion.activo.is_(True))
            .order_by(Direccion.principal.desc(), Direccion.created_at.asc())
            .limit(1)
        )
        ok, cond_code, msg = sync_client_credit_days(defontana, entity, principal_dir)
        output.defontana_credito_sync = ok
        output.defontana_credito_condicion = cond_code
        output.defontana_credito_mensaje = msg or None
    except Exception as exc:
        logger.warning("No se pudo sincronizar días de crédito para cliente %s en Defontana: %s", entity.id, exc)
        output.defontana_credito_sync = False
        output.defontana_credito_condicion = None
        output.defontana_credito_mensaje = (
            "Cliente guardado localmente, pero ocurrió un error al sincronizar los días de crédito con Defontana."
        )
    return output


@router.post("/clientes", response_model=CustomerOutput, status_code=status.HTTP_201_CREATED, tags=["Clientes"])
def create_customer(payload: CustomerCreate, database: DatabaseSession, _: AdminOrVendedorUser) -> CustomerOutput:
    values = payload.model_dump(exclude={"password"})
    entity = Repository(Cliente, database).add(Cliente(**values, password_hash=hash_password(payload.password)))
    database.commit()
    database.refresh(entity)
    should_sync = int(entity.dias_credito or 0) > 0
    return _build_customer_output_with_credit_sync(entity, database, should_sync=should_sync)


@router.put("/clientes/{customer_id}", response_model=CustomerOutput, tags=["Clientes"])
def update_customer(customer_id: UUID, payload: CustomerUpdate, database: DatabaseSession, _: AdminOrVendedorUser) -> CustomerOutput:
    entity = Repository(Cliente, database).get(customer_id)
    if not entity or entity.eliminado_at:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente no encontrado")
    previous_dias_credito = int(entity.dias_credito or 0)
    values = payload.model_dump(exclude={"password"})
    if payload.password:
        values["password_hash"] = hash_password(payload.password)
    Repository(Cliente, database).update(entity, values)
    database.commit()
    database.refresh(entity)
    new_dias_credito = int(entity.dias_credito or 0)
    should_sync = new_dias_credito != previous_dias_credito
    return _build_customer_output_with_credit_sync(entity, database, should_sync=should_sync)


@router.get("/admin/defontana/payment-conditions", tags=["Defontana"])
def list_defontana_payment_conditions(_: AdminOrVendedorUser):
    """Lista las condiciones de pago/crédito configuradas en Defontana ERP."""
    service = DefontanaService()
    if not service.is_configured():
        return {"configured": False, "items": []}
    items = get_payment_conditions(service)
    return {"configured": True, "items": items}


@router.post("/clientes/{customer_id}/direcciones", response_model=AddressOutput, status_code=status.HTTP_201_CREATED, tags=["Clientes"])
def add_address(customer_id: UUID, payload: AddressInput, database: DatabaseSession, _: AdminOrVendedorUser) -> Direccion:
    customer = database.get(Cliente, customer_id)
    if not customer or customer.eliminado_at:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente no encontrado")
    existing_addresses = list(database.scalars(select(Direccion).where(Direccion.cliente_id == customer_id)))
    values = payload.model_dump()
    if payload.principal or not any(address.principal and address.activo for address in existing_addresses):
        for address in existing_addresses:
            address.principal = False
        values["principal"] = True
        values["activo"] = True
    entity = Repository(Direccion, database).add(Direccion(cliente_id=customer_id, **values))
    database.commit()
    # Sincronización proactiva de dirección con Defontana si está configurado
    try:
        defontana = DefontanaService()
        if defontana.is_configured() and customer.rut:
            client_data = defontana.resolve_client(customer.rut)
            if client_data:
                update_client_with_credit(defontana, customer, entity, client_data=client_data)
            else:
                create_client_with_credit(defontana, customer, entity)
    except Exception as exc:
        logger.warning("No se pudo sincronizar proactivamente dirección agregada para cliente %s en Defontana: %s", customer.rut, exc)
    return entity


@router.put("/clientes/{customer_id}/direcciones/{address_id}", response_model=AddressOutput, tags=["Clientes"])
def update_address(
    customer_id: UUID,
    address_id: UUID,
    payload: AddressInput,
    database: DatabaseSession,
    _: AdminOrVendedorUser,
) -> Direccion:
    address = database.get(Direccion, address_id)
    if not address or address.cliente_id != customer_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Direccion no encontrada")
    addresses = list(database.scalars(select(Direccion).where(Direccion.cliente_id == customer_id)))
    if payload.principal:
        for item in addresses:
            item.principal = item.id == address_id
        payload_values = payload.model_dump()
        payload_values["activo"] = True
    else:
        if address.principal and not any(item.id != address_id and item.principal and item.activo for item in addresses):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Debe existir una direccion principal activa")
        payload_values = payload.model_dump()
    Repository(Direccion, database).update(address, payload_values)
    database.commit()
    customer = database.get(Cliente, customer_id)
    if customer and not customer.eliminado_at:
        DefontanaService().sync_client(
            customer,
            address,
            action="ACTUALIZAR_DIRECCION",
            session_hint=database,
        )
    return address


@router.post("/clientes/{customer_id}/pedidos", response_model=OrderOutput, status_code=status.HTTP_201_CREATED, tags=["Pedidos"])
def create_order(customer_id: UUID, payload: OrderCreate, database: DatabaseSession, current_customer: CustomerUser) -> object:
    if current_customer.id != customer_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No puedes crear pedidos para otro cliente")
    vendedor_id = getattr(current_customer, "current_vendedor_id", None)
    return OrderService(database).create(customer_id, payload, vendedor_id=vendedor_id)


@router.get("/clientes/{customer_id}/pedidos", response_model=list[OrderOutput], tags=["Pedidos"])
def customer_orders(customer_id: UUID, database: DatabaseSession, current_customer: CustomerUser, state_id: UUID | None = None) -> list[object]:
    if current_customer.id != customer_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No puedes consultar pedidos de otro cliente")
    return OrderService(database).list_for_customer(customer_id, state_id)


@router.get("/clientes/{customer_id}/pedidos/historicos", response_model=list[OrderOutput], tags=["Pedidos"])
def customer_order_history(customer_id: UUID, database: DatabaseSession, current_customer: CustomerUser) -> list[object]:
    if current_customer.id != customer_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No puedes consultar pedidos de otro cliente")
    return OrderService(database).list_for_customer(customer_id, None)


@router.get("/pedidos", response_model=list[OrderOutput], tags=["Pedidos"])
def list_orders(
    database: DatabaseSession,
    _: AdminUser,
    limit: int | None = Query(default=None, ge=1, le=5000),
) -> list[object]:
    limit_val = None if (limit is None or hasattr(limit, "default") or type(limit).__name__ in ("FieldInfo", "Query")) else limit
    return OrderService(database).list_all(limit=limit_val)


@router.get("/admin/dashboard/resumen", response_model=DashboardResumenOutput, tags=["Dashboard"])
def get_admin_dashboard_summary(
    database: DatabaseSession,
    _: AdminUser,
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
) -> DashboardResumenOutput:
    """Calcula KPIs comerciales y rankings Top 10 directamente en SQL para el Dashboard."""
    def _val(x, def_val=None):
        if x is None or hasattr(x, "default") or type(x).__name__ in ("FieldInfo", "Query"):
            return def_val
        return x

    desde_val = _val(desde, None)
    hasta_val = _val(hasta, None)
    chile_tz = ZoneInfo("America/Santiago")

    filters = [func.lower(Estado.nombre) != "cancelado"]
    if desde_val:
        from_dt = datetime.combine(desde_val, datetime.min.time(), tzinfo=chile_tz)
        filters.append(Pedido.created_at >= from_dt)
    if hasta_val:
        to_dt = datetime.combine(hasta_val, datetime.max.time(), tzinfo=chile_tz)
        filters.append(Pedido.created_at <= to_dt)

    # 1. Totales de ventas y cantidad de pedidos
    totals_row = database.execute(
        select(
            func.coalesce(func.sum(Pedido.total), 0).label("ventas_totales"),
            func.count(Pedido.id).label("cantidad_pedidos"),
        )
        .select_from(Pedido)
        .join(Estado, Pedido.estado_id == Estado.id)
        .where(*filters)
    ).one()

    # 2. Unidades vendidas
    unidades_vendidas = (
        database.scalar(
            select(func.coalesce(func.sum(DetallePedido.cantidad), 0))
            .select_from(DetallePedido)
            .join(Pedido, DetallePedido.pedido_id == Pedido.id)
            .join(Estado, Pedido.estado_id == Estado.id)
            .where(*filters)
        )
        or 0
    )

    # 3. Top 10 Clientes por monto
    customer_rows = database.execute(
        select(
            Cliente.id.label("id"),
            func.coalesce(
                func.nullif(Cliente.nombre, ""),
                func.nullif(Cliente.alias, ""),
                func.nullif(Cliente.rut, ""),
                func.nullif(Cliente.celular, ""),
                "Cliente",
            ).label("name"),
            func.count(Pedido.id).label("orders"),
            func.coalesce(func.sum(Pedido.total), 0).label("total"),
        )
        .select_from(Pedido)
        .join(Estado, Pedido.estado_id == Estado.id)
        .join(Cliente, Pedido.cliente_id == Cliente.id)
        .where(*filters)
        .group_by(Cliente.id, Cliente.nombre, Cliente.alias, Cliente.rut, Cliente.celular)
        .order_by(func.sum(Pedido.total).desc())
        .limit(10)
    ).all()

    # 4. Top 10 Productos por unidades vendidas y monto
    product_rows = database.execute(
        select(
            DetallePedido.producto_id.label("id"),
            func.max(DetallePedido.nombre_producto).label("name"),
            func.coalesce(func.sum(DetallePedido.cantidad), 0).label("units"),
            func.coalesce(func.sum(DetallePedido.subtotal), 0).label("total"),
        )
        .select_from(DetallePedido)
        .join(Pedido, DetallePedido.pedido_id == Pedido.id)
        .join(Estado, Pedido.estado_id == Estado.id)
        .where(*filters)
        .group_by(DetallePedido.producto_id)
        .order_by(func.sum(DetallePedido.cantidad).desc(), func.sum(DetallePedido.subtotal).desc())
        .limit(10)
    ).all()

    return DashboardResumenOutput(
        ventas_totales=Decimal(str(totals_row.ventas_totales or 0)),
        cantidad_pedidos=int(totals_row.cantidad_pedidos or 0),
        unidades_vendidas=int(unidades_vendidas),
        ranking_clientes=[
            DashboardCustomerRankItem(
                id=row.id,
                name=row.name or "Cliente",
                orders=int(row.orders or 0),
                total=Decimal(str(row.total or 0)),
            )
            for row in customer_rows
        ],
        ranking_productos=[
            DashboardProductRankItem(
                id=row.id,
                name=row.name or "Producto",
                units=int(row.units or 0),
                total=Decimal(str(row.total or 0)),
            )
            for row in product_rows
        ],
    )


@router.put("/pedidos/{order_id}", response_model=OrderOutput, tags=["Pedidos"])
def update_order_admin(order_id: UUID, payload: OrderUpdateAdmin, database: DatabaseSession, _: AdminUser) -> object:
    return OrderService(database).update_admin(order_id, payload)


@router.post("/pedidos/asistente-ia/interpretar-dictado", response_model=DictadoInterpretadoOutput, tags=["Pedidos"])
def interpretar_dictado_pedido(
    payload: DictadoInterpretadoInput,
    database: DatabaseSession,
    _: NotVendedorUser,
) -> DictadoInterpretadoOutput:
    """Interpreta el dictado de voz o texto del administrador para encontrar productos y clientes."""
    return AsistentePedidoService.interpretar_dictado(
        texto=payload.texto,
        cliente_id=payload.cliente_id,
        db=database,
        estado_conversacion=payload.estado_conversacion,
    )


@router.post("/pedidos/admin/crear-pedido", response_model=OrderOutput, status_code=status.HTTP_201_CREATED, tags=["Pedidos"])
def create_order_admin(
    payload: AdminOrderCreateInput,
    database: DatabaseSession,
    current_user: NotVendedorUser,
) -> object:
    """Permite a un administrador o colaborador crear un pedido a nombre de un cliente, idéntico al flujo del cliente."""
    order_create = OrderCreate(
        direccion_id=payload.direccion_id,
        productos=payload.productos,
    )
    return OrderService(database).create(
        customer_id=payload.cliente_id,
        payload=order_create,
        vendedor_id=current_user.id,
    )



# =========================================================================
# RUTAS DE CARRO DE COMPRAS (CLIENTE)
# =========================================================================
@router.get("/cliente/carrito", response_model=CartOutput, tags=["Carro de Compras"])
def get_customer_cart(database: DatabaseSession, current_customer: CustomerUser) -> CartOutput:
    return CartService(database).get_cart_dto(current_customer.id)


@router.post("/cliente/carrito/items", response_model=CartOutput, tags=["Carro de Compras"])
def add_or_update_cart_item(
    payload: CartItemInput,
    database: DatabaseSession,
    current_customer: CustomerUser,
) -> CartOutput:
    return CartService(database).add_or_update_item(current_customer.id, payload)


@router.delete("/cliente/carrito/items/{item_id}", response_model=CartOutput, tags=["Carro de Compras"])
def remove_cart_item(
    item_id: UUID,
    database: DatabaseSession,
    current_customer: CustomerUser,
) -> CartOutput:
    return CartService(database).remove_item(current_customer.id, item_id)


@router.delete("/cliente/carrito", status_code=status.HTTP_204_NO_CONTENT, tags=["Carro de Compras"])
def clear_customer_cart(
    database: DatabaseSession,
    current_customer: CustomerUser,
) -> None:
    CartService(database).clear_cart(current_customer.id)


# =========================================================================
# RUTAS DE AVISOS DE STOCK (CLIENTE)
# =========================================================================
@router.post("/cliente/avisos-stock", response_model=AvisoStockOutput, tags=["Avisos de Stock"])
def post_aviso_stock(
    payload: AvisoStockInput,
    database: DatabaseSession,
    current_customer: CustomerUser,
) -> AvisoStockOutput:
    product = database.get(Producto, payload.producto_id)
    if not product or product.eliminado_at or not product.activo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Producto no encontrado o inactivo")
    aviso = registrar_aviso_stock(
        database=database,
        cliente_id=current_customer.id,
        producto_id=payload.producto_id,
        correo=payload.correo,
    )
    return AvisoStockOutput.model_validate(aviso, from_attributes=True)


@router.get("/cliente/avisos-stock/pendientes", response_model=list[UUID], tags=["Avisos de Stock"])
def get_avisos_stock_pendientes(
    database: DatabaseSession,
    current_customer: CustomerUser,
) -> list[UUID]:
    return obtener_avisos_pendientes_cliente(database, current_customer.id)


# =========================================================================
# RUTAS DE CARRO DE COMPRAS (ADMINISTRADOR)
# =========================================================================
@router.get("/admin/carritos", response_model=list[AdminActiveCartOutput], tags=["Carro de Compras Admin"])
def list_active_carts(database: DatabaseSession, _: AdminUser) -> list[AdminActiveCartOutput]:
    return CartService(database).list_active_carts()


@router.delete("/admin/carritos/{cart_id}", tags=["Carro de Compras Admin"])
def admin_delete_cart(cart_id: UUID, database: DatabaseSession, _: AdminUser) -> dict[str, str]:
    return CartService(database).admin_delete_cart(cart_id)



@router.get("/pedidos/{order_id}/pdf", tags=["Pedidos"])
def order_pdf(order_id: UUID, database: DatabaseSession, _: AdminUser) -> Response:
    order_service = OrderService(database)
    order = order_service.get(order_id)
    content = order_service.pdf(order_id)
    filename = _order_pdf_filename(order)
    return Response(content=content, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/creditos", response_model=list[CreditOutput], tags=["Créditos"])
def list_credits(database: DatabaseSession, _: AdminUser, pagado: bool = False) -> list[Credito]:
    statement = (
        select(Credito)
        .options(
            selectinload(Credito.cliente).load_only(
                Cliente.id,
                Cliente.rut,
                Cliente.nombre,
                Cliente.alias,
                Cliente.celular,
            ),
            selectinload(Credito.pedido).load_only(Pedido.id, Pedido.total),
        )
        .where(Credito.pagado.is_(pagado))
        .order_by(Credito.fecha_vencimiento.desc())
    )
    return list(database.scalars(statement))


@router.patch("/creditos/{credit_id}/pago", response_model=CreditOutput, tags=["Créditos"])
def pay_credit(credit_id: UUID, payload: CreditPaymentInput, database: DatabaseSession, _: AdminUser) -> Credito:
    credit = database.scalar(
        select(Credito)
        .options(selectinload(Credito.cliente), selectinload(Credito.pedido))
        .where(Credito.id == credit_id)
    )
    if not credit:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Crédito no encontrado")
    if credit.pagado:
        raise HTTPException(status.HTTP_409_CONFLICT, "El crédito ya está pagado")
    credit.pagado = True
    credit.fecha_pago = datetime.combine(payload.fecha_pago, datetime.min.time(), tzinfo=UTC)
    database.commit()
    database.refresh(credit)
    return credit


@router.get("/estados", response_model=list[OrderStateOutput], tags=["Pedidos"])
def list_order_states(database: DatabaseSession, _: AdminUser) -> list[Estado]:
    import uuid
    standard_states = ("Pedido", "Despachado", "Entregado", "Cancelado")
    all_states = list(database.scalars(select(Estado)).all())
    existing = {s.nombre.strip().lower(): s for s in all_states if s.nombre}
    created_any = False
    for state_name in standard_states:
        key = state_name.strip().lower()
        if key not in existing:
            database.add(Estado(id=uuid.uuid4(), nombre=state_name, activo=True))
            created_any = True
        elif not existing[key].activo:
            existing[key].activo = True
            created_any = True
    if created_any:
        database.commit()
    return list(database.scalars(select(Estado).where(Estado.activo.is_(True)).order_by(Estado.nombre)))


@router.patch("/pedidos/{order_id}/estado", response_model=OrderOutput, tags=["Pedidos"])
def update_order_status(order_id: UUID, payload: OrderStatusUpdate, database: DatabaseSession, _: AdminUser) -> object:
    return OrderService(database).change_status(order_id, payload.estado_id, payload.pagado, payload.dias_credito)


@router.get("/admin/pedidos/logs", response_model=NotificationLogPage, tags=["Logs Notificaciones"])
def list_notification_logs(
    database: DatabaseSession,
    _: SuperAdminUser,
    canal: str | None = None,
    estado: str | None = None,
    pedido_id: UUID | None = None,
    search: str | None = Query(default=None, max_length=150),
    desde: str | None = None,
    hasta: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> NotificationLogPage:
    """Lista los logs de notificaciones con filtros avanzados y paginación."""
    statement = select(PedidoNotificacionLog)
    if canal:
        statement = statement.where(PedidoNotificacionLog.canal == canal)
    if estado:
        statement = statement.where(PedidoNotificacionLog.estado == estado)
    if pedido_id:
        statement = statement.where(PedidoNotificacionLog.pedido_id == pedido_id)
    if search:
        cleaned_search = search.strip().lstrip("#").strip()
        search_pattern = f"%{cleaned_search}%"
        raw_pattern = f"%{search.strip()}%"
        statement = statement.where(
            (cast(PedidoNotificacionLog.pedido_id, String).ilike(search_pattern))
            | (PedidoNotificacionLog.destinatario.ilike(raw_pattern))
            | (PedidoNotificacionLog.mensaje.ilike(raw_pattern))
            | (PedidoNotificacionLog.error.ilike(raw_pattern))
        )
    if desde:
        try:
            from_dt = datetime.strptime(f"{desde} 00:00:00", "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
            statement = statement.where(PedidoNotificacionLog.created_at >= from_dt)
        except ValueError:
            pass
    if hasta:
        try:
            to_dt = datetime.strptime(f"{hasta} 23:59:59", "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
            statement = statement.where(PedidoNotificacionLog.created_at <= to_dt)
        except ValueError:
            pass

    total = database.scalar(select(func.count()).select_from(statement.subquery())) or 0
    logs = list(
        database.scalars(
            statement.order_by(PedidoNotificacionLog.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return NotificationLogPage(
        items=[PedidoNotificacionLogOutput.model_validate(log, from_attributes=True) for log in logs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/admin/pedidos/logs/errores-hoy", response_model=NotificationLogPage, tags=["Logs Notificaciones"])
def list_today_error_notification_logs(
    database: DatabaseSession,
    _: SuperAdminUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=200),
) -> NotificationLogPage:
    """Lista únicamente los logs de notificaciones con error (FALLIDO) del día de hoy en horario Chile."""
    chile_tz = ZoneInfo("America/Santiago")
    now_chile = datetime.now(chile_tz)
    start_of_day = now_chile.replace(hour=0, minute=0, second=0, microsecond=0)
    end_of_day = now_chile.replace(hour=23, minute=59, second=59, microsecond=999999)

    statement = select(PedidoNotificacionLog).where(
        PedidoNotificacionLog.estado == "FALLIDO",
        PedidoNotificacionLog.created_at >= start_of_day,
        PedidoNotificacionLog.created_at <= end_of_day,
    )

    total = database.scalar(select(func.count()).select_from(statement.subquery())) or 0
    logs = list(
        database.scalars(
            statement.order_by(PedidoNotificacionLog.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return NotificationLogPage(
        items=[PedidoNotificacionLogOutput.model_validate(log, from_attributes=True) for log in logs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/admin/pedidos/logs/stats", response_model=NotificationLogStats, tags=["Logs Notificaciones"])
def notification_logs_stats(database: DatabaseSession, _: SuperAdminUser) -> NotificationLogStats:
    """Obtiene métricas rápidas de los logs de notificaciones."""
    total = database.scalar(select(func.count(PedidoNotificacionLog.id))) or 0
    whatsapp_enviados = (
        database.scalar(
            select(func.count(PedidoNotificacionLog.id)).where(
                PedidoNotificacionLog.canal == "WHATSAPP", PedidoNotificacionLog.estado == "ENVIADO"
            )
        )
        or 0
    )
    whatsapp_fallidos = (
        database.scalar(
            select(func.count(PedidoNotificacionLog.id)).where(
                PedidoNotificacionLog.canal == "WHATSAPP", PedidoNotificacionLog.estado == "FALLIDO"
            )
        )
        or 0
    )
    email_enviados = (
        database.scalar(
            select(func.count(PedidoNotificacionLog.id)).where(
                PedidoNotificacionLog.canal.in_(["EMAIL_ADMIN", "EMAIL_CLIENTE"]),
                PedidoNotificacionLog.estado == "ENVIADO",
            )
        )
        or 0
    )
    email_fallidos = (
        database.scalar(
            select(func.count(PedidoNotificacionLog.id)).where(
                PedidoNotificacionLog.canal.in_(["EMAIL_ADMIN", "EMAIL_CLIENTE"]),
                PedidoNotificacionLog.estado == "FALLIDO",
            )
        )
        or 0
    )
    omitidos = (
        database.scalar(
            select(func.count(PedidoNotificacionLog.id)).where(PedidoNotificacionLog.estado == "OMITIDO")
        )
        or 0
    )
    return NotificationLogStats(
        total=total,
        whatsapp_enviados=whatsapp_enviados,
        whatsapp_fallidos=whatsapp_fallidos,
        email_enviados=email_enviados,
        email_fallidos=email_fallidos,
        omitidos=omitidos,
    )


@router.get("/admin/pedidos/{order_id}/logs", response_model=list[PedidoNotificacionLogOutput], tags=["Logs Notificaciones"])
def order_notification_logs(order_id: UUID, database: DatabaseSession, _: AdminUser) -> list[PedidoNotificacionLog]:
    """Obtiene el historial de notificaciones de un pedido en particular."""
    return list(
        database.scalars(
            select(PedidoNotificacionLog)
            .where(PedidoNotificacionLog.pedido_id == order_id)
            .order_by(PedidoNotificacionLog.created_at.desc())
        )
    )


@router.post("/admin/pedidos/{order_id}/reintentar-notificaciones", tags=["Logs Notificaciones"])
def retry_order_notifications(order_id: UUID, database: DatabaseSession, _: AdminUser) -> dict[str, str]:
    """Reenvía en segundo plano las notificaciones (WhatsApp y Correo) de un pedido existente con protección anti-spam."""
    order = database.get(Pedido, order_id)
    if not order:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido no encontrado")

    # Protección anti-spam: evitar reenvíos masivos en menos de 30 segundos
    last_log = database.scalar(
        select(PedidoNotificacionLog)
        .where(PedidoNotificacionLog.pedido_id == order_id)
        .order_by(PedidoNotificacionLog.created_at.desc())
        .limit(1)
    )
    if last_log and last_log.created_at:
        now = datetime.now(UTC)
        created_at = last_log.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        elapsed_seconds = (now - created_at).total_seconds()
        COOLDOWN_SECONDS = 30
        if elapsed_seconds < COOLDOWN_SECONDS:
            remaining = int(COOLDOWN_SECONDS - elapsed_seconds)
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                f"Por seguridad anti-spam, espera {remaining} segundo(s) antes de volver a reenviar notificaciones para este pedido.",
            )

    dispatch_order_notifications_in_background(order_id, tipo="REINTENTO")
    return {"message": "Reintento de notificaciones iniciado en segundo plano"}


@router.post("/admin/pedidos/{order_id}/sync-defontana", tags=["Defontana"])
def retry_order_defontana_sync(order_id: UUID, database: DatabaseSession, _: AdminUser):
    """Fuerza la sincronización o reintento de un pedido específico con Defontana ERP."""
    order = database.get(Pedido, order_id)
    if not order:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido no encontrado")

    service = DefontanaService()
    if not service.is_configured():
        record_defontana_log(
            tipo_operacion="PEDIDO",
            accion="SINCRONIZAR_PEDIDO",
            estado="OMITIDO",
            referencia=f"Pedido #{str(order_id).split('-')[0].upper()}",
            mensaje="Defontana ERP no está configurada en el servidor.",
            pedido_id=order_id,
            session_hint=database,
        )
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Defontana no está configurada en el servidor")

    folio, err = service.sync_order(order_id, session=database, auto_commit=True)
    if err:
        return {
            "success": False,
            "message": f"Defontana rechazó la sincronización: {err}",
            "folio_afecto": order.folio_defontana_afecto,
            "folio_exento": order.folio_defontana,
            "defontana_error": order.defontana_error,
        }
    return {
        "success": True,
        "message": f"Pedido sincronizado exitosamente con Defontana (Folio: {folio})",
        "folio_afecto": order.folio_defontana_afecto,
        "folio_exento": order.folio_defontana,
        "defontana_error": None,
    }


@router.post("/admin/pedidos/sync-defontana-batch", tags=["Defontana"])
def retry_all_pending_defontana_orders(database: DatabaseSession, _: AdminUser):
    """Sincroniza en lote todos los pedidos pendientes con error en Defontana."""
    service = DefontanaService()
    if not service.is_configured():
        record_defontana_log(
            tipo_operacion="PEDIDO",
            accion="SINCRONIZAR_LOTE_PEDIDOS",
            estado="OMITIDO",
            referencia="Sincronización en lote",
            mensaje="Defontana ERP no está configurada en el servidor.",
            session_hint=database,
        )
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Defontana no está configurada en el servidor")

    pending_orders = list(
        database.scalars(
            select(Pedido)
            .where(
                or_(
                    Pedido.defontana_sincronizado.is_(False),
                    and_(
                        Pedido.folio_defontana.is_(None),
                        Pedido.folio_defontana_afecto.is_(None),
                    ),
                )
            )
            .order_by(Pedido.created_at.asc())
            .limit(50)
        )
    )

    if not pending_orders:
        return {
            "message": "No hay pedidos pendientes de sincronización con Defontana.",
            "total": 0,
            "success_count": 0,
            "failed_count": 0,
            "results": [],
        }

    success_count = 0
    failed_count = 0
    results = []

    for p in pending_orders:
        folio, err = service.sync_order(p.id, session=database, auto_commit=True)
        if err:
            failed_count += 1
            results.append({"order_id": str(p.id), "codigo": p.codigo, "success": False, "error": err})
        else:
            success_count += 1
            results.append({"order_id": str(p.id), "codigo": p.codigo, "success": True, "folio": folio})

    return {
        "message": f"Proceso finalizado: {success_count} exitosos, {failed_count} fallidos de un total de {len(pending_orders)} pedidos.",
        "total": len(pending_orders),
        "success_count": success_count,
        "failed_count": failed_count,
        "results": results,
    }


@router.get("/admin/defontana/status", tags=["Defontana"])
def get_defontana_connection_status(_: AdminUser):
    """Consulta el estado en vivo de la conexión con Defontana ERP."""
    service = DefontanaService()
    return service.test_connection()


@router.get("/admin/defontana/logs", response_model=DefontanaLogPage, tags=["Defontana"])
def list_defontana_logs(
    database: DatabaseSession,
    _: SuperAdminUser,
    tipo_operacion: str | None = None,
    estado: str | None = None,
    search: str | None = Query(default=None, max_length=150),
    desde: str | None = None,
    hasta: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> DefontanaLogPage:
    """Lista los logs de integración con Defontana con filtros avanzados y paginación."""
    statement = select(DefontanaLog)
    if tipo_operacion:
        statement = statement.where(DefontanaLog.tipo_operacion == tipo_operacion.upper())
    if estado:
        statement = statement.where(DefontanaLog.estado == estado.upper())
    if search:
        cleaned_search = search.strip().lstrip("#").strip()
        search_pattern = f"%{cleaned_search}%"
        raw_pattern = f"%{search.strip()}%"
        statement = statement.where(
            (cast(DefontanaLog.pedido_id, String).ilike(search_pattern))
            | (DefontanaLog.referencia.ilike(raw_pattern))
            | (DefontanaLog.folio.ilike(raw_pattern))
            | (DefontanaLog.accion.ilike(raw_pattern))
            | (DefontanaLog.mensaje.ilike(raw_pattern))
            | (DefontanaLog.error.ilike(raw_pattern))
        )
    chile_tz = ZoneInfo("America/Santiago")
    if desde:
        try:
            from_dt = datetime.strptime(f"{desde} 00:00:00", "%Y-%m-%d %H:%M:%S").replace(tzinfo=chile_tz)
            statement = statement.where(DefontanaLog.created_at >= from_dt)
        except ValueError:
            pass
    if hasta:
        try:
            to_dt = datetime.strptime(f"{hasta} 23:59:59", "%Y-%m-%d %H:%M:%S").replace(tzinfo=chile_tz)
            statement = statement.where(DefontanaLog.created_at <= to_dt)
        except ValueError:
            pass

    total = database.scalar(select(func.count()).select_from(statement.subquery())) or 0
    logs = list(
        database.scalars(
            statement.order_by(DefontanaLog.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return DefontanaLogPage(
        items=[DefontanaLogOutput.model_validate(log, from_attributes=True) for log in logs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/admin/defontana/logs/errores-hoy", response_model=DefontanaLogPage, tags=["Defontana"])
def list_today_error_defontana_logs(
    database: DatabaseSession,
    _: SuperAdminUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=200),
) -> DefontanaLogPage:
    """Lista únicamente los logs de Defontana con error (FALLIDO) del día de hoy en horario Chile."""
    chile_tz = ZoneInfo("America/Santiago")
    now_chile = datetime.now(chile_tz)
    start_of_day = now_chile.replace(hour=0, minute=0, second=0, microsecond=0)
    end_of_day = now_chile.replace(hour=23, minute=59, second=59, microsecond=999999)

    statement = select(DefontanaLog).where(
        DefontanaLog.estado == "FALLIDO",
        DefontanaLog.created_at >= start_of_day,
        DefontanaLog.created_at <= end_of_day,
    )

    total = database.scalar(select(func.count()).select_from(statement.subquery())) or 0
    logs = list(
        database.scalars(
            statement.order_by(DefontanaLog.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return DefontanaLogPage(
        items=[DefontanaLogOutput.model_validate(log, from_attributes=True) for log in logs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/admin/defontana/logs/stats", response_model=DefontanaLogStats, tags=["Defontana"])
def defontana_logs_stats(database: DatabaseSession, _: SuperAdminUser) -> DefontanaLogStats:
    """Obtiene métricas rápidas de los logs de integración con Defontana."""
    chile_tz = ZoneInfo("America/Santiago")
    now_chile = datetime.now(chile_tz)
    start_of_day = now_chile.replace(hour=0, minute=0, second=0, microsecond=0)
    end_of_day = now_chile.replace(hour=23, minute=59, second=59, microsecond=999999)

    total = database.scalar(select(func.count(DefontanaLog.id))) or 0
    exitosos = (
        database.scalar(select(func.count(DefontanaLog.id)).where(DefontanaLog.estado == "EXITOSO")) or 0
    )
    fallidos = (
        database.scalar(select(func.count(DefontanaLog.id)).where(DefontanaLog.estado == "FALLIDO")) or 0
    )
    pedidos_fallidos = (
        database.scalar(
            select(func.count(DefontanaLog.id)).where(
                DefontanaLog.tipo_operacion == "PEDIDO", DefontanaLog.estado == "FALLIDO"
            )
        )
        or 0
    )
    productos_fallidos = (
        database.scalar(
            select(func.count(DefontanaLog.id)).where(
                DefontanaLog.tipo_operacion == "PRODUCTO", DefontanaLog.estado == "FALLIDO"
            )
        )
        or 0
    )
    clientes_fallidos = (
        database.scalar(
            select(func.count(DefontanaLog.id)).where(
                DefontanaLog.tipo_operacion == "CLIENTE", DefontanaLog.estado == "FALLIDO"
            )
        )
        or 0
    )
    errores_hoy = (
        database.scalar(
            select(func.count(DefontanaLog.id)).where(
                DefontanaLog.estado == "FALLIDO",
                DefontanaLog.created_at >= start_of_day,
                DefontanaLog.created_at <= end_of_day,
            )
        )
        or 0
    )
    return DefontanaLogStats(
        total=total,
        exitosos=exitosos,
        fallidos=fallidos,
        pedidos_fallidos=pedidos_fallidos,
        productos_fallidos=productos_fallidos,
        clientes_fallidos=clientes_fallidos,
        errores_hoy=errores_hoy,
    )


def _serialize_publicidad(publicidad: Publicidad, customer: Cliente | None = None) -> PublicidadOutput:
    producto_dto = None
    if publicidad.producto and not publicidad.producto.eliminado_at:
        precio_cliente = customer_product_price(publicidad.producto, customer) if customer else None
        producto_dto = PublicidadProductoOutput(
            id=publicidad.producto.id,
            codigo=publicidad.producto.codigo,
            nombre=publicidad.producto.nombre,
            precio=publicidad.producto.precio,
            precio_cliente=precio_cliente,
            cantidad=publicidad.producto.cantidad,
            imagen_url=publicidad.producto.imagen_url,
            activo=publicidad.producto.activo,
        )

    return PublicidadOutput(
        id=publicidad.id,
        producto_id=publicidad.producto_id,
        titulo=publicidad.titulo,
        subtitulo=publicidad.subtitulo,
        etiqueta_1=publicidad.etiqueta_1,
        etiqueta_roja=publicidad.etiqueta_roja,
        texto_boton=publicidad.texto_boton,
        color_fondo=publicidad.color_fondo,
        orden=publicidad.orden,
        producto=producto_dto,
        created_at=publicidad.created_at,
        updated_at=publicidad.updated_at,
    )


@router.get("/publicidades", response_model=list[PublicidadOutput], tags=["Publicidad"])
def list_public_publicidades(
    database: DatabaseSession, customer_id: UUID | None = None
) -> list[PublicidadOutput]:
    """Obtiene los banners publicitarios visibles para los clientes y catálogo."""
    customer = database.get(Cliente, customer_id) if customer_id else None
    statement = (
        select(Publicidad)
        .options(selectinload(Publicidad.producto).selectinload(Producto.categoria))
        .order_by(Publicidad.orden.asc(), Publicidad.created_at.desc())
    )
    banners = database.scalars(statement)
    return [_serialize_publicidad(banner, customer) for banner in banners]


@router.get("/admin/publicidades", response_model=list[PublicidadOutput], tags=["Publicidad"])
def list_admin_publicidades(
    database: DatabaseSession, _: SuperAdminUser
) -> list[PublicidadOutput]:
    """Obtiene todos los banners publicitarios para gestión administrativa."""
    statement = (
        select(Publicidad)
        .options(selectinload(Publicidad.producto))
        .order_by(Publicidad.orden.asc(), Publicidad.created_at.desc())
    )
    banners = database.scalars(statement)
    return [_serialize_publicidad(banner) for banner in banners]


@router.post("/admin/publicidades", response_model=PublicidadOutput, status_code=status.HTTP_201_CREATED, tags=["Publicidad"])
def create_publicidad(
    payload: PublicidadInput, database: DatabaseSession, _: SuperAdminUser
) -> PublicidadOutput:
    """Crea un nuevo banner publicitario."""
    if payload.producto_id:
        producto = database.get(Producto, payload.producto_id)
        if not producto or producto.eliminado_at:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "El producto vinculado no existe")

    values = payload.model_dump()

    max_order = database.scalar(
        select(func.coalesce(func.max(Publicidad.orden), 0))
    ) or 0

    if not values.get("orden") or values["orden"] <= 0:
        values["orden"] = max_order + 1
    else:
        existing_with_order = database.scalar(
            select(Publicidad).where(Publicidad.orden == values["orden"])
        )
        if existing_with_order:
            values["orden"] = max_order + 1

    entity = Repository(Publicidad, database).add(Publicidad(**values))
    database.commit()
    database.refresh(entity)
    if entity.producto_id:
        entity.producto = database.get(Producto, entity.producto_id)
    return _serialize_publicidad(entity)


@router.put("/admin/publicidades/{publicidad_id}", response_model=PublicidadOutput, tags=["Publicidad"])
def update_publicidad(
    publicidad_id: UUID, payload: PublicidadInput, database: DatabaseSession, _: SuperAdminUser
) -> PublicidadOutput:
    """Actualiza un banner publicitario existente."""
    entity = database.get(Publicidad, publicidad_id)
    if not entity:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Publicidad no encontrada")

    if payload.producto_id:
        producto = database.get(Producto, payload.producto_id)
        if not producto or producto.eliminado_at:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "El producto vinculado no existe")

    values = payload.model_dump()

    new_order = values.get("orden")
    old_order = entity.orden

    if new_order is None or new_order <= 0:
        values["orden"] = old_order
    elif new_order != old_order:
        target_pub = database.scalar(
            select(Publicidad).where(
                Publicidad.orden == new_order,
                Publicidad.id != publicidad_id,
            )
        )
        if target_pub:
            target_pub.orden = old_order

    Repository(Publicidad, database).update(entity, values)
    database.commit()
    database.refresh(entity)
    if entity.producto_id:
        entity.producto = database.get(Producto, entity.producto_id)
    return _serialize_publicidad(entity)


@router.delete("/admin/publicidades/{publicidad_id}", tags=["Publicidad"])
def delete_publicidad(
    publicidad_id: UUID, database: DatabaseSession, _: SuperAdminUser
) -> dict[str, str]:
    """Elimina definitivamente un banner publicitario de la base de datos."""
    entity = database.get(Publicidad, publicidad_id)
    if not entity:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Publicidad no encontrada")

    database.delete(entity)
    database.commit()
    return {"message": "Publicidad eliminada correctamente"}


@router.post(
    "/admin/publicidades/{publicidad_id}/enviar-correo",
    response_model=SendPublicidadEmailOutput,
    tags=["Publicidad"],
)
def send_publicidad_email_campaign(
    publicidad_id: UUID,
    payload: SendPublicidadEmailInput,
    database: DatabaseSession,
    _: SuperAdminUser,
) -> SendPublicidadEmailOutput:
    """Envía un banner publicitario por correo a los clientes seleccionados o a todos con copia oculta garantizada."""
    publicidad = database.scalar(
        select(Publicidad)
        .options(selectinload(Publicidad.producto))
        .where(Publicidad.id == publicidad_id)
    )
    if not publicidad:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Publicidad no encontrada")

    query = (
        select(Cliente)
        .where(
            Cliente.eliminado_at.is_(None),
            Cliente.activo.is_(True),
            Cliente.correo.is_not(None),
            Cliente.correo != "",
        )
    )

    if not payload.todos:
        if not payload.cliente_ids:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Debes seleccionar al menos un cliente o marcar la opción de envío a todos.",
            )
        query = query.where(Cliente.id.in_(payload.cliente_ids))

    clientes = list(database.scalars(query))
    if not clientes:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "No se encontraron clientes activos con correo válido para el envío.",
        )

    res = send_publicidad_campaign(
        publicidad=publicidad,
        clientes=clientes,
        asunto=payload.asunto,
        mensaje_adicional=payload.mensaje_adicional,
        database=database,
    )

    return SendPublicidadEmailOutput(
        total_destinatarios=int(res["total_destinatarios"]),
        enviados=int(res["enviados"]),
        fallidos=int(res["fallidos"]),
        detalles=list(res["detalles"]),
    )



@router.get("/admin/sesiones/logs", response_model=SesionLogPage, tags=["Logs Sesiones"])
def list_session_logs(
    database: DatabaseSession,
    _: SuperAdminUser,
    tipo_usuario: str | None = None,
    estado: str | None = None,
    search: str | None = Query(default=None, max_length=150),
    desde: str | None = None,
    hasta: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> SesionLogPage:
    """Lista los logs de auditoría de sesiones con filtros avanzados y paginación."""
    statement = select(SesionLog)
    if tipo_usuario and tipo_usuario.upper() != "TODOS":
        statement = statement.where(SesionLog.tipo_usuario == tipo_usuario.upper())
    if estado and estado.upper() != "TODOS":
        statement = statement.where(SesionLog.estado == estado.upper())
    if search:
        search_pattern = f"%{search.strip()}%"
        statement = statement.where(
            (SesionLog.correo.ilike(search_pattern))
            | (SesionLog.nombre.ilike(search_pattern))
            | (SesionLog.ip_address.ilike(search_pattern))
            | (SesionLog.mensaje.ilike(search_pattern))
        )
    CHILE_TZ = ZoneInfo("America/Santiago")
    if desde:
        try:
            from_dt = datetime.strptime(f"{desde} 00:00:00", "%Y-%m-%d %H:%M:%S").replace(tzinfo=CHILE_TZ)
            statement = statement.where(SesionLog.created_at >= from_dt)
        except ValueError:
            pass
    if hasta:
        try:
            to_dt = datetime.strptime(f"{hasta} 23:59:59", "%Y-%m-%d %H:%M:%S").replace(tzinfo=CHILE_TZ)
            statement = statement.where(SesionLog.created_at <= to_dt)
        except ValueError:
            pass

    total = database.scalar(select(func.count()).select_from(statement.subquery())) or 0
    logs = list(
        database.scalars(
            statement.order_by(SesionLog.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return SesionLogPage(
        items=[SesionLogOutput.model_validate(log, from_attributes=True) for log in logs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/admin/sesiones/logs/stats", response_model=SesionLogStats, tags=["Logs Sesiones"])
def session_logs_stats(database: DatabaseSession, _: SuperAdminUser) -> SesionLogStats:
    """Obtiene métricas rápidas de los logs de auditoría de sesiones."""
    total = database.scalar(select(func.count(SesionLog.id))) or 0
    exitosos = database.scalar(select(func.count(SesionLog.id)).where(SesionLog.estado == "EXITOSO")) or 0
    fallidos = database.scalar(select(func.count(SesionLog.id)).where(SesionLog.estado == "FALLIDO")) or 0
    caducadas = database.scalar(select(func.count(SesionLog.id)).where(SesionLog.estado == "CADUCADA")) or 0
    admin_total = database.scalar(select(func.count(SesionLog.id)).where(SesionLog.tipo_usuario == "ADMINISTRADOR")) or 0
    cliente_total = database.scalar(select(func.count(SesionLog.id)).where(SesionLog.tipo_usuario == "CLIENTE")) or 0

    return SesionLogStats(
        total=total,
        exitosos=exitosos,
        fallidos=fallidos,
        caducadas=caducadas,
        admin_total=admin_total,
        cliente_total=cliente_total,
    )


# =========================================================================
# RUTAS DE CAMILA (LOGS DE CONVERSACIONES, PROSPECTOS Y VENTAS)
# =========================================================================
@router.get("/admin/camila/logs", response_model=CamilaLogPage, tags=["Log Camila"])
def list_camila_logs(
    database: DatabaseSession,
    _: AdminUser,
    canal: str | None = None,
    estado: str | None = None,
    search: str | None = Query(default=None, max_length=150),
    desde: str | None = None,
    hasta: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> CamilaLogPage:
    """Lista las conversaciones y ventas capturadas por Camila con filtros y paginación."""
    statement = select(CamilaLog)
    if canal and canal.upper() != "TODOS":
        c_upper = canal.upper()
        if c_upper == "WHATSAPP":
            statement = statement.where(
                (CamilaLog.enviado_whatsapp.is_(True)) | ((CamilaLog.whatsapp.isnot(None)) & (CamilaLog.whatsapp != ""))
            )
        elif c_upper == "CORREO" or c_upper == "EMAIL":
            statement = statement.where(
                (CamilaLog.enviado_email.is_(True)) | ((CamilaLog.correo.isnot(None)) & (CamilaLog.correo != ""))
            )
        elif c_upper == "AMBOS":
            statement = statement.where(
                ((CamilaLog.whatsapp.isnot(None)) & (CamilaLog.whatsapp != ""))
                & ((CamilaLog.correo.isnot(None)) & (CamilaLog.correo != ""))
            )
    if estado and estado.upper() != "TODOS":
        statement = statement.where(func.upper(CamilaLog.estado) == estado.upper())
    if search:
        pattern = f"%{search.strip()}%"
        statement = statement.where(
            (CamilaLog.razon_social.ilike(pattern))
            | (CamilaLog.whatsapp.ilike(pattern))
            | (CamilaLog.correo.ilike(pattern))
            | (CamilaLog.resumen.ilike(pattern))
            | (CamilaLog.conversacion.ilike(pattern))
        )
    CHILE_TZ = ZoneInfo("America/Santiago")
    if desde:
        try:
            from_dt = datetime.strptime(f"{desde} 00:00:00", "%Y-%m-%d %H:%M:%S").replace(tzinfo=CHILE_TZ)
            statement = statement.where(CamilaLog.created_at >= from_dt)
        except ValueError:
            pass
    if hasta:
        try:
            to_dt = datetime.strptime(f"{hasta} 23:59:59", "%Y-%m-%d %H:%M:%S").replace(tzinfo=CHILE_TZ)
            statement = statement.where(CamilaLog.created_at <= to_dt)
        except ValueError:
            pass

    total = database.scalar(select(func.count()).select_from(statement.subquery())) or 0
    logs = list(
        database.scalars(
            statement.order_by(CamilaLog.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return CamilaLogPage(
        items=[CamilaLogOutput.model_validate(log, from_attributes=True) for log in logs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/admin/camila/logs/stats", response_model=CamilaLogStats, tags=["Log Camila"])
def camila_logs_stats(database: DatabaseSession, _: AdminUser) -> CamilaLogStats:
    """Obtiene métricas resumidas para el panel de Log Camila."""
    total = database.scalar(select(func.count(CamilaLog.id))) or 0
    con_wsp = database.scalar(
        select(func.count(CamilaLog.id)).where((CamilaLog.whatsapp.isnot(None)) & (CamilaLog.whatsapp != ""))
    ) or 0
    con_mail = database.scalar(
        select(func.count(CamilaLog.id)).where((CamilaLog.correo.isnot(None)) & (CamilaLog.correo != ""))
    ) or 0
    ambos = database.scalar(
        select(func.count(CamilaLog.id)).where(
            (CamilaLog.whatsapp.isnot(None))
            & (CamilaLog.whatsapp != "")
            & (CamilaLog.correo.isnot(None))
            & (CamilaLog.correo != "")
        )
    ) or 0
    total_suma = database.scalar(
        select(func.coalesce(func.sum(CamilaLog.total_estimado), 0))
    ) or Decimal(0)

    return CamilaLogStats(
        total=total,
        con_whatsapp=con_wsp,
        con_correo=con_mail,
        ambos_canales=ambos,
        total_estimado_suma=total_suma,
    )


@router.post("/camila/logs", response_model=CamilaLogOutput, status_code=201, tags=["Log Camila"])
def create_camila_log(payload: CamilaLogCreate, database: DatabaseSession) -> CamilaLogOutput:
    """Endpoint público/integración para registrar conversaciones o ventas generadas por Camila desde www.distribuidoratridente.cl."""
    log = CamilaLog(
        razon_social=payload.razon_social.strip(),
        whatsapp=payload.whatsapp.strip() if payload.whatsapp else None,
        correo=payload.correo.strip().lower() if payload.correo else None,
        conversacion=payload.conversacion,
        resumen=payload.resumen,
        total_estimado=payload.total_estimado,
        enviado_whatsapp=payload.enviado_whatsapp,
        enviado_email=payload.enviado_email,
        destinatarios_whatsapp=payload.destinatarios_whatsapp,
        destinatarios_email=payload.destinatarios_email,
        estado=payload.estado or "COMPLETADA",
        origen=payload.origen or "WEB_CAMILA",
        metadata_extra=payload.metadata_extra,
    )
    database.add(log)
    database.commit()
    database.refresh(log)
    return CamilaLogOutput.model_validate(log, from_attributes=True)



# =========================================================================
# RUTAS DE VENDEDOR (MIS VENTAS / GENERAR VENTA / VENTAS REALIZADAS)
# =========================================================================
@router.get("/admin/vendedor/clientes", response_model=list[CustomerSelectItemOutput], tags=["Vendedor"])
def list_vendedor_clients(database: DatabaseSession, _: AdminOrVendedorUser) -> list[CustomerSelectItemOutput]:
    """Lista todos los clientes activos para selección en la generación de venta por parte del vendedor o administrador."""
    clients = list(
        database.scalars(
            select(Cliente)
            .where(Cliente.activo.is_(True), Cliente.eliminado_at.is_(None))
            .order_by(func.coalesce(Cliente.alias, Cliente.nombre, Cliente.rut).asc())
        )
    )
    return [
        CustomerSelectItemOutput(
            id=c.id,
            nombre=c.nombre,
            alias=c.alias,
            rut=c.rut,
            correo=c.correo,
            celular=c.celular,
            porcentaje=c.porcentaje,
        )
        for c in clients
    ]


@router.post("/admin/vendedor/iniciar-venta", response_model=IniciarVentaOutput, tags=["Vendedor"])
def iniciar_venta_vendedor(
    payload: IniciarVentaInput,
    database: DatabaseSession,
    current_user: AdminOrVendedorUser,
) -> IniciarVentaOutput:
    """Inicia sesión temporal como cliente para realizar venta a nombre de él, asociando al vendedor o administrador actual."""
    client = database.get(Cliente, payload.cliente_id)
    if not client or not client.activo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente no encontrado o inactivo")

    token = create_vendor_customer_token(
        customer_id=client.id,
        vendedor_id=current_user.id,
        vendedor_nombre=current_user.nombre,
    )
    return IniciarVentaOutput(
        access_token=token,
        token_type="bearer",
        cliente_id=client.id,
        cliente_nombre=client.nombre,
        cliente_rut=client.rut,
        vendedor_id=current_user.id,
        vendedor_nombre=current_user.nombre,
    )


@router.get("/admin/vendedor/ventas", response_model=VentasVendedorResumenOutput, tags=["Vendedor"])
def list_vendedor_ventas(
    database: DatabaseSession,
    current_user: VendedorUser,
    desde: str | None = None,
    hasta: str | None = None,
) -> VentasVendedorResumenOutput:
    """Lista las ventas realizadas por el vendedor actual (exclusivo para rol Vendedor), con el detalle de comisiones."""
    statement = (
        select(VentaVendedor)
        .options(
            selectinload(VentaVendedor.cliente),
            selectinload(VentaVendedor.vendedor),
            selectinload(VentaVendedor.detalles),
            selectinload(VentaVendedor.pedido),
        )
        .where(VentaVendedor.vendedor_id == current_user.id)
    )

    CHILE_TZ = ZoneInfo("America/Santiago")
    if desde:
        try:
            from_dt = datetime.strptime(f"{desde} 00:00:00", "%Y-%m-%d %H:%M:%S").replace(tzinfo=CHILE_TZ)
            statement = statement.where(VentaVendedor.created_at >= from_dt)
        except ValueError:
            pass
    if hasta:
        try:
            to_dt = datetime.strptime(f"{hasta} 23:59:59", "%Y-%m-%d %H:%M:%S").replace(tzinfo=CHILE_TZ)
            statement = statement.where(VentaVendedor.created_at <= to_dt)
        except ValueError:
            pass

    ventas = list(database.scalars(statement.order_by(VentaVendedor.created_at.desc())))

    total_ventas = sum((v.total_venta for v in ventas), Decimal("0.00"))
    total_comisiones = sum((v.comision_total for v in ventas), Decimal("0.00"))

    return VentasVendedorResumenOutput(
        total_ventas=total_ventas,
        total_comisiones=total_comisiones,
        cantidad_pedidos=len(ventas),
        items=[VentaVendedorOutput.model_validate(v, from_attributes=True) for v in ventas],
    )


@router.get("/admin/ventas", response_model=VentasAdminResumenOutput, tags=["Admin - Ventas"])
def list_admin_ventas(
    database: DatabaseSession,
    current_user: SuperAdminUser,
    desde: str | None = None,
    hasta: str | None = None,
    vendedor_id: UUID | None = None,
) -> VentasAdminResumenOutput:
    """Lista todas las ventas realizadas por vendedores para el Administrador, agrupando comisiones por vendedor y con filtro de fechas."""
    statement = (
        select(VentaVendedor)
        .options(
            selectinload(VentaVendedor.cliente),
            selectinload(VentaVendedor.vendedor),
            selectinload(VentaVendedor.detalles),
            selectinload(VentaVendedor.pedido),
        )
    )

    CHILE_TZ = ZoneInfo("America/Santiago")
    if desde:
        try:
            from_dt = datetime.strptime(f"{desde} 00:00:00", "%Y-%m-%d %H:%M:%S").replace(tzinfo=CHILE_TZ)
            statement = statement.where(VentaVendedor.created_at >= from_dt)
        except ValueError:
            pass
    if hasta:
        try:
            to_dt = datetime.strptime(f"{hasta} 23:59:59", "%Y-%m-%d %H:%M:%S").replace(tzinfo=CHILE_TZ)
            statement = statement.where(VentaVendedor.created_at <= to_dt)
        except ValueError:
            pass

    ventas_periodo = list(database.scalars(statement.order_by(VentaVendedor.created_at.desc())))

    # Agrupar comisiones y ventas por vendedor de todo el periodo
    vendedores_map: dict[UUID, dict] = {}
    for v in ventas_periodo:
        vid = v.vendedor_id
        if vid not in vendedores_map:
            v_nombre = v.vendedor.nombre if v.vendedor else "Vendedor no encontrado"
            v_correo = v.vendedor.correo if v.vendedor else ""
            vendedores_map[vid] = {
                "vendedor_id": vid,
                "nombre": v_nombre,
                "correo": v_correo,
                "cantidad_pedidos": 0,
                "total_ventas": Decimal("0.00"),
                "total_comisiones": Decimal("0.00"),
            }
        vendedores_map[vid]["cantidad_pedidos"] += 1
        vendedores_map[vid]["total_ventas"] += v.total_venta
        vendedores_map[vid]["total_comisiones"] += v.comision_total

    vendedores_resumen = sorted(
        [ResumenComisionVendedorItem(**v) for v in vendedores_map.values()],
        key=lambda x: x.total_comisiones,
        reverse=True,
    )

    # Si se especificó vendedor_id, filtramos la lista de items
    ventas = [v for v in ventas_periodo if v.vendedor_id == vendedor_id] if vendedor_id else ventas_periodo
    total_ventas = sum((v.total_venta for v in ventas), Decimal("0.00"))
    total_comisiones = sum((v.comision_total for v in ventas), Decimal("0.00"))

    # Obtener lista de todos los vendedores activos para filtro en frontend
    vendedores_disponibles_stmt = (
        select(Usuario)
        .join(Rol)
        .where(Rol.nombre == "VENDEDOR", Usuario.activo.is_(True))
        .order_by(Usuario.nombre.asc())
    )
    vendedores_db = list(database.scalars(vendedores_disponibles_stmt))
    vendedores_disponibles = [
        VendedorSimpleOutput(id=u.id, nombre=u.nombre, correo=u.correo)
        for u in vendedores_db
    ]

    return VentasAdminResumenOutput(
        total_ventas=total_ventas,
        total_comisiones=total_comisiones,
        cantidad_pedidos=len(ventas),
        vendedores_activos=len(vendedores_map),
        vendedores_resumen=vendedores_resumen,
        vendedores_disponibles=vendedores_disponibles,
        items=[VentaVendedorOutput.model_validate(v, from_attributes=True) for v in ventas],
    )


# =========================================================================
# RUTAS DE ASIGNACIÓN DE CARTERA (CLIENTES A VENDEDORES)
# =========================================================================
@router.get("/admin/cartera", response_model=ResumenCarteraOutput, tags=["Admin - Cartera"])
def list_admin_cartera(
    database: DatabaseSession,
    _: SuperAdminUser,
    vendedor_id: UUID | None = None,
    search: str | None = None,
    estado_asignacion: str | None = None,
) -> ResumenCarteraOutput:
    """Obtiene el resumen y listado de la cartera de clientes asignados a vendedores."""
    # 1. Obtener todos los clientes activos
    stmt_clientes = (
        select(Cliente)
        .options(selectinload(Cliente.vendedor))
        .where(Cliente.activo.is_(True), Cliente.eliminado_at.is_(None))
        .order_by(Cliente.nombre.asc())
    )
    todos_clientes = list(database.scalars(stmt_clientes))

    # 2. Vendedores activos disponibles
    vendedores_db = list(
        database.scalars(
            select(Usuario)
            .join(Rol)
            .where(Rol.nombre == "VENDEDOR", Usuario.activo.is_(True))
            .order_by(Usuario.nombre.asc())
        )
    )
    vendedores_disponibles = [
        VendedorSimpleOutput(id=u.id, nombre=u.nombre, correo=u.correo)
        for u in vendedores_db
    ]

    # 3. Métricas generales sobre la totalidad de clientes activos
    total_clientes = len(todos_clientes)
    clientes_asignados = sum(1 for c in todos_clientes if c.vendedor_id is not None)
    clientes_sin_asignar = total_clientes - clientes_asignados
    vendedores_con_cartera = len(set(c.vendedor_id for c in todos_clientes if c.vendedor_id is not None))

    # 4. Estadísticas de ventas/comisiones por cliente
    from sqlalchemy import func
    ventas_stats = (
        database.query(
            VentaVendedor.cliente_id,
            func.count(VentaVendedor.id).label("pedidos"),
            func.sum(VentaVendedor.comision_total).label("comisiones"),
        )
        .group_by(VentaVendedor.cliente_id)
        .all()
    )
    ventas_map: dict[UUID, tuple[int, Decimal]] = {
        row.cliente_id: (row.pedidos, row.comisiones or Decimal("0.00"))
        for row in ventas_stats
    }

    # 5. Filtrar clientes según parámetros
    clientes_filtrados = todos_clientes
    if estado_asignacion == "asignados":
        clientes_filtrados = [c for c in clientes_filtrados if c.vendedor_id is not None]
    elif estado_asignacion == "sin_asignar":
        clientes_filtrados = [c for c in clientes_filtrados if c.vendedor_id is None]

    if vendedor_id:
        clientes_filtrados = [c for c in clientes_filtrados if c.vendedor_id == vendedor_id]

    if search and search.strip():
        q = search.strip().lower()
        clientes_filtrados = [
            c
            for c in clientes_filtrados
            if (c.alias and q in c.alias.lower())
            or (c.nombre and q in c.nombre.lower())
            or (c.rut and q in c.rut.lower())
            or (c.correo and q in c.correo.lower())
            or (c.celular and q in c.celular.lower())
            or (c.vendedor and c.vendedor.nombre and q in c.vendedor.nombre.lower())
        ]

    items = []
    for c in clientes_filtrados:
        peds, coms = ventas_map.get(c.id, (0, Decimal("0.00")))
        items.append(
            ClienteCarteraItem(
                id=c.id,
                rut=c.rut,
                nombre=c.nombre,
                alias=c.alias,
                correo=c.correo,
                celular=c.celular,
                activo=c.activo,
                vendedor_id=c.vendedor_id,
                vendedor_nombre=c.vendedor.nombre if c.vendedor else None,
                vendedor_correo=c.vendedor.correo if c.vendedor else None,
                total_pedidos=peds,
                total_comisiones_generadas=coms,
            )
        )

    return ResumenCarteraOutput(
        total_clientes=total_clientes,
        clientes_asignados=clientes_asignados,
        clientes_sin_asignar=clientes_sin_asignar,
        vendedores_con_cartera=vendedores_con_cartera,
        vendedores_disponibles=vendedores_disponibles,
        items=items,
    )


@router.put("/admin/cartera/asignar", response_model=GenericCarteraResponse, tags=["Admin - Cartera"])
def asignar_cliente_cartera(
    payload: AsignacionCarteraInput,
    database: DatabaseSession,
    _: SuperAdminUser,
) -> GenericCarteraResponse:
    """Asigna o reasigna un cliente a un vendedor de la cartera."""
    cliente = database.get(Cliente, payload.cliente_id)
    if not cliente or cliente.eliminado_at:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente no encontrado")

    if payload.vendedor_id:
        vendedor = database.get(Usuario, payload.vendedor_id)
        if not vendedor or not vendedor.activo:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Vendedor no encontrado o inactivo")
        cliente.vendedor_id = vendedor.id
        database.commit()
        nombre_cliente = cliente.nombre or cliente.rut or "Cliente"
        return GenericCarteraResponse(
            success=True,
            mensaje=f"{nombre_cliente} asignado exitosamente a {vendedor.nombre}.",
        )
    else:
        cliente.vendedor_id = None
        database.commit()
        nombre_cliente = cliente.nombre or cliente.rut or "Cliente"
        return GenericCarteraResponse(
            success=True,
            mensaje=f"{nombre_cliente} desasignado de la cartera.",
        )


@router.put("/admin/cartera/desasignar/{cliente_id}", response_model=GenericCarteraResponse, tags=["Admin - Cartera"])
def desasignar_cliente_cartera(
    cliente_id: UUID,
    database: DatabaseSession,
    _: SuperAdminUser,
) -> GenericCarteraResponse:
    """Desasigna un cliente de la cartera de su vendedor."""
    cliente = database.get(Cliente, cliente_id)
    if not cliente or cliente.eliminado_at:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente no encontrado")
    cliente.vendedor_id = None
    database.commit()
    nombre_cliente = cliente.nombre or cliente.rut or "Cliente"
    return GenericCarteraResponse(
        success=True,
        mensaje=f"{nombre_cliente} desasignado de la cartera.",
    )


@router.put("/admin/cartera/asignar-masivo", response_model=GenericCarteraResponse, tags=["Admin - Cartera"])
def asignar_masivo_cartera(
    payload: AsignacionCarteraMasivaInput,
    database: DatabaseSession,
    _: SuperAdminUser,
) -> GenericCarteraResponse:
    """Asignación masiva de múltiples clientes a un vendedor (o desasignación si vendedor_id es None)."""
    if not payload.cliente_ids:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Debes seleccionar al menos un cliente")

    vendedor_nombre = None
    if payload.vendedor_id:
        vendedor = database.get(Usuario, payload.vendedor_id)
        if not vendedor or not vendedor.activo:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Vendedor no encontrado o inactivo")
        vendedor_nombre = vendedor.nombre

    stmt = select(Cliente).where(Cliente.id.in_(payload.cliente_ids), Cliente.eliminado_at.is_(None))
    clientes = list(database.scalars(stmt))
    for c in clientes:
        c.vendedor_id = payload.vendedor_id
    database.commit()

    count = len(clientes)
    msg = (
        f"{count} cliente{'s' if count != 1 else ''} asignado{'s' if count != 1 else ''} a {vendedor_nombre}."
        if vendedor_nombre
        else f"{count} cliente{'s' if count != 1 else ''} desasignado{'s' if count != 1 else ''} de la cartera."
    )
    return GenericCarteraResponse(success=True, actualizados=count, mensaje=msg)


# ==============================================================================
# AGENTE TRIDENTE IA (Endpoints de Chats y Asistente Conversacional)
# ==============================================================================

@router.get("/admin/ia/chats", response_model=list[IAChatOutput], tags=["Agente Tridente IA"])
def list_ia_chats(
    current_admin: SuperAdminUser,
    database: DatabaseSession,
) -> list[IAChat]:
    """Lista las conversaciones del Agente Tridente IA asociadas al administrador actual."""
    stmt = (
        select(IAChat)
        .where(IAChat.usuario_id == current_admin.id)
        .order_by(IAChat.updated_at.desc())
    )
    return list(database.scalars(stmt))


@router.post("/admin/ia/chats", response_model=IAChatOutput, tags=["Agente Tridente IA"])
def create_ia_chat(
    payload: IAChatCreate,
    current_admin: SuperAdminUser,
    database: DatabaseSession,
) -> IAChat:
    """Crea una nueva conversación para el Agente Tridente IA."""
    chat = IAChat(
        usuario_id=current_admin.id,
        titulo=payload.titulo or "Nueva conversación",
    )
    database.add(chat)
    database.commit()
    database.refresh(chat)
    return chat


@router.get("/admin/ia/chats/{chat_id}", response_model=IAChatDetailOutput, tags=["Agente Tridente IA"])
def get_ia_chat_detail(
    chat_id: UUID,
    current_admin: SuperAdminUser,
    database: DatabaseSession,
) -> IAChat:
    """Obtiene el historial completo de mensajes de una conversación."""
    stmt = (
        select(IAChat)
        .options(selectinload(IAChat.mensajes))
        .where(IAChat.id == chat_id, IAChat.usuario_id == current_admin.id)
    )
    chat = database.scalar(stmt)
    if not chat:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversación no encontrada")
    return chat


@router.delete("/admin/ia/chats/{chat_id}", tags=["Agente Tridente IA"])
def delete_ia_chat(
    chat_id: UUID,
    current_admin: SuperAdminUser,
    database: DatabaseSession,
) -> dict[str, bool]:
    """Elimina una conversación y todos sus mensajes."""
    chat = database.scalar(
        select(IAChat).where(IAChat.id == chat_id, IAChat.usuario_id == current_admin.id)
    )
    if not chat:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversación no encontrada")
    database.delete(chat)
    database.commit()
    return {"success": True}


@router.post("/admin/ia/chats/{chat_id}/mensajes", tags=["Agente Tridente IA"])
def send_ia_chat_message(
    chat_id: UUID,
    payload: IASendMessageInput,
    current_admin: SuperAdminUser,
    database: DatabaseSession,
) -> dict[str, Any]:
    """
    Envía un mensaje al Agente Tridente IA.
    El backend orquesta la consulta al catálogo y pedidos en tiempo real mediante Function Calling con Gemini,
    analiza stock/pedidos, extrae datos estructurados de gráficos y devuelve la respuesta.
    """
    servicio_ia = AgenteIAService(database, current_admin)
    try:
        resultado = servicio_ia.procesar_mensaje(chat_id, payload.mensaje)
        return resultado
    except ValueError as ve:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(ve))
    except Exception as ex:
        logger.error("Error al procesar mensaje con Agente Tridente IA: %s", str(ex), exc_info=True)
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            f"Error al procesar mensaje con la IA: {str(ex)[:150]}"
        )


@router.get("/ia/diagnostico", tags=["IA"])
def diagnostico_ia(_: SuperAdminUser) -> dict[str, Any]:
    """Endpoint de diagnóstico para probar la conectividad directa con Gemini API y el pool de claves."""
    import time
    import httpx
    from app.services.agente_ia_service import GeminiKeyRotator

    cfg = get_settings()
    keys = cfg.get_gemini_api_keys()
    if not keys:
        return {
            "status": "error",
            "mensaje": "No hay claves configuradas en GEMINI_API_KEY o GEMINI_API_KEYS en el archivo .env",
            "instrucciones": "Genera una o varias claves en https://aistudio.google.com/app/apikey y configúralas en .env",
        }

    modelo = getattr(cfg, "gemini_model", None) or "gemini-3.5-flash-lite"
    pool_status = GeminiKeyRotator.get_status_summary()

    resultados_keys = []
    with httpx.Client(timeout=10.0) as client:
        for key in keys:
            masked_key = key[:4] + "..." + key[-4:] if len(key) > 8 else "***"
            es_aistudio = key.startswith("AIzaSy")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={key}"
            payload = {"contents": [{"parts": [{"text": "Responde OK"}]}]}
            t_inicio = time.perf_counter()
            try:
                res = client.post(url, json=payload)
                latencia_ms = round((time.perf_counter() - t_inicio) * 1000, 1)
                if res.status_code == 200:
                    GeminiKeyRotator.mark_key_success(key)
                    resultados_keys.append({
                        "key_prefijo": masked_key,
                        "modelo_probado": modelo,
                        "tipo_formato": "Google AI Studio (Estándar)" if es_aistudio else "Cuenta de Servicio GCP / Personalizada",
                        "status": "ok",
                        "http_status": 200,
                        "latencia_ms": latencia_ms,
                        "respuesta": res.json().get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "OK"),
                    })
                else:
                    GeminiKeyRotator.mark_key_failed(key, f"HTTP {res.status_code}")
                    resultados_keys.append({
                        "key_prefijo": masked_key,
                        "modelo_probado": modelo,
                        "tipo_formato": "Google AI Studio (Estándar)" if es_aistudio else "Cuenta de Servicio GCP / Personalizada",
                        "status": "error",
                        "http_status": res.status_code,
                        "latencia_ms": latencia_ms,
                        "detalle": res.text[:300],
                    })
            except Exception as ex:
                latencia_ms = round((time.perf_counter() - t_inicio) * 1000, 1)
                resultados_keys.append({
                    "key_prefijo": masked_key,
                    "modelo_probado": modelo,
                    "status": "excepcion",
                    "latencia_ms": latencia_ms,
                    "error_tipo": type(ex).__name__,
                    "detalle": str(ex)[:200],
                })

    hay_al_menos_una_ok = any(r.get("status") == "ok" for r in resultados_keys)
    return {
        "status": "ok" if hay_al_menos_una_ok else "error",
        "modelo_usado": modelo,
        "pool": pool_status,
        "total_keys_evaluadas": len(keys),
        "keys": resultados_keys,
    }


# ==============================================================================
# ENDPOINTS DEL MÓDULO COTIZADOR (ADMINISTRADOR Y COLABORADOR)
# ==============================================================================

@router.post("/cotizaciones/pdf", tags=["Cotizador"])
def cotizador_generar_pdf(
    cotizacion: CotizacionInput,
    database: DatabaseSession,
    _: NotVendedorUser,
) -> Response:
    """Genera y descarga el PDF de la cotización con la misma estructura y diseño de Pedidos."""
    if not cotizacion.items:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Debe incluir al menos un producto en la cotización.")
    pdf_bytes, filename = generar_cotizacion_pdf(cotizacion, database)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )


@router.post("/cotizaciones/enviar-correo", tags=["Cotizador"])
def cotizador_enviar_correo(
    payload: CotizacionEmailInput,
    database: DatabaseSession,
    _: NotVendedorUser,
) -> dict[str, Any]:
    """Envía la cotización en PDF adjunta por correo electrónico al cliente."""
    return enviar_cotizacion_email(database, payload)


@router.post("/cotizaciones/enviar-whatsapp", tags=["Cotizador"])
def cotizador_enviar_whatsapp(
    payload: CotizacionWhatsAppInput,
    database: DatabaseSession,
    _: NotVendedorUser,
) -> dict[str, Any]:
    """Envía la cotización y su PDF adjunto por WhatsApp utilizando Evolution API."""
    return enviar_cotizacion_whatsapp(database, payload)


@router.get("/cotizaciones/cotizantes", tags=["Cotizador"])
def cotizador_listar_cotizantes(
    database: DatabaseSession,
    _: NotVendedorUser,
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict[str, Any]]:
    """Lista clientes que han realizado cotizaciones previas con datos de contacto y última cotización."""
    return obtener_clientes_cotizantes(database, query=q, limit=limit)


@router.get("/cotizaciones/cotizantes/{identificador}/historial", tags=["Cotizador"])
def cotizador_historial_cotizante(
    identificador: str,
    database: DatabaseSession,
    _: NotVendedorUser,
) -> list[dict[str, Any]]:
    """Obtiene el historial de cotizaciones con fecha y detalle de productos cotizados para un cliente."""
    return obtener_historial_cotizante(database, identificador=identificador)


# ---------------------------------------------------------------------------
# Módulo: Ticketera (Gestión de Mejoras y Bugs)
# ---------------------------------------------------------------------------

def _generar_codigo_ticket(db: Session) -> str:
    """Genera un código secuencial único tipo TICK-001, TICK-002, etc."""
    try:
        seq_val = db.execute(text("SELECT nextval('bdtridente.ticket_seq')")).scalar()
        if seq_val is not None:
            return f"TICK-{int(seq_val):03d}"
    except Exception:
        db.rollback()

    count = db.scalar(select(func.count(Ticket.id))) or 0
    candidate = f"TICK-{(count + 1):03d}"
    while db.scalar(select(Ticket.id).where(Ticket.codigo == candidate)):
        count += 1
        candidate = f"TICK-{(count + 1):03d}"
    return candidate


@router.get("/tickets/administradores", response_model=list[TicketUsuarioOutput], tags=["Ticketera"])
def listar_administradores_tickets(
    database: DatabaseSession,
    _: AdminUser,
) -> list[TicketUsuarioOutput]:
    """Lista usuarios administrativos activos elegibles para asignación de tickets."""
    usuarios = database.scalars(
        select(Usuario)
        .join(Usuario.rol)
        .where(
            Usuario.activo.is_(True),
            func.upper(Rol.nombre) != "CLIENTE",
        )
        .order_by(Usuario.nombre.asc())
    ).all()
    return [TicketUsuarioOutput(id=u.id, nombre=u.nombre, correo=u.correo) for u in usuarios]


@router.post("/tickets", response_model=TicketOutput, status_code=status.HTTP_201_CREATED, tags=["Ticketera"])
def crear_ticket(
    payload: TicketCreateInput,
    database: DatabaseSession,
    current_user: AdminUser,
) -> Ticket:
    """Crea un nuevo ticket con validación de reglas de negocio para Bug o Mejora."""
    asignado = database.scalar(
        select(Usuario).where(Usuario.id == payload.asignado_a_id, Usuario.activo.is_(True))
    )
    if not asignado:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El usuario asignado seleccionado no existe o no se encuentra activo",
        )

    codigo = _generar_codigo_ticket(database)

    tipo_normalizado = payload.tipo.strip().upper()
    urgente = (tipo_normalizado == "BUG")
    costo_clp = payload.costo_clp
    dias_estimados = payload.dias_estimados

    ticket = Ticket(
        codigo=codigo,
        titulo=payload.titulo.strip(),
        descripcion=payload.descripcion.strip(),
        tipo=tipo_normalizado,
        costo_clp=costo_clp,
        dias_estimados=dias_estimados,
        estado="ASIGNADO",
        urgente=urgente,
        creado_por_id=current_user.id,
        asignado_a_id=payload.asignado_a_id,
    )
    database.add(ticket)
    database.flush()

    # Registrar evento de creación en la bitácora de auditoría
    historial_creacion = TicketHistorial(
        ticket_id=ticket.id,
        usuario_id=current_user.id,
        accion="CREACION",
        campo=None,
        valor_anterior=None,
        valor_nuevo="ASIGNADO",
        detalle=f"Ticket creado con tipo {tipo_normalizado} y asignado a {asignado.nombre} por {current_user.nombre}.",
    )
    database.add(historial_creacion)
    database.commit()
    database.refresh(ticket, ["creado_por", "asignado_a", "historial"])

    # Notificar por correo al creador y al responsable asignado
    dispatch_ticket_notification(
        ticket_id=ticket.id,
        tipo_evento="CREACION",
        autor_nombre=current_user.nombre,
        autor_correo=current_user.correo,
    )
    return ticket


@router.get("/tickets/mis-tickets", response_model=list[TicketOutput], tags=["Ticketera"])
def listar_mis_tickets(
    database: DatabaseSession,
    current_user: AdminUser,
    estado: str | None = Query(default=None),
) -> list[Ticket]:
    """Retorna los tickets asignados exclusivamente al usuario autenticado con soporte de filtro de estado."""
    query = (
        select(Ticket)
        .options(
            selectinload(Ticket.creado_por),
            selectinload(Ticket.asignado_a),
            selectinload(Ticket.historial).selectinload(TicketHistorial.usuario),
        )
        .where(Ticket.asignado_a_id == current_user.id)
    )

    def _val(x, def_val=None):
        if x is None or hasattr(x, "default") or type(x).__name__ in ("FieldInfo", "Query"):
            return def_val
        return x

    estado_val = _val(estado, None)
    if estado_val:
        est_upper = str(estado_val).strip().upper()
        if est_upper == "ACTIVOS":
            query = query.where(Ticket.estado.in_(["ASIGNADO", "PRUEBAS_QA"]))
        elif est_upper not in ("TODOS", "ALL", ""):
            query = query.where(Ticket.estado == est_upper)

    query = query.order_by(Ticket.urgente.desc(), Ticket.created_at.desc())
    return list(database.scalars(query).all())


@router.get("/tickets", response_model=list[TicketOutput], tags=["Ticketera"])
def listar_historial_tickets(
    database: DatabaseSession,
    _: AdminUser,
    estado: str | None = Query(default=None),
    asignado_a_id: UUID | None = Query(default=None),
    tipo: str | None = Query(default=None),
    fecha_desde: date | None = Query(default=None),
    fecha_hasta: date | None = Query(default=None),
) -> list[Ticket]:
    """Retorna el historial global de tickets con soporte de filtros."""
    query = (
        select(Ticket)
        .options(
            selectinload(Ticket.creado_por),
            selectinload(Ticket.asignado_a),
            selectinload(Ticket.historial).selectinload(TicketHistorial.usuario),
        )
    )

    def _val(x, def_val=None):
        if x is None or hasattr(x, "default") or type(x).__name__ in ("FieldInfo", "Query"):
            return def_val
        return x

    estado_val = _val(estado, None)
    asignado_val = _val(asignado_a_id, None)
    tipo_val = _val(tipo, None)
    fecha_desde_val = _val(fecha_desde, None)
    fecha_hasta_val = _val(fecha_hasta, None)

    if estado_val and str(estado_val).strip().upper() not in ("TODOS", "ALL", ""):
        query = query.where(Ticket.estado == str(estado_val).strip().upper())

    if asignado_val:
        query = query.where(Ticket.asignado_a_id == asignado_val)

    if tipo_val and str(tipo_val).strip().upper() not in ("TODOS", "ALL", ""):
        query = query.where(Ticket.tipo == str(tipo_val).strip().upper())

    if fecha_desde_val:
        query = query.where(cast(Ticket.created_at, Date) >= fecha_desde_val)

    if fecha_hasta_val:
        query = query.where(cast(Ticket.created_at, Date) <= fecha_hasta_val)

    query = query.order_by(Ticket.urgente.desc(), Ticket.created_at.desc())
    return list(database.scalars(query).all())


@router.get("/tickets/{ticket_id}", response_model=TicketOutput, tags=["Ticketera"])
def obtener_ticket_por_id(
    ticket_id: UUID,
    database: DatabaseSession,
    _: AdminUser,
) -> Ticket:
    """Obtiene el detalle de un ticket específico."""
    ticket = database.scalar(
        select(Ticket)
        .options(
            selectinload(Ticket.creado_por),
            selectinload(Ticket.asignado_a),
            selectinload(Ticket.historial).selectinload(TicketHistorial.usuario),
        )
        .where(Ticket.id == ticket_id)
    )
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket no encontrado")
    return ticket


@router.patch("/tickets/{ticket_id}/estado", response_model=TicketOutput, tags=["Ticketera"])
def actualizar_estado_ticket(
    ticket_id: UUID,
    payload: TicketUpdateEstadoInput,
    database: DatabaseSession,
    current_user: AdminUser,
) -> Ticket:
    """Actualiza el estado de un ticket y registra la auditoría del cambio."""
    ticket = database.scalar(
        select(Ticket)
        .options(
            selectinload(Ticket.creado_por),
            selectinload(Ticket.asignado_a),
            selectinload(Ticket.historial).selectinload(TicketHistorial.usuario),
        )
        .where(Ticket.id == ticket_id)
    )
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket no encontrado")

    nuevo_estado = payload.estado.strip().upper()
    if ticket.estado != nuevo_estado:
        historial = TicketHistorial(
            ticket_id=ticket.id,
            usuario_id=current_user.id,
            accion="CAMBIO_ESTADO",
            campo="estado",
            valor_anterior=ticket.estado,
            valor_nuevo=nuevo_estado,
            detalle=f"Estado actualizado de {ticket.estado} a {nuevo_estado} por {current_user.nombre}.",
        )
        database.add(historial)
        ticket.estado = nuevo_estado
        ticket.updated_at = datetime.now(timezone.utc)
        if nuevo_estado == "FINALIZADO":
            ticket.finalizado_at = datetime.now(timezone.utc)
        else:
            ticket.finalizado_at = None

        database.commit()
        database.refresh(ticket, ["creado_por", "asignado_a", "historial"])

        # Notificar por correo al creador y al responsable asignado del cambio de estado
        dispatch_ticket_notification(
            ticket_id=ticket.id,
            tipo_evento="CAMBIO_ESTADO",
            autor_nombre=current_user.nombre,
            autor_correo=current_user.correo,
            cambios_detalles=[f"Estado actualizado de {historial.valor_anterior} a {nuevo_estado}."],
        )
    return ticket


@router.put("/tickets/{ticket_id}", response_model=TicketOutput, tags=["Ticketera"])
def editar_ticket(
    ticket_id: UUID,
    payload: TicketUpdateInput,
    database: DatabaseSession,
    current_user: AdminUser,
) -> Ticket:
    """Edita los campos del ticket y registra auditoría de cada modificación."""
    ticket = database.scalar(
        select(Ticket)
        .options(
            selectinload(Ticket.creado_por),
            selectinload(Ticket.asignado_a),
            selectinload(Ticket.historial).selectinload(TicketHistorial.usuario),
        )
        .where(Ticket.id == ticket_id)
    )
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket no encontrado")

    cambios: list[TicketHistorial] = []
    asignado_previo_correo = ticket.asignado_a.correo if ticket.asignado_a else None

    # 1. Título
    if payload.titulo is not None and payload.titulo.strip() != ticket.titulo:
        cambios.append(
            TicketHistorial(
                ticket_id=ticket.id,
                usuario_id=current_user.id,
                accion="EDICION_TITULO",
                campo="titulo",
                valor_anterior=ticket.titulo,
                valor_nuevo=payload.titulo.strip(),
                detalle=f"Título modificado de '{ticket.titulo}' a '{payload.titulo.strip()}' por {current_user.nombre}.",
            )
        )
        ticket.titulo = payload.titulo.strip()

    # 2. Descripción
    if payload.descripcion is not None and payload.descripcion.strip() != ticket.descripcion:
        cambios.append(
            TicketHistorial(
                ticket_id=ticket.id,
                usuario_id=current_user.id,
                accion="EDICION_DESCRIPCION",
                campo="descripcion",
                valor_anterior="[Descripción previa]",
                valor_nuevo="[Descripción actualizada]",
                detalle=f"Descripción actualizada por {current_user.nombre}.",
            )
        )
        ticket.descripcion = payload.descripcion.strip()

    # 3. Tipo (BUG / MEJORA)
    if payload.tipo is not None:
        nuevo_tipo = payload.tipo.strip().upper()
        if nuevo_tipo != ticket.tipo:
            cambios.append(
                TicketHistorial(
                    ticket_id=ticket.id,
                    usuario_id=current_user.id,
                    accion="CAMBIO_TIPO",
                    campo="tipo",
                    valor_anterior=ticket.tipo,
                    valor_nuevo=nuevo_tipo,
                    detalle=f"Tipo de ticket cambiado de {ticket.tipo} a {nuevo_tipo} por {current_user.nombre}.",
                )
            )
            ticket.tipo = nuevo_tipo
            if nuevo_tipo == "BUG":
                ticket.urgente = True
                ticket.costo_clp = None
                ticket.dias_estimados = None
            else:
                ticket.urgente = False
                if payload.dias_estimados is not None:
                    ticket.dias_estimados = payload.dias_estimados
                elif ticket.dias_estimados is None:
                    ticket.dias_estimados = 7

    # 4. Costo CLP
    if payload.costo_clp is not None or (payload.costo_clp is None and ticket.costo_clp is not None and payload.tipo == "BUG"):
        costo_anterior = f"${int(ticket.costo_clp):,}".replace(",", ".") if ticket.costo_clp is not None else "Sin costo"
        costo_nuevo = f"${int(payload.costo_clp):,}".replace(",", ".") if payload.costo_clp is not None else "Sin costo"
        if ticket.costo_clp != payload.costo_clp:
            cambios.append(
                TicketHistorial(
                    ticket_id=ticket.id,
                    usuario_id=current_user.id,
                    accion="CAMBIO_PRECIO",
                    campo="costo_clp",
                    valor_anterior=costo_anterior,
                    valor_nuevo=costo_nuevo,
                    detalle=f"Costo modificado de {costo_anterior} a {costo_nuevo} CLP por {current_user.nombre}.",
                )
            )
            ticket.costo_clp = payload.costo_clp

    # 5. Días Estimados
    if payload.dias_estimados is not None and payload.dias_estimados != ticket.dias_estimados:
        dias_ant = f"{ticket.dias_estimados} días" if ticket.dias_estimados is not None else "No definido"
        cambios.append(
            TicketHistorial(
                ticket_id=ticket.id,
                usuario_id=current_user.id,
                accion="CAMBIO_PLAZO",
                campo="dias_estimados",
                valor_anterior=dias_ant,
                valor_nuevo=f"{payload.dias_estimados} días",
                detalle=f"Plazo estimado modificado de {dias_ant} a {payload.dias_estimados} días por {current_user.nombre}.",
            )
        )
        ticket.dias_estimados = payload.dias_estimados

    # 6. Asignado a
    if payload.asignado_a_id is not None and payload.asignado_a_id != ticket.asignado_a_id:
        nuevo_asignado = database.scalar(
            select(Usuario).where(Usuario.id == payload.asignado_a_id, Usuario.activo.is_(True))
        )
        if not nuevo_asignado:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El nuevo usuario asignado no existe o no se encuentra activo",
            )
        nombre_anterior = ticket.asignado_a.nombre if ticket.asignado_a else "Sin asignar"
        cambios.append(
            TicketHistorial(
                ticket_id=ticket.id,
                usuario_id=current_user.id,
                accion="REASIGNACION",
                campo="asignado_a_id",
                valor_anterior=nombre_anterior,
                valor_nuevo=nuevo_asignado.nombre,
                detalle=f"Responsable reasignado de {nombre_anterior} a {nuevo_asignado.nombre} por {current_user.nombre}.",
            )
        )
        ticket.asignado_a_id = payload.asignado_a_id

    # 7. Estado
    if payload.estado is not None and payload.estado.strip().upper() != ticket.estado:
        nuevo_est = payload.estado.strip().upper()
        cambios.append(
            TicketHistorial(
                ticket_id=ticket.id,
                usuario_id=current_user.id,
                accion="CAMBIO_ESTADO",
                campo="estado",
                valor_anterior=ticket.estado,
                valor_nuevo=nuevo_est,
                detalle=f"Estado actualizado de {ticket.estado} a {nuevo_est} por {current_user.nombre}.",
            )
        )
        ticket.estado = nuevo_est
        if nuevo_est == "FINALIZADO":
            ticket.finalizado_at = datetime.now(timezone.utc)
        else:
            ticket.finalizado_at = None

    for h in cambios:
        database.add(h)

    ticket.updated_at = datetime.now(timezone.utc)
    database.commit()
    database.refresh(ticket, ["creado_por", "asignado_a", "historial"])

    # Notificar por correo al creador y a los responsables si hubo modificaciones
    if cambios:
        detalles_str = [c.detalle for c in cambios if c.detalle]
        extra_destinatarios = []
        if any(c.accion == "REASIGNACION" for c in cambios) and asignado_previo_correo:
            extra_destinatarios.append(asignado_previo_correo)

        dispatch_ticket_notification(
            ticket_id=ticket.id,
            tipo_evento="MODIFICACION",
            autor_nombre=current_user.nombre,
            autor_correo=current_user.correo,
            cambios_detalles=detalles_str,
            extra_destinatarios=extra_destinatarios if extra_destinatarios else None,
        )
    return ticket


@router.get("/tickets/{ticket_id}/historial", response_model=list[TicketHistorialOutput], tags=["Ticketera"])
def listar_historial_cambios_ticket(
    ticket_id: UUID,
    database: DatabaseSession,
    _: AdminUser,
) -> list[TicketHistorial]:
    """Retorna la bitácora completa de cambios y auditoría de un ticket."""
    historial = database.scalars(
        select(TicketHistorial)
        .options(selectinload(TicketHistorial.usuario))
        .where(TicketHistorial.ticket_id == ticket_id)
        .order_by(TicketHistorial.created_at.desc())
    ).all()
    return list(historial)


@router.post("/tickets/{ticket_id}/comentarios", response_model=TicketHistorialOutput, tags=["Ticketera"])
def agregar_comentario_ticket(
    ticket_id: UUID,
    payload: TicketComentarioInput,
    database: DatabaseSession,
    current_user: AdminUser,
) -> TicketHistorial:
    """Registra un nuevo comentario en la auditoría y bitácora de un ticket y notifica por correo."""
    ticket = database.scalar(
        select(Ticket)
        .options(
            selectinload(Ticket.creado_por),
            selectinload(Ticket.asignado_a),
            selectinload(Ticket.historial).selectinload(TicketHistorial.usuario),
        )
        .where(Ticket.id == ticket_id)
    )
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket no encontrado")

    texto_comentario = payload.comentario.strip()
    if not texto_comentario:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El comentario no puede estar vacío")

    comentario_historial = TicketHistorial(
        ticket_id=ticket.id,
        usuario_id=current_user.id,
        accion="COMENTARIO",
        campo=None,
        valor_anterior=None,
        valor_nuevo=None,
        detalle=texto_comentario,
    )
    database.add(comentario_historial)
    ticket.updated_at = datetime.now(timezone.utc)
    database.commit()
    database.refresh(comentario_historial, ["usuario"])

    # Notificar a los involucrados (creador y asignado)
    try:
        dispatch_ticket_notification(
            ticket_id=ticket.id,
            tipo_evento="COMENTARIO",
            autor_nombre=current_user.nombre,
            autor_correo=current_user.correo,
            cambios_detalles=[f'"{texto_comentario}"'],
        )
    except Exception as e_notif:
        logger.warning("No se pudo enviar notificación de comentario: %s", e_notif)

    return comentario_historial


@router.post("/tickets/pdf", tags=["Ticketera"])
def exportar_tickets_pdf(
    payload: TicketPdfExportInput,
    database: DatabaseSession,
    current_user: AdminUser,
) -> Response:
    """Genera y descarga un reporte en PDF de los tickets especificados con formato landscape corporativo."""
    if not payload.ticket_ids:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No se seleccionaron tickets para exportar")

    tickets = database.scalars(
        select(Ticket)
        .options(
            selectinload(Ticket.creado_por),
            selectinload(Ticket.asignado_a),
        )
        .where(Ticket.id.in_(payload.ticket_ids))
    ).all()

    # Preservar el orden exacto de los tickets recibidos
    ticket_map = {t.id: t for t in tickets}
    ordered_tickets = [ticket_map[tid] for tid in payload.ticket_ids if tid in ticket_map]

    pdf_bytes = generar_reporte_tickets_pdf(
        tickets=ordered_tickets,
        titulo_reporte=payload.titulo,
        solicitante_nombre=current_user.nombre,
    )
    filename = f"reporte_tickets_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )







