from __future__ import annotations

import logging
import time
import traceback
from typing import Any

import httpx
from sqlalchemy import event

logger = logging.getLogger(__name__)


def format_rut_variants(rut: str) -> tuple[str, str]:
    """Retorna (rut_sin_puntos, rut_con_puntos) normalizados en mayúsculas."""
    clean = str(rut).strip().upper().replace(" ", "")
    rut_no_dots = clean.replace(".", "")
    parts = rut_no_dots.split("-")
    if len(parts) == 2 and parts[0]:
        body, dv = parts
        formatted_body = ""
        for i, ch in enumerate(reversed(body)):
            if i > 0 and i % 3 == 0:
                formatted_body = "." + formatted_body
            formatted_body = ch + formatted_body
        rut_with_dots = f"{formatted_body}-{dv}"
    else:
        rut_with_dots = clean
    return rut_no_dots, rut_with_dots


def _norm_txt(val: Any) -> str:
    return " ".join(str(val or "").strip().split()).lower()


def _maybe_record_log(**kwargs: Any) -> None:
    """Invoca record_defontana_log si está disponible en defontana_service (compatibilidad con rama QA)."""
    try:
        from app.services import defontana_service as df_mod

        fn = getattr(df_mod, "record_defontana_log", None)
        if callable(fn):
            fn(**kwargs)
    except Exception:
        pass


