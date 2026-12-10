from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from app.services.defontana_service import DefontanaService


def test_defontana_update_client_preserves_legal_code_databilling_and_retries_rut():
    service = DefontanaService()
    cliente = SimpleNamespace(
        rut="76632099-6",
        nombre="COMERCIALIZADORA LICORES Y ABARROTES GUILLERMO NAVARRO ALARMA E.I.R.L.",
        correo="botilleriaelpiratacarrera305@hotmail.com",
        celular="+56944837292",
    )
    direccion = SimpleNamespace(direccion="Aurora 2799", comuna="La Serena")
    client_data = {
        "fileID": "76632099-6",
        "legalCode": "76632099-6",
        "address": "Calle Vicuña 100",
        "district": "Vicuña",
        "city": "Vicuña",
        "rubroID": "4",
        "sellerID": "V02",
        "localID": "Local",
        "priceList": "1",
        "paymentID": "Contado",
    }

    captured = []

    def mock_post(url, json=None, headers=None):
        captured.append(json)
        return SimpleNamespace(
            status_code=200,
            is_success=True,
            json=lambda: {"success": True, "message": "OK"},
            raise_for_status=lambda: None,
        )

    with patch("httpx.Client.post", side_effect=mock_post), \
         patch.object(service, "get_token", return_value="fake-token"):
        res = service.update_client(cliente, direccion, client_data=client_data)

    assert res is not None
    assert len(captured) == 1
    assert captured[0]["legalCode"] == "76632099-6"
    assert captured[0]["rubroId"] == "4"
    assert captured[0]["address"] == "Aurora 2799"
    assert captured[0]["district"] == "La Serena"
    assert captured[0]["city"] == "La Serena"
    assert captured[0]["dataBilling"] == {
        "sellerId": "V02",
        "shopId": "Local",
        "priceListId": 1.0,
        "paymentConditionId": "Contado",
    }

    # Reintento con formato alterno si el primero falla
    captured_retry = []

    def mock_post_retry(url, json=None, headers=None):
        captured_retry.append(json["legalCode"])
        if len(captured_retry) == 1:
            return SimpleNamespace(
                status_code=200,
                is_success=True,
                json=lambda: {"success": False, "message": "Cliente no encontrado"},
                raise_for_status=lambda: None,
            )
        return SimpleNamespace(
            status_code=200,
            is_success=True,
            json=lambda: {"success": True, "message": "OK"},
            raise_for_status=lambda: None,
        )

    with patch("httpx.Client.post", side_effect=mock_post_retry), \
         patch.object(service, "get_token", return_value="fake-token"):
        res_retry = service.update_client(cliente, direccion, client_data=None)

    assert res_retry is not None
    assert captured_retry == ["76.632.099-6", "76632099-6"]
    print("test_defontana_update_client_preserves_legal_code_databilling_and_retries_rut: OK")


def test_defontana_sync_order_aborts_when_address_differs_and_update_client_fails():
    service = DefontanaService()
    customer = SimpleNamespace(
        rut="76632099-6",
        nombre="COMERCIALIZADORA LICORES Y ABARROTES GUILLERMO NAVARRO ALARMA E.I.R.L.",
        correo="botilleriaelpiratacarrera305@hotmail.com",
        celular="+56944837292",
    )
    selected_address = SimpleNamespace(direccion="Aurora 2799", comuna="La Serena")
    item = SimpleNamespace(
        codigo_producto="39",
        nombre_producto="LATINO AZUL 10",
        tipo_empaque="unidad",
        cantidad_caja=None,
        precio_unitario=Decimal("32118"),
        cantidad=2,
        producto=SimpleNamespace(afecto=False, cantidad_caja=None),
    )
    fake_order = SimpleNamespace(
        id=uuid4(),
        cliente=customer,
        direccion=selected_address,
        detalles=[item],
        folio_defontana=None,
        folio_defontana_afecto=None,
        defontana_sincronizado=False,
        defontana_error=None,
    )

    class FakeSession:
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc_val, exc_tb):
            pass
        def scalar(self, stmt):
            return fake_order
        def commit(self):
            pass

    client_in_defontana = {
        "fileID": "76632099-6",
        "legalCode": "76632099-6",
        "address": "Gabriela Mistral 500",
        "district": "Vicuña",
        "city": "Vicuña",
    }

    with patch("app.core.database.SessionLocal", return_value=FakeSession()), \
         patch.object(service, "is_configured", return_value=True), \
         patch.object(service, "resolve_client", return_value=client_in_defontana), \
         patch.object(service, "update_client", return_value=None), \
         patch.object(service, "save_order") as mock_save:
        service._last_update_client_error = "Error 400 UpdateClient"
        folio, err = service.sync_order(fake_order.id)

    assert folio is None
    assert err is not None
    assert "Aurora 2799, La Serena" in err
    assert "Vicuña" in err
    assert fake_order.defontana_sincronizado is False
    mock_save.assert_not_called()
    print("test_defontana_sync_order_aborts_when_address_differs_and_update_client_fails: OK")


