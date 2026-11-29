import html
import logging
import smtplib
import threading
import time
import uuid
from datetime import datetime
from email.message import EmailMessage
from email.utils import make_msgid
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import SessionLocal
from app.models.entities import LogCorreo, Ticket, Usuario
from app.services.notifications import _get_smtp_settings

logger = logging.getLogger(__name__)

PORTAL_URL = "https://pedidos.distribuidoratridente.cl/admin"


def _format_clp(amount: int | float | None) -> str:
    if amount is None:
        return "Sin costo"
    return f"${int(amount):,}".replace(",", ".")


def _build_ticket_email_content(
    ticket: Ticket,
    tipo_evento: str,
    autor_nombre: str,
    autor_correo: str,
    cambios_detalles: list[str] | None = None,
) -> tuple[str, str, str]:
    """Construye el asunto, texto plano y HTML para la notificación de tickets."""
    codigo = ticket.codigo
    titulo = ticket.titulo
    tipo = ticket.tipo  # 'BUG' | 'MEJORA'
    es_bug = (tipo == "BUG")
    estado = ticket.estado
    creador_nombre = ticket.creado_por.nombre if ticket.creado_por else "Administración"
    creador_correo = ticket.creado_por.correo if ticket.creado_por else ""
    asignado_nombre = ticket.asignado_a.nombre if ticket.asignado_a else "Sin asignar"
    asignado_correo = ticket.asignado_a.correo if ticket.asignado_a else ""

    estado_labels = {
        "ASIGNADO": "Asignado",
        "PRUEBAS_QA": "Pruebas QA",
        "FINALIZADO": "Finalizado",
    }
    estado_display = estado_labels.get(estado, estado)

    costo_str = _format_clp(ticket.costo_clp)
    plazo_str = (
        f"{ticket.dias_estimados} días"
        if ticket.dias_estimados
        else ("Inmediato (Urgente)" if es_bug else "7 días")
    )

    if tipo_evento == "CREACION":
        asunto = f"[Ticketera] [{codigo}] Nueva Solicitud: {titulo} ({tipo})"
        evento_badge_text = "NUEVA SOLICITUD REGISTRADA"
        evento_badge_bg = "#dc2626" if es_bug else "#2563eb"
        intro_mensaje = (
            f"Se ha registrado un nuevo ticket en el sistema y ha sido asignado a "
            f"<strong>{html.escape(asignado_nombre)}</strong>."
        )
    elif tipo_evento == "CAMBIO_ESTADO":
        asunto = f"[Ticketera] [{codigo}] Cambio de Estado: {estado_display} - {titulo}"
        evento_badge_text = f"ESTADO ACTUALIZADO: {estado_display.upper()}"
        evento_badge_bg = (
            "#16a34a" if estado == "FINALIZADO" else ("#2563eb" if estado == "PRUEBAS_QA" else "#b45309")
        )
        intro_mensaje = (
            f"El estado del ticket <strong>{html.escape(codigo)}</strong> ha sido actualizado a "
            f"<strong>{html.escape(estado_display)}</strong> por <strong>{html.escape(autor_nombre)}</strong>."
        )
    elif tipo_evento == "COMENTARIO":
        asunto = f"[Ticketera] [{codigo}] Nuevo Comentario: {titulo}"
        evento_badge_text = "NUEVO COMENTARIO EN BITÁCORA"
        evento_badge_bg = "#4f46e5"
        intro_mensaje = (
            f"<strong>{html.escape(autor_nombre)}</strong> ha agregado un nuevo comentario en la bitácora del ticket "
            f"<strong>{html.escape(codigo)}</strong>."
        )
    else:  # MODIFICACION
        asunto = f"[Ticketera] [{codigo}] Ticket Modificado: {titulo}"
        evento_badge_text = "SOLICITUD MODIFICADA"
        evento_badge_bg = "#7c3aed"
        intro_mensaje = (
            f"Se han realizado modificaciones en el ticket <strong>{html.escape(codigo)}</strong> "
            f"por parte de <strong>{html.escape(autor_nombre)}</strong>."
        )

    # Texto plano
    cuerpo_texto = f"""Distribuidora Tridente - Notificación de Ticketera
--------------------------------------------------
Evento: {asunto}
Código: {codigo}
Título: {titulo}
Tipo: {tipo} {"(URGENTE)" if es_bug else ""}
Estado: {estado_display}
Responsable Asignado: {asignado_nombre} ({asignado_correo})
Creado por: {creador_nombre} ({creador_correo})
Modificado / Actualizado por: {autor_nombre} ({autor_correo})
Plazo estimado: {plazo_str}
Costo: {costo_str}

Descripción:
{ticket.descripcion}
"""
    if cambios_detalles:
        cuerpo_texto += "\nDetalle de modificaciones:\n"
        for detalle in cambios_detalles:
            cuerpo_texto += f"- {detalle}\n"
    cuerpo_texto += f"\nAccede a la Ticketera en: {PORTAL_URL}\n"

    # Bloque de cambios en HTML
    cambios_html = ""
    if cambios_detalles and len(cambios_detalles) > 0:
        items_li = "".join(
            [
                f"<li style='margin-bottom: 6px; color: #334155; font-size: 13px;'>{html.escape(c)}</li>"
                for c in cambios_detalles
            ]
        )
        cambios_html = f"""
        <tr>
          <td style="padding: 16px 28px; background-color: #f8fafc; border-top: 1px solid #e2e8f0; border-bottom: 1px solid #e2e8f0;">
            <div style="font-size: 11px; font-weight: 700; color: #64748b; text-transform: uppercase; margin-bottom: 8px; letter-spacing: 0.5px;">
              Bitácora de Modificaciones Realizadas:
            </div>
            <ul style="margin: 0; padding-left: 18px;">
              {items_li}
            </ul>
          </td>
        </tr>
        """

    urgente_banner = ""
    if es_bug and estado != "FINALIZADO":
        urgente_banner = """
        <tr>
          <td style="padding: 12px 28px; background-color: #fef2f2; border-bottom: 1px solid #fecaca;">
            <div style="color: #991b1b; font-size: 13px; font-weight: 700;">
              ⚠️ ATENCIÓN URGENTE: Reporte de Error del Sistema (Bug). Requiere atención prioritaria.
            </div>
          </td>
        </tr>
        """

    costo_row_html = (
        f"""<tr>
          <td style="padding:6px 0;color:#64748b;font-size:13px;">Costo Estimado:</td>
          <td style="padding:6px 0;color:#0f172a;font-size:13px;font-weight:700;">
            {costo_str} CLP
          </td>
        </tr>"""
        if not es_bug and ticket.costo_clp is not None
        else ""
    )

    tipo_badge_color = "#dc2626" if es_bug else "#2563eb"
    tipo_label_text = "🐞 BUG (Error urgente)" if es_bug else "✨ MEJORA DEL SISTEMA"

    cuerpo_html = f"""<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN" "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
  <meta http-equiv="Content-Type" content="text/html; charset=UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>{html.escape(asunto)}</title>
</head>
<body style="margin:0;padding:0;background-color:#f1f5f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#1e293b;">
  <table border="0" cellpadding="0" cellspacing="0" width="100%" style="background-color:#f1f5f9;table-layout:fixed;">
    <tr>
      <td align="center" style="padding:28px 12px;">
        <table border="0" cellpadding="0" cellspacing="0" width="100%" style="max-width:620px;background-color:#ffffff;border:1px solid #cbd5e1;border-top:5px solid {evento_badge_bg};border-radius:10px;overflow:hidden;box-shadow:0 4px 6px -1px rgba(0,0,0,0.07);">
          
          <!-- Encabezado corporativo con Logo Tridente -->
          <tr>
            <td style="padding:22px 28px;background-color:#102a43;color:#ffffff;">
              <table border="0" cellpadding="0" cellspacing="0" width="100%">
                <tr>
                  <td width="48" style="vertical-align:middle;padding-right:14px;">
                    <img src="https://pedidos.distribuidoratridente.cl/logo_tridente.png" alt="Logo Tridente" width="42" height="42" style="display:block;border:0;outline:none;" />
                  </td>
                  <td style="vertical-align:middle;">
                    <div style="font-size:19px;font-weight:800;color:#ffffff;letter-spacing:-0.3px;">Distribuidora Tridente</div>
                    <div style="color:#38bdf8;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;margin-top:2px;">Ticketera · Sistema de Soporte y Mejoras</div>
                  </td>
                  <td align="right" style="vertical-align:middle;">
                    <span style="background-color:{evento_badge_bg};color:#ffffff;font-size:11px;font-weight:700;padding:5px 10px;border-radius:16px;text-transform:uppercase;letter-spacing:0.5px;">
                      {html.escape(codigo)}
                    </span>
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          {urgente_banner}

          <!-- Banner del evento -->
          <tr>
            <td style="padding:20px 28px 14px 28px;background-color:#ffffff;">
              <div style="display:inline-block;background-color:#f1f5f9;border:1px solid #e2e8f0;padding:4px 10px;border-radius:6px;font-size:11px;font-weight:700;color:#475569;margin-bottom:10px;text-transform:uppercase;">
                {evento_badge_text}
              </div>
              <h2 style="margin:0 0 8px 0;font-size:18px;font-weight:700;color:#0f172a;line-height:1.3;">
                {html.escape(titulo)}
              </h2>
              <p style="margin:0;font-size:14px;color:#475569;line-height:1.5;">
                {intro_mensaje}
              </p>
            </td>
          </tr>

          <!-- Ficha de Datos del Ticket -->
          <tr>
            <td style="padding:10px 28px 20px 28px;">
              <table border="0" cellpadding="0" cellspacing="0" width="100%" style="background-color:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:12px 16px;">
                <tr>
                  <td style="padding:6px 0;color:#64748b;font-size:13px;width:38%;">Tipo de Solicitud:</td>
                  <td style="padding:6px 0;color:#0f172a;font-size:13px;font-weight:700;">
                    <span style="color:{tipo_badge_color};">{tipo_label_text}</span>
                  </td>
                </tr>
                <tr>
                  <td style="padding:6px 0;color:#64748b;font-size:13px;">Estado Actual:</td>
                  <td style="padding:6px 0;color:#0f172a;font-size:13px;font-weight:700;">
                    {html.escape(estado_display)}
                  </td>
                </tr>
                <tr>
                  <td style="padding:6px 0;color:#64748b;font-size:13px;">Responsable Asignado:</td>
                  <td style="padding:6px 0;color:#0f172a;font-size:13px;font-weight:700;">
                    {html.escape(asignado_nombre)} <span style="font-weight:normal;color:#64748b;font-size:12px;">({html.escape(asignado_correo)})</span>
                  </td>
                </tr>
                <tr>
                  <td style="padding:6px 0;color:#64748b;font-size:13px;">Creado por:</td>
                  <td style="padding:6px 0;color:#0f172a;font-size:13px;font-weight:600;">
                    {html.escape(creador_nombre)} <span style="font-weight:normal;color:#64748b;font-size:12px;">({html.escape(creador_correo)})</span>
                  </td>
                </tr>
                <tr>
                  <td style="padding:6px 0;color:#64748b;font-size:13px;">Plazo Estimado:</td>
                  <td style="padding:6px 0;color:#0f172a;font-size:13px;font-weight:600;">
                    {plazo_str}
                  </td>
                </tr>
                {costo_row_html}
              </table>
            </td>
          </tr>

          <!-- Descripción de la Solicitud -->
          <tr>
            <td style="padding:0 28px 18px 28px;">
              <div style="font-size:11px;font-weight:700;color:#64748b;text-transform:uppercase;margin-bottom:6px;letter-spacing:0.5px;">
                Descripción de la Solicitud:
              </div>
              <div style="background-color:#ffffff;border:1px solid #cbd5e1;border-left:4px solid #0284c7;border-radius:6px;padding:12px 16px;font-size:13px;color:#1e293b;line-height:1.6;white-space:pre-wrap;">
                {html.escape(ticket.descripcion)}
              </div>
            </td>
          </tr>

          {cambios_html}

          <!-- Botón de Acción -->
          <tr>
            <td align="center" style="padding:22px 28px;">
              <table border="0" cellpadding="0" cellspacing="0">
                <tr>
                  <td align="center" style="background-color:#146cce;border-radius:6px;">
                    <a href="{PORTAL_URL}" target="_blank" style="display:inline-block;padding:12px 26px;color:#ffffff;font-size:14px;font-weight:700;text-decoration:none;letter-spacing:0.3px;">
                      Abrir Ticketera en el Sistema &rarr;
                    </a>
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- Footer -->
          <tr>
            <td style="padding:16px 28px;background-color:#f8fafc;border-top:1px solid #e2e8f0;text-align:center;">
              <div style="font-size:11px;color:#94a3b8;line-height:1.5;">
                Distribuidora Tridente &middot; Este correo fue generado automáticamente por el módulo de Ticketera.<br />
                Para gestionar o actualizar este ticket, ingresa con tu cuenta administrativa.
              </div>
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""

    return asunto, cuerpo_texto, cuerpo_html


def _send_single_ticket_email(
    smtp_config: dict,
    destinatario: str,
    asunto: str,
    cuerpo_texto: str,
    cuerpo_html: str,
    database: Session,
) -> bool:
    """Envía un correo individual a través del servidor SMTP y registra en log_correos."""
    if not smtp_config.get("configured") or not smtp_config.get("host"):
        logger.warning("SMTP no configurado al intentar enviar notificación de ticket a %s", destinatario)
        return False

    from_name = smtp_config.get("from_name") or "Distribuidora Tridente"
    from_email = smtp_config.get("from_email") or smtp_config.get("username")
    host = smtp_config.get("host")
    port = int(smtp_config.get("port") or 465)
    username = smtp_config.get("username")
    password = smtp_config.get("password")

    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = f"{from_name} <{from_email}>"
    msg["To"] = destinatario
    msg["Message-ID"] = make_msgid(domain="distribuidoratridente.cl")
    msg["X-Entity-Ref-ID"] = make_msgid(domain="distribuidoratridente.cl")
    msg.set_content(cuerpo_texto)
    msg.add_alternative(cuerpo_html, subtype="html")

    exito = False
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=15) as smtp:
                smtp.login(username, password)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as smtp:
                smtp.ehlo()
                smtp.login(username, password)
                smtp.send_message(msg)
        exito = True
        logger.info("Notificación de ticket enviada exitosamente a %s", destinatario)
    except Exception as e:
        logger.error("Error al enviar correo de ticket a %s: %s", destinatario, e)

    # Registrar en bitácora de correos
    try:
        log_entry = LogCorreo(
            destinatario=destinatario,
            tipo="TICKET_NOTIFICACION",
            asunto=asunto,
            cuerpo_enviado=cuerpo_texto,
            estado="ENVIADO" if exito else "ERROR_SMTP",
        )
        database.add(log_entry)
        database.commit()
    except Exception as log_err:
        logger.warning("No fue posible guardar el log de correo para ticket: %s", log_err)
        try:
            database.rollback()
        except Exception:
            pass

    return exito


def _background_ticket_notification_runner(
    ticket_id: uuid.UUID,
    tipo_evento: str,
    autor_nombre: str,
    autor_correo: str,
    cambios_detalles: list[str] | None = None,
    extra_destinatarios: list[str] | None = None,
) -> None:
    """Función ejecutada en hilo independiente para enviar los correos a responsable y creador."""
    try:
        with SessionLocal() as db:
            ticket = db.scalar(
                select(Ticket)
                .options(
                    selectinload(Ticket.creado_por),
                    selectinload(Ticket.asignado_a),
                )
                .where(Ticket.id == ticket_id)
            )
            if not ticket:
                logger.warning("No se encontró el ticket %s para despachar notificación", ticket_id)
                return

            destinatarios: set[str] = set()

            # Correo del creador
            if ticket.creado_por and ticket.creado_por.correo:
                correo_c = ticket.creado_por.correo.strip().lower()
                if "@" in correo_c:
                    destinatarios.add(correo_c)

            # Correo del asignado
            if ticket.asignado_a and ticket.asignado_a.correo:
                correo_a = ticket.asignado_a.correo.strip().lower()
                if "@" in correo_a:
                    destinatarios.add(correo_a)

            # Destinatarios adicionales (ej: reasignado anterior)
            if extra_destinatarios:
                for ed in extra_destinatarios:
                    if ed and "@" in ed:
                        destinatarios.add(ed.strip().lower())

            if not destinatarios:
                logger.info("El ticket %s no tiene destinatarios con correo válido configurado", ticket.codigo)
                return

            asunto, texto, html_body = _build_ticket_email_content(
                ticket=ticket,
                tipo_evento=tipo_evento,
                autor_nombre=autor_nombre,
                autor_correo=autor_correo,
                cambios_detalles=cambios_detalles,
            )

            smtp_config = _get_smtp_settings(db)
            if not smtp_config.get("configured"):
                logger.warning("Servidor SMTP no configurado; no se enviarán correos para el ticket %s", ticket.codigo)
                return

            for dest in destinatarios:
                _send_single_ticket_email(
                    smtp_config=smtp_config,
                    destinatario=dest,
                    asunto=asunto,
                    cuerpo_texto=texto,
                    cuerpo_html=html_body,
                    database=db,
                )

    except Exception as e:
        logger.error("Error inesperado en background runner de notificaciones de tickets: %s", e)


def dispatch_ticket_notification(
    ticket_id: uuid.UUID,
    tipo_evento: str,
    autor_nombre: str,
    autor_correo: str,
    cambios_detalles: list[str] | None = None,
    extra_destinatarios: list[str] | None = None,
) -> None:
    """
    Despacha la notificación por correo al creador, responsable y destinatarios extras en segundo plano.
    tipo_evento: 'CREACION' | 'CAMBIO_ESTADO' | 'MODIFICACION'
    """
    thread = threading.Thread(
        target=_background_ticket_notification_runner,
        args=(ticket_id, tipo_evento, autor_nombre, autor_correo, cambios_detalles, extra_destinatarios),
        daemon=True,
    )
    thread.start()
