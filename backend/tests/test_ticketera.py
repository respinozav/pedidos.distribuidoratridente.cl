import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from decimal import Decimal
from uuid import uuid4
from sqlalchemy import text
from app.core.database import SessionLocal, engine
from app.core.config import get_settings
from app.models.entities import Rol, Ticket, Usuario
from app.schemas.dto import TicketCreateInput, TicketUpdateEstadoInput, TicketUpdateInput
from app.controllers.routes import (
    crear_ticket,
    editar_ticket,
    listar_administradores_tickets,
    listar_mis_tickets,
    listar_historial_tickets,
    listar_historial_cambios_ticket,
    obtener_ticket_por_id,
    actualizar_estado_ticket,
)
from app.services.ticket_notifications import _build_ticket_email_content


def ensure_tickets_table():
    schema = get_settings().database_schema
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SEQUENCE IF NOT EXISTS {schema}.ticket_seq START 1;"))
        conn.execute(
            text(
                f"""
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
            """
            )
        )
        conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_tickets_estado ON {schema}.tickets (estado);"))
        conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_tickets_tipo ON {schema}.tickets (tipo);"))
        conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_tickets_asignado_a_id ON {schema}.tickets (asignado_a_id);"))
        conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_tickets_created_at ON {schema}.tickets (created_at DESC);"))
        try:
            conn.execute(text(f"ALTER TABLE {schema}.tickets ALTER COLUMN dias_estimados DROP DEFAULT;"))
        except Exception:
            pass
        conn.execute(
            text(
                f"""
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
            """
            )
        )
        conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_ticket_historial_ticket_id ON {schema}.ticket_historial (ticket_id);"))
        conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_ticket_historial_created_at ON {schema}.ticket_historial (created_at DESC);"))