def test_defontana_sync_order_updates_address_after_create_client_fallback():
    service = DefontanaService()
    customer = SimpleNamespace(
        rut="76632099-6",
        nombre="Cliente Fallback",
        correo="cliente@test.cl",
        celular="+56944837292",
    )
    selected_address = SimpleNamespace(direccion="Aurora 2799", comuna="La Serena")
    item = SimpleNamespace(
        codigo_producto="39",
        nombre_producto="LATINO AZUL 10",
        tipo_empaque="unidad",
        cantidad_caja=None,
        precio_unitario=Decimal("32118"),
        cantidad=1,
        producto=SimpleNamespace(afecto=False, cantidad_caja=None),
    )
    fake_order = SimpleNamespace(
        id=uuid4(),
        cliente=customer,
        direccion=selected_address,
        detalles=[item],
        folio_defontana=None,
        folio_defontana_afecto=None,
        defontana_sincronizado=False,
        defontana_error=None,
    )

    class FakeSession:
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc_val, exc_tb):
            pass
        def scalar(self, stmt):
            return fake_order
        def commit(self):
            pass

    existing_vicuna = {
        "fileID": "76632099-6",
        "legalCode": "76632099-6",
        "address": "Calle Vicuña 100",
        "district": "Vicuña",
        "city": "Vicuña",
    }

    with patch("app.core.database.SessionLocal", return_value=FakeSession()), \
         patch.object(service, "is_configured", return_value=True), \
         patch.object(service, "resolve_client", side_effect=[None, existing_vicuna]), \
         patch.object(service, "create_client", return_value=existing_vicuna), \
         patch.object(service, "update_client", return_value={"success": True}) as mock_upd, \
         patch.object(service, "resolve_product", return_value={"type": "A", "unit": "UN"}), \
         patch.object(service, "save_order", return_value={"success": True, "folio": 6033}) as mock_save:
        folio, err = service.sync_order(fake_order.id)

    assert err is None
    assert folio == 6033
    mock_upd.assert_called_once()
    mock_save.assert_called_once()
    print("test_defontana_sync_order_updates_address_after_create_client_fallback: OK")


def test_schedule_address_sync_on_commit_invokes_after_commit():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from app.services.defontana_address_sync import schedule_address_sync_on_commit

    engine = create_engine("sqlite:///:memory:")
    fake_customer = SimpleNamespace(
        id=uuid4(),
        rut="76599560-4",
        nombre="LA PREVIA LIMITADA",
        correo="contacto@laprevials.cl",
        celular="+56949148920",
        eliminado_at=None,
    )
    fake_addr = SimpleNamespace(
        __tablename__="direcciones",
        id=uuid4(),
        cliente_id=fake_customer.id,
        direccion="Balmaceda 3483",
        comuna="La Serena",
        principal=True,
        activo=True,
    )

    synced = []
    with Session(engine) as session, \
         patch.object(session, "get", return_value=fake_customer), \
         patch("app.services.defontana_address_sync.sync_customer_address_to_defontana", side_effect=lambda c, a: synced.append((c.rut, a.direccion, a.comuna))):
        schedule_address_sync_on_commit(session, fake_addr)
        assert synced == []
        session.commit()

    assert synced == [("76599560-4", "Balmaceda 3483", "La Serena")]
    print("test_schedule_address_sync_on_commit_invokes_after_commit: OK")


if __name__ == "__main__":
    test_defontana_update_client_preserves_legal_code_databilling_and_retries_rut()
    test_defontana_sync_order_aborts_when_address_differs_and_update_client_fails()
    test_defontana_sync_order_updates_address_after_create_client_fallback()
    test_schedule_address_sync_on_commit_invokes_after_commit()
    print("TODOS LOS TESTS DE DEFONTANA ADDRESS SYNC PASARON EXITOSAMENTE!")
