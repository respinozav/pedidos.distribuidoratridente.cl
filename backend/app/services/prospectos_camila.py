"""
Servicio para gestionar los prospectos captados por Camila (camila_logs),
su llave de desuscripción y el job semanal de envío de invitaciones por correo SMTP.
"""

import html
import logging
import secrets
from datetime import datetime, time
from urllib.parse import quote
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.entities import (
    CamilaLog,
    Cliente,
    ConfiguracionProspectosCamila,
    LogCorreoProspecto,
    ProspectoCamilaPreferencia,
)
from app.schemas.prospectos_camila import (
    DEFAULT_ASUNTO_PROSPECTO,
    DEFAULT_PLANTILLA_PROSPECTO,
    ProspectoCamilaItem,
    ProspectoCamilaPage,
    ProspectoCamilaResumen,
)
from app.services.cobranzas import _enviar_email_smtp, _render_template_vars
from app.services.notifications import _get_smtp_settings

logger = logging.getLogger(__name__)

CHILE_TZ = ZoneInfo("America/Santiago")
DEFAULT_HORA_PROSPECTO = time(9, 0, 0)
DEFAULT_DIA_SEMANA_JUEVES = 3
DEFAULT_PUBLIC_BASE_URL = "https://pedidos.distribuidoratridente.cl"


def get_or_create_prospectos_config(database: Session) -> ConfiguracionProspectosCamila:
    config = database.scalar(
        select(ConfiguracionProspectosCamila).filter(ConfiguracionProspectosCamila.id == 1)
    )
    if not config:
        config = ConfiguracionProspectosCamila(
            id=1,
            hora_envio=DEFAULT_HORA_PROSPECTO,
            dia_semana=DEFAULT_DIA_SEMANA_JUEVES,
            asunto_invitacion=DEFAULT_ASUNTO_PROSPECTO,
            plantilla_invitacion=DEFAULT_PLANTILLA_PROSPECTO,
            activo=True,
        )
        database.add(config)
        database.commit()
        database.refresh(config)
    return config


def get_or_create_unsubscribe_preference(
    database: Session, correo: str
) -> ProspectoCamilaPreferencia:
    clean_email = correo.strip().lower()
    pref = database.scalar(
        select(ProspectoCamilaPreferencia).where(
            func.lower(ProspectoCamilaPreferencia.correo) == clean_email
        )
    )
    if not pref:
        pref = ProspectoCamilaPreferencia(
            correo=clean_email,
            unsubscribe_token=secrets.token_urlsafe(32),
            no_recibir_mas=False,
        )
        database.add(pref)
        database.commit()
        database.refresh(pref)
    elif not pref.unsubscribe_token:
        pref.unsubscribe_token = secrets.token_urlsafe(32)
        database.commit()
        database.refresh(pref)
    return pref


