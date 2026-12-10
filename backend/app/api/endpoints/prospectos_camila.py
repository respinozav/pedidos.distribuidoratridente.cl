from datetime import UTC, datetime
import html
from typing import Annotated, List
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy import desc, func, select

from app.api.dependencies import DatabaseSession, SuperAdminUser
from app.models.entities import LogCorreoProspecto, ProspectoCamilaPreferencia
from app.schemas.prospectos_camila import (
    ConfiguracionProspectosCamilaResponse,
    ConfiguracionProspectosCamilaUpdate,
    LogCorreoProspectoResponse,
    ProspectoCamilaPage,
    ProspectoPreferenciaUpdate,
)
from app.services.prospectos_camila import (
    get_or_create_prospectos_config,
    get_or_create_unsubscribe_preference,
    listar_prospectos_camila,
    procesar_correos_prospectos_camila,
)

router = APIRouter(tags=["Prospectos de Camila"])


@router.get("/configuracion_prospectos_camila", response_model=ConfiguracionProspectosCamilaResponse)
def get_configuracion_prospectos_camila(database: DatabaseSession, _: SuperAdminUser):
    return get_or_create_prospectos_config(database)


@router.patch("/configuracion_prospectos_camila", response_model=ConfiguracionProspectosCamilaResponse)
@router.put("/configuracion_prospectos_camila", response_model=ConfiguracionProspectosCamilaResponse)
def update_configuracion_prospectos_camila(
    payload: ConfiguracionProspectosCamilaUpdate,
    database: DatabaseSession,
    _: SuperAdminUser,
):
    config = get_or_create_prospectos_config(database)

    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is None:
            continue
        if field == "hora_envio":
            time_str = str(value).strip()
            if len(time_str) == 5:
                time_str += ":00"
            try:
                parsed_time = datetime.strptime(time_str, "%H:%M:%S").time()
                setattr(config, field, parsed_time)
            except ValueError:
                setattr(config, field, time_str)
        else:
            setattr(config, field, value)

    config.actualizado_el = datetime.now(UTC)
    database.commit()
    database.refresh(config)
    return config


