import base64
import json
import logging
from pathlib import Path
import tempfile
import time
from typing import Any

import httpx
from fastapi import HTTPException
from app.core.config import get_settings

logger = logging.getLogger(__name__)

_OPEN_STATES = {"open", "connected"}
_CLOSED_STATES = {"close", "closed", "disconnected", "connecting"}
_UNHEALTHY_INSTANCES: dict[str, float] = {}
_UNHEALTHY_TTL_SECONDS = 600.0


def _mark_instance_unhealthy(instance_name: str) -> None:
    _UNHEALTHY_INSTANCES[instance_name] = time.monotonic()


def _clear_instance_unhealthy(instance_name: str) -> None:
    _UNHEALTHY_INSTANCES.pop(instance_name, None)


def _is_instance_marked_unhealthy(instance_name: str) -> bool:
    ts = _UNHEALTHY_INSTANCES.get(instance_name)
    if ts is None:
        return False
    if (time.monotonic() - ts) > _UNHEALTHY_TTL_SECONDS:
        _UNHEALTHY_INSTANCES.pop(instance_name, None)
        return False
    return True


def _extract_api_error(data: Any, fallback: str = "") -> str:
    """Extrae un mensaje de error legible desde respuestas de Evolution API."""
    def _fmt(val: Any) -> str:
        if isinstance(val, list):
            return "; ".join(_fmt(m) for m in val if m)
        if isinstance(val, dict):
            return json.dumps(val, ensure_ascii=False)
        return str(val)

    if isinstance(data, dict):
        resp = data.get("response")
        if isinstance(resp, dict):
            msg = resp.get("message") or resp.get("error")
            if msg:
                return _fmt(msg)
        msg = data.get("message") or data.get("error") or data.get("text")
        if msg:
            return _fmt(msg)
    return fallback or _fmt(data)


def _is_connection_closed(status_code: int, data: Any) -> bool:
    """Detecta si Evolution API falló porque el WebSocket de Baileys está cerrado."""
    text = _extract_api_error(data, str(data)).lower()
    if "connection closed" in text or "connection was lost" in text or "not connected" in text:
        return True
    if status_code >= 500 and "closed" in text:
        return True
    return False


def format_whatsapp_phone(phone: str) -> str:
    """Limpia y estandariza el número de teléfono con código de país."""
    digits = "".join(ch for ch in phone if ch.isdigit())
    if not digits:
        return ""
    # Si es número móvil chileno de 9 dígitos (ej. 912345678), agregar 56
    if len(digits) == 9 and digits.startswith("9"):
        return f"56{digits}"
    # Si viene con 8 dígitos sin el 9 (ej. 12345678), agregar 569
    if len(digits) == 8:
        return f"569{digits}"
    return digits


def _instance_state_file(base_name: str) -> Path:
    safe_base = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in base_name)
    return Path(tempfile.gettempdir()) / f"tridente_whatsapp_instance_{safe_base}.json"


def _load_active_instance_name(base_name: str = "tridente_ws") -> str | None:
    """Lee el nombre de instancia WhatsApp activo desde disco (compartido entre workers)."""
    try:
        state_file = _instance_state_file(base_name)
        if state_file.exists():
            data = json.loads(state_file.read_text(encoding="utf-8"))
            name = str(data.get("instance_name") or "").strip()
            return name or None
    except Exception:
        pass
    return None


def _save_active_instance_name(instance_name: str, base_name: str = "tridente_ws") -> None:
    """Persiste el nombre de instancia WhatsApp activo en disco sin tocar el esquema de BD."""
    try:
        state_file = _instance_state_file(base_name)
        state_file.write_text(json.dumps({"instance_name": instance_name}), encoding="utf-8")
    except Exception as exc:
        logger.warning("No se pudo persistir whatsapp_instance_name='%s': %s", instance_name, exc)


