"""Crea tablas defontana_logs y tablas de Prospectos de Camila para QA y Produccion.

Revision ID: 20261209_0045
Revises: 20261201_0044
Create Date: 2026-12-09
"""

from alembic import op
from app.core.config import get_settings

revision = "20261209_0045"
down_revision = "20261201_0044"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = get_settings().database_schema.strip('"')

    op.execute(
        f"""
        CREATE TABLE IF NOT EXISTS "{schema}".defontana_logs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            pedido_id UUID REFERENCES "{schema}".pedidos(id) ON DELETE SET NULL,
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
        """
    )
    op.execute(f'CREATE INDEX IF NOT EXISTS ix_defontana_logs_pedido_id ON "{schema}".defontana_logs (pedido_id);')
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_defontana_logs_tipo_estado ON "{schema}".defontana_logs (tipo_operacion, estado);'
    )
    op.execute(f'CREATE INDEX IF NOT EXISTS ix_defontana_logs_created_at ON "{schema}".defontana_logs (created_at DESC);')

    op.execute(
        f"""
        CREATE TABLE IF NOT EXISTS "{schema}".configuracion_prospectos_camila (
            id INTEGER PRIMARY KEY,
            hora_envio TIME NOT NULL DEFAULT '09:00:00',
            dia_semana INTEGER NOT NULL DEFAULT 3,
            asunto_invitacion VARCHAR(255) NOT NULL,
            plantilla_invitacion TEXT NOT NULL,
            activo BOOLEAN NOT NULL DEFAULT true,
            actualizado_el TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )

    op.execute(
        f"""
        CREATE TABLE IF NOT EXISTS "{schema}".prospectos_camila_preferencias (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            correo VARCHAR(255) UNIQUE NOT NULL,
            unsubscribe_token VARCHAR(120) UNIQUE NOT NULL,
            no_recibir_mas BOOLEAN NOT NULL DEFAULT false,
            desuscrito_el TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_prospectos_camila_pref_correo ON "{schema}".prospectos_camila_preferencias (correo);'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_prospectos_camila_pref_token ON "{schema}".prospectos_camila_preferencias (unsubscribe_token);'
    )

    op.execute(
        f"""
        CREATE TABLE IF NOT EXISTS "{schema}".prospectos_camila_logs (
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
        """
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_prospectos_camila_logs_enviado_el ON "{schema}".prospectos_camila_logs (enviado_el DESC);'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_prospectos_camila_logs_destinatario ON "{schema}".prospectos_camila_logs (destinatario);'
    )


def downgrade() -> None:
    schema = get_settings().database_schema.strip('"')
    op.execute(f'DROP TABLE IF EXISTS "{schema}".prospectos_camila_logs CASCADE;')
    op.execute(f'DROP TABLE IF EXISTS "{schema}".prospectos_camila_preferencias CASCADE;')
    op.execute(f'DROP TABLE IF EXISTS "{schema}".configuracion_prospectos_camila CASCADE;')
    op.execute(f'DROP TABLE IF EXISTS "{schema}".defontana_logs CASCADE;')