def test_ticketera_full_flow():
    ensure_tickets_table()
    db = SessionLocal()
    try:
        # 1. Obtener o crear usuarios administradores para la prueba
        admin_rol = db.query(Rol).filter(Rol.nombre.ilike("%ADMIN%")).first()
        if not admin_rol:
            admin_rol = Rol(nombre="ADMINISTRADOR", activo=True)
            db.add(admin_rol)
            db.commit()
            db.refresh(admin_rol)

        admin1 = db.query(Usuario).filter(Usuario.activo.is_(True), Usuario.rol_id == admin_rol.id).first()
        if not admin1:
            admin1 = Usuario(
                nombre="Admin Creador Test",
                correo=f"admin_creador_{uuid4().hex[:6]}@tridente.cl",
                password_hash="hash",
                rol_id=admin_rol.id,
                activo=True,
            )
            db.add(admin1)
            db.commit()
            db.refresh(admin1)

        admin2 = Usuario(
            nombre="Admin Asignado Test",
            correo=f"admin_asignado_{uuid4().hex[:6]}@tridente.cl",
            password_hash="hash",
            rol_id=admin_rol.id,
            activo=True,
        )
        db.add(admin2)
        db.commit()
        db.refresh(admin2)

        # 2. Test listar_administradores_tickets
        admins = listar_administradores_tickets(database=db, _=admin1)
        assert len(admins) >= 2
        admin_ids = [a.id for a in admins]
        assert admin1.id in admin_ids
        assert admin2.id in admin_ids

        # 3. Test crear ticket de tipo BUG (debe ser urgente automáticamente, sin costo ni días)
        payload_bug = TicketCreateInput(
            titulo="Error crítico en pasarela de pagos",
            descripcion="El checkout arroja error 500 al procesar tarjetas de débito",
            tipo="BUG",
            costo_clp=Decimal("999999"),  # Debe ser ignorado
            dias_estimados=15,  # Debe ser ignorado
            asignado_a_id=admin2.id,
        )
        ticket_bug = crear_ticket(payload=payload_bug, database=db, current_user=admin1)
        assert ticket_bug.tipo == "BUG"
        assert ticket_bug.urgente is True
        assert ticket_bug.costo_clp is None
        assert ticket_bug.dias_estimados is None
        assert ticket_bug.estado == "ASIGNADO"
        assert ticket_bug.codigo.startswith("TICK-")
        assert ticket_bug.asignado_a_id == admin2.id
        assert ticket_bug.creado_por_id == admin1.id

        # 4. Test crear ticket de tipo MEJORA (debe permitir costo y asignar 7 días por defecto)
        payload_mejora = TicketCreateInput(
            titulo="Exportación a formato Excel en reportería",
            descripcion="Permitir descargar reporte de ventas mensual en XLSX",
            tipo="MEJORA",
            costo_clp=Decimal("150000"),
            dias_estimados=7,
            asignado_a_id=admin2.id,
        )
        ticket_mejora = crear_ticket(payload=payload_mejora, database=db, current_user=admin1)
        assert ticket_mejora.tipo == "MEJORA"
        assert ticket_mejora.urgente is False
        assert ticket_mejora.costo_clp == Decimal("150000")
        assert ticket_mejora.dias_estimados == 7
        assert ticket_mejora.estado == "ASIGNADO"

        # 5. Test listar_mis_tickets (admin2 debe ver ambos tickets asignados)
        mis_tickets_admin2 = listar_mis_tickets(database=db, current_user=admin2)
        mis_ids = [t.id for t in mis_tickets_admin2]
        assert ticket_bug.id in mis_ids
        assert ticket_mejora.id in mis_ids

        # admin1 no tiene asignados estos dos
        mis_tickets_admin1 = listar_mis_tickets(database=db, current_user=admin1)
        assert ticket_bug.id not in [t.id for t in mis_tickets_admin1]

        # 6. Test listar_historial_tickets con filtro por defecto (ASIGNADO)
        historial_asignados = listar_historial_tickets(
            database=db,
            _=admin1,
            estado="ASIGNADO",
        )
        hist_ids = [t.id for t in historial_asignados]
        assert ticket_bug.id in hist_ids
        assert ticket_mejora.id in hist_ids

        # 7. Test transición de estado: ASIGNADO -> PRUEBAS_QA -> FINALIZADO
        ticket_qa = actualizar_estado_ticket(
            ticket_id=ticket_bug.id,
            payload=TicketUpdateEstadoInput(estado="PRUEBAS_QA"),
            database=db,
            current_user=admin2,
        )
        assert ticket_qa.estado == "PRUEBAS_QA"
        assert ticket_qa.finalizado_at is None

        # El ticket BUG ya no debe aparecer en filtro ASIGNADO
        historial_post_qa = listar_historial_tickets(
            database=db,
            _=admin1,
            estado="ASIGNADO",
        )
        assert ticket_bug.id not in [t.id for t in historial_post_qa]

        # Pasar a FINALIZADO
        ticket_fin = actualizar_estado_ticket(
            ticket_id=ticket_bug.id,
            payload=TicketUpdateEstadoInput(estado="FINALIZADO"),
            database=db,
            current_user=admin2,
        )
        assert ticket_fin.estado == "FINALIZADO"
        assert ticket_fin.finalizado_at is not None

        # Obtener por ID
        det = obtener_ticket_por_id(ticket_id=ticket_bug.id, database=db, _=admin1)
        assert det.id == ticket_bug.id
        assert det.estado == "FINALIZADO"

        # 8. Test editor de ticket (editar costo, días estimados, reasignar) y verificar auditoría
        payload_edit = TicketUpdateInput(
            costo_clp=Decimal("220000"),
            dias_estimados=10,
            asignado_a_id=admin1.id,
        )
        ticket_editado = editar_ticket(
            ticket_id=ticket_mejora.id,
            payload=payload_edit,
            database=db,
            current_user=admin2,
        )
        assert ticket_editado.costo_clp == Decimal("220000")
        assert ticket_editado.dias_estimados == 10
        assert ticket_editado.asignado_a_id == admin1.id

        # 9. Verificar bitácora de auditoría / historial del ticket editado
        historial_cambios = listar_historial_cambios_ticket(
            ticket_id=ticket_mejora.id,
            database=db,
            _=admin1,
        )
        assert len(historial_cambios) >= 4  # CREACION + CAMBIO_PRECIO + CAMBIO_PLAZO + REASIGNACION
        acciones = [h.accion for h in historial_cambios]
        assert "CREACION" in acciones
        assert "CAMBIO_PRECIO" in acciones
        assert "CAMBIO_PLAZO" in acciones
        assert "REASIGNACION" in acciones

        # 10. Test generación y contenido de correos de notificación
        asunto_c, texto_c, html_c = _build_ticket_email_content(
            ticket=ticket_bug,
            tipo_evento="CREACION",
            autor_nombre=admin1.nombre,
            autor_correo=admin1.correo,
        )
        assert ticket_bug.codigo in asunto_c
        assert "Nueva Solicitud" in asunto_c
        assert "BUG" in texto_c
        assert "logo_tridente.png" in html_c

        asunto_e, texto_e, html_e = _build_ticket_email_content(
            ticket=ticket_fin,
            tipo_evento="CAMBIO_ESTADO",
            autor_nombre=admin2.nombre,
            autor_correo=admin2.correo,
        )
        assert "Cambio de Estado" in asunto_e
        assert "Finalizado" in asunto_e

        asunto_m, texto_m, html_m = _build_ticket_email_content(
            ticket=ticket_editado,
            tipo_evento="MODIFICACION",
            autor_nombre=admin2.nombre,
            autor_correo=admin2.correo,
            cambios_detalles=["Costo modificado a $220.000 CLP", "Responsable reasignado a Admin Creador Test"],
        )
        assert "Ticket Modificado" in asunto_m
        assert "Bitácora de Modificaciones Realizadas" in html_m
        assert "Admin Creador Test" in html_m

    finally:
        db.close()


if __name__ == "__main__":
    test_ticketera_full_flow()
    print(">>> TEST TICKETERA PASSED SUCCESSFULLY <<<")

