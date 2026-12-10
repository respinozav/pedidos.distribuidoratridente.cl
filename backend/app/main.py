import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.controllers.routes import router
from app.core.config import get_settings
from app.services.scheduler import cobranzas_scheduler_loop

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Asegurar que las tablas y columnas necesarias existan en la base de datos sin depender de migraciones manuales
    from app.core.database import engine
    from sqlalchemy import text
    import logging

    raw_schema = settings.database_schema.strip('"')
    schema = f'"{raw_schema}"'
    logger = logging.getLogger(__name__)

    # 1. BLOQUE PRIORITARIO E INDEPENDIENTE: Tablas y secuencias para el módulo de Ticketera
    try:
        with engine.begin() as conn:
            conn.execute(text(f"CREATE SEQUENCE IF NOT EXISTS {schema}.ticket_seq START 1;"))
            conn.execute(text(f"""
                CREATE TABLE IF NOT EXISTS {schema}.tickets (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    codigo VARCHAR(50) UNIQUE NOT NULL,
                    titulo VARCHAR(200) NOT NULL,
                    descripcion TEXT NOT NULL,
                    tipo VARCHAR(20) NOT NULL,
                    costo_clp NUMERIC(12, 0) NULL,
                    dias_estimados INTEGER NULL,
                    estado VARCHAR(30) NOT NULL DEFAULT 'ASIGNADO',
                    urgente BOOLEAN NOT NULL DEFAULT false,
                    creado_por_id UUID REFERENCES {schema}.usuarios(id) ON DELETE SET NULL,
                    asignado_a_id UUID NOT NULL REFERENCES {schema}.usuarios(id) ON DELETE RESTRICT,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    finalizado_at TIMESTAMPTZ NULL
                );
            """))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_tickets_estado ON {schema}.tickets (estado);"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_tickets_tipo ON {schema}.tickets (tipo);"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_tickets_asignado_a_id ON {schema}.tickets (asignado_a_id);"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_tickets_created_at ON {schema}.tickets (created_at DESC);"))
            try:
                conn.execute(text(f"ALTER TABLE {schema}.tickets ALTER COLUMN dias_estimados DROP DEFAULT;"))
            except Exception:
                pass

            # Tabla de historial y auditoría para tickets
            conn.execute(text(f"""
                CREATE TABLE IF NOT EXISTS {schema}.ticket_historial (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    ticket_id UUID NOT NULL REFERENCES {schema}.tickets(id) ON DELETE CASCADE,
                    usuario_id UUID REFERENCES {schema}.usuarios(id) ON DELETE SET NULL,
                    accion VARCHAR(50) NOT NULL,
                    campo VARCHAR(50) NULL,
                    valor_anterior TEXT NULL,
                    valor_nuevo TEXT NULL,
                    detalle TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
            """))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_ticket_historial_ticket_id ON {schema}.ticket_historial (ticket_id);"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_ticket_historial_created_at ON {schema}.ticket_historial (created_at DESC);"))
            logger.info("Auto-creación y verificación de tablas de Ticketera exitosa.")
    except Exception as e_tick:
        logger.error("Error auto-creando tablas de Ticketera: %s", e_tick)

    # 2. BLOQUE: Columnas auxiliares en usuarios y tablas de auditoría/logs
    try:
        with engine.begin() as conn:
            conn.execute(text(f"ALTER TABLE {schema}.usuarios ADD COLUMN IF NOT EXISTS recibe_camila_whatsapp BOOLEAN NOT NULL DEFAULT false;"))
            conn.execute(text(f"ALTER TABLE {schema}.usuarios ADD COLUMN IF NOT EXISTS recibe_camila_email BOOLEAN NOT NULL DEFAULT false;"))
            
            # Limpieza y seguridad crítica protegida: Eliminar usuarios clientes solo si no tienen dependencias
            try:
                with conn.begin_nested():
                    conn.execute(text(f"""
                        DELETE FROM {schema}.usuarios 
                        WHERE LOWER(correo) IN (
                            SELECT LOWER(correo) FROM {schema}.clientes WHERE correo IS NOT NULL
                        )
                        AND LOWER(correo) NOT IN ('roderick.espinoza@gmail.com', 'admin@correodistribuidoratridente.cl', 'pedidos.tridente2026@gmail.com');
                    """))
            except Exception:
                pass

            try:
                with conn.begin_nested():
                    conn.execute(text(f"""
                        DELETE FROM {schema}.usuarios 
                        WHERE LOWER(correo) IN ('andres.cortes.meza.98@gmail.com', 'almabyabbie@gmail.com');
                    """))
            except Exception:
                pass

            try:
                with conn.begin_nested():
                    conn.execute(text(f"""
                        UPDATE {schema}.usuarios 
                        SET recibe_pedido = false 
                        WHERE LOWER(correo) IN ('andres.cortes.meza.98@gmail.com', 'almabyabbie@gmail.com');
                    """))
            except Exception:
                pass

            try:
                with conn.begin_nested():
                    conn.execute(text(f"""
                        DO $$
                        BEGIN
                            IF EXISTS (SELECT FROM pg_tables WHERE schemaname = '{raw_schema}' AND tablename = 'ia_chat_mensajes') THEN
                                DELETE FROM {schema}.ia_chat_mensajes 
                                WHERE chat_id IN (
                                    SELECT id FROM {schema}.ia_chats 
                                    WHERE usuario_id NOT IN (SELECT id FROM {schema}.usuarios)
                                );
                            END IF;
                            IF EXISTS (SELECT FROM pg_tables WHERE schemaname = '{raw_schema}' AND tablename = 'ia_chats') THEN
                                DELETE FROM {schema}.ia_chats 
                                WHERE usuario_id NOT IN (SELECT id FROM {schema}.usuarios);
                            END IF;
                        END $$;
                    """))
            except Exception:
                pass

            conn.execute(text(f"""
                CREATE TABLE IF NOT EXISTS {schema}.camila_logs (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    razon_social VARCHAR(255) NOT NULL,
                    whatsapp VARCHAR(50),
                    correo VARCHAR(255),
                    conversacion TEXT,
                    resumen TEXT,
                    total_estimado NUMERIC(12, 2),
                    enviado_whatsapp BOOLEAN NOT NULL DEFAULT false,
                    enviado_email BOOLEAN NOT NULL DEFAULT false,
                    destinatarios_whatsapp TEXT,
                    destinatarios_email TEXT,
                    estado VARCHAR(50) NOT NULL DEFAULT 'COMPLETADA',
                    origen VARCHAR(100) NOT NULL DEFAULT 'WEB_CAMILA',
                    metadata_extra JSONB,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
            """))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_camila_logs_created_at ON {schema}.camila_logs (created_at DESC);"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_camila_logs_razon_social ON {schema}.camila_logs (razon_social);"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_camila_logs_whatsapp ON {schema}.camila_logs (whatsapp);"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_camila_logs_correo ON {schema}.camila_logs (correo);"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_camila_logs_estado ON {schema}.camila_logs (estado);"))
    except Exception as exc:
        logger.warning("No se pudo auto-aplicar columnas o logs de Camila: %s", exc)

    # 2b. BLOQUE: Tabla independiente de logs ERP Defontana
    try:
        with engine.begin() as conn:
            conn.execute(text(f"""
                CREATE TABLE IF NOT EXISTS {schema}.defontana_logs (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    pedido_id UUID REFERENCES {schema}.pedidos(id) ON DELETE SET NULL,
                    tipo_operacion VARCHAR(30) NOT NULL,
                    accion VARCHAR(60) NOT NULL,
                    referencia VARCHAR(255),
                    folio VARCHAR(120),
                    estado VARCHAR(30) NOT NULL,
                    mensaje TEXT,
                    error TEXT,
                    duracion_ms INTEGER,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    created_by UUID,
                    updated_by UUID
                );
            """))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_defontana_logs_pedido_id ON {schema}.defontana_logs (pedido_id);"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_defontana_logs_tipo_estado ON {schema}.defontana_logs (tipo_operacion, estado);"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_defontana_logs_created_at ON {schema}.defontana_logs (created_at DESC);"))
    except Exception as exc:
        logger.warning("No se pudo auto-crear tabla defontana_logs: %s", exc)

    # 3. BLOQUE: Imágenes en alta definición para la categoría DESECHABLES
    try:
        with engine.begin() as conn:
            from pathlib import Path
            import base64

            static_desechables = Path(__file__).resolve().parent / "static" / "images" / "desechables"
            if static_desechables.exists():
                product_map = {
                    "760": "bolsa_camiseta_blanca.jpg",
                    "761": "bolsa_camiseta_blanca.jpg",
                    "762": "bolsa_camiseta_blanca.jpg",
                    "763": "bolsa_camiseta_blanca.jpg",
                    "764": "bolsa_taco_transparente.jpg",
                    "765": "vaso_transparente_300cc.jpg",
                    "766": "vaso_transparente_500cc.jpg",
                    "767": "vaso_polipapel_blanco.jpg",
                    "768": "vaso_polipapel_diseno.jpg",
                    "769": "vaso_polipapel_kraft.jpg",
                    "770": "pinchos_bambu.jpg",
                    "771": "pinchos_bambu.jpg",
                    "772": "pinchos_bambu.jpg",
                    "773": "revolvedor_madera.jpg",
                    "774": "portacomidas_sin_division.jpg",
                    "775": "portacomidas_con_division.jpg",
                    "776": "contenedor_marmita.jpg",
                    "777": "contenedor_marmita.jpg",
                    "778": "contenedor_sandwich.jpg",
                }
                cache_imgs = {}
                for fn in set(product_map.values()):
                    img_file = static_desechables / fn
                    if img_file.exists():
                        cache_imgs[fn] = base64.b64encode(img_file.read_bytes()).decode("utf-8")

                for cod, fn in product_map.items():
                    b64_val = cache_imgs.get(fn)
                    if b64_val:
                        conn.execute(
                            text(f"UPDATE {schema}.productos SET imagen_url = :b64 WHERE codigo = :codigo"),
                            {"b64": b64_val, "codigo": cod}
                        )
    except Exception as exc:
        logger.warning("No se pudo actualizar imágenes de desechables: %s", exc)

    # 4. BLOQUE: Tablas de configuración, preferencias y logs para Prospectos de Camila
    try:
        with engine.begin() as conn:
            conn.execute(text(f"""
                CREATE TABLE IF NOT EXISTS {schema}.configuracion_prospectos_camila (
                    id INTEGER PRIMARY KEY,
                    hora_envio TIME NOT NULL DEFAULT '09:00:00',
                    dia_semana INTEGER NOT NULL DEFAULT 3,
                    asunto_invitacion VARCHAR(255) NOT NULL,
                    plantilla_invitacion TEXT NOT NULL,
                    activo BOOLEAN NOT NULL DEFAULT true,
                    actualizado_el TIMESTAMPTZ NOT NULL DEFAULT now()
                );
            """))

            conn.execute(text(f"""
                CREATE TABLE IF NOT EXISTS {schema}.prospectos_camila_preferencias (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    correo VARCHAR(255) UNIQUE NOT NULL,
                    unsubscribe_token VARCHAR(120) UNIQUE NOT NULL,
                    no_recibir_mas BOOLEAN NOT NULL DEFAULT false,
                    desuscrito_el TIMESTAMPTZ,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
            """))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_prospectos_camila_pref_correo ON {schema}.prospectos_camila_preferencias (correo);"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_prospectos_camila_pref_token ON {schema}.prospectos_camila_preferencias (unsubscribe_token);"))

            conn.execute(text(f"""
                CREATE TABLE IF NOT EXISTS {schema}.prospectos_camila_logs (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    camila_log_id UUID,
                    destinatario VARCHAR(255) NOT NULL,
                    razon_social VARCHAR(255),
                    asunto VARCHAR(255),
                    cuerpo_enviado TEXT NOT NULL,
                    estado VARCHAR(50) NOT NULL DEFAULT 'ENVIADO',
                    error TEXT,
                    enviado_el TIMESTAMPTZ NOT NULL DEFAULT now()
                );
            """))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_prospectos_camila_logs_enviado_el ON {schema}.prospectos_camila_logs (enviado_el DESC);"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_prospectos_camila_logs_destinatario ON {schema}.prospectos_camila_logs (destinatario);"))
    except Exception as exc:
        logger.warning("No se pudo auto-aplicar tablas de Prospectos de Camila: %s", exc)

    # Iniciar background task de cobranzas
    scheduler_task = asyncio.create_task(cobranzas_scheduler_loop())
    yield
    scheduler_task.cancel()
    try:
        await scheduler_task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Sistema de Pedidos Distribuidora Tridente API",
    version="0.1.0",
    openapi_url="/api/openapi.json",
    docs_url="/api/docs",
    lifespan=lifespan,
)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[*settings.cors_origin_list, "http://localhost:5173", "http://localhost:5174", "http://localhost:5175", "http://localhost:5176", "http://127.0.0.1:5173", "http://127.0.0.1:5174", "http://127.0.0.1:5175", "http://127.0.0.1:5176"],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


@app.get("/api/health", tags=["Sistema"])
async def health_check() -> dict[str, str]:
    return {"status": "ok"}