"""
export_engine.py — Export query results to PDF (reportlab) and Excel (openpyxl).
"""
import os
from xml.sax.saxutils import escape
import pandas as pd
from datetime import datetime

EXPORT_DIR = "exports"


def _ensure():
    os.makedirs(EXPORT_DIR, exist_ok=True)


def export_excel(df: pd.DataFrame, filename: str = None, sheet_name: str = "Results") -> str:
    """Export DataFrame to a formatted Excel file. Returns file path."""
    _ensure()
    if filename is None:
        ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.join(EXPORT_DIR, f"export_{ts}.xlsx")

    from openpyxl import Workbook
    from openpyxl.styles import (
        PatternFill, Font, Alignment, Border, Side, NamedStyle
    )
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name

    # Header style
    header_fill = PatternFill("solid", fgColor="0E639C")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    alt_fill    = PatternFill("solid", fgColor="1E3A52")
    thin        = Side(style="thin", color="2A4A6E")
    border      = Border(bottom=Side(style="thin", color="2A4A6E"))

    cols = list(df.columns)
    for ci, col in enumerate(cols, 1):
        cell = ws.cell(row=1, column=ci, value=str(col).replace("_", " ").title())
        cell.data_type = "s"
        cell.fill    = header_fill
        cell.font    = header_font
        cell.alignment = Alignment(horizontal="center")

    for ri, row in enumerate(df.itertuples(index=False, name=None), 2):
        fill = alt_fill if ri % 2 == 0 else PatternFill("solid", fgColor="152A3E")
        for ci, val in enumerate(row, 1):
            cell = ws.cell(row=ri, column=ci, value=None if pd.isna(val) else val)
            if isinstance(val, str):
                cell.data_type = "s"
            cell.fill      = fill
            cell.font      = Font(color="E0E9F5", size=10)
            cell.alignment = Alignment(horizontal="left")

    # Auto-width
    for ci, col in enumerate(cols, 1):
        max_len = max([len(str(col))] + [len(str(v)) for v in df.iloc[:, ci-1]])
        ws.column_dimensions[get_column_letter(ci)].width = min(max_len + 4, 40)

    # Freeze header
    ws.freeze_panes = "A2"

    wb.save(filename)
    return filename


def export_pdf(df: pd.DataFrame, title: str = "Query Results",
               sql: str = "", explanation: str = "",
               chart_path: str = None, filename: str = None) -> str:
    """Export DataFrame + metadata to a styled PDF. Returns file path."""
    _ensure()
    if filename is None:
        ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.join(EXPORT_DIR, f"report_{ts}.pdf")

    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Table, TableStyle,
        Spacer, Image, HRFlowable
    )
    from reportlab.lib.enums import TA_LEFT, TA_CENTER

    doc    = SimpleDocTemplate(filename, pagesize=A4,
                               leftMargin=15*mm, rightMargin=15*mm,
                               topMargin=20*mm, bottomMargin=20*mm)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle("Title",
        fontSize=18, fontName="Helvetica-Bold", textColor=colors.HexColor("#4A90E2"),
        spaceAfter=6, alignment=TA_LEFT)
    sub_style = ParagraphStyle("Sub",
        fontSize=9, fontName="Helvetica", textColor=colors.HexColor("#888888"),
        spaceAfter=12)
    label_style = ParagraphStyle("Label",
        fontSize=10, fontName="Helvetica-Bold", textColor=colors.HexColor("#d4d4d4"),
        spaceAfter=4)
    code_style = ParagraphStyle("Code",
        fontSize=9, fontName="Courier", textColor=colors.HexColor("#a0c4e8"),
        backColor=colors.HexColor("#1e2a3a"), spaceAfter=12,
        leftIndent=8, rightIndent=8, spaceBefore=4)
    body_style = ParagraphStyle("Body",
        fontSize=10, fontName="Helvetica", textColor=colors.HexColor("#cccccc"),
        spaceAfter=12)

    story = []

    # Title
    story.append(Paragraph(escape(title), title_style))
    ts_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    story.append(Paragraph(f"Generated: {ts_str}", sub_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2a4a6e")))
    story.append(Spacer(1, 6*mm))

    # SQL
    if sql:
        story.append(Paragraph("Generated SQL:", label_style))
        sql_safe = escape(sql).replace("\n", "<br/>")
        story.append(Paragraph(sql_safe, code_style))

    # Explanation
    if explanation:
        story.append(Paragraph("Query Explanation:", label_style))
        story.append(Paragraph(escape(explanation), body_style))

    # Chart image
    if chart_path and os.path.exists(chart_path):
        story.append(Paragraph("Chart:", label_style))
        story.append(Image(chart_path, width=160*mm, height=90*mm, kind="proportional"))
        story.append(Spacer(1, 4*mm))

    # Data table
    if df is not None and not df.empty:
        story.append(Paragraph(f"Results ({len(df)} rows):", label_style))

        max_rows = 50
        display_df = df.head(max_rows)

        col_widths = [max(30, min(55, 8 + max(len(str(c)), *(len(str(v)) for v in display_df[c].astype(str)))*4))
                      for c in display_df.columns]
        total_w  = sum(col_widths)
        page_w   = 180 * mm
        col_widths = [w * page_w / total_w for w in col_widths]

        table_data = [list(display_df.columns)]
        for _, row in display_df.iterrows():
            table_data.append([str(v) if v is not None else "" for v in row])

        t = Table(table_data, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND",  (0, 0), (-1, 0),  colors.HexColor("#0e639c")),
            ("TEXTCOLOR",   (0, 0), (-1, 0),  colors.white),
            ("FONTNAME",    (0, 0), (-1, 0),  "Helvetica-Bold"),
            ("FONTSIZE",    (0, 0), (-1, 0),  9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.HexColor("#1a2a3a"), colors.HexColor("#152233")]),
            ("TEXTCOLOR",   (0, 1), (-1, -1), colors.HexColor("#d4d4d4")),
            ("FONTSIZE",    (0, 1), (-1, -1), 8),
            ("FONTNAME",    (0, 1), (-1, -1), "Helvetica"),
            ("GRID",        (0, 0), (-1, -1), 0.3, colors.HexColor("#2a4a6e")),
            ("ROWHEIGHT",   (0, 0), (-1, -1), 14),
            ("TOPPADDING",  (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING",(0,0), (-1, -1), 3),
        ]))
        story.append(t)

        if len(df) > max_rows:
            story.append(Paragraph(f"... ({len(df) - max_rows} more rows not shown)", sub_style))

    doc.build(story)
    return filename