@router.get("/prospectos_camila", response_model=ProspectoCamilaPage)
def get_prospectos_camila(
    database: DatabaseSession,
    _: SuperAdminUser,
    search: str | None = Query(default=None, max_length=150),
    filtro: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return listar_prospectos_camila(
        database=database,
        search=search,
        filtro=filtro,
        page=page,
        page_size=page_size,
    )


@router.patch("/prospectos_camila/preferencia")
def update_prospecto_preferencia(
    payload: ProspectoPreferenciaUpdate,
    database: DatabaseSession,
    _: SuperAdminUser,
):
    clean_email = (payload.correo or "").strip().lower()
    if not clean_email or "@" not in clean_email:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Correo electrónico inválido")

    pref = get_or_create_unsubscribe_preference(database, clean_email)
    pref.no_recibir_mas = bool(payload.no_recibir_mas)
    pref.desuscrito_el = datetime.now(UTC) if pref.no_recibir_mas else None
    database.commit()
    database.refresh(pref)
    return {
        "correo": pref.correo,
        "no_recibir_mas": pref.no_recibir_mas,
        "desuscrito_el": pref.desuscrito_el,
        "unsubscribe_token": pref.unsubscribe_token,
    }


@router.get("/prospectos_camila/logs", response_model=List[LogCorreoProspectoResponse])
def get_prospectos_camila_logs(
    response: Response,
    database: DatabaseSession,
    _: SuperAdminUser,
    limit: int = Query(default=15, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    total = database.scalar(select(func.count(LogCorreoProspecto.id))) or 0
    response.headers["X-Total-Count"] = str(total)
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    statement = (
        select(LogCorreoProspecto)
        .order_by(desc(LogCorreoProspecto.enviado_el))
        .offset(offset)
        .limit(limit)
    )
    return list(database.scalars(statement))


@router.post("/prospectos_camila/ejecutar")
def trigger_procesar_prospectos_camila(
    database: DatabaseSession,
    _: SuperAdminUser,
    forzar_reenvio: bool = Query(default=False, description="Reenviar aunque ya se haya despachado hoy"),
):
    return procesar_correos_prospectos_camila(database, forzar_reenvio=forzar_reenvio)


@router.get("/prospectos-camila/desuscribir", response_class=HTMLResponse)
def unsubscribe_prospecto_camila(
    database: DatabaseSession,
    token: Annotated[str, Query(min_length=8, max_length=200)],
    accion: Annotated[str, Query()] = "desuscribir",
):
    """Endpoint público activado desde la llave única en el correo para dejar de recibir invitaciones."""
    pref = database.scalar(
        select(ProspectoCamilaPreferencia).where(
            ProspectoCamilaPreferencia.unsubscribe_token == token.strip()
        )
    )
    if not pref:
        return HTMLResponse(
            status_code=404,
            content="""<!DOCTYPE html>
<html lang="es">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"><title>Enlace inválido | Distribuidora Tridente</title></head>
<body style="margin:0;padding:32px 16px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#f1f5f9;color:#0f172a;">
  <div style="max-width:520px;margin:40px auto;background:#fff;border:1px solid #cbd5e1;border-top:5px solid #dc2626;border-radius:12px;padding:32px;text-align:center;">
    <h2 style="margin-top:0;">Enlace no válido o expirado</h2>
    <p style="color:#475569;line-height:1.6;">No encontramos una suscripción asociada a esta llave de seguridad.</p>
    <a href="https://pedidos.distribuidoratridente.cl" style="display:inline-block;margin-top:12px;padding:10px 20px;background:#0284c7;color:#fff;text-decoration:none;border-radius:8px;font-weight:600;">Ir a Distribuidora Tridente</a>
  </div>
</body>
</html>""",
        )

    is_reactivate = accion.strip().lower() == "reactivar"
    if is_reactivate:
        pref.no_recibir_mas = False
        pref.desuscrito_el = None
    else:
        pref.no_recibir_mas = True
        if not pref.desuscrito_el:
            pref.desuscrito_el = datetime.now(UTC)

    database.commit()
    database.refresh(pref)

    safe_email = html.escape(pref.correo)
    safe_token = quote(pref.unsubscribe_token)

    if pref.no_recibir_mas:
        badge_html = '<span style="display:inline-block;background:#fee2e2;color:#991b1b;border:1px solid #fca5a5;border-radius:999px;padding:6px 14px;font-size:12px;font-weight:700;">DESUSCRIPCIÓN CONFIRMADA</span>'
        title = "No recibirás más correos de invitación"
        checkbox_html = '<div style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:14px 16px;margin:18px 0;text-align:left;font-size:14px;color:#0f172a;"><strong>&#9745; Marcado:</strong> No quiero recibir más correos de invitación de Distribuidora Tridente.</div>'
        msg = f"Hemos registrado tu solicitud para el correo <strong>{safe_email}</strong>. Ya no recibirás nuestras invitaciones semanales."
        alt_link = f'<a href="/api/prospectos-camila/desuscribir?token={safe_token}&accion=reactivar" style="color:#0369a1;text-decoration:underline;font-size:13px;">¿Presionaste por error? Volver a recibir invitaciones</a>'
        top_color = "#dc2626"
    else:
        badge_html = '<span style="display:inline-block;background:#dcfce7;color:#166534;border:1px solid #86efac;border-radius:999px;padding:6px 14px;font-size:12px;font-weight:700;">SUSCRIPCIÓN REACTIVADA</span>'
        title = "Invitaciones reactivadas"
        checkbox_html = '<div style="background:#f0fdf4;border:1px solid #bbf7d0;border-radius:8px;padding:14px 16px;margin:18px 0;text-align:left;font-size:14px;color:#14532d;"><strong>&#9744; Activo:</strong> Volverás a recibir nuestras invitaciones y novedades comerciales.</div>'
        msg = f"El correo <strong>{safe_email}</strong> volvió a quedar habilitado para recibir invitaciones de Distribuidora Tridente."
        alt_link = f'<a href="/api/prospectos-camila/desuscribir?token={safe_token}" style="color:#dc2626;text-decoration:underline;font-size:13px;">Dejar de recibir correos nuevamente</a>'
        top_color = "#16a34a"

    return HTMLResponse(
        content=f"""<!DOCTYPE html>
<html lang="es">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"><title>{html.escape(title)} | Distribuidora Tridente</title></head>
<body style="margin:0;padding:32px 16px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#f1f5f9;color:#0f172a;">
  <div style="max-width:540px;margin:32px auto;background:#fff;border:1px solid #cbd5e1;border-top:6px solid {top_color};border-radius:12px;padding:32px;text-align:center;box-shadow:0 4px 10px rgba(0,0,0,0.06);">
    <img src="https://pedidos.distribuidoratridente.cl/logo_tridente.png" alt="Logo Tridente" width="48" height="48" style="margin-bottom:12px;" />
    <div style="margin-bottom:14px;">{badge_html}</div>
    <h2 style="margin:0 0 10px 0;font-size:22px;">{html.escape(title)}</h2>
    <p style="color:#475569;line-height:1.6;font-size:15px;">{msg}</p>
    {checkbox_html}
    <div style="margin-top:20px;display:flex;flex-direction:column;gap:12px;align-items:center;">
      <a href="https://pedidos.distribuidoratridente.cl" style="display:inline-block;padding:11px 22px;background:#0284c7;color:#fff;text-decoration:none;border-radius:8px;font-weight:700;font-size:14px;">Ir a Distribuidora Tridente</a>
      <div>{alt_link}</div>
    </div>
  </div>
</body>
</html>"""
    )