def update_client_resilient(
    service: Any,
    cliente: Any,
    direccion: Any = None,
    client_data: dict[str, Any] | None = None,
    *,
    session_hint: Any = None,
) -> dict[str, Any] | None:
    """
    Actualiza los datos (especialmente dirección de despacho y contacto) en Defontana vía POST /api/Sale/UpdateClient.
    Preserva legalCode real, fileid, rubroId y dataBilling, y reintenta variantes de RUT si el primero falla.
    """
    from app.services.defontana_service import _extract_defontana_error

    if not cliente:
        return None

    rut = getattr(cliente, "rut", None) or (cliente.get("rut") if isinstance(cliente, dict) else None)
    if not rut:
        logger.warning("No se puede actualizar cliente en Defontana sin RUT.")
        return None

    rut_no_dots, rut_formatted = format_rut_variants(rut)
    primary_legal_code = (
        (client_data.get("legalCode") if client_data else None)
        or (client_data.get("legalcode") if client_data else None)
        or rut_formatted
    )
    legal_code_candidates = [str(primary_legal_code).strip()]
    for alt_code in (rut_formatted, rut_no_dots):
        if alt_code and alt_code not in legal_code_candidates:
            legal_code_candidates.append(alt_code)

    file_id = (
        (client_data.get("fileID") if client_data else None)
        or (client_data.get("fileid") if client_data else None)
        or primary_legal_code
    )
    name = (
        getattr(cliente, "nombre", None)
        or (cliente.get("nombre") if isinstance(cliente, dict) else None)
        or (client_data.get("name") if client_data else None)
        or f"Cliente {rut_formatted}"
    )
    email = (
        getattr(cliente, "correo", None)
        or (cliente.get("correo") if isinstance(cliente, dict) else None)
        or (client_data.get("email") if client_data else None)
        or ""
    )
    phone = (
        getattr(cliente, "celular", None)
        or (cliente.get("celular") if isinstance(cliente, dict) else None)
        or (client_data.get("phone") if client_data else None)
        or ""
    )

    addr_str = ""
    district_str = ""
    city_str = ""
    if direccion:
        addr_str = getattr(direccion, "direccion", None) or (direccion.get("direccion") if isinstance(direccion, dict) else "")
        district_str = getattr(direccion, "comuna", None) or (direccion.get("comuna") if isinstance(direccion, dict) else "")
        city_str = getattr(direccion, "ciudad", None) or (direccion.get("ciudad") if isinstance(direccion, dict) else "")

    address = (addr_str or (client_data.get("address") if client_data else None) or "Sin Dirección").strip()
    district = (district_str or (client_data.get("district") if client_data else None) or "Santiago").strip()
    city = (city_str or district_str or (client_data.get("city") if client_data else None) or "Santiago").strip()

    business = (client_data.get("business") if client_data else None) or "Particular"
    giro = (client_data.get("giro") if client_data else None) or "Particular"
    rubro_id = (
        (client_data.get("rubroId") if client_data else None)
        or (client_data.get("rubroID") if client_data else None)
        or "1"
    )

    base_payload: dict[str, Any] = {
        "legalCode": legal_code_candidates[0],
        "fileid": str(file_id),
        "name": str(name)[:100],
        "address": str(address)[:100],
        "district": str(district)[:50],
        "city": str(city)[:50],
        "email": str(email)[:100],
        "phone": str(phone)[:30],
        "business": str(business)[:100],
        "giro": str(giro)[:100],
        "rubroId": str(rubro_id),
        "customFields": [],
    }

    if client_data:
        data_billing: dict[str, Any] = {}
        seller_id = client_data.get("sellerID") or client_data.get("sellerId")
        shop_id = client_data.get("localID") or client_data.get("shopId")
        price_list_raw = client_data.get("priceList") or client_data.get("priceListId")
        payment_id = client_data.get("paymentID") or client_data.get("paymentConditionId")
        if seller_id:
            data_billing["sellerId"] = str(seller_id)
        if shop_id:
            data_billing["shopId"] = str(shop_id)
        if price_list_raw not in (None, ""):
            try:
                data_billing["priceListId"] = float(price_list_raw)
            except (TypeError, ValueError):
                pass
        if payment_id:
            data_billing["paymentConditionId"] = str(payment_id)
        if data_billing:
            base_payload["dataBilling"] = data_billing

    url = f"{service.base_url}/api/Sale/UpdateClient"
    t_start = time.perf_counter()
    last_err = ""
    last_trace = ""

    for legal_code_candidate in legal_code_candidates:
        payload = dict(base_payload)
        payload["legalCode"] = legal_code_candidate
        try:
            headers = service._get_headers()
            with httpx.Client(timeout=20.0) as client_http:
                resp = client_http.post(url, json=payload, headers=headers)
                if resp.status_code == 401:
                    headers["Authorization"] = f"Bearer {service.get_token(force_refresh=True)}"
                    resp = client_http.post(url, json=payload, headers=headers)

                data = None
                try:
                    parsed = resp.json()
                    if isinstance(parsed, dict):
                        data = parsed
                except Exception:
                    data = None

                status_ok = getattr(resp, "is_success", 200 <= getattr(resp, "status_code", 200) < 300)
                if status_ok and isinstance(data, dict):
                    success = bool(data.get("success", False) or data.get("isSuccess", False))
                    msg = data.get("message") or data.get("exceptionMessage")
                    if success:
                        dur_ms = int((time.perf_counter() - t_start) * 1000)
                        logger.info(
                            "Cliente %s (%s) actualizado exitosamente en Defontana con dirección '%s, %s'",
                            legal_code_candidate,
                            name,
                            address,
                            district,
                        )
                        _maybe_record_log(
                            tipo_operacion="CLIENTE",
                            accion="ACTUALIZAR_CLIENTE",
                            estado="EXITOSO",
                            referencia=f"{legal_code_candidate} - {name}",
                            mensaje=f"Cliente actualizado en Defontana ({address}, {district}).",
                            duracion_ms=dur_ms,
                            session_hint=session_hint,
                        )
                        return data
                    last_err = str(msg or data)
                    last_trace = last_err
                    logger.warning(
                        "Defontana respondió no exitoso al actualizar cliente %s (legalCode=%s): %s",
                        rut_formatted,
                        legal_code_candidate,
                        last_err,
                    )
                else:
                    resp.raise_for_status()
        except Exception as e:
            last_err = _extract_defontana_error(e)
            last_trace = traceback.format_exc()
            logger.warning(
                "Error al actualizar cliente con RUT %s (legalCode=%s) en Defontana: %s",
                rut_formatted,
                legal_code_candidate,
                last_err,
            )

    if last_err:
        service._last_update_client_error = last_err
        _maybe_record_log(
            tipo_operacion="CLIENTE",
            accion="ACTUALIZAR_CLIENTE",
            estado="FALLIDO",
            referencia=f"{rut_formatted} - {name}",
            mensaje=f"Error al actualizar cliente {rut_formatted}: {last_err}",
            error=last_trace or last_err,
            duracion_ms=int((time.perf_counter() - t_start) * 1000),
            session_hint=session_hint,
        )
    return None


