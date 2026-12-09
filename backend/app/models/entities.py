import enum
import uuid
from datetime import datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, Integer, Numeric, String, Text, Time, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class AuditMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)


class Rol(AuditMixin, Base):
    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nombre: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    usuarios: Mapped[list["Usuario"]] = relationship(back_populates="rol")


class Estado(AuditMixin, Base):
    __tablename__ = "estados"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nombre: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    pedidos: Mapped[list["Pedido"]] = relationship(back_populates="estado")


class Usuario(AuditMixin, Base):
    __tablename__ = "usuarios"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nombre: Mapped[str] = mapped_column(String(150))
    correo: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    rol_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id"), index=True)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    celular: Mapped[str | None] = mapped_column(String(30), nullable=True)
    recibe_pedido: Mapped[bool] = mapped_column(Boolean, default=False)
    recibe_camila_whatsapp: Mapped[bool] = mapped_column(Boolean, default=False)
    recibe_camila_email: Mapped[bool] = mapped_column(Boolean, default=False)
    rol: Mapped[Rol] = relationship(back_populates="usuarios")


class Categoria(AuditMixin, Base):
    __tablename__ = "categorias"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nombre: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    orden: Mapped[int] = mapped_column(Integer, default=0)
    usa_porcentaje_cliente: Mapped[bool] = mapped_column(Boolean, default=True)
    porcentaje: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    comision_porcentaje: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"), server_default="0.00")
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    en_catalogo_publico: Mapped[bool] = mapped_column(Boolean, default=True)
    eliminado_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    productos: Mapped[list["Producto"]] = relationship(back_populates="categoria")


