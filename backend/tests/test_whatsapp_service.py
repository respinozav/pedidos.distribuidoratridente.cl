from pathlib import Path
import asyncio
import sys
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.whatsapp_service import (
    WhatsAppService,
    _clear_instance_unhealthy,
    _extract_api_error,
    _is_connection_closed,
)


def _mock_response(status_code: int, json_data: dict):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data
    resp.text = str(json_data)
    return resp


def test_detects_connection_closed_payload() -> None:
    payload = {
        "status": 500,
        "error": "Internal Server Error",
        "response": {"message": "Connection Closed"},
    }
    assert _is_connection_closed(500, payload) is True
    assert _extract_api_error(payload) == "Connection Closed"


def test_get_instance_state_sync_respects_live_close_state() -> None:
    svc = WhatsAppService()
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.get.return_value = _mock_response(
        200, {"instance": {"instanceName": svc.instance_name, "state": "close"}}
    )

    with patch("app.services.whatsapp_service.httpx.Client", return_value=mock_client):
        result = svc.get_instance_state_sync()

    assert result["instance"]["state"] == "close"
    assert mock_client.get.call_count == 1


def test_send_pdf_reconnects_and_retries_on_connection_closed() -> None:
    svc = WhatsAppService()
    closed_resp = _mock_response(
        500,
        {
            "status": 500,
            "error": "Internal Server Error",
            "response": {"message": "Connection Closed"},
        },
    )
    ok_resp = _mock_response(201, {"key": {"id": "MSG-123"}})

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.side_effect = [closed_resp, ok_resp]

    with (
        patch("app.services.whatsapp_service.httpx.Client", return_value=mock_client),
        patch.object(svc, "reconnect_instance_sync", return_value=True) as mock_reconnect,
    ):
        res = svc.send_pdf_document_sync("+56912345678", b"%PDF-1.4 test", "pedido.pdf", "Hola")

    mock_reconnect.assert_called_once()
    assert mock_client.post.call_count == 2
    assert res == {"key": {"id": "MSG-123"}}


def test_send_pdf_returns_clear_error_when_reconnect_fails() -> None:
    svc = WhatsAppService()
    closed_resp = _mock_response(
        500,
        {
            "status": 500,
            "error": "Internal Server Error",
            "response": {"message": "Connection Closed"},
        },
    )

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = closed_resp

    with (
        patch("app.services.whatsapp_service.httpx.Client", return_value=mock_client),
        patch.object(svc, "reconnect_instance_sync", return_value=False) as mock_reconnect,
    ):
        res = svc.send_pdf_document_sync("+56912345678", b"%PDF-1.4 test", "pedido.pdf", "Hola")

    mock_reconnect.assert_called_once()
    # No debe intentar fallback de texto si el socket está cerrado y no reconectó
    assert mock_client.post.call_count == 1
    assert res["status"] == "ERROR"
    assert res["code"] == "WHATSAPP_CONNECTION_CLOSED"
    assert "Connection Closed" in res["message"]


def test_send_message_sync_reconnects_and_retries() -> None:
    svc = WhatsAppService()
    closed_resp = _mock_response(
        500,
        {
            "status": 500,
            "error": "Internal Server Error",
            "response": {"message": "Connection Closed"},
        },
    )
    ok_resp = _mock_response(201, {"key": {"id": "TXT-1"}})

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.side_effect = [closed_resp, ok_resp]

    with (
        patch("app.services.whatsapp_service.httpx.Client", return_value=mock_client),
        patch.object(svc, "reconnect_instance_sync", return_value=True) as mock_reconnect,
    ):
        res = svc.send_message_sync("+56912345678", "Mensaje de prueba")

    mock_reconnect.assert_called_once()
    assert mock_client.post.call_count == 2
    assert res == {"key": {"id": "TXT-1"}}


def test_async_get_instance_state_does_not_trust_stale_fetch_instances_when_closed() -> None:
    svc = WhatsAppService()
    live_closed = _mock_response(200, {"instance": {"instanceName": svc.instance_name, "state": "close"}})
    stale_fetch = _mock_response(
        200,
        [{"name": svc.instance_name, "connectionStatus": "open", "ownerJid": "+56979875179@s.whatsapp.net"}],
    )

    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)
    mock_client.get = AsyncMock(side_effect=[live_closed, stale_fetch])

    with patch("app.services.whatsapp_service.httpx.AsyncClient", return_value=mock_client):
        result = asyncio.run(svc.get_instance_state())

    assert result["instance"]["state"] == "DISCONNECTED"
    assert result["instance"]["phone_number"] == "+56979875179"


