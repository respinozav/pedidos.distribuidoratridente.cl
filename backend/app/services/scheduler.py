"""
Background worker para ejecutar la evaluación de cobranzas en FastAPI de forma continua.
Verifica cada 60 segundos si la hora actual de Chile (America/Santiago) coincide con la 'hora_envio'
configurada en configuracion_avisos, y si aún no se ha ejecutado hoy, despacha los correos.
"""

import asyncio
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.entities import ConfiguracionAvisos, ConfiguracionProspectosCamila
from app.services.cart_service import CartService
from app.services.cobranzas import procesar_avisos_cobranza_smtp
from app.services.prospectos_camila import get_or_create_prospectos_config, procesar_correos_prospectos_camila
from app.services.stock_notifications import procesar_avisos_stock_disponible

logger = logging.getLogger(__name__)
CHILE_TZ = ZoneInfo("America/Santiago")

_ultimo_dia_ejecutado: str | None = None
_ultimo_dia_prospectos_ejecutado: str | None = None


async def cobranzas_scheduler_loop() -> None:
    global _ultimo_dia_ejecutado, _ultimo_dia_prospectos_ejecutado
    logger.info("Iniciando background scheduler de cobranzas...")

    while True:
        try:
            ahora = datetime.now(CHILE_TZ)
            hoy_str = ahora.strftime("%Y-%m-%d")

            # Solo verificamos si no se ha ejecutado hoy en esta fecha
            if _ultimo_dia_ejecutado != hoy_str:
                with SessionLocal() as db:
                    config = db.scalar(select(ConfiguracionAvisos).filter(ConfiguracionAvisos.id == 1))
                    if config and config.activo:
                        hora_cfg = config.hora_envio  # datetime.time
                        # Comparar si la hora y minuto coinciden o ya pasaron hoy
                        if (ahora.hour, ahora.minute) >= (hora_cfg.hour, hora_cfg.minute):
                            logger.info(
                                "Disparando job diario de cobranzas para la fecha %s (hora actual: %s, hora programada: %s)",
                                hoy_str,
                                ahora.strftime("%H:%M:%S"),
                                hora_cfg.strftime("%H:%M:%S"),
                            )
                            resultado = procesar_avisos_cobranza_smtp(db)
                            logger.info("Resultado job de cobranzas: %s", resultado)
                            _ultimo_dia_ejecutado = hoy_str

            # Job semanal de invitaciones por correo a Prospectos de Camila (por defecto todos los jueves)
            if _ultimo_dia_prospectos_ejecutado != hoy_str:
                with SessionLocal() as db:
                    prospecto_cfg = get_or_create_prospectos_config(db)
                    if prospecto_cfg and prospecto_cfg.activo:
                        dia_cfg = int(prospecto_cfg.dia_semana if prospecto_cfg.dia_semana is not None else 3)
                        hora_p = prospecto_cfg.hora_envio
                        if ahora.weekday() == dia_cfg and (ahora.hour, ahora.minute) >= (hora_p.hour, hora_p.minute):
                            logger.info(
                                "Disparando job semanal de Prospectos de Camila para %s (día=%s, hora programada=%s)",
                                hoy_str,
                                dia_cfg,
                                hora_p.strftime("%H:%M:%S"),
                            )
                            res_p = procesar_correos_prospectos_camila(db)
                            logger.info("Resultado job Prospectos de Camila: %s", res_p)
                            _ultimo_dia_prospectos_ejecutado = hoy_str

            # Verificación periódica de carritos de compra inactivos
            with SessionLocal() as db:
                carritos_expirados = CartService.expire_inactive_carts(db)
                if carritos_expirados > 0:
                    logger.info("Job de Carrito: Se eliminaron %s carritos inactivos y se devolvió su stock.", carritos_expirados)

            # Verificación periódica de avisos de reposición de stock (cuando producto.cantidad > 1)
            with SessionLocal() as db:
                avisos_notificados = procesar_avisos_stock_disponible(db)
                if avisos_notificados > 0:
                    logger.info("Job de Avisos de Stock: Se notificaron %s solicitudes de clientes.", avisos_notificados)

        except asyncio.CancelledError:
            logger.info("Scheduler de cobranzas cancelado.")
            break
        except Exception as e:
            logger.error("Error en el ciclo del scheduler de cobranzas: %s", e)

        # Esperar 60 segundos antes de la siguiente verificación
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            break
