from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

from app.controllers.routes import create_customer, update_customer
from app.models.entities import Cliente
from app.schemas.dto import CustomerCreate, CustomerUpdate
from app.services.defontana_credit_sync import (
    create_client_with_credit,
    resolve_payment_condition_id,
    sync_client_credit_days,
    update_client_with_credit,
)
from app.services.defontana_service import DefontanaService


SAMPLE_CONDITIONS = [
    {"code": "Contado", "name": "Contado", "type": "cash", "duesAmount": 0, "daysBetweenPayments": 0},
    {"code": "crédito 2", "name": "crédito 2 días", "type": "credit", "duesAmount": 1, "daysBetweenPayments": 7},
    {"code": "Credito10", "name": "Crédito 10 dias", "type": "credit", "duesAmount": 1, "daysBetweenPayments": 10},
    {"code": "Credito14", "name": "Crédito 14 dias", "type": "credit", "duesAmount": 1, "daysBetweenPayments": 14},
    {"code": "Credito15", "name": "Credito 15 dias", "type": "credit", "duesAmount": 1, "daysBetweenPayments": 15},
    {"code": "Crédito17", "name": "Crédito 17 dias", "type": "credit", "duesAmount": 1, "daysBetweenPayments": 17},
    {"code": "crédito7", "name": "crédito 7 dias", "type": "credit", "duesAmount": 1, "daysBetweenPayments": 7},
]


def test_resolve_payment_condition_id_mapping() -> None:
    service = DefontanaService()
    with patch("app.services.defontana_credit_sync.get_payment_conditions", return_value=SAMPLE_CONDITIONS):
        assert resolve_payment_condition_id(service, 0)[0] == "Contado"
        assert resolve_payment_condition_id(service, 2)[0] == "crédito 2"
        assert resolve_payment_condition_id(service, 7)[0] == "crédito7"
        assert resolve_payment_condition_id(service, 10)[0] == "Credito10"
        assert resolve_payment_condition_id(service, 14)[0] == "Credito14"
        assert resolve_payment_condition_id(service, 15)[0] == "Credito15"
        assert resolve_payment_condition_id(service, 17)[0] == "Crédito17"
        assert resolve_payment_condition_id(service, 30)[0] is None


def test_update_and_create_client_send_databilling_payment_condition() -> None:
    service = DefontanaService()
    cliente = SimpleNamespace(
        rut="77.673.176-5",
        nombre="Cliente Crédito SpA",
        correo="credito@cliente.cl",
        celular="+56912345678",
        dias_credito=15,
    )
    existing_data = {
        "fileID": "77.673.176-5",
        "name": "Cliente Crédito SpA",
        "sellerID": "VENDEDOR",
        "localID": "Local",
        "priceList": "1",
        "paymentID": "Contado",
    }

    captured_calls = []

    class MockResp:
        status_code = 200

        def json(self):
            return {"success": True, "message": "OK"}

        def raise_for_status(self):
            pass

    def mock_post(url, json=None, headers=None):
        captured_calls.append({"url": url, "json": json})
        return MockResp()

    with patch("httpx.Client.post", side_effect=mock_post), \
         patch.object(service, "get_token", return_value="fake-token"):
        res_upd = update_client_with_credit(
            service, cliente, None, client_data=existing_data, payment_condition_id="Credito15"
        )
        assert res_upd is not None
        assert "/api/Sale/UpdateClient" in captured_calls[0]["url"]
        assert captured_calls[0]["json"]["dataBilling"] == {
            "sellerId": "VENDEDOR",
            "shopId": "Local",
            "priceListId": 1.0,
            "paymentConditionId": "Credito15",
        }

        res_create = create_client_with_credit(service, cliente, None, payment_condition_id="crédito7")
        assert res_create is not None
        assert "/api/Sale/SaveClientExtended" in captured_calls[1]["url"]
        assert captured_calls[1]["json"]["dataBilling"]["paymentConditionId"] == "crédito7"


def test_sync_client_credit_days_handles_existing_missing_and_no_rut() -> None:
    service = DefontanaService()
    with patch.object(service, "is_configured", return_value=True), \
         patch("app.services.defontana_credit_sync.get_payment_conditions", return_value=SAMPLE_CONDITIONS):
        no_rut_cli = SimpleNamespace(rut=None, nombre="Sin Rut", dias_credito=7)
        ok, cond, msg = sync_client_credit_days(service, no_rut_cli)
        assert ok is False
        assert cond is None
        assert "RUT" in msg

        unsupported_cli = SimpleNamespace(rut="77.673.176-5", nombre="Con Rut", dias_credito=45)
        ok2, cond2, msg2 = sync_client_credit_days(service, unsupported_cli)
        assert ok2 is False
        assert cond2 is None
        assert "45" in msg2

        existing_cli = SimpleNamespace(rut="77.673.176-5", nombre="Con Rut", dias_credito=15)
        with patch.object(service, "resolve_client", return_value={"fileID": "77.673.176-5", "paymentID": "Contado"}), \
             patch("app.services.defontana_credit_sync.update_client_with_credit", return_value={"success": True}) as mock_upd:
            ok3, cond3, msg3 = sync_client_credit_days(service, existing_cli)
            assert ok3 is True
            assert cond3 == "Credito15"
            assert "Defontana" in msg3
            mock_upd.assert_called_once()


