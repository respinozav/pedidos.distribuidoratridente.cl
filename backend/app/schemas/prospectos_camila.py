from datetime import datetime, time
from typing import Optional, Union
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

DEFAULT_ASUNTO_PROSPECTO = "¡Te invitamos a ser cliente de Distribuidora Tridente!"
DEFAULT_PLANTILLA_PROSPECTO = (
    "Hola {{nombre}},\n\n"
    "Gracias por conversar con Camila, nuestra asistente virtual en Distribuidora Tridente. "
    "Queremos invitarte formalmente a formar parte de nuestra cartera de clientes para acceder a "
    "precios mayoristas, despacho directo y atención personalizada.\n\n"
    "Si deseas activar tu cuenta o realizar tu primer pedido, responde este correo o escríbenos por WhatsApp. "
    "¡Estaremos encantados de atenderte!"
)


class ConfiguracionProspectosCamilaUpdate(BaseModel):
    hora_envio: Optional[Union[time, str]] = None
    dia_semana: Optional[int] = Field(default=None, ge=0, le=6)
    asunto_invitacion: Optional[str] = None
    plantilla_invitacion: Optional[str] = None
    activo: Optional[bool] = None


class ConfiguracionProspectosCamilaResponse(BaseModel):
    id: int
    hora_envio: Union[time, str]
    dia_semana: int = 3
    asunto_invitacion: str = DEFAULT_ASUNTO_PROSPECTO
    plantilla_invitacion: str = DEFAULT_PLANTILLA_PROSPECTO
    activo: bool = True
    actualizado_el: datetime

    @field_validator("hora_envio", mode="before")
    @classmethod
    def serialize_hora(cls, v: Union[time, str]) -> str:
        if isinstance(v, time):
            return v.strftime("%H:%M:%S")
        return str(v)

    model_config = ConfigDict(from_attributes=True)


class ProspectoCamilaItem(BaseModel):
    camila_log_id: UUID
    razon_social: str
    correo: Optional[str] = None
    whatsapp: Optional[str] = None
    resumen: Optional[str] = None
    estado_camila: str
    captado_el: datetime
    ya_es_cliente: bool = False
    no_recibir_mas: bool = False
    desuscrito_el: Optional[datetime] = None
    unsubscribe_token: Optional[str] = None
    total_envios: int = 0
    ultimo_envio_el: Optional[datetime] = None


class ProspectoCamilaResumen(BaseModel):
    total_prospectos: int
    con_correo: int
    elegibles: int
    desuscritos: int
    ya_clientes: int


class ProspectoCamilaPage(BaseModel):
    items: list[ProspectoCamilaItem]
    total: int
    page: int
    page_size: int
    resumen: ProspectoCamilaResumen


class ProspectoPreferenciaUpdate(BaseModel):
    correo: str
    no_recibir_mas: bool


class LogCorreoProspectoResponse(BaseModel):
    id: UUID
    camila_log_id: Optional[UUID] = None
    destinatario: str
    razon_social: Optional[str] = None
    asunto: Optional[str] = None
    cuerpo_enviado: str
    estado: str
    error: Optional[str] = None
    enviado_el: datetime

    model_config = ConfigDict(from_attributes=True)
