import base64
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator



class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel):
    items: list[ORMModel]
    total: int


class CategoryInput(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    orden: int | None = Field(default=None)
    usa_porcentaje_cliente: bool = True
    porcentaje: Decimal = Field(default=0, ge=0, le=100, max_digits=5, decimal_places=2)
    comision_porcentaje: Decimal = Field(default=Decimal("0.00"), ge=0, le=100, max_digits=5, decimal_places=2)
    activo: bool = True
    en_catalogo_publico: bool = True


class CategoryOutput(CategoryInput, ORMModel):
    id: UUID


class ProductInput(BaseModel):
    categoria_id: UUID
    codigo: str | None = Field(default=None, max_length=50)
    nombre: str = Field(min_length=2, max_length=180)
    precio: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    cantidad: int
    imagen_url: str | None = Field(default=None, max_length=7_000_000)
    activo: bool = True
    afecto: bool = False
    tiene_caja: bool = False
    cantidad_caja: int | None = Field(default=None, ge=1)
    precio_caja: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    notificar_stock: bool = False
    stock_notificacion: int | None = Field(default=None, ge=1)

    @field_validator("stock_notificacion")
    @classmethod
    def validate_stock_notificacion(cls, value: int | None) -> int | None:
        if value is not None and value < 1:
            raise ValueError("El número de stock para notificación debe ser igual o mayor a 1")
        return value

    @model_validator(mode="after")
    def validate_notification_stock(self) -> "ProductInput":
        if self.notificar_stock:
            if self.stock_notificacion is None or self.stock_notificacion < 1:
                raise ValueError("Si notificar stock está activo, el número de stock debe ser igual o mayor a 1")
        else:
            self.stock_notificacion = None
        return self

    @field_validator("nombre")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return value.strip()

    @field_validator("codigo")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip().upper()
        return stripped if stripped else None

    @field_validator("cantidad_caja")
    @classmethod
    def validate_cantidad_caja(cls, value: int | None) -> int | None:
        if value is not None and value <= 0:
            raise ValueError("La cantidad por caja debe ser mayor a 0")
        return value

    @field_validator("precio_caja")
    @classmethod
    def validate_precio_caja(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and value <= 0:
            raise ValueError("El precio por caja debe ser mayor a 0")
        return value

    @field_validator("imagen_url")
    @classmethod
    def validate_jpeg_base64(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            image = base64.b64decode(value, validate=True)
        except ValueError as error:
            raise ValueError("La imagen debe estar codificada en Base64") from error
        if not image.startswith(b"\xff\xd8\xff"):
            raise ValueError("La imagen debe ser un archivo JPG")
        if len(image) > 5 * 1024 * 1024:
            raise ValueError("La imagen JPG no puede superar 5 MB")
        return value


class ProductOutput(ProductInput, ORMModel):
    id: UUID
    precio_cliente: Decimal | None = None
    precio_caja_cliente: Decimal | None = None
    categoria: CategoryOutput | None = None


class ProductPage(BaseModel):
    items: list[ProductOutput]
    total: int
    page: int
    page_size: int


class ProductStockUpdateItem(BaseModel):
    producto_id: UUID
    tipo_ajuste: str = Field(default="FIJAR", pattern="^(FIJAR|AGREGAR)$")
    cantidad: int = Field(ge=0)


class ProductStockBatchInput(BaseModel):
    cambios: list[ProductStockUpdateItem] = Field(..., min_length=1)


class AddressInput(BaseModel):
    direccion: str = Field(min_length=3)
    comuna: str | None = Field(default=None, max_length=100)
    principal: bool = False
    activo: bool = True


class AddressOutput(AddressInput, ORMModel):
    id: UUID
    cliente_id: UUID


class CustomerInput(BaseModel):
    rut: str | None = Field(default=None, max_length=20)
    nombre: str | None = Field(default=None, max_length=180)
    alias: str | None = Field(default=None, max_length=180)
    celular: str | None = Field(default=None, max_length=30)
    correo: EmailStr | None = None
    vendedor_id: UUID | None = None
    porcentaje: Decimal = Field(default=0, ge=0, le=100, max_digits=5, decimal_places=2)
    dias_credito: int = Field(default=0, ge=0, le=365)
    activo: bool = True

    @field_validator("rut", "nombre", "alias", "celular", mode="before")
    @classmethod
    def empty_values_to_none(cls, value: str | None) -> str | None:
        return value.strip() or None if isinstance(value, str) else value

    def model_post_init(self, __context: object) -> None:
        if not any((self.rut, self.nombre, self.alias, self.celular)):
            raise ValueError("Debes indicar RUT, nombre, alias o celular")


class CustomerOutput(CustomerInput, ORMModel):
    id: UUID
    vendedor_id: UUID | None = None
    direcciones: list[AddressOutput] = []
    defontana_credito_sync: bool | None = None
    defontana_credito_condicion: str | None = None
    defontana_credito_mensaje: str | None = None


class CustomerPage(BaseModel):
    items: list[CustomerOutput]
    total: int
    page: int
    page_size: int


def normalize_and_validate_rut(value: str | None) -> str | None:
    """Valida un RUT chileno (módulo 11) y lo normaliza a formato 'XXXXXXXX-X' sin puntos y con K mayúscula."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("RUT inválido.")
    trimmed = value.strip()
    if not trimmed:
        return None
    if not re.fullmatch(r"[0-9kK.\-\s]+", trimmed):
        raise ValueError("RUT inválido: usa solo números, guion y dígito verificador (0-9 o K).")
    if "-" in trimmed and not re.fullmatch(r"[0-9.\s]+-\s*[0-9kK]", trimmed):
        raise ValueError("RUT inválido: formato incorrecto alrededor del guion (ej: 76599560-4).")

    clean = re.sub(r"[.\-\s]", "", trimmed).upper()
    if len(clean) < 2:
        raise ValueError("RUT inválido: debes ingresar cuerpo y dígito verificador (ej: 76599560-4).")

    body_raw, dv = clean[:-1], clean[-1]
    if not body_raw.isdigit() or dv not in "0123456789K":
        raise ValueError("RUT inválido: debes ingresar cuerpo numérico y dígito verificador (0-9 o K).")

    body_int = int(body_raw)
    if body_int <= 0:
        raise ValueError("RUT inválido.")
    body = str(body_int)

    total = 0
    multiplier = 2
    for ch in reversed(body):
        total += int(ch) * multiplier
        multiplier = 2 if multiplier == 7 else multiplier + 1

    remainder = 11 - (total % 11)
    expected_dv = "0" if remainder == 11 else ("K" if remainder == 10 else str(remainder))
    if dv != expected_dv:
        raise ValueError("RUT inválido: el dígito verificador no corresponde.")

    formatted = f"{body}-{dv}"
    if len(formatted) > 20:
        raise ValueError("El RUT excede el largo máximo permitido.")
    return formatted


class _CustomerWriteBase(CustomerInput):
    @field_validator("rut", mode="before")
    @classmethod
    def validate_and_format_rut(cls, value: str | None) -> str | None:
        return normalize_and_validate_rut(value)


class CustomerCreate(_CustomerWriteBase):
    correo: EmailStr
    password: str = Field(min_length=8, max_length=128)


class CustomerUpdate(_CustomerWriteBase):
    password: str | None = Field(default=None, min_length=8, max_length=128)


class CustomerLogin(BaseModel):
    correo: str
    password: str


class CustomerProfileUpdate(BaseModel):
    nombre: str | None = Field(default=None, max_length=180)
    alias: str | None = Field(default=None, max_length=180)
    celular: str | None = Field(default=None, max_length=30)

    @field_validator("nombre", "alias", "celular", mode="before")
    @classmethod
    def empty_values_to_none(cls, value: str | None) -> str | None:
        return value.strip() or None if isinstance(value, str) else value


class CustomerPasswordUpdate(BaseModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

class CustomerPasswordResetRequest(BaseModel):
    correo: EmailStr


class CustomerPasswordResetConfirm(BaseModel):
    token: str
    nueva_contrasena: str = Field(min_length=8, max_length=128)


class MessageResponse(BaseModel):
    message: str


class UserLogin(BaseModel):
    correo: str
    password: str


class RoleOutput(ORMModel):
    id: UUID
    nombre: str
    activo: bool


class UserInput(BaseModel):
    nombre: str = Field(min_length=2, max_length=150)
    correo: EmailStr
    celular: str | None = Field(default=None, max_length=30)
    recibe_pedido: bool = False
    recibe_camila_whatsapp: bool = False
    recibe_camila_email: bool = False
    rol_id: UUID
    activo: bool = True

    @field_validator("celular", mode="before")
    @classmethod
    def empty_celular_to_none(cls, value: str | None) -> str | None:
        return value.strip() or None if isinstance(value, str) else value


class UserCreate(UserInput):
    password: str = Field(min_length=8, max_length=128)


class AdminProfileUpdate(BaseModel):
    nombre: str = Field(min_length=2, max_length=150)
    celular: str | None = Field(default=None, max_length=30)

    @field_validator("nombre", "celular", mode="before")
    @classmethod
    def clean_profile_fields(cls, value: str | None) -> str | None:
        return value.strip() or None if isinstance(value, str) else value


class AdminPasswordUpdate(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserUpdate(UserInput):
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserOutput(UserInput, ORMModel):
    id: UUID
    rol: RoleOutput


class TokenOutput(BaseModel):
    access_token: str
    token_type: str = "bearer"


class OrderLineInput(BaseModel):
    producto_id: UUID
    cantidad: int = Field(gt=0)
    tipo_empaque: str = Field(default="unidad")
    precio_unitario: Decimal | None = None  # Precio override (solo para edición admin)

    @field_validator("tipo_empaque")
    @classmethod
    def validate_tipo_empaque(cls, value: str) -> str:
        val = value.strip().lower()
        if val not in ("unidad", "caja"):
            raise ValueError("El tipo de empaque debe ser 'unidad' o 'caja'")
        return val

    @field_validator("precio_unitario")
    @classmethod
    def validate_precio(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and value <= 0:
            raise ValueError("El precio unitario debe ser mayor a 0")
        return value


class OrderCreate(BaseModel):
    direccion_id: UUID
    productos: list[OrderLineInput] = Field(min_length=1)


class AdminOrderCreateInput(BaseModel):
    cliente_id: UUID
    direccion_id: UUID
    productos: list[OrderLineInput] = Field(min_length=1)


class DictadoProductoMatch(BaseModel):
    id: UUID
    codigo: str
    nombre: str
    precio: Decimal
    afecto: bool = False
    tiene_caja: bool = False
    cantidad_caja: int | None = None
    precio_caja: Decimal | None = None
    stock: int = 0
    score: float = 0.0


class DictadoItemInterpretado(BaseModel):
    termino_original: str
    cantidad: int = 1
    tipo_empaque: str = "unidad"  # "unidad" o "caja"
    estado: str  # "exacto", "multiple", "no_encontrado"
    producto: DictadoProductoMatch | None = None
    opciones: list[DictadoProductoMatch] = []
    cantidad_explicita: bool = True  # True si el usuario dictó un número explícito


class DictadoInterpretadoInput(BaseModel):
    texto: str = Field(min_length=1)
    cliente_id: UUID | None = None
    estado_conversacion: str | None = None


class DictadoClienteCandidato(BaseModel):
    id: UUID
    nombre: str
    alias: str | None = None
    rut: str | None = None


class DictadoInterpretadoOutput(BaseModel):
    cliente_detectado_id: UUID | None = None
    cliente_detectado_nombre: str | None = None
    items: list[DictadoItemInterpretado] = []
    mensaje_asistente: str = ""
    mensaje_voz: str = ""
    estado_conversacion: str = "ESPERANDO_PRODUCTOS"
    comando_detectado: str | None = None  # "finalizar", "confirmar", "eliminar", "vaciar", etc.
    parametro_comando: str | None = None
    producto_pendiente_cantidad: DictadoProductoMatch | None = None
    clientes_candidatos: list[DictadoClienteCandidato] = []
    categoria_detectada: str | None = None
    marcas_categoria: list[str] = []
    productos_categoria: list[DictadoProductoMatch] = []


class OrderUpdateAdmin(BaseModel):
    direccion_id: UUID | None = None
    productos: list[OrderLineInput] = Field(min_length=1)



class OrderLineOutput(ORMModel):
    producto_id: UUID
    codigo_producto: str
    nombre_producto: str
    precio_unitario: Decimal
    cantidad: int
    tipo_empaque: str = "unidad"
    cantidad_caja: int | None = None
    subtotal: Decimal
    afecto: bool = False


class OrderStateOutput(ORMModel):
    id: UUID
    nombre: str


class OrderCustomerOutput(ORMModel):
    id: UUID
    rut: str | None
    nombre: str | None
    alias: str | None = None
    celular: str | None
    dias_credito: int = 0


class OrderAddressOutput(ORMModel):
    id: UUID
    direccion: str
    comuna: str | None


class OrderOutput(ORMModel):
    id: UUID
    created_at: datetime
    cliente_id: UUID
    direccion_id: UUID
    estado_id: UUID
    estado: OrderStateOutput
    cliente: OrderCustomerOutput
    direccion: OrderAddressOutput
    subtotal: Decimal
    total: Decimal
    folio_defontana: int | None = None
    folio_defontana_afecto: int | None = None
    defontana_sincronizado: bool = False
    defontana_error: str | None = None
    vendedor_id: UUID | None = None
    detalles: list[OrderLineOutput] = []


class OrderStatusUpdate(BaseModel):
    estado_id: UUID
    pagado: bool | None = None
    dias_credito: int | None = Field(default=None, ge=1, le=365)


class CreditCustomerOutput(ORMModel):
    id: UUID
    rut: str | None
    nombre: str | None
    alias: str | None = None
    celular: str | None


class CreditOrderOutput(ORMModel):
    id: UUID
    total: Decimal


class CreditOutput(ORMModel):
    id: UUID
    cliente_id: UUID
    pedido_id: UUID
    dias_credito: int
    fecha_entrega: datetime
    fecha_vencimiento: datetime
    pagado: bool
    fecha_pago: datetime | None
    cliente: CreditCustomerOutput
    pedido: CreditOrderOutput


class CreditPaymentInput(BaseModel):
    fecha_pago: date


class PedidoNotificacionLogOutput(ORMModel):
    id: UUID
    pedido_id: UUID | None = None
    canal: str
    tipo: str
    destinatario: str
    estado: str
    mensaje: str | None = None
    error: str | None = None
    duracion_ms: int | None = None
    created_at: datetime


class NotificationLogPage(BaseModel):
    items: list[PedidoNotificacionLogOutput]
    total: int
    page: int
    page_size: int


class NotificationLogStats(BaseModel):
    total: int
    whatsapp_enviados: int
    whatsapp_fallidos: int
    email_enviados: int
    email_fallidos: int
    omitidos: int


class DefontanaLogOutput(ORMModel):
    id: UUID
    pedido_id: UUID | None = None
    tipo_operacion: str
    accion: str
    referencia: str | None = None
    folio: str | None = None
    estado: str
    mensaje: str | None = None
    error: str | None = None
    duracion_ms: int | None = None
    created_at: datetime


class DefontanaLogPage(BaseModel):
    items: list[DefontanaLogOutput]
    total: int
    page: int
    page_size: int


class DefontanaLogStats(BaseModel):
    total: int
    exitosos: int
    fallidos: int
    pedidos_fallidos: int
    productos_fallidos: int
    clientes_fallidos: int
    errores_hoy: int


class PublicidadProductoOutput(ORMModel):
    id: UUID
    codigo: str
    nombre: str
    precio: Decimal
    precio_cliente: Decimal | None = None
    cantidad: int = 0
    imagen_url: str | None = None
    activo: bool = True


class PublicidadInput(BaseModel):
    producto_id: UUID | None = None
    titulo: str = Field(min_length=2, max_length=200)
    subtitulo: str | None = None
    etiqueta_1: str | None = Field(default=None, max_length=255)
    etiqueta_roja: str = Field(default="OFERTA", max_length=50)
    texto_boton: str = Field(default="Aprovechar Beneficio →", max_length=80)
    color_fondo: str = Field(default="#082620", max_length=60)
    orden: int = Field(default=0)


class PublicidadOutput(PublicidadInput, ORMModel):
    id: UUID
    producto: PublicidadProductoOutput | None = None
    created_at: datetime
    updated_at: datetime


class SesionLogOutput(ORMModel):
    id: UUID
    tipo_usuario: str
    usuario_id: UUID | None = None
    cliente_id: UUID | None = None
    correo: str
    nombre: str | None = None
    estado: str
    mensaje: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    created_at: datetime


class SesionLogPage(BaseModel):
    items: list[SesionLogOutput]
    total: int
    page: int
    page_size: int


class SesionCaducadaInput(BaseModel):
    correo: str | None = None
    tipo_usuario: str | None = None
    motivo: str | None = "Inactividad"
    minutos_inactividad: int | None = None


class SesionLogStats(BaseModel):
    total: int
    exitosos: int
    fallidos: int
    caducadas: int = 0
    admin_total: int
    cliente_total: int


class CamilaLogCreate(BaseModel):
    razon_social: str = Field(min_length=1, max_length=255)
    whatsapp: str | None = Field(default=None, max_length=50)
    correo: str | None = Field(default=None, max_length=255)
    conversacion: str | None = None
    resumen: str | None = None
    total_estimado: Decimal | None = None
    enviado_whatsapp: bool = False
    enviado_email: bool = False
    destinatarios_whatsapp: str | None = None
    destinatarios_email: str | None = None
    estado: str = Field(default="COMPLETADA", max_length=50)
    origen: str = Field(default="WEB_CAMILA", max_length=100)
    metadata_extra: dict[str, Any] | None = None


class CamilaLogOutput(ORMModel):
    id: UUID
    razon_social: str
    whatsapp: str | None = None
    correo: str | None = None
    conversacion: str | None = None
    resumen: str | None = None
    total_estimado: Decimal | None = None
    enviado_whatsapp: bool
    enviado_email: bool
    destinatarios_whatsapp: str | None = None
    destinatarios_email: str | None = None
    estado: str
    origen: str
    metadata_extra: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime | None = None


class CamilaLogPage(BaseModel):
    items: list[CamilaLogOutput]
    total: int
    page: int
    page_size: int


class CamilaLogStats(BaseModel):
    total: int
    con_whatsapp: int
    con_correo: int
    ambos_canales: int
    total_estimado_suma: Decimal | float = 0



class SendPublicidadEmailInput(BaseModel):
    asunto: str = Field(min_length=1, max_length=200)
    mensaje_adicional: str | None = None
    todos: bool = False
    cliente_ids: list[UUID] = Field(default_factory=list)


class SendPublicidadEmailOutput(BaseModel):
    total_destinatarios: int
    enviados: int
    fallidos: int
    detalles: list[dict] = Field(default_factory=list)


class IniciarVentaInput(BaseModel):
    cliente_id: UUID


class IniciarVentaOutput(BaseModel):
    access_token: str
    token_type: str = "bearer"
    cliente_id: UUID
    cliente_nombre: str | None = None
    cliente_rut: str | None = None
    vendedor_id: UUID
    vendedor_nombre: str


class CustomerSelectItemOutput(BaseModel):
    id: UUID
    nombre: str | None = None
    alias: str | None = None
    rut: str | None = None
    correo: str | None = None
    celular: str | None = None
    porcentaje: Decimal = Decimal("0.00")


class DetalleVentaVendedorOutput(ORMModel):
    id: UUID
    producto_id: UUID | None = None
    categoria_id: UUID | None = None
    nombre_producto: str
    nombre_categoria: str | None = None
    cantidad: int
    precio_unitario: Decimal
    subtotal: Decimal
    comision_porcentaje: Decimal
    comision_monto: Decimal


class VentaVendedorOutput(ORMModel):
    id: UUID
    vendedor_id: UUID
    pedido_id: UUID
    cliente_id: UUID
    total_venta: Decimal
    comision_total: Decimal
    created_at: datetime
    cliente: OrderCustomerOutput | None = None
    vendedor: UserOutput | None = None
    detalles: list[DetalleVentaVendedorOutput] = []


class VentasVendedorResumenOutput(BaseModel):
    total_ventas: Decimal = Decimal("0.00")
    total_comisiones: Decimal = Decimal("0.00")
    cantidad_pedidos: int = 0
    items: list[VentaVendedorOutput] = []


class VendedorSimpleOutput(BaseModel):
    id: UUID
    nombre: str
    correo: str


class ResumenComisionVendedorItem(BaseModel):
    vendedor_id: UUID
    nombre: str
    correo: str
    cantidad_pedidos: int = 0
    total_ventas: Decimal = Decimal("0.00")
    total_comisiones: Decimal = Decimal("0.00")


class VentasAdminResumenOutput(BaseModel):
    total_ventas: Decimal = Decimal("0.00")
    total_comisiones: Decimal = Decimal("0.00")
    cantidad_pedidos: int = 0
    vendedores_activos: int = 0
    vendedores_resumen: list[ResumenComisionVendedorItem] = []
    vendedores_disponibles: list[VendedorSimpleOutput] = []
    items: list[VentaVendedorOutput] = []


class ProductSuggestionInput(BaseModel):
    opciones: list[str] = Field(default_factory=list)
    otro: str | None = Field(default=None, max_length=500)
    producto: str | None = Field(default=None, max_length=255)
    comentarios: str | None = Field(default=None, max_length=1500)


class ProductSuggestionOutput(BaseModel):
    success: bool
    mensaje: str
    destinatarios_notificados: int = 0


# =========================================================================
# ASIGNACIÓN DE CARTERA (CLIENTES A VENDEDORES)
# =========================================================================
class AsignacionCarteraInput(BaseModel):
    cliente_id: UUID
    vendedor_id: UUID | None = None


class AsignacionCarteraMasivaInput(BaseModel):
    cliente_ids: list[UUID]
    vendedor_id: UUID | None = None


class ClienteCarteraItem(ORMModel):
    id: UUID
    rut: str | None = None
    nombre: str | None = None
    alias: str | None = None
    correo: str | None = None
    celular: str | None = None
    activo: bool = True
    vendedor_id: UUID | None = None
    vendedor_nombre: str | None = None
    vendedor_correo: str | None = None
    total_pedidos: int = 0
    total_comisiones_generadas: Decimal = Decimal("0.00")


class ResumenCarteraOutput(BaseModel):
    total_clientes: int
    clientes_asignados: int
    clientes_sin_asignar: int
    vendedores_con_cartera: int
    vendedores_disponibles: list[VendedorSimpleOutput] = []
    items: list[ClienteCarteraItem] = []


class GenericCarteraResponse(BaseModel):
    success: bool
    mensaje: str
    actualizados: int = 1


class AvisoStockInput(BaseModel):
    producto_id: UUID
    correo: EmailStr


class AvisoStockOutput(ORMModel):
    id: UUID
    cliente_id: UUID
    producto_id: UUID
    correo: str
    estado: str
    notificado_at: datetime | None = None
    created_at: datetime


class AvisoStockPendienteItem(BaseModel):
    producto_id: UUID
    estado: str
    correo: str
    created_at: datetime


class IAChatCreate(BaseModel):
    titulo: str | None = Field(default="Nueva conversación", max_length=255)


class IAMensajeOutput(ORMModel):
    id: UUID
    chat_id: UUID
    rol: str
    contenido: str
    datos_estructurados: dict | list | None = None
    herramientas_usadas: list | None = None
    created_at: datetime


class IAChatOutput(ORMModel):
    id: UUID
    usuario_id: UUID
    titulo: str
    created_at: datetime
    updated_at: datetime


class IAChatDetailOutput(IAChatOutput):
    mensajes: list[IAMensajeOutput] = []


class IASendMessageInput(BaseModel):
    mensaje: str = Field(min_length=1, max_length=4000)


class TicketCreateInput(BaseModel):
    titulo: str = Field(..., min_length=3, max_length=200)
    descripcion: str = Field(..., min_length=3)
    tipo: str = Field(..., pattern="^(BUG|MEJORA)$")
    costo_clp: Decimal = Field(..., ge=0)
    dias_estimados: int = Field(..., ge=1, le=365)
    asignado_a_id: UUID


class TicketUpdateInput(BaseModel):
    titulo: str | None = Field(None, min_length=3, max_length=200)
    descripcion: str | None = Field(None, min_length=3)
    tipo: str | None = Field(None, pattern="^(BUG|MEJORA)$")
    costo_clp: Decimal | None = Field(None, ge=0)
    dias_estimados: int | None = Field(None, ge=1, le=365)
    estado: str | None = Field(None, pattern="^(ASIGNADO|PRUEBAS_QA|FINALIZADO)$")
    asignado_a_id: UUID | None = None


class TicketUpdateEstadoInput(BaseModel):
    estado: str = Field(..., pattern="^(ASIGNADO|PRUEBAS_QA|FINALIZADO)$")


class TicketComentarioInput(BaseModel):
    comentario: str = Field(..., min_length=1, max_length=3000)


class TicketPdfExportInput(BaseModel):
    ticket_ids: list[UUID] = Field(..., min_length=1)
    titulo: str = "Reporte de Solicitudes y Tickets"


class TicketUsuarioOutput(ORMModel):
    id: UUID
    nombre: str
    correo: str


class TicketHistorialOutput(ORMModel):
    id: UUID
    ticket_id: UUID
    usuario_id: UUID | None = None
    accion: str
    campo: str | None = None
    valor_anterior: str | None = None
    valor_nuevo: str | None = None
    detalle: str
    usuario: TicketUsuarioOutput | None = None
    created_at: datetime


class TicketOutput(ORMModel):
    id: UUID
    codigo: str
    titulo: str
    descripcion: str
    tipo: str
    costo_clp: Decimal | None = None
    dias_estimados: int | None = None
    estado: str
    urgente: bool
    creado_por_id: UUID | None = None
    asignado_a_id: UUID
    creado_por: TicketUsuarioOutput | None = None
    asignado_a: TicketUsuarioOutput | None = None
    created_at: datetime
    updated_at: datetime
    finalizado_at: datetime | None = None
    historial: list[TicketHistorialOutput] = []


class MejorarImagenInput(BaseModel):
    imagen_base64: str = Field(min_length=10, max_length=15_000_000)
    categoria_nombre: str | None = None


class MejorarImagenOutput(BaseModel):
    imagen_base64: str
    peso_kb: float
    ancho: int
    alto: int
    formato: str = "JPEG"
    metodo: str
    mensaje: str | None = None


class DashboardCustomerRankItem(BaseModel):
    id: UUID
    name: str
    orders: int
    total: Decimal


class DashboardProductRankItem(BaseModel):
    id: UUID
    name: str
    units: int
    total: Decimal


class DashboardResumenOutput(BaseModel):
    ventas_totales: Decimal
    cantidad_pedidos: int
    unidades_vendidas: int
    ranking_clientes: list[DashboardCustomerRankItem]
    ranking_productos: list[DashboardProductRankItem]