def test_create_and_update_customer_endpoints_report_credit_sync() -> None:
    fake_admin = SimpleNamespace(id=uuid4(), nombre="Admin")

    mock_db = MagicMock()
    mock_db.scalar.return_value = None
    created_entity = Cliente(
        id=uuid4(),
        rut="77.673.176-5",
        nombre="Cliente Nuevo",
        correo="nuevo@cliente.cl",
        password_hash="hashed",
        porcentaje=Decimal("0"),
        dias_credito=15,
        activo=True,
    )
    created_entity.direcciones = []

    with patch("app.controllers.routes.Repository") as MockRepo, \
         patch("app.controllers.routes.DefontanaService") as MockDefontana, \
         patch("app.controllers.routes.sync_client_credit_days") as mock_sync:
        MockRepo.return_value.add.return_value = created_entity
        MockDefontana.return_value.is_configured.return_value = True
        mock_sync.return_value = (
            True,
            "Credito15",
            "Días de crédito (15 d) sincronizados en Defontana (Credito15).",
        )

        payload = CustomerCreate(
            rut="77.673.176-5",
            nombre="Cliente Nuevo",
            correo="nuevo@cliente.cl",
            password="Password123!",
            porcentaje=Decimal("0"),
            dias_credito=15,
            activo=True,
        )
        out = create_customer(payload=payload, database=mock_db, _=fake_admin)
        assert out.defontana_credito_sync is True
        assert out.defontana_credito_condicion == "Credito15"
        assert "Defontana" in (out.defontana_credito_mensaje or "")

    existing_entity = Cliente(
        id=uuid4(),
        rut="77.673.176-5",
        nombre="Cliente Existente",
        correo="existente@cliente.cl",
        password_hash="hashed",
        porcentaje=Decimal("0"),
        dias_credito=0,
        activo=True,
    )
    existing_entity.eliminado_at = None
    existing_entity.direcciones = []

    def fake_update(entity, values):
        for k, v in values.items():
            setattr(entity, k, v)
        return entity

    with patch("app.controllers.routes.Repository") as MockRepo, \
         patch("app.controllers.routes.DefontanaService") as MockDefontana, \
         patch("app.controllers.routes.sync_client_credit_days") as mock_sync:
        MockRepo.return_value.get.return_value = existing_entity
        MockRepo.return_value.update.side_effect = fake_update
        MockDefontana.return_value.is_configured.return_value = True
        mock_sync.return_value = (
            True,
            "crédito7",
            "Días de crédito (7 d) sincronizados en Defontana (crédito7).",
        )

        upd_payload = CustomerUpdate(
            rut="77.673.176-5",
            nombre="Cliente Existente",
            correo="existente@cliente.cl",
            porcentaje=Decimal("0"),
            dias_credito=7,
            activo=True,
        )
        out2 = update_customer(customer_id=existing_entity.id, payload=upd_payload, database=mock_db, _=fake_admin)
        assert out2.defontana_credito_sync is True
        assert out2.defontana_credito_condicion == "crédito7"
        assert "7 d" in (out2.defontana_credito_mensaje or "")

    with patch("app.controllers.routes.Repository") as MockRepo, \
         patch("app.controllers.routes.sync_client_credit_days") as mock_sync:
        MockRepo.return_value.get.return_value = existing_entity
        MockRepo.return_value.update.side_effect = fake_update

        upd_same = CustomerUpdate(
            rut="77.673.176-5",
            nombre="Cliente Existente Editado",
            correo="existente@cliente.cl",
            porcentaje=Decimal("5"),
            dias_credito=7,
            activo=True,
        )
        out3 = update_customer(customer_id=existing_entity.id, payload=upd_same, database=mock_db, _=fake_admin)
        assert out3.defontana_credito_sync is None
        mock_sync.assert_not_called()


if __name__ == "__main__":
    test_resolve_payment_condition_id_mapping()
    test_update_and_create_client_send_databilling_payment_condition()
    test_sync_client_credit_days_handles_existing_missing_and_no_rut()
    test_create_and_update_customer_endpoints_report_credit_sync()
    print("OK: all test_customer_credit_defontana tests passed")