def test_connection_closed_marks_unhealthy_and_overrides_fake_open() -> None:
    svc = WhatsAppService()
    _clear_instance_unhealthy(svc.instance_name)
    closed_resp = _mock_response(
        500,
        {"status": 500, "error": "Internal Server Error", "response": {"message": ["Error: Connection Closed"]}},
    )
    mock_sync = MagicMock()
    mock_sync.__enter__.return_value = mock_sync
    mock_sync.post.return_value = closed_resp

    with (
        patch("app.services.whatsapp_service.httpx.Client", return_value=mock_sync),
        patch.object(svc, "reconnect_instance_sync", return_value=False),
    ):
        svc.send_message_sync("+56912345678", "Hola")

    fake_open = _mock_response(200, {"instance": {"state": "open"}})
    empty_fetch = _mock_response(200, [])
    mock_async = MagicMock()
    mock_async.__aenter__ = AsyncMock(return_value=mock_async)
    mock_async.__aexit__ = AsyncMock(return_value=None)
    mock_async.get = AsyncMock(side_effect=[fake_open, empty_fetch])

    with patch("app.services.whatsapp_service.httpx.AsyncClient", return_value=mock_async):
        state_res = asyncio.run(svc.get_instance_state())

    assert state_res["instance"]["state"] == "DISCONNECTED"
    assert "Connection Closed" in (state_res["instance"]["connection_warning"] or "")
    _clear_instance_unhealthy(svc.instance_name)


def test_logout_deletes_ghost_instance_and_force_qr_regenerates() -> None:
    svc = WhatsAppService()
    mock_async = MagicMock()
    mock_async.__aenter__ = AsyncMock(return_value=mock_async)
    mock_async.__aexit__ = AsyncMock(return_value=None)
    mock_async.delete = AsyncMock(side_effect=[_mock_response(400, {"error": "closed"}), _mock_response(200, {"deleted": True})])
    mock_async.post = AsyncMock(return_value=_mock_response(201, {"qrcode": {"base64": "data:image/png;base64,NEWQR"}}))

    with patch("app.services.whatsapp_service.httpx.AsyncClient", return_value=mock_async):
        logout_res = asyncio.run(svc.logout_instance())
        assert logout_res["status"] == "SUCCESS"

        mock_async.delete = AsyncMock(return_value=_mock_response(200, {}))
        qr_res = asyncio.run(svc.create_and_get_qr(force_new=True))
        assert qr_res["state"] == "QR_READY"
        assert qr_res["qr_code"] == "data:image/png;base64,NEWQR"