def build_prospecto_invitacion_html(
    asunto: str,
    cuerpo_texto: str,
    unsubscribe_url: str,
    portal_url: str = DEFAULT_PUBLIC_BASE_URL,
) -> str:
    cuerpo_html = html.escape(cuerpo_texto).replace("\n", "<br/>")
    safe_unsub = html.escape(unsubscribe_url, quote=True)
    safe_portal = html.escape(portal_url, quote=True)

    return f"""<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN" "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
  <meta http-equiv="Content-Type" content="text/html; charset=UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <meta name="color-scheme" content="light" />
  <meta name="supported-color-schemes" content="light" />
  <title>{html.escape(asunto)}</title>
</head>
<body style="margin:0;padding:0;background-color:#f1f5f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;-webkit-text-size-adjust:none;color:#1e293b;">
  <table border="0" cellpadding="0" cellspacing="0" width="100%" style="background-color:#f1f5f9;table-layout:fixed;">
    <tr>
      <td align="center" style="padding:28px 12px;">
        <table border="0" cellpadding="0" cellspacing="0" width="100%" style="max-width:600px;background-color:#ffffff;border:1px solid #cbd5e1;border-top:6px solid #0284c7;border-radius:12px;overflow:hidden;box-shadow:0 4px 6px -1px rgba(0,0,0,0.07);">
          <tr>
            <td style="padding:28px 32px 20px 32px;border-bottom:1px solid #e2e8f0;background-color:#ffffff;">
              <table border="0" cellpadding="0" cellspacing="0" width="100%">
                <tr>
                  <td width="52" style="vertical-align:middle;padding-right:16px;">
                    <img src="https://pedidos.distribuidoratridente.cl/logo_tridente.png" alt="Logo Tridente" width="46" height="46" style="display:block;border:0;outline:none;" />
                  </td>
                  <td style="vertical-align:middle;">
                    <div style="font-size:22px;font-weight:800;color:#0f172a;letter-spacing:-0.5px;line-height:1.2;">Distribuidora Tridente</div>
                    <div style="color:#64748b;font-size:13px;font-weight:600;margin-top:4px;">Invitación Comercial · Asistente Camila</div>
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <tr>
            <td style="padding:28px 32px;background-color:#ffffff;">
              <table border="0" cellpadding="0" cellspacing="0" style="margin-bottom:18px;">
                <tr>
                  <td style="background-color:#e0f2fe;border:1.5px solid #7dd3fc;border-radius:24px;padding:6px 14px;color:#0369a1;font-size:12px;font-weight:800;letter-spacing:0.04em;">
                    ✨ TE INVITAMOS A SER CLIENTE
                  </td>
                </tr>
              </table>

              <div style="font-size:19px;font-weight:700;color:#0f172a;margin-bottom:16px;">
                ¡Únete a Distribuidora Tridente!
              </div>

              <table border="0" cellpadding="0" cellspacing="0" width="100%" style="background-color:#f0f9ff;border:2px solid #bae6fd;border-left:8px solid #0284c7;border-radius:8px;margin-bottom:22px;">
                <tr>
                  <td style="padding:20px 24px;font-size:15px;line-height:1.7;color:#0c4a6e;font-weight:500;">
                    {cuerpo_html}
                  </td>
                </tr>
              </table>

              <table border="0" cellpadding="0" cellspacing="0" style="margin-bottom:22px;">
                <tr>
                  <td align="center" style="border-radius:8px;background-color:#0284c7;">
                    <a href="{safe_portal}" target="_blank" style="display:inline-block;padding:12px 24px;font-size:14px;font-weight:700;color:#ffffff;text-decoration:none;border-radius:8px;">
                      Visitar Portal de Pedidos →
                    </a>
                  </td>
                </tr>
              </table>

              <table border="0" cellpadding="0" cellspacing="0" width="100%" style="background-color:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;">
                <tr>
                  <td style="padding:14px 16px;font-size:12.5px;color:#475569;line-height:1.5;">
                    ¿Prefieres no recibir más correos de invitación?
                    <a href="{safe_unsub}" target="_blank" style="color:#0369a1;font-weight:700;text-decoration:underline;">
                      Presiona aquí para dejar de recibir estos correos
                    </a>.
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <tr>
            <td style="padding:18px 28px;background-color:#f8fafc;border-top:1px solid #e2e8f0;text-align:center;font-size:12px;color:#94a3b8;">
              Distribuidora Tridente · Correo de invitación comercial
              <br/>
              <a href="{safe_unsub}" target="_blank" style="color:#64748b;text-decoration:underline;">
                ☐ No quiero recibir más mensajes (presiona aquí)
              </a>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def _collect_prospects(database: Session) -> list[ProspectoCamilaItem]:
    logs = list(database.scalars(select(CamilaLog).order_by(CamilaLog.created_at.desc())))

    client_emails = {
        str(email).strip().lower()
        for email in database.scalars(
            select(Cliente.correo).where(
                Cliente.eliminado_at.is_(None),
                Cliente.correo.isnot(None),
                Cliente.correo != "",
            )
        )
        if email and str(email).strip()
    }

    prefs = {
        str(p.correo).strip().lower(): p
        for p in database.scalars(select(ProspectoCamilaPreferencia))
    }

    sent_stats_rows = list(
        database.execute(
            select(
                func.lower(LogCorreoProspecto.destinatario),
                func.count(LogCorreoProspecto.id),
                func.max(LogCorreoProspecto.enviado_el),
            )
            .where(LogCorreoProspecto.estado == "ENVIADO")
            .group_by(func.lower(LogCorreoProspecto.destinatario))
        ).all()
    )
    sent_stats = {
        str(email).strip().lower(): (int(cnt or 0), last_dt)
        for email, cnt, last_dt in sent_stats_rows
        if email
    }

    seen_emails: set[str] = set()
    prospects: list[ProspectoCamilaItem] = []

    for row in logs:
        raw_email = (row.correo or "").strip()
        clean_email = raw_email.lower() if "@" in raw_email else ""

        if clean_email:
            if clean_email in seen_emails:
                continue
            seen_emails.add(clean_email)

        pref = prefs.get(clean_email) if clean_email else None
        total_envios, ultimo_envio_el = sent_stats.get(clean_email, (0, None)) if clean_email else (0, None)

        prospects.append(
            ProspectoCamilaItem(
                camila_log_id=row.id,
                razon_social=row.razon_social,
                correo=raw_email or None,
                whatsapp=row.whatsapp,
                resumen=row.resumen,
                estado_camila=row.estado,
                captado_el=row.created_at,
                ya_es_cliente=bool(clean_email and clean_email in client_emails),
                no_recibir_mas=bool(pref.no_recibir_mas) if pref else False,
                desuscrito_el=pref.desuscrito_el if pref else None,
                unsubscribe_token=pref.unsubscribe_token if pref else None,
                total_envios=total_envios,
                ultimo_envio_el=ultimo_envio_el,
            )
        )

    return prospects


def listar_prospectos_camila(
    database: Session,
    search: str | None = None,
    filtro: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> ProspectoCamilaPage:
    all_prospects = _collect_prospects(database)

    con_correo = sum(1 for p in all_prospects if p.correo and "@" in p.correo)
    desuscritos = sum(1 for p in all_prospects if p.no_recibir_mas)
    ya_clientes = sum(1 for p in all_prospects if p.ya_es_cliente)
    elegibles = sum(
        1
        for p in all_prospects
        if p.correo and "@" in p.correo and not p.no_recibir_mas and not p.ya_es_cliente
    )

    filtered = all_prospects
    if filtro == "ELEGIBLES":
        filtered = [
            p
            for p in filtered
            if p.correo and "@" in p.correo and not p.no_recibir_mas and not p.ya_es_cliente
        ]
    elif filtro == "DESUSCRITOS":
        filtered = [p for p in filtered if p.no_recibir_mas]
    elif filtro == "YA_CLIENTES":
        filtered = [p for p in filtered if p.ya_es_cliente]
    elif filtro == "SIN_CORREO":
        filtered = [p for p in filtered if not p.correo or "@" not in p.correo]

    if search and search.strip():
        q = search.strip().lower()
        filtered = [
            p
            for p in filtered
            if q in (p.razon_social or "").lower()
            or q in (p.correo or "").lower()
            or q in (p.whatsapp or "").lower()
        ]

    total = len(filtered)
    start = (page - 1) * page_size
    items = filtered[start : start + page_size]

    return ProspectoCamilaPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        resumen=ProspectoCamilaResumen(
            total_prospectos=len(all_prospects),
            con_correo=con_correo,
            elegibles=elegibles,
            desuscritos=desuscritos,
            ya_clientes=ya_clientes,
        ),
    )


def procesar_correos_prospectos_camila(
    database: Session,
    forzar_reenvio: bool = False,
    base_url: str = DEFAULT_PUBLIC_BASE_URL,
) -> dict:
    """
    Evalúa los prospectos captados por Camila y envía el correo de invitación
    respetando la llave de desuscripción (`no_recibir_mas`) y clientes ya registrados.
    """
    config = get_or_create_prospectos_config(database)
    if not config.activo and not forzar_reenvio:
        return {
            "status": "skipped",
            "mensaje": "El job automático de prospectos de Camila está pausado.",
            "enviados": 0,
            "omitidos_desuscritos": 0,
            "omitidos_ya_clientes": 0,
            "omitidos_ya_enviados_hoy": 0,
            "omitidos_sin_correo": 0,
            "total_evaluados": 0,
            "errores": [],
        }

    smtp_config = _get_smtp_settings(database)
    if not smtp_config.get("configured"):
        logger.error("No se pudo ejecutar el job de prospectos de Camila: SMTP no configurado.")
        return {
            "status": "error",
            "mensaje": "Servidor SMTP no configurado en los ajustes del sistema.",
            "enviados": 0,
            "omitidos_desuscritos": 0,
            "omitidos_ya_clientes": 0,
            "omitidos_ya_enviados_hoy": 0,
            "omitidos_sin_correo": 0,
            "total_evaluados": 0,
            "errores": [],
        }

    ahora_santiago = datetime.now(CHILE_TZ)
    hoy_santiago = ahora_santiago.date()
    all_prospects = _collect_prospects(database)

    enviados = 0
    omitidos_desuscritos = 0
    omitidos_ya_clientes = 0
    omitidos_ya_enviados_hoy = 0
    omitidos_sin_correo = 0
    total_evaluados = len(all_prospects)
    errores: list[str] = []

    clean_base = base_url.rstrip("/")

    for prospecto in all_prospects:
        if not prospecto.correo or "@" not in prospecto.correo:
            omitidos_sin_correo += 1
            continue

        destinatario = prospecto.correo.strip().lower()

        if prospecto.ya_es_cliente:
            omitidos_ya_clientes += 1
            continue

        pref = get_or_create_unsubscribe_preference(database, destinatario)
        if pref.no_recibir_mas:
            omitidos_desuscritos += 1
            continue

        if not forzar_reenvio:
            ya_enviado_hoy = database.scalar(
                select(LogCorreoProspecto.id).filter(
                    func.lower(LogCorreoProspecto.destinatario) == destinatario,
                    LogCorreoProspecto.estado == "ENVIADO",
                    text("DATE(enviado_el AT TIME ZONE 'America/Santiago') = :hoy").params(hoy=hoy_santiago),
                )
            )
            if ya_enviado_hoy:
                omitidos_ya_enviados_hoy += 1
                continue

        vars_dict = {
            "nombre": prospecto.razon_social or "Estimado/a",
            "correo": destinatario,
            "whatsapp": prospecto.whatsapp or "",
        }
        asunto = _render_template_vars(
            config.asunto_invitacion or DEFAULT_ASUNTO_PROSPECTO,
            vars_dict,
        )
        cuerpo_base = _render_template_vars(
            config.plantilla_invitacion or DEFAULT_PLANTILLA_PROSPECTO,
            vars_dict,
        )
        unsubscribe_url = f"{clean_base}/api/prospectos-camila/desuscribir?token={quote(pref.unsubscribe_token)}"
        cuerpo_texto = (
            f"{cuerpo_base}\n\n"
            f"---\n"
            f"Si no deseas recibir más correos de invitación de Distribuidora Tridente, presiona aquí:\n"
            f"{unsubscribe_url}"
        )
        html_content = build_prospecto_invitacion_html(
            asunto=asunto,
            cuerpo_texto=cuerpo_base,
            unsubscribe_url=unsubscribe_url,
            portal_url=clean_base,
        )

        try:
            _enviar_email_smtp(
                smtp_config=smtp_config,
                destinatario=destinatario,
                asunto=asunto,
                cuerpo_texto=cuerpo_texto,
                cuerpo_html=html_content,
            )
            log_entry = LogCorreoProspecto(
                camila_log_id=prospecto.camila_log_id,
                destinatario=destinatario,
                razon_social=prospecto.razon_social,
                asunto=asunto,
                cuerpo_enviado=cuerpo_base,
                estado="ENVIADO",
            )
            database.add(log_entry)
            database.commit()
            enviados += 1
        except Exception as exc:
            logger.exception("Error enviando invitación a prospecto %s: %s", destinatario, exc)
            errores.append(f"{destinatario}: {str(exc)}")
            try:
                database.rollback()
                err_log = LogCorreoProspecto(
                    camila_log_id=prospecto.camila_log_id,
                    destinatario=destinatario,
                    razon_social=prospecto.razon_social,
                    asunto=asunto,
                    cuerpo_enviado=cuerpo_base,
                    estado="FALLIDO",
                    error=str(exc),
                )
                database.add(err_log)
                database.commit()
            except Exception:
                database.rollback()

    return {
        "status": "success" if not errores else ("partial" if enviados > 0 else "error"),
        "enviados": enviados,
        "omitidos_desuscritos": omitidos_desuscritos,
        "omitidos_ya_clientes": omitidos_ya_clientes,
        "omitidos_ya_enviados_hoy": omitidos_ya_enviados_hoy,
        "omitidos_sin_correo": omitidos_sin_correo,
        "total_evaluados": total_evaluados,
        "errores": errores,
        "ejecutado_el": ahora_santiago.isoformat(),
    }