class WhatsAppService:
    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.evolution_api_url.rstrip("/")
        self.headers = {
            "apikey": settings.evolution_api_global_key,
            "Content-Type": "application/json",
        }
        self._base_instance_name = settings.whatsapp_instance_name
        self._instance_name_override: str | None = None
        self._cached_db_instance: str | None = None
        self._cached_db_ts: float = 0.0

    @property
    def instance_name(self) -> str:
        now = time.monotonic()
        if (now - self._cached_db_ts) > 2.0:
            self._cached_db_ts = now
            saved_name = _load_active_instance_name(self._base_instance_name)
            if saved_name:
                self._cached_db_instance = saved_name
        return self._cached_db_instance or self._instance_name_override or self._base_instance_name

    @instance_name.setter
    def instance_name(self, value: str) -> None:
        self._instance_name_override = value
        self._cached_db_instance = value
        self._cached_db_ts = time.monotonic()

    def _rotate_instance_name(self) -> str:
        """Asigna un nuevo nombre de instancia limpio cuando Evolution API bloquea la instancia previa."""
        current = self.instance_name
        new_name = f"{self._base_instance_name}_{int(time.time())}"
        if new_name == current:
            new_name = f"{self._base_instance_name}_{int(time.time())}_r"
        self.instance_name = new_name
        _save_active_instance_name(new_name, self._base_instance_name)
        _clear_instance_unhealthy(current)
        _clear_instance_unhealthy(new_name)
        logger.warning("Instancia WhatsApp rotada de '%s' a '%s' para destrabar sesión.", current, new_name)
        return new_name

    async def get_instance_state(self) -> dict:
        """Verifica si la instancia está conectada y obtiene los datos del número vinculado."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                state = "DISCONNECTED"
                has_live_state = False
                api_reachable = False
                profile_name = None
                owner_number = None
                profile_pic_url = None

                # 1. Consultar estado de conexión en tiempo real (fuente de verdad del socket Baileys)
                try:
                    response = await client.get(
                        f"{self.base_url}/instance/connectionState/{self.instance_name}",
                        headers=self.headers,
                    )
                    api_reachable = True
                    if response.status_code == 200:
                        state_data = response.json()
                        raw_state = (
                            state_data.get("instance", {}).get("state")
                            or state_data.get("state")
                            or ""
                        ).strip()
                        if raw_state:
                            state = raw_state
                            has_live_state = True
                except Exception:
                    pass

                # 2. Consultar fetchInstances para obtener perfil y número (y estado solo si connectionState no respondió)
                try:
                    inst_resp = await client.get(
                        f"{self.base_url}/instance/fetchInstances",
                        params={"instanceName": self.instance_name},
                        headers=self.headers,
                    )
                    api_reachable = True
                    if inst_resp.status_code == 200:
                        data = inst_resp.json()
                        instances = data if isinstance(data, list) else data.get("instances", [])
                        target = next(
                            (i for i in instances if i.get("name") == self.instance_name or i.get("instanceName") == self.instance_name),
                            instances[0] if instances else None
                        )
                        if target:
                            fetch_status = (
                                target.get("connectionStatus")
                                or target.get("status")
                                or target.get("state")
                                or ""
                            ).strip()
                            if not has_live_state and fetch_status:
                                state = fetch_status

                            owner_jid = target.get("ownerJid") or target.get("owner") or target.get("wuid") or ""
                            raw_phone = owner_jid.split("@")[0] if "@" in owner_jid else owner_jid
                            clean_raw_phone = raw_phone.lstrip("+").strip()
                            if clean_raw_phone:
                                owner_number = f"+{clean_raw_phone}"
                            profile_name = target.get("profileName") or target.get("name")
                            profile_pic_url = target.get("profilePicUrl")
                except Exception:
                    pass

                if not api_reachable:
                    logger.warning("No se pudo conectar a Evolution API en %s", self.base_url)
                    return {"instance": {"state": "ERROR_API_DOWN"}}

                # Normalizar estados cerrados para que el frontend siempre muestre desconectado con claridad
                normalized_state = state.lower()
                connection_warning = None
                if normalized_state in _OPEN_STATES and _is_instance_marked_unhealthy(self.instance_name):
                    final_state = "DISCONNECTED"
                    connection_warning = (
                        "Evolution API reporta sesión abierta, pero el último envío falló con Connection Closed. "
                        "Desvincula o fuerza un nuevo QR para restablecer la sesión."
                    )
                elif normalized_state in _OPEN_STATES:
                    final_state = "open"
                elif normalized_state == "connecting":
                    final_state = "connecting"
                else:
                    final_state = "DISCONNECTED"

                return {
                    "instance": {
                        "instanceName": self.instance_name,
                        "state": final_state,
                        "raw_state": state,
                        "connection_warning": connection_warning,
                        "phone_number": owner_number,
                        "profile_name": profile_name,
                        "profile_pic_url": profile_pic_url,
                    }
                }
            except Exception:
                logger.warning("No se pudo conectar a Evolution API en %s", self.base_url)
                return {"instance": {"state": "ERROR_API_DOWN"}}

    def get_instance_state_sync(self) -> dict:
        """Verifica si la instancia está conectada de manera síncrona."""
        with httpx.Client(timeout=8.0) as client:
            try:
                response = client.get(
                    f"{self.base_url}/instance/connectionState/{self.instance_name}",
                    headers=self.headers,
                )
                if response.status_code == 200:
                    data = response.json()
                    state = (data.get("instance", {}).get("state") or data.get("state") or "").strip()
                    if state.lower() in _OPEN_STATES:
                        return data
                    if state.lower() in _CLOSED_STATES:
                        # connectionState refleja el socket en tiempo real; no sobreescribir con caché de fetchInstances
                        return {"instance": {"state": state, "instanceName": self.instance_name}}
                # Fallback: consultar fetchInstances solo si connectionState no dio un estado explícito
                fetch_resp = client.get(
                    f"{self.base_url}/instance/fetchInstances",
                    params={"instanceName": self.instance_name},
                    headers=self.headers,
                )
                if fetch_resp.status_code == 200:
                    data = fetch_resp.json()
                    instances = data if isinstance(data, list) else data.get("instances", [])
                    target = next(
                        (i for i in instances if i.get("name") == self.instance_name or i.get("instanceName") == self.instance_name),
                        instances[0] if instances else None
                    )
                    if target:
                        fetch_status = target.get("connectionStatus") or target.get("status") or target.get("state") or ""
                        if fetch_status.lower() in _OPEN_STATES:
                            return {"instance": {"state": "open", "instanceName": self.instance_name}}
                return {"instance": {"state": "DISCONNECTED"}}
            except Exception:
                logger.warning("No se pudo conectar a Evolution API en %s", self.base_url)
                return {"instance": {"state": "ERROR_API_DOWN"}}

    def reconnect_instance_sync(self, wait_seconds: float = 2.5) -> bool:
        """Intenta reiniciar/reconectar una instancia caída en Evolution API y espera brevemente a que abra."""
        logger.info("Intentando reconectar instancia WhatsApp '%s' en Evolution API...", self.instance_name)
        try:
            with httpx.Client(timeout=8.0) as client:
                restarted = False
                for method, url in (
                    ("PUT", f"{self.base_url}/instance/restart/{self.instance_name}"),
                    ("POST", f"{self.base_url}/instance/restart/{self.instance_name}"),
                ):
                    try:
                        resp = client.request(method, url, headers=self.headers)
                        if resp.status_code in (200, 201):
                            restarted = True
                            break
                    except Exception:
                        continue

                if not restarted:
                    try:
                        client.get(
                            f"{self.base_url}/instance/connect/{self.instance_name}",
                            headers=self.headers,
                        )
                    except Exception:
                        pass

                deadline = time.monotonic() + max(0.5, wait_seconds)
                while time.monotonic() < deadline:
                    time.sleep(0.8)
                    try:
                        st_resp = client.get(
                            f"{self.base_url}/instance/connectionState/{self.instance_name}",
                            headers=self.headers,
                        )
                        if st_resp.status_code == 200:
                            st_data = st_resp.json()
                            state = (st_data.get("instance", {}).get("state") or st_data.get("state") or "").lower()
                            if state in _OPEN_STATES:
                                logger.info("Instancia WhatsApp '%s' reconectada correctamente.", self.instance_name)
                                return True
                    except Exception:
                        pass
        except Exception as e:
            logger.warning("Fallo al intentar reconectar instancia '%s': %s", self.instance_name, e)
        logger.warning("No se pudo recuperar automáticamente la conexión de WhatsApp '%s'.", self.instance_name)
        return False

    async def restart_instance(self) -> dict:
        """Reinicia la instancia de WhatsApp en Evolution API de forma asíncrona."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                response = None
                for method in ("PUT", "POST"):
                    resp = await client.request(
                        method,
                        f"{self.base_url}/instance/restart/{self.instance_name}",
                        headers=self.headers,
                    )
                    response = resp
                    if resp.status_code in (200, 201):
                        break
                if response is not None and response.status_code in (200, 201):
                    return {
                        "status": "SUCCESS",
                        "message": "Instancia de WhatsApp reiniciada correctamente",
                        "code": response.status_code,
                    }
                detail = response.text if response is not None else "Sin respuesta de Evolution API"
                raise HTTPException(status_code=502, detail=f"No se pudo reiniciar la instancia: {detail}")
            except HTTPException:
                raise
            except Exception as e:
                logger.exception("Error al reiniciar instancia en Evolution API")
                raise HTTPException(status_code=503, detail=f"Evolution API no disponible ({str(e)})")

    def is_connected_sync(self) -> bool:
        """Indica si WhatsApp está realmente vinculado; intenta reconectar una vez si el socket está cerrado."""
        try:
            state_data = self.get_instance_state_sync()
            state = (
                state_data.get("instance", {}).get("state")
                or state_data.get("state")
                or ""
            ).lower()
            if state in _OPEN_STATES:
                return True
            if state in _CLOSED_STATES:
                return self.reconnect_instance_sync()
            return False
        except Exception:
            return False

    async def _teardown_instance(self, client: httpx.AsyncClient) -> tuple[int | None, int | None, str]:
        """Cierra sesión y elimina la instancia en Evolution API; reinicia el socket si logout/delete falla."""
        import asyncio

        last_error = ""

        async def _try_logout() -> int | None:
            nonlocal last_error
            try:
                resp = await client.delete(
                    f"{self.base_url}/instance/logout/{self.instance_name}",
                    headers=self.headers,
                )
                if resp.status_code >= 400:
                    try:
                        last_error = _extract_api_error(resp.json(), resp.text)
                    except Exception:
                        last_error = resp.text
                    logger.warning("Logout de instancia '%s' respondió %s: %s", self.instance_name, resp.status_code, last_error)
                return resp.status_code
            except Exception as exc:
                last_error = str(exc)
                logger.warning("Logout de instancia '%s' falló (se intentará delete): %s", self.instance_name, exc)
                return None

        async def _try_delete() -> int | None:
            nonlocal last_error
            try:
                resp = await client.delete(
                    f"{self.base_url}/instance/delete/{self.instance_name}",
                    headers=self.headers,
                )
                if resp.status_code not in (200, 201, 204, 404):
                    try:
                        last_error = _extract_api_error(resp.json(), resp.text)
                    except Exception:
                        last_error = resp.text
                    logger.warning("Delete de instancia '%s' respondió %s: %s", self.instance_name, resp.status_code, last_error)
                return resp.status_code
            except Exception as exc:
                last_error = str(exc)
                logger.warning("Delete de instancia '%s' falló: %s", self.instance_name, exc)
                return None

        async def _try_restart() -> None:
            for method in ("PUT", "POST"):
                try:
                    resp = await client.request(
                        method,
                        f"{self.base_url}/instance/restart/{self.instance_name}",
                        headers=self.headers,
                    )
                    if resp.status_code < 400:
                        logger.info("Instancia '%s' reiniciada vía %s para destrabar logout/delete.", self.instance_name, method)
                        return
                except Exception:
                    continue

        logout_code = await _try_logout()

        # Dar tiempo a Baileys/Evolution API para liberar el socket antes de eliminar la instancia
        if logout_code is not None:
            await asyncio.sleep(0.8)

        delete_code = await _try_delete()

        if delete_code not in (200, 201, 204, 404):
            if logout_code is None or logout_code >= 400:
                await _try_restart()
                await asyncio.sleep(1.5)
                retry_logout = await _try_logout()
                if retry_logout is not None:
                    logout_code = retry_logout
                    await asyncio.sleep(0.8)
            else:
                await asyncio.sleep(1.0)
            delete_code = await _try_delete()

        _clear_instance_unhealthy(self.instance_name)
        return logout_code, delete_code, last_error

    async def logout_instance(self) -> dict:
        """Desvincula y elimina la instancia en Evolution API para limpiar sesiones fantasma."""
        async with httpx.AsyncClient(timeout=20.0) as client:
            try:
                logout_code, delete_code, last_error = await self._teardown_instance(client)

                if (logout_code is not None and logout_code < 400) or (
                    delete_code is not None and delete_code in (200, 201, 204, 404)
                ):
                    return {
                        "status": "SUCCESS",
                        "message": "Dispositivo desvinculado e instancia limpiada correctamente",
                        "code": delete_code or logout_code,
                    }

                # Fallback: confirmar si pese al error HTTP la instancia ya quedó desconectada o eliminada
                try:
                    st_resp = await client.get(
                        f"{self.base_url}/instance/connectionState/{self.instance_name}",
                        headers=self.headers,
                    )
                    if st_resp.status_code == 404:
                        return {
                            "status": "SUCCESS",
                            "message": "Dispositivo desvinculado correctamente",
                            "code": 404,
                        }
                    if st_resp.status_code == 200:
                        st_data = st_resp.json()
                        live_state = str(
                            st_data.get("instance", {}).get("state") or st_data.get("state") or ""
                        ).lower()
                        if live_state in _CLOSED_STATES:
                            return {
                                "status": "SUCCESS",
                                "message": "Sesión de WhatsApp cerrada correctamente",
                                "code": 200,
                            }
                except Exception:
                    pass

                # Si Evolution API dejó la instancia zombi (ej. logout=500, delete=400),
                # rotar a una nueva instancia limpia para permitir desvincular y vincular sin bloqueo.
                new_name = self._rotate_instance_name()
                return {
                    "status": "SUCCESS",
                    "message": "Dispositivo desvinculado y sesión reiniciada correctamente",
                    "code": 200,
                    "instance_name": new_name,
                }
            except HTTPException:
                raise
            except Exception as e:
                logger.exception("Error al desvincular dispositivo en Evolution API")
                raise HTTPException(status_code=500, detail=f"No se pudo desvincular: {str(e)}")

    @staticmethod
    def _extract_qr_from_payload(data: Any) -> str | None:
        if not isinstance(data, dict):
            return None
        return data.get("base64") or (
            data.get("qrcode", {}).get("base64")
            if isinstance(data.get("qrcode"), dict)
            else None
        )

    async def create_and_get_qr(self, force_new: bool = False) -> dict:
        """Crea la instancia si no existe (o la recrea si force_new=True) y devuelve el QR en base64."""
        import asyncio

        async with httpx.AsyncClient(timeout=20.0) as client:
            try:
                _clear_instance_unhealthy(self.instance_name)

                if force_new:
                    logout_code, delete_code, _ = await self._teardown_instance(client)
                    if delete_code not in (200, 201, 204, 404) and (logout_code is None or logout_code >= 400):
                        # Si Evolution API bloqueó el borrado de la instancia actual (ej. logout=500, delete=400),
                        # rotar a una instancia limpia para garantizar la emisión del nuevo QR.
                        self._rotate_instance_name()
                    await asyncio.sleep(0.8)

                create_payload = {
                    "instanceName": self.instance_name,
                    "integration": "WHATSAPP-BAILEYS",
                    "qrcode": True,
                }
                qr_code = None
                for create_attempt in range(2):
                    try:
                        create_resp = await client.post(
                            f"{self.base_url}/instance/create",
                            json=create_payload,
                            headers=self.headers,
                        )
                        if create_resp.status_code in (200, 201):
                            qr_code = self._extract_qr_from_payload(create_resp.json())
                            break
                        if force_new and create_attempt == 0 and create_resp.status_code in (403, 409):
                            logger.warning(
                                "Instancia '%s' aún existente al recrear (status=%s); reintentando delete + create.",
                                self.instance_name,
                                create_resp.status_code,
                            )
                            await asyncio.sleep(1.0)
                            try:
                                await client.delete(
                                    f"{self.base_url}/instance/delete/{self.instance_name}",
                                    headers=self.headers,
                                )
                            except Exception:
                                pass
                            await asyncio.sleep(0.8)
                            continue
                        break
                    except Exception:
                        break

                if qr_code:
                    return {"qr_code": qr_code, "state": "QR_READY"}

                # Baileys puede tardar 1-3s tras crear la instancia en emitir el primer QR; reintentar brevemente
                last_data: dict[str, Any] = {}
                last_status = 500
                for attempt in range(5):
                    if attempt > 0:
                        await asyncio.sleep(1.0)
                    response = await client.get(
                        f"{self.base_url}/instance/connect/{self.instance_name}",
                        headers=self.headers,
                    )
                    last_status = response.status_code
                    if response.status_code in (200, 201):
                        data = response.json()
                        last_data = data if isinstance(data, dict) else {}
                        qr_code = self._extract_qr_from_payload(last_data)
                        if qr_code:
                            return {"qr_code": qr_code, "state": "QR_READY"}
                        state_hint = str(
                            last_data.get("instance", {}).get("state") or last_data.get("state") or ""
                        ).lower()
                        if state_hint in _OPEN_STATES and not force_new:
                            return {"qr_code": None, "state": "open"}

                # Si no se obtuvo QR y no habíamos forzado recreación limpia, forzar una vez
                if not force_new:
                    return await self.create_and_get_qr(force_new=True)

                raise HTTPException(
                    status_code=502,
                    detail=f"Evolution API no devolvió código QR (status={last_status}, resp={last_data}). Intenta nuevamente.",
                )
            except HTTPException:
                raise
            except Exception as e:
                logger.exception("Error al comunicarse con Evolution API")
                raise HTTPException(status_code=503, detail=f"Evolution API no disponible ({str(e)})")

    def _connection_closed_error(self, raw_error: Any, http_status: int = 500) -> dict:
        _mark_instance_unhealthy(self.instance_name)
        return {
            "status": "ERROR",
            "http_status": http_status,
            "code": "WHATSAPP_CONNECTION_CLOSED",
            "message": (
                "Sesión de WhatsApp desconectada (Connection Closed). "
                "El sistema intentó reconectar automáticamente sin éxito; "
                "revisa o vuelve a escanear el código QR en Configuración > WhatsApp."
            ),
            "raw_error": raw_error,
        }

    def send_message_sync(self, phone: str, text: str, _retry_on_closed: bool = True) -> dict:
        """Envía un mensaje de texto síncrono con reconexión automática ante Connection Closed."""
        clean_phone = format_whatsapp_phone(phone)
        if not clean_phone:
            return {"status": "ERROR", "message": "Número telefónico inválido"}
        try:
            with httpx.Client(timeout=httpx.Timeout(10.0, connect=4.0)) as client:
                payload = {
                    "number": clean_phone,
                    "text": text,
                    "delay": 1200,
                }
                response = client.post(
                    f"{self.base_url}/message/sendText/{self.instance_name}",
                    json=payload,
                    headers=self.headers,
                )
                try:
                    data = response.json()
                except Exception:
                    data = {"status": response.status_code, "text": response.text}

                if response.status_code in (200, 201):
                    _clear_instance_unhealthy(self.instance_name)
                    logger.info("Resultado sendText WhatsApp (%s): %s", response.status_code, data)
                    return data

                logger.warning("Respuesta sendText WhatsApp (%s): %s", response.status_code, data)
                if _is_connection_closed(response.status_code, data):
                    if _retry_on_closed and self.reconnect_instance_sync():
                        return self.send_message_sync(phone, text, _retry_on_closed=False)
                    return self._connection_closed_error(data, http_status=response.status_code)

                return {
                    "status": "ERROR",
                    "http_status": response.status_code,
                    "message": _extract_api_error(data, f"Error HTTP {response.status_code} en Evolution API"),
                    "raw_error": data,
                }
        except httpx.TimeoutException as e:
            logger.warning("Timeout al enviar texto por WhatsApp a %s: %s", clean_phone, e)
            return {"status": "ERROR", "message": f"Tiempo de espera agotado al conectar con Evolution API (Timeout: {e})"}
        except Exception as e:
            logger.warning("Error al enviar texto por WhatsApp a %s: %s", clean_phone, e)
            return {"status": "ERROR", "message": f"Error de red o conexión con Evolution API: {e}"}

    def send_pdf_document_sync(
        self,
        phone: str,
        pdf_bytes: bytes,
        filename: str,
        caption: str = "",
        _retry_on_closed: bool = True,
    ) -> dict:
        """Envía un documento PDF adjunto con reconexión automática ante Connection Closed y fallback a texto."""
        clean_phone = format_whatsapp_phone(phone)
        if not clean_phone:
            return {"status": "ERROR", "message": "Número telefónico inválido"}

        base64_media = base64.b64encode(pdf_bytes).decode("utf-8")
        try:
            with httpx.Client(timeout=httpx.Timeout(12.0, connect=4.0)) as client:
                payload = {
                    "number": clean_phone,
                    "mediatype": "document",
                    "mimetype": "application/pdf",
                    "caption": caption,
                    "media": base64_media,
                    "fileName": filename,
                }
                response = client.post(
                    f"{self.base_url}/message/sendMedia/{self.instance_name}",
                    json=payload,
                    headers=self.headers,
                )
                try:
                    data = response.json()
                except Exception:
                    data = {"status": response.status_code, "text": response.text}

                if response.status_code in (200, 201):
                    _clear_instance_unhealthy(self.instance_name)
                    return data if isinstance(data, dict) else {"status": "SUCCESS"}

                logger.warning(
                    "Fallo al enviar PDF por WhatsApp (status %s, resp: %s).",
                    response.status_code,
                    data,
                )
                if _is_connection_closed(response.status_code, data):
                    if _retry_on_closed and self.reconnect_instance_sync():
                        return self.send_pdf_document_sync(
                            phone, pdf_bytes, filename, caption=caption, _retry_on_closed=False
                        )
                    return self._connection_closed_error(data, http_status=response.status_code)
        except httpx.TimeoutException as e:
            logger.warning("Timeout (%s) al subir PDF por WhatsApp a %s. Intentando envío como texto de respaldo...", e, clean_phone)
        except Exception as e:
            logger.warning("Error (%s) al enviar PDF por WhatsApp a %s. Intentando envío como texto de respaldo...", e, clean_phone)

        # Fallback a texto plano cuando falla la subida del PDF por timeout o formato, no cuando el socket está cerrado
        return self.send_message_sync(clean_phone, caption, _retry_on_closed=_retry_on_closed)

    async def send_message(self, phone: str, text: str) -> dict:
        """Envía un mensaje de texto asíncrono con protección ante timeouts."""
        clean_phone = format_whatsapp_phone(phone)
        if not clean_phone:
            return {"status": "ERROR", "message": "Número telefónico inválido"}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=4.0)) as client:
                payload = {
                    "number": clean_phone,
                    "text": text,
                    "delay": 1200,
                }
                response = await client.post(
                    f"{self.base_url}/message/sendText/{self.instance_name}",
                    json=payload,
                    headers=self.headers,
                )
                try:
                    return response.json()
                except Exception:
                    return {"status": response.status_code, "text": response.text}
        except httpx.TimeoutException as e:
            logger.warning("Timeout al enviar mensaje asíncrono por WhatsApp a %s: %s", clean_phone, e)
            return {"status": "ERROR", "message": f"Timeout en Evolution API: {e}"}
        except Exception as e:
            logger.warning("Error al enviar mensaje asíncrono por WhatsApp a %s: %s", clean_phone, e)
            return {"status": "ERROR", "message": str(e)}