def test_force_qr_retries_connect_until_qr_ready() -> None:
    svc = WhatsAppService()
    mock_async = MagicMock()
    mock_async.__aenter__ = AsyncMock(return_value=mock_async)
    mock_async.__aexit__ = AsyncMock(return_value=None)
    mock_async.delete = AsyncMock(return_value=_mock_response(200, {}))
    mock_async.post = AsyncMock(return_value=_mock_response(201, {"instance": {"state": "connecting"}}))
    mock_async.get = AsyncMock(
        side_effect=[
            _mock_response(200, {"count": 0}),
            _mock_response(200, {"base64": "data:image/png;base64,DELAYEDQR"}),
        ]
    )

    with (
        patch("app.services.whatsapp_service.httpx.AsyncClient", return_value=mock_async),
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        qr_res = asyncio.run(svc.create_and_get_qr(force_new=True))

    assert qr_res["state"] == "QR_READY"
    assert qr_res["qr_code"] == "data:image/png;base64,DELAYEDQR"
    assert mock_async.get.call_count == 2


def test_logout_retries_delete_after_transient_error() -> None:
    svc = WhatsAppService()
    mock_async = MagicMock()
    mock_async.__aenter__ = AsyncMock(return_value=mock_async)
    mock_async.__aexit__ = AsyncMock(return_value=None)
    mock_async.request = AsyncMock(return_value=_mock_response(200, {"restarted": True}))
    mock_async.delete = AsyncMock(
        side_effect=[
            _mock_response(500, {"error": "socket busy"}),
            _mock_response(400, {"error": "still connected"}),
            _mock_response(200, {"loggedOut": True}),
            _mock_response(200, {"deleted": True}),
        ]
    )

    with (
        patch("app.services.whatsapp_service.httpx.AsyncClient", return_value=mock_async),
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        res = asyncio.run(svc.logout_instance())

    assert res["status"] == "SUCCESS"
    mock_async.request.assert_called_once()
    assert mock_async.delete.call_count == 4


def test_logout_succeeds_when_connection_state_already_closed() -> None:
    svc = WhatsAppService()
    mock_async = MagicMock()
    mock_async.__aenter__ = AsyncMock(return_value=mock_async)
    mock_async.__aexit__ = AsyncMock(return_value=None)
    mock_async.request = AsyncMock(return_value=_mock_response(200, {}))
    mock_async.delete = AsyncMock(
        side_effect=[
            _mock_response(500, {"error": "logout failed 1"}),
            _mock_response(400, {"error": "delete failed 1"}),
            _mock_response(500, {"error": "logout failed 2"}),
            _mock_response(400, {"error": "delete failed 2"}),
        ]
    )
    mock_async.get = AsyncMock(return_value=_mock_response(200, {"instance": {"state": "close"}}))

    with (
        patch("app.services.whatsapp_service.httpx.AsyncClient", return_value=mock_async),
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        res = asyncio.run(svc.logout_instance())

    assert res["status"] == "SUCCESS"
    mock_async.get.assert_called_once()


def test_force_qr_retries_create_when_instance_already_exists() -> None:
    svc = WhatsAppService()
    mock_async = MagicMock()
    mock_async.__aenter__ = AsyncMock(return_value=mock_async)
    mock_async.__aexit__ = AsyncMock(return_value=None)
    mock_async.delete = AsyncMock(return_value=_mock_response(200, {}))
    mock_async.post = AsyncMock(
        side_effect=[
            _mock_response(403, {"error": "This name already exists"}),
            _mock_response(201, {"qrcode": {"base64": "data:image/png;base64,RETRYQR"}}),
        ]
    )

    with (
        patch("app.services.whatsapp_service.httpx.AsyncClient", return_value=mock_async),
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        qr_res = asyncio.run(svc.create_and_get_qr(force_new=True))

    assert qr_res["state"] == "QR_READY"
    assert qr_res["qr_code"] == "data:image/png;base64,RETRYQR"
    assert mock_async.post.call_count == 2


def test_logout_rotates_instance_when_evolution_blocks_delete() -> None:
    svc = WhatsAppService()
    original_name = svc.instance_name
    mock_async = MagicMock()
    mock_async.__aenter__ = AsyncMock(return_value=mock_async)
    mock_async.__aexit__ = AsyncMock(return_value=None)
    mock_async.request = AsyncMock(return_value=_mock_response(500, {"error": "restart failed"}))
    mock_async.delete = AsyncMock(
        side_effect=[
            _mock_response(500, {"response": {"message": "[object Object]"}}),
            _mock_response(400, {"response": {"message": "[object Object]"}}),
            _mock_response(500, {"response": {"message": "[object Object]"}}),
            _mock_response(400, {"response": {"message": "[object Object]"}}),
        ]
    )
    mock_async.get = AsyncMock(return_value=_mock_response(200, {"instance": {"state": "open"}}))

    with (
        patch("app.services.whatsapp_service.httpx.AsyncClient", return_value=mock_async),
        patch("app.services.whatsapp_service._load_active_instance_name", return_value=None),
        patch("app.services.whatsapp_service._save_active_instance_name") as mock_save,
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        res = asyncio.run(svc.logout_instance())

    assert res["status"] == "SUCCESS"
    assert svc.instance_name != original_name
    assert svc.instance_name.startswith(f"{original_name}_")
    mock_save.assert_called_once_with(svc.instance_name, original_name)


def test_force_qr_rotates_instance_when_teardown_blocked() -> None:
    svc = WhatsAppService()
    original_name = svc.instance_name
    mock_async = MagicMock()
    mock_async.__aenter__ = AsyncMock(return_value=mock_async)
    mock_async.__aexit__ = AsyncMock(return_value=None)
    mock_async.request = AsyncMock(return_value=_mock_response(500, {}))
    mock_async.delete = AsyncMock(
        side_effect=[
            _mock_response(500, {"error": "logout blocked"}),
            _mock_response(400, {"error": "delete blocked"}),
            _mock_response(500, {"error": "logout blocked"}),
            _mock_response(400, {"error": "delete blocked"}),
        ]
    )
    mock_async.post = AsyncMock(return_value=_mock_response(201, {"qrcode": {"base64": "data:image/png;base64,FRESHQR"}}))

    with (
        patch("app.services.whatsapp_service.httpx.AsyncClient", return_value=mock_async),
        patch("app.services.whatsapp_service._load_active_instance_name", return_value=None),
        patch("app.services.whatsapp_service._save_active_instance_name") as mock_save,
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        qr_res = asyncio.run(svc.create_and_get_qr(force_new=True))

    assert qr_res["state"] == "QR_READY"
    assert qr_res["qr_code"] == "data:image/png;base64,FRESHQR"
    assert svc.instance_name != original_name
    mock_save.assert_called_once_with(svc.instance_name, original_name)
