"""
Sincronización de días de crédito de clientes (`dias_credito`) con Defontana ERP
mediante condiciones de pago (`/api/Sale/GetPaymentConditions`, `UpdateClient`, `SaveClientExtended`).
"""

import logging
import re
from typing import Any

import httpx

logger = logging.getLogger(__name__)


def _format_rut_with_dots(rut: str) -> str:
    clean = str(rut).strip().upper().replace(" ", "")
    rut_no_dots = clean.replace(".", "")
    parts = rut_no_dots.split("-")
    if len(parts) == 2:
        body, dv = parts
        formatted_body = ""
        for i, ch in enumerate(reversed(body)):
            if i > 0 and i % 3 == 0:
                formatted_body = "." + formatted_body
            formatted_body = ch + formatted_body
        return f"{formatted_body}-{dv}"
    return clean


def _extract_condition_label_days(item: dict[str, Any]) -> set[int]:
    days_set: set[int] = set()
    for raw_field in (item.get("code"), item.get("name")):
        if not raw_field:
            continue
        for match in re.findall(r"\d+", str(raw_field)):
            try:
                days_set.add(int(match))
            except ValueError:
                pass
    return days_set


def get_payment_conditions(service: Any) -> list[dict[str, Any]]:
    """Obtiene las condiciones de pago configuradas en Defontana (GET /api/Sale/GetPaymentConditions)."""
    if not service.is_configured():
        return []
    url = f"{service.base_url}/api/Sale/GetPaymentConditions"
    try:
        headers = service._get_headers()
        with httpx.Client(timeout=15.0) as client_http:
            resp = client_http.get(url, headers=headers)
            if resp.status_code == 401:
                headers["Authorization"] = f"Bearer {service.get_token(force_refresh=True)}"
                resp = client_http.get(url, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        items = data.get("items") or []
        return [item for item in items if isinstance(item, dict)]
    except Exception as e:
        logger.warning("Error obteniendo condiciones de pago desde Defontana: %s", e)
        return []


def resolve_payment_condition_id(
    service: Any,
    dias_credito: int,
) -> tuple[str | None, list[dict[str, Any]]]:
    """
    Resuelve el código (`paymentConditionId`) en Defontana para una cantidad de días de crédito.
    Retorna (code | None, lista_de_condiciones).
    """
    conditions = get_payment_conditions(service)
    if not conditions:
        return None, []

    target_days = max(0, int(dias_credito or 0))
    if target_days == 0:
        for item in conditions:
            code = str(item.get("code") or "").strip()
            if not code:
                continue
            cond_type = str(item.get("type") or "").strip().lower()
            days_val = int(item.get("daysBetweenPayments") or 0)
            if cond_type == "cash" or days_val == 0 or "contado" in code.lower():
                return code, conditions
        return None, conditions

    credit_items = [
        item
        for item in conditions
        if str(item.get("code") or "").strip()
        and str(item.get("type") or "").strip().lower() != "cash"
        and "contado" not in str(item.get("code") or "").strip().lower()
    ]

    # 1. Coincidencia exacta en días configurados y número del nombre/código
    for item in credit_items:
        days_val = int(item.get("daysBetweenPayments") or 0)
        if days_val == target_days and target_days in _extract_condition_label_days(item):
            return str(item["code"]).strip(), conditions

    # 2. Coincidencia por número explícito en nombre o código (ej: "crédito 2" -> 2 días)
    for item in credit_items:
        if target_days in _extract_condition_label_days(item):
            return str(item["code"]).strip(), conditions

    # 3. Coincidencia por daysBetweenPayments
    for item in credit_items:
        if int(item.get("daysBetweenPayments") or 0) == target_days:
            return str(item["code"]).strip(), conditions

    return None, conditions


def create_client_with_credit(
    service: Any,
    cliente: Any,
    direccion: Any = None,
    payment_condition_id: str | None = None,
) -> dict[str, Any] | None:
    """Registra un cliente en Defontana incluyendo `dataBilling.paymentConditionId` vía SaveClientExtended."""
    if not cliente:
        return None
    rut = getattr(cliente, "rut", None) or (cliente.get("rut") if isinstance(cliente, dict) else None)
    if not rut:
        return None

    rut_formatted = _format_rut_with_dots(rut)
    name = (
        getattr(cliente, "nombre", None)
        or (cliente.get("nombre") if isinstance(cliente, dict) else None)
        or f"Cliente {rut_formatted}"
    )
    email = (
        getattr(cliente, "correo", None)
        or (cliente.get("correo") if isinstance(cliente, dict) else None)
        or ""
    )
    phone = (
        getattr(cliente, "celular", None)
        or (cliente.get("celular") if isinstance(cliente, dict) else None)
        or ""
    )

    addr_str = ""
    district_str = ""
    city_str = ""
    if direccion:
        addr_str = getattr(direccion, "direccion", None) or (direccion.get("direccion") if isinstance(direccion, dict) else "")
        district_str = getattr(direccion, "comuna", None) or (direccion.get("comuna") if isinstance(direccion, dict) else "")
        city_str = getattr(direccion, "ciudad", None) or (direccion.get("ciudad") if isinstance(direccion, dict) else "")

    address = (addr_str or "Sin Dirección").strip()
    district = (district_str or "Santiago").strip()
    city = (city_str or district_str or "Santiago").strip()

    payload: dict[str, Any] = {
        "legalCode": rut_formatted,
        "fileid": rut_formatted,
        "name": str(name)[:100],
        "address": str(address)[:100],
        "district": str(district)[:50],
        "city": str(city)[:50],
        "email": str(email)[:100],
        "business": "Particular",
        "giro": "Particular",
        "rubroId": "1",
        "customFields": [],
    }

    if payment_condition_id:
        if phone:
            payload["phone"] = str(phone)[:30]
        payload["dataBilling"] = {
            "sellerId": "VENDEDOR",
            "shopId": "Local",
            "paymentConditionId": str(payment_condition_id),
        }
        url = f"{service.base_url}/api/Sale/SaveClientExtended"
    else:
        url = f"{service.base_url}/api/Sale/SaveClient"

    try:
        headers = service._get_headers()
        with httpx.Client(timeout=20.0) as client_http:
            resp = client_http.post(url, json=payload, headers=headers)
            if resp.status_code == 401:
                headers["Authorization"] = f"Bearer {service.get_token(force_refresh=True)}"
                resp = client_http.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        if data.get("success", False):
            return {
                "fileID": rut_formatted,
                "legalCode": rut_formatted,
                "name": name,
                "success": True,
            }
        return service.resolve_client(rut_formatted)
    except Exception as e:
        logger.exception("Error al crear cliente con RUT %s en Defontana: %s", rut_formatted, e)
        return None


def update_client_with_credit(
    service: Any,
    cliente: Any,
    direccion: Any = None,
    client_data: dict[str, Any] | None = None,
    payment_condition_id: str | None = None,
) -> dict[str, Any] | None:
    """Actualiza cliente en Defontana preservando dataBilling y aplicando paymentConditionId."""
    if not cliente:
        return None
    rut = getattr(cliente, "rut", None) or (cliente.get("rut") if isinstance(cliente, dict) else None)
    if not rut:
        return None

    rut_formatted = _format_rut_with_dots(rut)
    file_id = (
        (client_data.get("fileID") if client_data else None)
        or (client_data.get("fileid") if client_data else None)
        or rut_formatted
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
    rubro_id = (client_data.get("rubroId") if client_data else None) or "1"

    payload: dict[str, Any] = {
        "legalCode": rut_formatted,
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

    data_billing: dict[str, Any] = {}
    seller_id = (client_data.get("sellerID") if client_data else None) or None
    shop_id = (client_data.get("localID") if client_data else None) or None
    price_list_raw = client_data.get("priceList") if client_data else None
    effective_payment = payment_condition_id or (client_data.get("paymentID") if client_data else None)
    if seller_id:
        data_billing["sellerId"] = str(seller_id)
    if shop_id:
        data_billing["shopId"] = str(shop_id)
    if price_list_raw not in (None, ""):
        try:
            data_billing["priceListId"] = float(price_list_raw)
        except (TypeError, ValueError):
            pass
    if effective_payment:
        data_billing["paymentConditionId"] = str(effective_payment)
    if data_billing:
        payload["dataBilling"] = data_billing

    url = f"{service.base_url}/api/Sale/UpdateClient"
    try:
        headers = service._get_headers()
        with httpx.Client(timeout=20.0) as client_http:
            resp = client_http.post(url, json=payload, headers=headers)
            if resp.status_code == 401:
                headers["Authorization"] = f"Bearer {service.get_token(force_refresh=True)}"
                resp = client_http.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        if data.get("success", False):
            return data
        return None
    except Exception as e:
        logger.warning("Error al actualizar cliente con RUT %s en Defontana: %s", rut_formatted, e)
        return None


def sync_client_credit_days(
    service: Any,
    cliente: Any,
    direccion: Any = None,
) -> tuple[bool, str | None, str]:
    """
    Sincroniza los días de crédito (`dias_credito`) de un cliente con su condición de pago
    en Defontana (`dataBilling.paymentConditionId`).
    Retorna (exito: bool, condicion_codigo: str | None, mensaje_usuario: str).
    """
    if not service.is_configured():
        return True, None, ""

    rut = getattr(cliente, "rut", None) or (cliente.get("rut") if isinstance(cliente, dict) else None)
    dias_credito = max(0, int(getattr(cliente, "dias_credito", 0) or 0))
    if not rut:
        return (
            False,
            None,
            "Cliente guardado, pero no tiene RUT registrado para sincronizar los días de crédito con Defontana.",
        )

    payment_code, conditions = resolve_payment_condition_id(service, dias_credito)
    if not conditions:
        return (
            False,
            None,
            "Cliente guardado localmente, pero no se pudieron consultar las condiciones de pago en Defontana.",
        )

    if not payment_code:
        available_labels = []
        for cond in conditions:
            code = str(cond.get("code") or "").strip()
            days_set = sorted(_extract_condition_label_days(cond))
            if str(cond.get("type") or "").strip().lower() == "cash" or int(cond.get("daysBetweenPayments") or 0) == 0:
                available_labels.append("0d (Contado)")
            elif days_set:
                available_labels.append(f"{days_set[0]}d ({code})")
            elif cond.get("daysBetweenPayments") is not None:
                available_labels.append(f"{cond['daysBetweenPayments']}d ({code})")
        avail_text = ", ".join(available_labels)
        return (
            False,
            None,
            f"Cliente guardado localmente, pero Defontana no tiene una condición de pago para {dias_credito} días (disponibles: {avail_text}).",
        )

    client_data = service.resolve_client(rut)
    if client_data:
        res = update_client_with_credit(
            service,
            cliente,
            direccion,
            client_data=client_data,
            payment_condition_id=payment_code,
        )
        if res:
            return (
                True,
                payment_code,
                f"Días de crédito ({dias_credito} d) sincronizados en Defontana ({payment_code}).",
            )
        return (
            False,
            payment_code,
            f"Cliente guardado localmente, pero falló la actualización de días de crédito ({dias_credito} d) en Defontana.",
        )

    res = create_client_with_credit(service, cliente, direccion, payment_condition_id=payment_code)
    if res:
        return (
            True,
            payment_code,
            f"Cliente y días de crédito ({dias_credito} d) sincronizados en Defontana ({payment_code}).",
        )
    return (
        False,
        payment_code,
        f"Cliente guardado localmente, pero no se pudo crear en Defontana con {dias_credito} días de crédito.",
    )
