from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.controllers.routes import (
    defontana_logs_stats,
    list_defontana_logs,
    list_today_error_defontana_logs,
    list_today_error_notification_logs,
)
from app.core.database import SessionLocal, engine
from app.models.entities import DefontanaLog, PedidoNotificacionLog


def test_list_today_error_notification_logs_filters_only_today_failed() -> None:
    db = SessionLocal()
    created_ids = []
    try:
        chile_tz = ZoneInfo("America/Santiago")
        now_chile = datetime.now(chile_tz)
        yesterday_chile = now_chile - timedelta(days=2)
        marker = uuid4().hex[:8]

        failed_today = PedidoNotificacionLog(
            id=uuid4(),
            pedido_id=None,
            canal="WHATSAPP",
            tipo="NUEVO_PEDIDO",
            destinatario=f"test-failed-today-{marker}",
            estado="FALLIDO",
            mensaje="Error de prueba hoy",
            error="Traceback test",
            duracion_ms=120,
            created_at=now_chile,
        )
        sent_today = PedidoNotificacionLog(
            id=uuid4(),
            pedido_id=None,
            canal="EMAIL_ADMIN",
            tipo="NUEVO_PEDIDO",
            destinatario=f"test-sent-today-{marker}",
            estado="ENVIADO",
            mensaje="Enviado ok hoy",
            duracion_ms=80,
            created_at=now_chile,
        )
        omitted_today = PedidoNotificacionLog(
            id=uuid4(),
            pedido_id=None,
            canal="EMAIL_CLIENTE",
            tipo="NUEVO_PEDIDO",
            destinatario=f"test-omitted-today-{marker}",
            estado="OMITIDO",
            mensaje="Omitido hoy",
            duracion_ms=10,
            created_at=now_chile,
        )
        failed_old = PedidoNotificacionLog(
            id=uuid4(),
            pedido_id=None,
            canal="WHATSAPP",
            tipo="NUEVO_PEDIDO",
            destinatario=f"test-failed-old-{marker}",
            estado="FALLIDO",
            mensaje="Error antiguo",
            error="Old traceback",
            duracion_ms=150,
            created_at=yesterday_chile,
        )

        db.add_all([failed_today, sent_today, omitted_today, failed_old])
        db.commit()
        created_ids = [failed_today.id, sent_today.id, omitted_today.id, failed_old.id]

        admin_mock = type("MockUser", (), {"id": uuid4(), "nombre": "Admin"})()
        result = list_today_error_notification_logs(database=db, _=admin_mock, page=1, page_size=200)
        returned_ids = {item.id for item in result.items}

        assert failed_today.id in returned_ids
        assert sent_today.id not in returned_ids
        assert omitted_today.id not in returned_ids
        assert failed_old.id not in returned_ids
        assert all(item.estado == "FALLIDO" for item in result.items)
    finally:
        if created_ids:
            db.query(PedidoNotificacionLog).filter(PedidoNotificacionLog.id.in_(created_ids)).delete(
                synchronize_session=False
            )
            db.commit()
        db.close()


def test_defontana_logs_and_today_errors() -> None:
    DefontanaLog.__table__.create(bind=engine, checkfirst=True)
    db = SessionLocal()
    created_ids = []
    try:
        chile_tz = ZoneInfo("America/Santiago")
        now_chile = datetime.now(chile_tz)
        yesterday_chile = now_chile - timedelta(days=2)
        marker = uuid4().hex[:8]

        failed_today = DefontanaLog(
            id=uuid4(),
            pedido_id=None,
            tipo_operacion="PEDIDO",
            accion="SINCRONIZAR_PEDIDO",
            referencia=f"Pedido #{marker}",
            folio=None,
            estado="FALLIDO",
            mensaje="Error Defontana hoy",
            error="Error detalle ERP",
            duracion_ms=250,
            created_at=now_chile,
        )
        ok_today = DefontanaLog(
            id=uuid4(),
            pedido_id=None,
            tipo_operacion="PRODUCTO",
            accion="CREAR_PRODUCTO",
            referencia=f"Prod {marker}",
            folio="901",
            estado="EXITOSO",
            mensaje="Producto creado ok",
            duracion_ms=140,
            created_at=now_chile,
        )
        failed_old = DefontanaLog(
            id=uuid4(),
            pedido_id=None,
            tipo_operacion="CLIENTE",
            accion="CREAR_CLIENTE",
            referencia=f"Cli {marker}",
            folio=None,
            estado="FALLIDO",
            mensaje="Error Defontana antiguo",
            error="Old ERP error",
            duracion_ms=300,
            created_at=yesterday_chile,
        )

        db.add_all([failed_today, ok_today, failed_old])
        db.commit()
        created_ids = [failed_today.id, ok_today.id, failed_old.id]

        admin_mock = type("MockUser", (), {"id": uuid4(), "nombre": "Admin"})()

        today_errors = list_today_error_defontana_logs(database=db, _=admin_mock, page=1, page_size=200)
        today_ids = {item.id for item in today_errors.items}
        assert failed_today.id in today_ids
        assert ok_today.id not in today_ids
        assert failed_old.id not in today_ids

        filtered = list_defontana_logs(
            database=db,
            _=admin_mock,
            tipo_operacion="PRODUCTO",
            estado="EXITOSO",
            search=marker,
            page=1,
            page_size=20,
        )
        assert [item.id for item in filtered.items] == [ok_today.id]

        stats = defontana_logs_stats(database=db, _=admin_mock)
        assert stats.total >= 3
        assert stats.errores_hoy >= 1
    finally:
        if created_ids:
            db.query(DefontanaLog).filter(DefontanaLog.id.in_(created_ids)).delete(synchronize_session=False)
            db.commit()
        db.close()


if __name__ == "__main__":
    test_list_today_error_notification_logs_filters_only_today_failed()
    test_defontana_logs_and_today_errors()
    print("OK: delivery_error_logs_today & defontana_logs tests passed")