def sync_order_client_address_before_save(
    service: Any,
    order: Any,
    session: Any,
    *,
    addr_val: str,
    dist_val: str,
    city_val: str,
    dispatch_address: str,
    dispatch_district: str,
    dispatch_city: str,
    dispatch_full: str,
    auto_commit: bool,
) -> tuple[dict[str, Any] | None, str | None]:
    """
    Resuelve o crea el cliente en Defontana y garantiza que su dirección de despacho
    en el ERP coincida con la del pedido antes de enviar SaveOrder.
    Si la dirección difiere y UpdateClient falla, aborta retornando mensaje de error.
    """
    from app.services.defontana_service import _extract_defontana_error

    client_data: dict[str, Any] | None = None
    if not (order.cliente and order.cliente.rut):
        return None, None

    client_data = service.resolve_client(order.cliente.rut)
    existed_before = client_data is not None
    if not client_data:
        logger.info(
            "Cliente RUT %s no encontrado en Defontana. Registrando cliente automáticamente...",
            order.cliente.rut,
        )
        created_data = service.create_client(order.cliente, order.direccion)
        if created_data:
            resolved = service.resolve_client(order.cliente.rut)
            client_data = resolved or created_data

    if client_data and order.direccion:
        def_address = (client_data.get("address") or "").strip()
        def_district = (client_data.get("district") or "").strip()
        def_city = (client_data.get("city") or "").strip()

        address_differs = bool(
            addr_val
            and (
                _norm_txt(def_address) != _norm_txt(addr_val)
                or (dist_val and _norm_txt(def_district) != _norm_txt(dist_val))
                or (city_val and _norm_txt(def_city) != _norm_txt(city_val))
            )
        )

        should_sync_addr = (
            (existed_before and (address_differs or not def_address or def_address == "Sin Dirección"))
            or (not existed_before and bool(def_address) and address_differs)
        )

        if should_sync_addr:
            logger.info(
                "Dirección de despacho del pedido ('%s, %s') no coincide o no existe en Defontana ('%s, %s') para cliente %s. Actualizando cliente en Defontana...",
                addr_val,
                dist_val,
                def_address,
                def_district,
                order.cliente.rut,
            )
            service._last_update_client_error = None
            update_res = None
            try:
                update_res = service.update_client(order.cliente, order.direccion, client_data=client_data)
            except Exception as exc:
                service._last_update_client_error = _extract_defontana_error(exc)
                logger.warning("No se pudo actualizar la dirección del cliente %s en Defontana: %s", order.cliente.rut, exc)

            if update_res:
                client_data["address"] = dispatch_address
                client_data["district"] = dispatch_district
                client_data["city"] = dispatch_city
            elif address_differs:
                detail_err = getattr(service, "_last_update_client_error", None)
                err_msg = (
                    f"No se pudo actualizar la dirección de despacho ('{dispatch_full}') en Defontana "
                    f"(ERP mantiene '{def_address}, {def_district}')"
                )
                if detail_err:
                    err_msg = f"{err_msg}: {detail_err}"
                order.defontana_sincronizado = False
                order.defontana_error = err_msg
                if auto_commit:
                    session.commit()
                logger.error("Pedido %s abortado en Defontana para evitar despacho a dirección errónea: %s", order.id, err_msg)
                return None, err_msg
        else:
            logger.info(
                "Cliente RUT %s ya cuenta con la dirección de despacho '%s' en Defontana.",
                order.cliente.rut,
                dispatch_full,
            )

    return client_data, None


def sync_customer_address_to_defontana(customer: Any, address: Any) -> None:
    """Sincroniza proactivamente una dirección de cliente con Defontana ERP si está configurado."""
    try:
        from app.services.defontana_service import DefontanaService

        defontana = DefontanaService()
        if defontana.is_configured() and getattr(customer, "rut", None):
            client_data = defontana.resolve_client(customer.rut)
            if client_data:
                defontana.update_client(customer, address, client_data=client_data)
            else:
                defontana.create_client(customer, address)
    except Exception as exc:
        logger.warning(
            "No se pudo sincronizar proactivamente dirección de cliente %s en Defontana: %s",
            getattr(customer, "rut", None),
            exc,
        )


def schedule_address_sync_on_commit(database: Any, entity: Any) -> None:
    """Programa sincronización post-commit cuando se actualiza una dirección principal activa."""
    if getattr(entity, "__tablename__", None) != "direcciones":
        return
    if not (getattr(entity, "principal", False) and getattr(entity, "activo", True)):
        return

    from types import SimpleNamespace
    from app.models.entities import Cliente

    customer = database.get(Cliente, getattr(entity, "cliente_id", None))
    if not customer or getattr(customer, "eliminado_at", None) or not getattr(customer, "rut", None):
        return

    customer_snapshot = SimpleNamespace(
        rut=customer.rut,
        nombre=customer.nombre,
        correo=customer.correo,
        celular=customer.celular,
    )
    address_snapshot = SimpleNamespace(
        direccion=getattr(entity, "direccion", None),
        comuna=getattr(entity, "comuna", None),
    )

    pending = database.info.setdefault("_pending_defontana_addr_sync", {})
    pending[str(getattr(entity, "id", id(entity)))] = (customer_snapshot, address_snapshot)

    if database.info.get("_defontana_addr_hook_registered"):
        return
    database.info["_defontana_addr_hook_registered"] = True

    @event.listens_for(database, "after_commit", once=True)
    def _after_commit_sync_address(session: Any) -> None:
        session.info.pop("_defontana_addr_hook_registered", None)
        items = list(session.info.pop("_pending_defontana_addr_sync", {}).values())
        if not items:
            return
        from app.services.defontana_service import DefontanaService

        # Si el endpoint ya usa sync_client (ej. rama QA), evitar duplicar llamadas a Defontana
        if hasattr(DefontanaService, "sync_client"):
            return

        for cust_snap, addr_snap in items:
            sync_customer_address_to_defontana(cust_snap, addr_snap)