class Producto(AuditMixin, Base):
    __tablename__ = "productos"
    __table_args__ = (Index("ix_productos_nombre_activo", "nombre", "activo"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    categoria_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categorias.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    nombre: Mapped[str] = mapped_column(String(180), index=True)
    precio: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    cantidad: Mapped[int] = mapped_column(default=0)
    imagen_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    afecto: Mapped[bool] = mapped_column(Boolean, default=False)
    tiene_caja: Mapped[bool] = mapped_column(Boolean, default=False)
    cantidad_caja: Mapped[int | None] = mapped_column(Integer, nullable=True)
    precio_caja: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    notificar_stock: Mapped[bool] = mapped_column(Boolean, default=False)
    stock_notificacion: Mapped[int | None] = mapped_column(Integer, nullable=True)
    eliminado_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    categoria: Mapped[Categoria] = relationship(back_populates="productos")


class Cliente(AuditMixin, Base):
    __tablename__ = "clientes"
    __table_args__ = (
        Index("ix_clientes_nombre_activo", "nombre", "activo"),
        Index("ix_clientes_alias", "alias"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rut: Mapped[str | None] = mapped_column(String(20), index=True, nullable=True)
    nombre: Mapped[str | None] = mapped_column(String(180), nullable=True)
    alias: Mapped[str | None] = mapped_column(String(180), nullable=True, index=True)
    celular: Mapped[str | None] = mapped_column(String(30), unique=True, index=True, nullable=True)
    correo: Mapped[str | None] = mapped_column(String(255), unique=True, index=True, nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    porcentaje: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    dias_credito: Mapped[int] = mapped_column(Integer, default=0)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    eliminado_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    vendedor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True, index=True)
    vendedor: Mapped["Usuario | None"] = relationship(foreign_keys=[vendedor_id])
    direcciones: Mapped[list["Direccion"]] = relationship(back_populates="cliente")
    pedidos: Mapped[list["Pedido"]] = relationship(back_populates="cliente")
    creditos: Mapped[list["Credito"]] = relationship(back_populates="cliente")
    carrito_compra: Mapped["CarritoCompra | None"] = relationship(back_populates="cliente", uselist=False, cascade="all, delete-orphan")


class Direccion(AuditMixin, Base):
    __tablename__ = "direcciones"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clientes.id"), index=True)
    direccion: Mapped[str] = mapped_column(Text)
    comuna: Mapped[str | None] = mapped_column(String(100), nullable=True)
    principal: Mapped[bool] = mapped_column(Boolean, default=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    cliente: Mapped[Cliente] = relationship(back_populates="direcciones")


class Pedido(AuditMixin, Base):
    __tablename__ = "pedidos"
    __table_args__ = (Index("ix_pedidos_cliente_estado", "cliente_id", "estado_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clientes.id"), index=True)
    direccion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("direcciones.id"))
    estado_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("estados.id"), index=True)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    folio_defontana: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    folio_defontana_afecto: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    defontana_sincronizado: Mapped[bool] = mapped_column(Boolean, default=False)
    defontana_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    vendedor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True, index=True)
    cliente: Mapped[Cliente] = relationship(back_populates="pedidos")
    vendedor: Mapped["Usuario | None"] = relationship(foreign_keys=[vendedor_id])
    direccion: Mapped[Direccion] = relationship()
    estado: Mapped[Estado] = relationship(back_populates="pedidos")
    detalles: Mapped[list["DetallePedido"]] = relationship(back_populates="pedido", cascade="all, delete-orphan")
    credito: Mapped["Credito | None"] = relationship(back_populates="pedido", uselist=False)
    notificaciones_logs: Mapped[list["PedidoNotificacionLog"]] = relationship(
        back_populates="pedido", cascade="all, delete-orphan", order_by="PedidoNotificacionLog.created_at.desc()"
    )
    venta_vendedor: Mapped["VentaVendedor | None"] = relationship(back_populates="pedido", uselist=False, cascade="all, delete-orphan")


class Credito(AuditMixin, Base):
    __tablename__ = "creditos"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clientes.id"), index=True)
    pedido_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pedidos.id"), unique=True, index=True)
    dias_credito: Mapped[int] = mapped_column()
    fecha_entrega: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_vencimiento: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    pagado: Mapped[bool] = mapped_column(Boolean, default=False)
    fecha_pago: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cliente: Mapped[Cliente] = relationship(back_populates="creditos")
    pedido: Mapped[Pedido] = relationship(back_populates="credito")


class DetallePedido(AuditMixin, Base):
    __tablename__ = "detalle_pedidos"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pedido_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pedidos.id"), index=True)
    producto_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("productos.id"))
    codigo_producto: Mapped[str] = mapped_column(String(50))
    nombre_producto: Mapped[str] = mapped_column(String(180))
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    cantidad: Mapped[int] = mapped_column()
    tipo_empaque: Mapped[str] = mapped_column(String(20), default="unidad")
    cantidad_caja: Mapped[int | None] = mapped_column(Integer, nullable=True)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    pedido: Mapped[Pedido] = relationship(back_populates="detalles")
    producto: Mapped["Producto | None"] = relationship()

    @property
    def afecto(self) -> bool:
        return bool(self.producto.afecto) if self.producto is not None else False



class PedidoNotificacionLog(AuditMixin, Base):
    __tablename__ = "pedido_notificacion_logs"
    __table_args__ = (
        Index("ix_pedido_notificacion_logs_pedido_id", "pedido_id"),
        Index("ix_pedido_notificacion_logs_canal_estado", "canal", "estado"),
        Index("ix_pedido_notificacion_logs_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pedido_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pedidos.id", ondelete="CASCADE"), nullable=True, index=True
    )
    canal: Mapped[str] = mapped_column(String(30))  # "WHATSAPP", "EMAIL_ADMIN", "EMAIL_CLIENTE", "SISTEMA"
    tipo: Mapped[str] = mapped_column(String(50))  # "NUEVO_PEDIDO", "REINTENTO", "CAMBIO_ESTADO"
    destinatario: Mapped[str] = mapped_column(String(255))
    estado: Mapped[str] = mapped_column(String(30))  # "ENVIADO", "FALLIDO", "OMITIDO"
    mensaje: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    duracion_ms: Mapped[int | None] = mapped_column(nullable=True)
    pedido: Mapped[Pedido | None] = relationship(back_populates="notificaciones_logs")


class Publicidad(AuditMixin, Base):
    __tablename__ = "publicidades"
    __table_args__ = (
        Index("ix_publicidades_orden", "orden"),
        Index("ix_publicidades_producto_id", "producto_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    producto_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("productos.id", ondelete="SET NULL"), nullable=True, index=True
    )
    titulo: Mapped[str] = mapped_column(String(200))
    subtitulo: Mapped[str | None] = mapped_column(Text, nullable=True)
    etiqueta_1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    etiqueta_roja: Mapped[str] = mapped_column(String(50), default="OFERTA")
    texto_boton: Mapped[str] = mapped_column(String(80), default="Aprovechar Beneficio →")
    color_fondo: Mapped[str] = mapped_column(String(60), default="#082620")
    orden: Mapped[int] = mapped_column(Integer, default=0)

    producto: Mapped[Producto | None] = relationship("Producto")


class SesionLog(Base):
    __tablename__ = "sesion_logs"
    __table_args__ = (
        Index("ix_sesion_logs_tipo_usuario_estado", "tipo_usuario", "estado"),
        Index("ix_sesion_logs_correo", "correo"),
        Index("ix_sesion_logs_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tipo_usuario: Mapped[str] = mapped_column(String(30))  # "ADMINISTRADOR", "CLIENTE"
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True, index=True
    )
    cliente_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("clientes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    correo: Mapped[str] = mapped_column(String(255), index=True)
    nombre: Mapped[str | None] = mapped_column(String(255), nullable=True)
    estado: Mapped[str] = mapped_column(String(30))  # "EXITOSO", "FALLIDO"
    mensaje: Mapped[str | None] = mapped_column(String(255), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(100), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    usuario: Mapped[Usuario | None] = relationship("Usuario")
    cliente: Mapped[Cliente | None] = relationship("Cliente")


class ConfiguracionAvisos(Base):
    __tablename__ = "configuracion_avisos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hora_envio: Mapped[time] = mapped_column(Time, default=time(9, 0, 0))
    asunto_recordatorio: Mapped[str] = mapped_column(String(255))
    plantilla_recordatorio: Mapped[str] = mapped_column(Text)
    asunto_aviso: Mapped[str] = mapped_column(String(255))
    plantilla_aviso: Mapped[str] = mapped_column(Text)
    asunto_vencido: Mapped[str | None] = mapped_column(String(255), nullable=True)
    plantilla_vencido: Mapped[str | None] = mapped_column(Text, nullable=True)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    actualizado_el: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LogCorreo(Base):
    __tablename__ = "log_correos"
    __table_args__ = (
        Index("ix_log_correos_enviado_el", "enviado_el"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    credito_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    cliente_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    destinatario: Mapped[str] = mapped_column(String(255))
    tipo: Mapped[str] = mapped_column(String(50))
    asunto: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cuerpo_enviado: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(50), default="ENVIADO")
    net_request_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    enviado_el: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ConfiguracionProspectosCamila(Base):
    __tablename__ = "configuracion_prospectos_camila"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hora_envio: Mapped[time] = mapped_column(Time, default=time(9, 0, 0))
    dia_semana: Mapped[int] = mapped_column(Integer, default=3)  # 0=Lunes ... 3=Jueves ... 6=Domingo
    asunto_invitacion: Mapped[str] = mapped_column(String(255))
    plantilla_invitacion: Mapped[str] = mapped_column(Text)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    actualizado_el: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProspectoCamilaPreferencia(Base):
    __tablename__ = "prospectos_camila_preferencias"
    __table_args__ = (
        Index("ix_prospectos_camila_pref_correo", "correo"),
        Index("ix_prospectos_camila_pref_token", "unsubscribe_token"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    correo: Mapped[str] = mapped_column(String(255), unique=True)
    unsubscribe_token: Mapped[str] = mapped_column(String(120), unique=True)
    no_recibir_mas: Mapped[bool] = mapped_column(Boolean, default=False)
    desuscrito_el: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class LogCorreoProspecto(Base):
    __tablename__ = "prospectos_camila_logs"
    __table_args__ = (
        Index("ix_prospectos_camila_logs_enviado_el", "enviado_el"),
        Index("ix_prospectos_camila_logs_destinatario", "destinatario"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    camila_log_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    destinatario: Mapped[str] = mapped_column(String(255))
    razon_social: Mapped[str | None] = mapped_column(String(255), nullable=True)
    asunto: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cuerpo_enviado: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(50), default="ENVIADO")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    enviado_el: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CarritoCompra(Base):
    __tablename__ = "carritos_compras"
    __table_args__ = (
        Index("ix_carritos_compras_cliente_id", "cliente_id"),
        Index("ix_carritos_compras_updated_at", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cliente_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clientes.id", ondelete="CASCADE"), unique=True, index=True
    )
    direccion_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("direcciones.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    cliente: Mapped[Cliente] = relationship(back_populates="carrito_compra")
    direccion: Mapped[Direccion | None] = relationship()
    items: Mapped[list["CarritoCompraItem"]] = relationship(
        back_populates="carrito", cascade="all, delete-orphan", order_by="CarritoCompraItem.created_at.asc()"
    )


class CarritoCompraItem(Base):
    __tablename__ = "carritos_compras_items"
    __table_args__ = (
        Index("ix_carritos_compras_items_carrito_id", "carrito_id"),
        Index("ix_carritos_compras_items_producto_id", "producto_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    carrito_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("carritos_compras.id", ondelete="CASCADE"), index=True
    )
    producto_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("productos.id", ondelete="RESTRICT"), index=True
    )
    cantidad: Mapped[int] = mapped_column(Integer)
    tipo_empaque: Mapped[str] = mapped_column(String(20), default="unidad")
    cantidad_caja: Mapped[int | None] = mapped_column(Integer, nullable=True)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    carrito: Mapped[CarritoCompra] = relationship(back_populates="items")
    producto: Mapped[Producto] = relationship()


class VentaVendedor(Base):
    __tablename__ = "ventas_vendedor"
    __table_args__ = (
        Index("ix_ventas_vendedor_vendedor_id", "vendedor_id"),
        Index("ix_ventas_vendedor_cliente_id", "cliente_id"),
        Index("ix_ventas_vendedor_pedido_id", "pedido_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuarios.id"), index=True)
    pedido_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pedidos.id"), unique=True, index=True)
    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clientes.id"), index=True)
    total_venta: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    comision_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    vendedor: Mapped["Usuario"] = relationship(foreign_keys=[vendedor_id])
    pedido: Mapped["Pedido"] = relationship(back_populates="venta_vendedor")
    cliente: Mapped[Cliente] = relationship()
    detalles: Mapped[list["DetalleVentaVendedor"]] = relationship(
        back_populates="venta_vendedor", cascade="all, delete-orphan"
    )


class DetalleVentaVendedor(Base):
    __tablename__ = "detalles_ventas_vendedor"
    __table_args__ = (
        Index("ix_detalles_ventas_vendedor_venta_id", "venta_vendedor_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    venta_vendedor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ventas_vendedor.id", ondelete="CASCADE"), index=True
    )
    producto_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("productos.id"), nullable=True)
    categoria_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categorias.id"), nullable=True)
    nombre_producto: Mapped[str] = mapped_column(String(180))
    nombre_categoria: Mapped[str | None] = mapped_column(String(120), nullable=True)
    cantidad: Mapped[int] = mapped_column(Integer, default=1)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    comision_porcentaje: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"))
    comision_monto: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    venta_vendedor: Mapped[VentaVendedor] = relationship(back_populates="detalles")
    producto: Mapped[Producto | None] = relationship()
    categoria: Mapped[Categoria | None] = relationship()


class AvisoStockCliente(Base):
    __tablename__ = "avisos_stock_cliente"
    __table_args__ = (
        Index("ix_avisos_stock_cliente_producto_estado", "producto_id", "estado"),
        Index("ix_avisos_stock_cliente_cliente_id", "cliente_id"),
        Index("ix_avisos_stock_cliente_estado", "estado"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cliente_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clientes.id", ondelete="CASCADE"), index=True
    )
    producto_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("productos.id", ondelete="CASCADE"), index=True
    )
    correo: Mapped[str] = mapped_column(String(255))
    estado: Mapped[str] = mapped_column(String(30), default="PENDIENTE")
    notificado_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    cliente: Mapped[Cliente] = relationship()
    producto: Mapped[Producto] = relationship()


class IAChat(Base):
    __tablename__ = "ia_chats"
    __table_args__ = (
        Index("ix_ia_chats_usuario_updated", "usuario_id", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    titulo: Mapped[str] = mapped_column(String(255), default="Nueva conversación")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    usuario: Mapped[Usuario] = relationship()
    mensajes: Mapped[list["IAMensaje"]] = relationship(
        back_populates="chat", cascade="all, delete-orphan", order_by="IAMensaje.created_at.asc()"
    )


class IAMensaje(Base):
    __tablename__ = "ia_mensajes"
    __table_args__ = (
        Index("ix_ia_mensajes_chat_created", "chat_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    chat_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ia_chats.id", ondelete="CASCADE"), index=True
    )
    rol: Mapped[str] = mapped_column(String(20))
    contenido: Mapped[str] = mapped_column(Text)
    datos_estructurados: Mapped[Any] = mapped_column(JSONB, nullable=True)
    herramientas_usadas: Mapped[Any] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    chat: Mapped[IAChat] = relationship(back_populates="mensajes")


class CotizacionCliente(Base):
    __tablename__ = "cotizaciones_clientes"
    __table_args__ = (
        Index("idx_cotizaciones_clientes_rut", "cliente_rut"),
        Index("idx_cotizaciones_clientes_folio", "folio"),
        Index("idx_cotizaciones_clientes_fecha", "fecha_emision"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    folio: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    cliente_razon_social: Mapped[str] = mapped_column(String(255))
    cliente_rut: Mapped[str] = mapped_column(String(20), index=True)
    cliente_telefono: Mapped[str] = mapped_column(String(50))
    cliente_correo: Mapped[str] = mapped_column(String(255))
    cliente_direccion: Mapped[str] = mapped_column(Text)
    cliente_comuna: Mapped[str | None] = mapped_column(String(100), default="", nullable=True)
    cliente_observaciones: Mapped[str | None] = mapped_column(Text, default="", nullable=True)
    fecha_emision: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    fecha_vencimiento: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    subtotal_neto: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal(0))
    subtotal_exento: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal(0))
    iva: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal(0))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    total_items: Mapped[int] = mapped_column(Integer, default=0)
    total_unidades: Mapped[int] = mapped_column(Integer, default=0)
    productos: Mapped[Any] = mapped_column(JSONB, default=list)
    estado: Mapped[str] = mapped_column(String(50), default="emitida")
    ip_origen: Mapped[str | None] = mapped_column(String(50), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    items: Mapped[list["CotizacionProducto"]] = relationship(
        back_populates="cotizacion", cascade="all, delete-orphan", order_by="CotizacionProducto.created_at.asc()"
    )
    usuario: Mapped[Usuario | None] = relationship()


class CotizacionProducto(Base):
    __tablename__ = "cotizaciones_productos"
    __table_args__ = (
        Index("idx_cotizaciones_productos_cot_id", "cotizacion_id"),
        Index("idx_cotizaciones_productos_rut", "cliente_rut"),
        Index("idx_cotizaciones_productos_fecha", "fecha_cotizacion"),
        Index("idx_cotizaciones_productos_sku", "codigo_sku"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cotizacion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cotizaciones_clientes.id", ondelete="CASCADE"), index=True
    )
    cotizacion_folio: Mapped[str] = mapped_column(String(50), index=True)
    cliente_rut: Mapped[str] = mapped_column(String(20), index=True)
    cliente_razon_social: Mapped[str] = mapped_column(String(255))
    producto_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    codigo_sku: Mapped[str | None] = mapped_column(String(50), nullable=True)
    nombre_producto: Mapped[str] = mapped_column(String(255))
    tipo_empaque: Mapped[str] = mapped_column(String(50), default="unidad")
    cantidad_caja: Mapped[int | None] = mapped_column(Integer, nullable=True)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    cantidad: Mapped[int] = mapped_column(Integer, default=1)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    afecto_iva: Mapped[bool] = mapped_column(Boolean, default=True)
    fecha_cotizacion: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    cotizacion: Mapped[CotizacionCliente] = relationship(back_populates="items")


class CamilaLog(Base):
    __tablename__ = "camila_logs"
    __table_args__ = (
        Index("ix_camila_logs_created_at", "created_at"),
        Index("ix_camila_logs_razon_social", "razon_social"),
        Index("ix_camila_logs_whatsapp", "whatsapp"),
        Index("ix_camila_logs_correo", "correo"),
        Index("ix_camila_logs_estado", "estado"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    razon_social: Mapped[str] = mapped_column(String(255), nullable=False)
    whatsapp: Mapped[str | None] = mapped_column(String(50), nullable=True)
    correo: Mapped[str | None] = mapped_column(String(255), nullable=True)
    conversacion: Mapped[str | None] = mapped_column(Text, nullable=True)
    resumen: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_estimado: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    enviado_whatsapp: Mapped[bool] = mapped_column(Boolean, default=False)
    enviado_email: Mapped[bool] = mapped_column(Boolean, default=False)
    destinatarios_whatsapp: Mapped[str | None] = mapped_column(Text, nullable=True)
    destinatarios_email: Mapped[str | None] = mapped_column(Text, nullable=True)
    estado: Mapped[str] = mapped_column(String(50), default="COMPLETADA")
    origen: Mapped[str] = mapped_column(String(100), default="WEB_CAMILA")
    metadata_extra: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (
        Index("ix_tickets_estado", "estado"),
        Index("ix_tickets_tipo", "tipo"),
        Index("ix_tickets_asignado_a_id", "asignado_a_id"),
        Index("ix_tickets_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    codigo: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    titulo: Mapped[str] = mapped_column(String(200), nullable=False)
    descripcion: Mapped[str] = mapped_column(Text, nullable=False)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)  # 'BUG' | 'MEJORA'
    costo_clp: Mapped[Decimal | None] = mapped_column(Numeric(12, 0), nullable=True)
    dias_estimados: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estado: Mapped[str] = mapped_column(String(30), default="ASIGNADO", nullable=False)  # 'ASIGNADO' | 'PRUEBAS_QA' | 'FINALIZADO'
    urgente: Mapped[bool] = mapped_column(Boolean, default=False)
    creado_por_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    asignado_a_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    finalizado_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    creado_por: Mapped[Usuario | None] = relationship("Usuario", foreign_keys=[creado_por_id])
    asignado_a: Mapped[Usuario] = relationship("Usuario", foreign_keys=[asignado_a_id])
    historial: Mapped[list["TicketHistorial"]] = relationship(
        "TicketHistorial",
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="TicketHistorial.created_at.desc()",
    )


class TicketHistorial(Base):
    __tablename__ = "ticket_historial"
    __table_args__ = (
        Index("ix_ticket_historial_ticket_id", "ticket_id"),
        Index("ix_ticket_historial_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ticket_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False)
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    accion: Mapped[str] = mapped_column(String(50), nullable=False)
    campo: Mapped[str | None] = mapped_column(String(50), nullable=True)
    valor_anterior: Mapped[str | None] = mapped_column(Text, nullable=True)
    valor_nuevo: Mapped[str | None] = mapped_column(Text, nullable=True)
    detalle: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    ticket: Mapped["Ticket"] = relationship("Ticket", back_populates="historial")
    usuario: Mapped[Usuario | None] = relationship("Usuario", foreign_keys=[usuario_id])


class DefontanaLog(AuditMixin, Base):
    __tablename__ = "defontana_logs"
    __table_args__ = (
        Index("ix_defontana_logs_pedido_id", "pedido_id"),
        Index("ix_defontana_logs_tipo_estado", "tipo_operacion", "estado"),
        Index("ix_defontana_logs_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pedido_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pedidos.id", ondelete="SET NULL"), nullable=True
    )
    tipo_operacion: Mapped[str] = mapped_column(String(30))  # "PEDIDO", "PRODUCTO", "CLIENTE"
    accion: Mapped[str] = mapped_column(String(60))  # "SINCRONIZAR_PEDIDO", "ACTUALIZAR_PEDIDO", "CREAR_PRODUCTO", etc.
    referencia: Mapped[str | None] = mapped_column(String(255), nullable=True)
    folio: Mapped[str | None] = mapped_column(String(120), nullable=True)
    estado: Mapped[str] = mapped_column(String(30))  # "EXITOSO", "FALLIDO"
    mensaje: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    duracion_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)






