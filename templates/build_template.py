"""
Genera la plantilla Word profesional (templates/plantilla_informe.docx)
con marcadores Jinja2 compatibles con docxtpl, utilizando la identidad visual
real de una organización jurídica.
"""

from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "assets" / "logo_estudio.jpeg"
OUTPUT_TEMPLATE = BASE_DIR / "plantilla_informe.docx"

NAVY = RGBColor(0x0D, 0x2B, 0x5C)      # Azul marino institucional
GOLD = RGBColor(0xB8, 0x8E, 0x2E)      # Dorado institucional
TEXT_DARK = RGBColor(0x1F, 0x29, 0x37)
TEXT_MUTED = RGBColor(0x4B, 0x55, 0x63)


def set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=90, bottom=90, left=140, right=140) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, color="CBD5E1", sz="4") -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_bottom_border(paragraph, color="B88E2E", sz="12") -> None:
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color}"/>'
        f'</w:pBdr>'
    )
    pPr.append(pBdr)


def add_section_heading(doc: Document, title_text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(title_text)
    run.bold = True
    run.font.name = "Calibri"
    run.font.size = Pt(12)
    run.font.color.rgb = NAVY
    add_bottom_border(p, color="B88E2E", sz="8")


def build_template() -> Path:
    doc = Document()

    # Configuración de página A4
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)
    section.header_distance = Cm(0.9)
    section.footer_distance = Cm(0.9)

    # Estilo base Normal
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)
    normal_style.font.color.rgb = TEXT_DARK

    # ------------------------------------------------------------------
    # Encabezado institucional (Header)
    # ------------------------------------------------------------------
    header = section.header
    htbl = header.add_table(rows=1, cols=2, width=Cm(16.6))
    htbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    c_logo, c_text = htbl.rows[0].cells
    c_logo.width = Cm(6.2)
    c_text.width = Cm(10.4)

    p_logo = c_logo.paragraphs[0]
    p_logo.paragraph_format.space_after = Pt(0)
    if LOGO_PATH.exists():
        p_logo.add_run().add_picture(str(LOGO_PATH), width=Cm(5.2))
    else:
        r_fallback = p_logo.add_run("[nombre del estudio]")
        r_fallback.bold = True
        r_fallback.font.color.rgb = NAVY

    p_htxt = c_text.paragraphs[0]
    p_htxt.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_htxt.paragraph_format.space_after = Pt(0)
    r1 = p_htxt.add_run("ESTUDIO JURÍDICO [NOMBRE DEL ESTUDIO]\n")
    r1.bold = True
    r1.font.size = Pt(9.5)
    r1.font.color.rgb = NAVY
    r2 = p_htxt.add_run("Abogados Asociados · Área de Gestión Procesal e IA\n")
    r2.font.size = Pt(8.5)
    r2.font.color.rgb = GOLD
    r3 = p_htxt.add_run("Puno – Perú")
    r3.font.size = Pt(8)
    r3.font.color.rgb = TEXT_MUTED

    p_rule = header.add_paragraph()
    p_rule.paragraph_format.space_before = Pt(2)
    p_rule.paragraph_format.space_after = Pt(4)
    add_bottom_border(p_rule, color="0D2B5C", sz="10")

    # ------------------------------------------------------------------
    # Pie de página institucional (Footer)
    # ------------------------------------------------------------------
    footer = section.footer
    p_foot = footer.paragraphs[0]
    p_foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_foot.paragraph_format.space_before = Pt(4)
    pPr = p_foot._p.get_or_add_pPr()
    pPr.append(
        parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'  <w:top w:val="single" w:sz="6" w:space="4" w:color="CBD5E1"/>'
            f'</w:pBdr>'
        )
    )
    rf1 = p_foot.add_run(
        "Domicilio: [domicilio profesional]  |  "
        "Teléfono: [teléfono]\n"
    )
    rf1.font.size = Pt(8)
    rf1.font.color.rgb = TEXT_MUTED
    rf2 = p_foot.add_run("Web: [sitio web]  |  Documento generado automáticamente por el Sistema de Informes IA")
    rf2.font.size = Pt(8)
    rf2.font.color.rgb = NAVY

    # ------------------------------------------------------------------
    # Título principal del documento
    # ------------------------------------------------------------------
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(4)
    p_title.paragraph_format.space_after = Pt(2)
    rt = p_title.add_run("INFORME TÉCNICO JURÍDICO N.° {{ codigo_informe }}")
    rt.bold = True
    rt.font.size = Pt(14)
    rt.font.color.rgb = NAVY

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_after = Pt(10)
    rs = p_sub.add_run("{{ titulo }}")
    rs.bold = True
    rs.font.size = Pt(11)
    rs.font.color.rgb = GOLD

    # ------------------------------------------------------------------
    # Tabla de Encabezado (estructura estática + marcadores Jinja2)
    # ------------------------------------------------------------------
    campos_encabezado = [
        ("Código del Informe", "{{ codigo_informe }}"),
        ("Fecha de Emisión", "{{ fecha_emision }}"),
        ("Área Responsable", "{{ area }}"),
        ("Solicitante / Patrocinado", "{{ solicitante }}"),
        ("Abogado Responsable", "{{ responsable }}"),
        ("N.° Registro / Expediente", "{{ nro_registro }}  |  Exp.: {{ nro_expediente }}"),
        ("Carpeta Fiscal / Caso", "{{ carpeta_fiscal }}  —  {{ detalle_caso }}"),
        ("Parte Contraria", "{{ parte_contraria }}"),
        ("Órgano Jurisdiccional", "{{ juzgado_sala }}"),
    ]

    tbl = doc.add_table(rows=len(campos_encabezado), cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl, color="CBD5E1", sz="4")

    for idx, (label, var_placeholder) in enumerate(campos_encabezado):
        row = tbl.rows[idx]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width = Cm(5.2)
        c1.width = Cm(11.4)
        c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

        set_cell_shading(c0, "EEF2F7")
        set_cell_shading(c1, "FFFFFF" if idx % 2 == 0 else "F8FAFC")
        set_cell_margins(c0, top=75, bottom=75, left=120, right=120)
        set_cell_margins(c1, top=75, bottom=75, left=120, right=120)

        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_after = Pt(0)
        r0 = p0.add_run(label)
        r0.bold = True
        r0.font.size = Pt(9.5)
        r0.font.color.rgb = NAVY

        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_after = Pt(0)
        r1 = p1.add_run(var_placeholder)
        r1.font.size = Pt(9.5)
        r1.font.color.rgb = TEXT_DARK

    # ------------------------------------------------------------------
    # Sección I: Cuerpo del Informe (desde archivo .txt)
    # ------------------------------------------------------------------
    add_section_heading(doc, "I. ANTECEDENTES Y DESARROLLO DEL INFORME")
    p_body = doc.add_paragraph()
    p_body.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_body.paragraph_format.space_after = Pt(8)
    p_body.paragraph_format.line_spacing = 1.15
    rb = p_body.add_run("{{ cuerpo }}")
    rb.font.size = Pt(10.5)
    rb.font.color.rgb = TEXT_DARK

    # ------------------------------------------------------------------
    # Sección II: Conclusiones (generadas por Qwen/Qwen3-1.7B)
    # ------------------------------------------------------------------
    add_section_heading(doc, "II. CONCLUSIONES")
    p_conc = doc.add_paragraph()
    p_conc.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_conc.paragraph_format.space_after = Pt(8)
    p_conc.paragraph_format.line_spacing = 1.15
    rc = p_conc.add_run("{{ conclusiones }}")
    rc.font.size = Pt(10.5)
    rc.font.color.rgb = TEXT_DARK

    # ------------------------------------------------------------------
    # Sección III: Recomendaciones (generadas por Qwen/Qwen3-1.7B)
    # ------------------------------------------------------------------
    add_section_heading(doc, "III. RECOMENDACIONES")
    p_rec = doc.add_paragraph()
    p_rec.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_rec.paragraph_format.space_after = Pt(14)
    p_rec.paragraph_format.line_spacing = 1.15
    rr = p_rec.add_run("{{ recomendaciones }}")
    rr.font.size = Pt(10.5)
    rr.font.color.rgb = TEXT_DARK

    # ------------------------------------------------------------------
    # Bloque de cierre / firma y trazabilidad
    # ------------------------------------------------------------------
    p_date = doc.add_paragraph()
    p_date.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_date.paragraph_format.space_before = Pt(8)
    p_date.paragraph_format.space_after = Pt(22)
    rd = p_date.add_run("Puno, {{ fecha_emision }}")
    rd.italic = True
    rd.font.size = Pt(10)
    rd.font.color.rgb = TEXT_MUTED

    p_sig = doc.add_paragraph()
    p_sig.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sig.paragraph_format.space_after = Pt(4)
    rs1 = p_sig.add_run("_____________________________________________\n")
    rs1.font.color.rgb = NAVY
    rs2 = p_sig.add_run("{{ responsable }}\n")
    rs2.bold = True
    rs2.font.size = Pt(10)
    rs2.font.color.rgb = NAVY
    rs3 = p_sig.add_run("[nombre del estudio]")
    rs3.font.size = Pt(9)
    rs3.font.color.rgb = TEXT_MUTED

    p_meta = doc.add_paragraph()
    p_meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_meta.paragraph_format.space_before = Pt(10)
    rm = p_meta.add_run("Motor de redacción asistida: {{ modelo_ia }}  |  Estado: {{ estado_generacion }}")
    rm.font.size = Pt(8)
    rm.font.color.rgb = TEXT_MUTED

    doc.save(str(OUTPUT_TEMPLATE))
    print(f"Plantilla generada exitosamente en: {OUTPUT_TEMPLATE}")
    return OUTPUT_TEMPLATE


if __name__ == "__main__":
    build_template()
