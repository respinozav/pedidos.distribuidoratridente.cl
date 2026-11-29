import logging
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Sequence
from zoneinfo import ZoneInfo
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models.entities import Ticket

logger = logging.getLogger(__name__)

LOGO_PATH = Path(__file__).resolve().parents[2] / "assets" / "logo_tridente.png"


class NumberedCanvas(canvas.Canvas):
    """Canvas de dos pasadas para calcular y numerar 'Página X de Y'."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            super().showPage()
        super().save()

    def draw_page_number(self, page_count: int):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748b"))

        # Línea divisoria de pie de página
        self.setStrokeColor(colors.HexColor("#e2e8f0"))
        self.setLineWidth(0.5)
        self.line(15 * mm, 12 * mm, 282 * mm, 12 * mm)

        # Textos de pie de página
        texto_pie = "Distribuidora Tridente SpA · Sistema de Gestión y Ticketera"
        self.drawString(15 * mm, 8 * mm, texto_pie)

        page_text = f"Página {self._pageNumber} de {page_count}"
        self.drawRightString(282 * mm, 8 * mm, page_text)
        self.restoreState()


def _format_fecha(dt: datetime | None) -> str:
    if not dt:
        return "-"
    try:
        tz = ZoneInfo("America/Santiago")
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
        local_dt = dt.astimezone(tz)
        return local_dt.strftime("%d-%m-%Y · %H:%M hrs")
    except Exception:
        return dt.strftime("%d-%m-%Y · %H:%M hrs")


def _format_clp(amount) -> str:
    if amount is None or amount == "":
        return "Sin costo"
    try:
        val = int(amount)
        if val == 0:
            return "$0"
        return f"${val:,}".replace(",", ".")
    except Exception:
        return str(amount)


def generar_reporte_tickets_pdf(
    tickets: Sequence[Ticket],
    titulo_reporte: str = "Reporte de Solicitudes y Tickets",
    solicitante_nombre: str = "Administración",
) -> bytes:
    """Genera un PDF horizontal (landscape A4) corporativo con la tabla de tickets."""
    buffer = BytesIO()

    # Dimensiones A4 Landscape: 297mm x 210mm
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=16 * mm,
    )

    styles = getSampleStyleSheet()

    # Estilos tipográficos
    style_brand = ParagraphStyle(
        "BrandHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=15,
        textColor=colors.HexColor("#0f172a"),
        leading=18,
    )

    style_subbrand = ParagraphStyle(
        "SubBrandHeader",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        leading=12,
    )

    style_meta_right = ParagraphStyle(
        "MetaRight",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        textColor=colors.HexColor("#64748b"),
        alignment=TA_RIGHT,
        leading=11,
    )

    style_th = ParagraphStyle(
        "TableHead",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=colors.white,
        alignment=TA_LEFT,
        leading=11,
    )

    style_td_code = ParagraphStyle(
        "TableCode",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=colors.HexColor("#0f172a"),
        leading=11,
    )

    style_td_badge_mejora = ParagraphStyle(
        "BadgeMejora",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.5,
        textColor=colors.HexColor("#1d4ed8"),
        leading=9,
    )

    style_td_badge_bug = ParagraphStyle(
        "BadgeBug",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.5,
        textColor=colors.HexColor("#b91c1c"),
        leading=9,
    )

    style_td_resp_nombre = ParagraphStyle(
        "RespNombre",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=colors.HexColor("#1e293b"),
        leading=11,
    )

    style_td_resp_correo = ParagraphStyle(
        "RespCorreo",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        textColor=colors.HexColor("#64748b"),
        leading=9,
    )

    style_td_costo = ParagraphStyle(
        "PlazoCosto",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=colors.HexColor("#0f172a"),
        leading=11,
    )

    style_td_plazo = ParagraphStyle(
        "PlazoDias",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        textColor=colors.HexColor("#64748b"),
        leading=9,
    )

    style_td_estado_asignado = ParagraphStyle(
        "EstAsignado",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        textColor=colors.HexColor("#b45309"),
        leading=10,
    )

    style_td_estado_qa = ParagraphStyle(
        "EstQA",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        textColor=colors.HexColor("#1d4ed8"),
        leading=10,
    )

    style_td_estado_fin = ParagraphStyle(
        "EstFin",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        textColor=colors.HexColor("#15803d"),
        leading=10,
    )

    style_td_fecha = ParagraphStyle(
        "FechaTicket",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        textColor=colors.HexColor("#334155"),
        leading=10,
    )

    story = []

    # 1. ENCABEZADO CORPORATIVO
    tz_chile = ZoneInfo("America/Santiago")
    hora_emision = datetime.now(tz_chile).strftime("%d-%m-%Y %H:%M hrs")

    header_left = [
        Paragraph("<b>DISTRIBUIDORA TRIDENTE</b>", style_brand),
        Paragraph(f"{titulo_reporte}", style_subbrand),
    ]

    header_right = [
        Paragraph(f"<b>Fecha de emisión:</b> {hora_emision}", style_meta_right),
        Paragraph(f"<b>Generado por:</b> {solicitante_nombre}", style_meta_right),
        Paragraph(f"<b>Total registros:</b> {len(tickets)} ticket(s)", style_meta_right),
    ]

    # Logo opcional si existe en el sistema
    logo_cell = ""
    if LOGO_PATH.exists():
        try:
            img = Image(str(LOGO_PATH), width=32 * mm, height=14 * mm)
            logo_cell = img
        except Exception:
            logo_cell = ""

    header_data = [
        [
            logo_cell if logo_cell else Paragraph("<b>TRIDENTE</b>", style_brand),
            header_left,
            header_right,
        ]
    ]

    header_table = Table(header_data, colWidths=[36 * mm, 140 * mm, 91 * mm])
    header_table.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ])
    )
    story.append(header_table)
    story.append(Spacer(1, 4 * mm))

    # Línea decorativa
    line_table = Table([[""]], colWidths=[267 * mm], rowHeights=[1.5])
    line_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0284c7")),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ])
    )
    story.append(line_table)
    story.append(Spacer(1, 4 * mm))

    # 2. TABLA PRINCIPAL DE TICKETS (5 COLUMNAS SOLICITADAS)
    # Anchos de columna en landscape A4 (Total = 267 mm)
    # CÓDIGO/TIPO (42mm), RESPONSABLE (70mm), PLAZO/COSTO (48mm), ESTADO (45mm), FECHA (62mm)
    col_widths = [42 * mm, 70 * mm, 48 * mm, 45 * mm, 62 * mm]

    table_data = [
        [
            Paragraph("CÓDIGO / TIPO", style_th),
            Paragraph("RESPONSABLE", style_th),
            Paragraph("PLAZO / COSTO", style_th),
            Paragraph("ESTADO", style_th),
            Paragraph("FECHA", style_th),
        ]
    ]

    for t in tickets:
        is_bug = (t.tipo == "BUG")

        # Columna 1: Código + Tipo
        cell_codigo_tipo = [
            Paragraph(f"<b>{t.codigo}</b>", style_td_code),
            Paragraph(
                f"<font color='{'#b91c1c' if is_bug else '#1d4ed8'}'><b>[{t.tipo}]</b></font>",
                style_td_badge_bug if is_bug else style_td_badge_mejora,
            ),
        ]

        # Columna 2: Responsable (Nombre y correo)
        resp_nom = t.asignado_a.nombre if t.asignado_a else "Sin asignar"
        resp_cor = t.asignado_a.correo if t.asignado_a else ""
        cell_responsable = [
            Paragraph(f"<b>{resp_nom}</b>", style_td_resp_nombre),
            Paragraph(f"{resp_cor}", style_td_resp_correo) if resp_cor else "",
        ]

        # Columna 3: Plazo / Costo
        costo_texto = _format_clp(t.costo_clp)
        if is_bug:
            plazo_texto = "Atención Inmediata"
        elif t.dias_estimados:
            plazo_texto = f"{t.dias_estimados} días estimados"
        else:
            plazo_texto = "7 días estimados"

        cell_plazo_costo = [
            Paragraph(f"<b>{costo_texto}</b>", style_td_costo),
            Paragraph(f"{plazo_texto}", style_td_plazo),
        ]

        # Columna 4: Estado
        if t.estado == "ASIGNADO":
            cell_estado = Paragraph("<b>● Asignado</b>", style_td_estado_asignado)
        elif t.estado == "PRUEBAS_QA":
            cell_estado = Paragraph("<b>● Pruebas QA</b>", style_td_estado_qa)
        elif t.estado == "FINALIZADO":
            cell_estado = Paragraph("<b>● Finalizado</b>", style_td_estado_fin)
        else:
            cell_estado = Paragraph(f"<b>{t.estado}</b>", style_td_code)

        # Columna 5: Fecha
        cell_fecha = [
            Paragraph(f"<b>Registro:</b> {_format_fecha(t.created_at)}", style_td_fecha),
        ]
        if t.finalizado_at:
            cell_fecha.append(
                Paragraph(f"<font color='#15803d'><b>Fin:</b> {_format_fecha(t.finalizado_at)}</font>", style_td_fecha)
            )

        table_data.append([
            cell_codigo_tipo,
            cell_responsable,
            cell_plazo_costo,
            cell_estado,
            cell_fecha,
        ])

    t_style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
    ]

    # Filas alternas
    for row_idx in range(1, len(table_data)):
        if row_idx % 2 == 0:
            t_style.append(("BACKGROUND", (0, row_idx), (-1, row_idx), colors.HexColor("#f8fafc")))
        else:
            t_style.append(("BACKGROUND", (0, row_idx), (-1, row_idx), colors.white))

    main_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    main_table.setStyle(TableStyle(t_style))
    story.append(main_table)

    doc.build(story, canvasmaker=NumberedCanvas)
    return buffer.getvalue()
