"""Crea tablas y secuencias para el módulo de Ticketera (tickets y ticket_historial).

Revision ID: 20261128_0043
Revises: 20261113_0042
Create Date: 2026-11-28
"""

from alembic import op
from app.core.config import get_settings

revision = "20261128_0043"
down_revision = "20261113_0042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    settings = get_settings()
    schema = settings.database_schema.strip('"')

    # 1. Secuencia para códigos secuenciales de ticket (TICK-001, TICK-002...)
    op.execute(f"CREATE SEQUENCE IF NOT EXISTS \"{schema}\".ticket_seq START 1;")

    # 2. Tabla principal de Tickets
    op.execute(
        f"""
        CREATE TABLE IF NOT EXISTS "{schema}".tickets (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            codigo VARCHAR(50) UNIQUE NOT NULL,
            titulo VARCHAR(200) NOT NULL,
            descripcion TEXT NOT NULL,
            tipo VARCHAR(20) NOT NULL,
            costo_clp NUMERIC(12, 0) NULL,
            dias_estimados INTEGER NULL,
            estado VARCHAR(30) NOT NULL DEFAULT 'ASIGNADO',
            urgente BOOLEAN NOT NULL DEFAULT false,
            creado_por_id UUID REFERENCES "{schema}".usuarios(id) ON DELETE SET NULL,
            asignado_a_id UUID NOT NULL REFERENCES "{schema}".usuarios(id) ON DELETE RESTRICT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            finalizado_at TIMESTAMPTZ NULL
        );
        """
    )

    # 3. Índices de consulta rápida
    op.execute(f"CREATE INDEX IF NOT EXISTS ix_tickets_estado ON \"{schema}\".tickets (estado);")
    op.execute(f"CREATE INDEX IF NOT EXISTS ix_tickets_tipo ON \"{schema}\".tickets (tipo);")
    op.execute(f"CREATE INDEX IF NOT EXISTS ix_tickets_asignado_a_id ON \"{schema}\".tickets (asignado_a_id);")
    op.execute(f"CREATE INDEX IF NOT EXISTS ix_tickets_created_at ON \"{schema}\".tickets (created_at DESC);")

    # 4. Tabla de auditoría e historial de cambios
    op.execute(
        f"""
        CREATE TABLE IF NOT EXISTS "{schema}".ticket_historial (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            ticket_id UUID NOT NULL REFERENCES "{schema}".tickets(id) ON DELETE CASCADE,
            usuario_id UUID REFERENCES "{schema}".usuarios(id) ON DELETE SET NULL,
            accion VARCHAR(50) NOT NULL,
            campo VARCHAR(50) NULL,
            valor_anterior TEXT NULL,
            valor_nuevo TEXT NULL,
            detalle TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )

    op.execute(f"CREATE INDEX IF NOT EXISTS ix_ticket_historial_ticket_id ON \"{schema}\".ticket_historial (ticket_id);")
    op.execute(f"CREATE INDEX IF NOT EXISTS ix_ticket_historial_created_at ON \"{schema}\".ticket_historial (created_at DESC);")


def downgrade() -> None:
    settings = get_settings()
    schema = settings.database_schema.strip('"')

    op.execute(f"DROP TABLE IF EXISTS \"{schema}\".ticket_historial CASCADE;")
    op.execute(f"DROP TABLE IF EXISTS \"{schema}\".tickets CASCADE;")
    op.execute(f"DROP SEQUENCE IF EXISTS \"{schema}\".ticket_seq CASCADE;")
