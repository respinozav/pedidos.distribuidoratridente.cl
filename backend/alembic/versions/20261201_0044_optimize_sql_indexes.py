"""Agrega índices SQL compuestos, parciales y de trigramas para acelerar consultas frecuentes.

Revision ID: 20261201_0044
Revises: 20261128_0043
Create Date: 2026-12-01
"""

from alembic import op
from app.core.config import get_settings

revision = "20261201_0044"
down_revision = "20261128_0043"
branch_labels = None
depends_on = None


def upgrade() -> None:
    settings = get_settings()
    schema = settings.database_schema.strip('"')

    # Índices B-Tree compuestos y parciales para catálogo, pedidos, créditos, clientes y ventas
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_productos_cat_activo_noelim ON "{schema}".productos (categoria_id, activo) WHERE eliminado_at IS NULL;'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_productos_activo_cantidad_noelim ON "{schema}".productos (activo, cantidad) WHERE eliminado_at IS NULL;'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_categorias_orden_nombre ON "{schema}".categorias (orden, nombre);'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_pedidos_created_at_desc ON "{schema}".pedidos (created_at DESC);'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_pedidos_estado_created_at ON "{schema}".pedidos (estado_id, created_at DESC);'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_pedidos_cliente_created_at ON "{schema}".pedidos (cliente_id, created_at DESC);'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_detalle_pedidos_producto_id ON "{schema}".detalle_pedidos (producto_id);'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_detalle_pedidos_pedido_producto ON "{schema}".detalle_pedidos (pedido_id, producto_id);'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_creditos_pagado_vencimiento ON "{schema}".creditos (pagado, fecha_vencimiento DESC);'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_ventas_vendedor_vendedor_created ON "{schema}".ventas_vendedor (vendedor_id, created_at DESC);'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_ventas_vendedor_created_at ON "{schema}".ventas_vendedor (created_at DESC);'
    )
    op.execute(
        f'CREATE INDEX IF NOT EXISTS ix_clientes_activo_noelim ON "{schema}".clientes (activo) WHERE eliminado_at IS NULL;'
    )

    # Extensión pg_trgm + índices GIN para búsquedas ILIKE '%texto%' (tolerante si no hay permisos de superusuario)
    op.execute(
        f"""
        DO $$
        BEGIN
            CREATE EXTENSION IF NOT EXISTS pg_trgm;
            CREATE INDEX IF NOT EXISTS ix_productos_nombre_trgm ON "{schema}".productos USING gin (LOWER(nombre) gin_trgm_ops);
            CREATE INDEX IF NOT EXISTS ix_productos_codigo_trgm ON "{schema}".productos USING gin (LOWER(codigo) gin_trgm_ops);
            CREATE INDEX IF NOT EXISTS ix_clientes_nombre_trgm ON "{schema}".clientes USING gin (LOWER(nombre) gin_trgm_ops);
            CREATE INDEX IF NOT EXISTS ix_clientes_alias_trgm ON "{schema}".clientes USING gin (LOWER(alias) gin_trgm_ops);
        EXCEPTION
            WHEN OTHERS THEN
                NULL;
        END
        $$;
        """
    )


def downgrade() -> None:
    settings = get_settings()
    schema = settings.database_schema.strip('"')

    for idx_name in [
        "ix_clientes_alias_trgm",
        "ix_clientes_nombre_trgm",
        "ix_productos_codigo_trgm",
        "ix_productos_nombre_trgm",
        "ix_clientes_activo_noelim",
        "ix_ventas_vendedor_created_at",
        "ix_ventas_vendedor_vendedor_created",
        "ix_creditos_pagado_vencimiento",
        "ix_detalle_pedidos_pedido_producto",
        "ix_detalle_pedidos_producto_id",
        "ix_pedidos_cliente_created_at",
        "ix_pedidos_estado_created_at",
        "ix_pedidos_created_at_desc",
        "ix_categorias_orden_nombre",
        "ix_productos_activo_cantidad_noelim",
        "ix_productos_cat_activo_noelim",
    ]:
        op.execute(f'DROP INDEX IF EXISTS "{schema}".{idx_name};')
