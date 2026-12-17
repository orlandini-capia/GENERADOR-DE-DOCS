"""
Genera las 5 plantillas Word (.docx) con marcadores Jinja2 compatibles con docxtpl
para los distintos tipos de documentos jurídicos:
  1. plantilla_informe.docx              (INFORME_JURIDICO)
  2. plantilla_contradocumento.docx      (CONTRADOCUMENTO)
  3. plantilla_transcripcion.docx        (TRANSCRIPCION)
  4. plantilla_escrito_cumplimiento.docx (ESCRITO_CUMPLIMIENTO)
  5. plantilla_escrito_apelacion.docx    (ESCRITO_APELACION)
"""

from pathlib import Path
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "assets" / "logo_estudio.jpeg"

NAVY = RGBColor(0x0D, 0x2B, 0x5C)
GOLD = RGBColor(0xB8, 0x8E, 0x2E)
TEXT_DARK = RGBColor(0x1F, 0x29, 0x37)
TEXT_MUTED = RGBColor(0x4B, 0x55, 0x63)


def set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=80, bottom=80, left=130, right=130) -> None:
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


def remove_table_borders(table) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'  <w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'  <w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'  <w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'  <w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'  <w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_bottom_border(paragraph, color="B88E2E", sz="10") -> None:
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color}"/>'
        f'</w:pBdr>'
    )
    pPr.append(pBdr)


def add_section_heading(doc: Document, title_text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(title_text)
    run.bold = True
    run.font.size = Pt(11.5)
    run.font.color.rgb = NAVY
    add_bottom_border(p, color="B88E2E", sz="8")


def apply_institutional_header_footer(doc: Document, subtitle_right: str) -> None:
    section = doc.sections[0]
    header = section.header
    htbl = header.add_table(rows=1, cols=2, width=Cm(16.0))
    htbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    remove_table_borders(htbl)
    c_logo, c_text = htbl.rows[0].cells
    c_logo.width = Cm(6.0)
    c_text.width = Cm(10.0)

    p_logo = c_logo.paragraphs[0]
    p_logo.paragraph_format.space_after = Pt(0)
    if LOGO_PATH.exists():
        p_logo.add_run().add_picture(str(LOGO_PATH), width=Cm(5.0))
    else:
        r_fb = p_logo.add_run("[nombre del estudio]")
        r_fb.bold = True
        r_fb.font.color.rgb = NAVY

    p_htxt = c_text.paragraphs[0]
    p_htxt.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_htxt.paragraph_format.space_after = Pt(0)
    r1 = p_htxt.add_run("ESTUDIO JURÍDICO [NOMBRE DEL ESTUDIO]\n")
    r1.bold = True
    r1.font.size = Pt(9.5)
    r1.font.color.rgb = NAVY
    r2 = p_htxt.add_run(f"{subtitle_right}\n")
    r2.font.size = Pt(8.5)
    r2.font.color.rgb = GOLD
    r3 = p_htxt.add_run("Puno – Perú")
    r3.font.size = Pt(8)
    r3.font.color.rgb = TEXT_MUTED

    p_rule = header.add_paragraph()
    p_rule.paragraph_format.space_before = Pt(2)
    p_rule.paragraph_format.space_after = Pt(4)
    add_bottom_border(p_rule, color="0D2B5C", sz="10")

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
    rf2 = p_foot.add_run("Web: [sitio web]  |  [nombre del estudio]")
    rf2.font.size = Pt(8)
    rf2.font.color.rgb = NAVY


def add_lawyer_signature_block(doc: Document, include_art290: bool = True) -> None:
    p_date = doc.add_paragraph()
    p_date.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_date.paragraph_format.space_before = Pt(12)
    p_date.paragraph_format.space_after = Pt(10)
    rd = p_date.add_run("Puno, {{ fecha_emision_larga }}")
    rd.font.size = Pt(10.5)
    rd.font.color.rgb = TEXT_DARK

    tbl = doc.add_table(rows=1, cols=2 if include_art290 else 1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    remove_table_borders(tbl)

    c0 = tbl.rows[0].cells[0]
    c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_after = Pt(2)
    r_img = p0.add_run("{{ firma_abogado }}")
    r_img.font.size = Pt(10)

    p0_lbl = c0.add_paragraph()
    p0_lbl.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0_lbl.paragraph_format.space_after = Pt(0)
    r_line = p0_lbl.add_run("________________________________________\n")
    r_line.font.color.rgb = NAVY
    r_resp = p0_lbl.add_run("{{ responsable }}\n")
    r_resp.bold = True
    r_resp.font.size = Pt(9.5)
    r_resp.font.color.rgb = NAVY
    r_cap = p0_lbl.add_run("[nombre del estudio]")
    r_cap.font.size = Pt(8.5)
    r_cap.font.color.rgb = TEXT_MUTED

    if include_art290:
        c1 = tbl.rows[0].cells[1]
        c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p1.add_run("{{ sello_abogado }}").font.size = Pt(9.5)


def add_metadata_table(doc: Document) -> None:
    campos = [
        ("Código / Registro", "{{ codigo_informe }}  |  Reg.: {{ nro_registro }}"),
        ("Área Legal", "{{ area }}"),
        ("Fecha de Emisión", "{{ fecha_emision }}"),
        ("Expediente / Caso", "{{ nro_expediente }}  —  {{ detalle_caso }}"),
        ("Patrocinado / Solicitante", "{{ solicitante }}"),
        ("Parte Contraria", "{{ parte_contraria }}"),
        ("Órgano / Sede", "{{ juzgado_sala }}"),
        ("Abogado Responsable", "{{ responsable }}"),
    ]
    tbl = doc.add_table(rows=len(campos), cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl, color="CBD5E1", sz="4")
    for idx, (label, var) in enumerate(campos):
        c0, c1 = tbl.rows[idx].cells
        c0.width = Cm(5.0)
        c1.width = Cm(11.6)
        set_cell_shading(c0, "EEF2F7")
        set_cell_shading(c1, "FFFFFF" if idx % 2 == 0 else "F8FAFC")
        set_cell_margins(c0, top=65, bottom=65, left=110, right=110)
        set_cell_margins(c1, top=65, bottom=65, left=110, right=110)

        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_after = Pt(0)
        r0 = p0.add_run(label)
        r0.bold = True
        r0.font.size = Pt(9.2)
        r0.font.color.rgb = NAVY

        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_after = Pt(0)
        r1 = p1.add_run(var)
        r1.font.size = Pt(9.2)
        r1.font.color.rgb = TEXT_DARK


# ============================================================================
# 1. INFORME TÉCNICO JURÍDICO (plantilla_informe.docx)
# ============================================================================
def build_informe_template() -> Path:
    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21.0), Cm(29.7)
    s.top_margin, s.bottom_margin = Cm(2.0), Cm(2.0)
    s.left_margin, s.right_margin = Cm(2.2), Cm(2.2)
    s.header_distance, s.footer_distance = Cm(0.9), Cm(0.9)
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10.5)

    apply_institutional_header_footer(doc, "Abogados Asociados · Informe Técnico Jurídico")

    pt = doc.add_paragraph()
    pt.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pt.paragraph_format.space_after = Pt(2)
    rt = pt.add_run("INFORME TÉCNICO JURÍDICO N.° {{ codigo_informe }}")
    rt.bold = True
    rt.font.size = Pt(14)
    rt.font.color.rgb = NAVY

    ps = doc.add_paragraph()
    ps.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ps.paragraph_format.space_after = Pt(8)
    rs = ps.add_run("{{ titulo }}")
    rs.bold = True
    rs.font.size = Pt(11)
    rs.font.color.rgb = GOLD

    add_metadata_table(doc)

    add_section_heading(doc, "I. ANTECEDENTES Y DESARROLLO DEL INFORME")
    pb = doc.add_paragraph()
    pb.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pb.paragraph_format.line_spacing = 1.15
    pb.add_run("{{ cuerpo }}").font.color.rgb = TEXT_DARK

    add_section_heading(doc, "II. CONCLUSIONES")
    pc = doc.add_paragraph()
    pc.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pc.paragraph_format.line_spacing = 1.15
    pc.add_run("{{ conclusiones }}").font.color.rgb = TEXT_DARK

    add_section_heading(doc, "III. RECOMENDACIONES")
    pr = doc.add_paragraph()
    pr.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pr.paragraph_format.line_spacing = 1.15
    pr.add_run("{{ recomendaciones }}").font.color.rgb = TEXT_DARK

    add_lawyer_signature_block(doc, include_art290=False)

    pm = doc.add_paragraph()
    pm.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pm.paragraph_format.space_before = Pt(8)
    rm = pm.add_run("Motor de redacción asistida: {{ modelo_ia }}  |  Estado: {{ estado_generacion }}")
    rm.font.size = Pt(8)
    rm.font.color.rgb = TEXT_MUTED

    out = BASE_DIR / "plantilla_informe.docx"
    doc.save(str(out))
    return out


# ============================================================================
# 2. CONTRADOCUMENTO (plantilla_contradocumento.docx)
# ============================================================================
def build_contradocumento_template() -> Path:
    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21.0), Cm(29.7)
    s.top_margin, s.bottom_margin = Cm(2.4), Cm(2.2)
    s.left_margin, s.right_margin = Cm(2.8), Cm(2.8)
    doc.styles["Normal"].font.name = "Arial Narrow"
    doc.styles["Normal"].font.size = Pt(10.5)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(2)
    rt = p_title.add_run("CONTRADOCUMENTO")
    rt.bold = True
    rt.underline = True
    rt.font.size = Pt(13)
    rt.font.color.rgb = TEXT_DARK

    p_ref = doc.add_paragraph()
    p_ref.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ref.paragraph_format.space_after = Pt(10)
    rref = p_ref.add_run("{{ area }}  |  Ref.: {{ nro_expediente }} ({{ nro_registro }})  |  {{ juzgado_sala }}")
    rref.font.size = Pt(8.5)
    rref.font.color.rgb = TEXT_MUTED

    p_intro = doc.add_paragraph()
    p_intro.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_intro.paragraph_format.line_spacing = 1.15
    p_intro.paragraph_format.space_after = Pt(8)
    ri = p_intro.add_run(
        "Conste por el presente documento privado que celebran de una parte: {{ solicitante }} "
        "(en adelante, LOS OTORGANTES / VENDEDORES), y de otra parte: {{ parte_contraria }} "
        "(en adelante, LA CONTRAPARTE / COMPRADOR), en los términos y condiciones siguientes:"
    )
    ri.font.size = Pt(10.5)

    p_c1_t = doc.add_paragraph()
    p_c1_t.paragraph_format.space_before = Pt(4)
    p_c1_t.paragraph_format.space_after = Pt(3)
    r_c1t = p_c1_t.add_run("CLÁUSULAS SUSTANTIVAS Y DECLARACIÓN REAL:")
    r_c1t.bold = True
    r_c1t.font.size = Pt(10.5)

    p_c1 = doc.add_paragraph()
    p_c1.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_c1.paragraph_format.line_spacing = 1.15
    p_c1.paragraph_format.space_after = Pt(8)
    p_c1.add_run("{{ conclusiones }}").font.size = Pt(10.5)

    p_c2_t = doc.add_paragraph()
    p_c2_t.paragraph_format.space_before = Pt(4)
    p_c2_t.paragraph_format.space_after = Pt(3)
    r_c2t = p_c2_t.add_run("RATIFICACIÓN, RESGUARDO Y OBSERVACIONES LEGALES:")
    r_c2t.bold = True
    r_c2t.font.size = Pt(10.5)

    p_c2 = doc.add_paragraph()
    p_c2.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_c2.paragraph_format.line_spacing = 1.15
    p_c2.paragraph_format.space_after = Pt(10)
    p_c2.add_run("{{ recomendaciones }}").font.size = Pt(10.5)

    p_place = doc.add_paragraph()
    p_place.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_place.paragraph_format.space_before = Pt(8)
    p_place.paragraph_format.space_after = Pt(24)
    p_place.add_run(
        "En señal de conformidad y sin vicio de la voluntad, suscribimos en la ciudad de Puno, a {{ fecha_emision_larga }}."
    ).font.size = Pt(10)

    # Firmas de las partes (Vendedor / Comprador)
    tbl_p = doc.add_table(rows=1, cols=2)
    tbl_p.alignment = WD_TABLE_ALIGNMENT.CENTER
    remove_table_borders(tbl_p)
    for col_idx, role_title, party_var in [
        (0, "EL VENDEDOR / OTORGANTE", "{{ solicitante }}"),
        (1, "EL COMPRADOR / CONTRAPARTE", "{{ parte_contraria }}"),
    ]:
        cell = tbl_p.rows[0].cells[col_idx]
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run("____________________________________\n").font.size = Pt(9.5)
        r_role = p.add_run(f"{role_title}\n")
        r_role.bold = True
        r_role.font.size = Pt(9)
        p.add_run(party_var).font.size = Pt(8.5)

    # Firma del abogado autorizante
    p_abg = doc.add_paragraph()
    p_abg.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_abg.paragraph_format.space_before = Pt(16)
    p_abg.paragraph_format.space_after = Pt(2)
    p_abg.add_run("{{ firma_abogado }}").font.size = Pt(9)

    p_abg_lbl = doc.add_paragraph()
    p_abg_lbl.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_abg_lbl.paragraph_format.space_after = Pt(0)
    r_al = p_abg_lbl.add_run("Abogado Autorizante: {{ responsable }}\n")
    r_al.bold = True
    r_al.font.size = Pt(8.5)
    r_al.font.color.rgb = NAVY
    r_m = p_abg_lbl.add_run("Documento asistido con {{ modelo_ia }}")
    r_m.font.size = Pt(7.5)
    r_m.font.color.rgb = TEXT_MUTED

    out = BASE_DIR / "plantilla_contradocumento.docx"
    doc.save(str(out))
    return out


# ============================================================================
# 3. TRANSCRIPCIÓN DE ACTUADO / DILIGENCIA (plantilla_transcripcion.docx)
# ============================================================================
def build_transcripcion_template() -> Path:
    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21.0), Cm(29.7)
    s.top_margin, s.bottom_margin = Cm(2.0), Cm(2.0)
    s.left_margin, s.right_margin = Cm(2.2), Cm(2.2)
    s.header_distance, s.footer_distance = Cm(0.9), Cm(0.9)
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10.5)

    apply_institutional_header_footer(doc, "Abogados Asociados · Unidad de Transcripción y Registro")

    pt = doc.add_paragraph()
    pt.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pt.paragraph_format.space_after = Pt(2)
    rt = pt.add_run("ACTA DE TRANSCRIPCIÓN N.° {{ codigo_informe }}")
    rt.bold = True
    rt.font.size = Pt(14)
    rt.font.color.rgb = NAVY

    ps = doc.add_paragraph()
    ps.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ps.paragraph_format.space_after = Pt(8)
    rs = ps.add_run("{{ titulo }}")
    rs.bold = True
    rs.font.size = Pt(11)
    rs.font.color.rgb = GOLD

    add_metadata_table(doc)

    add_section_heading(doc, "I. TRANSCRIPCIÓN LITERAL / RELATO DE HECHOS")
    pb = doc.add_paragraph()
    pb.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pb.paragraph_format.line_spacing = 1.15
    pb.add_run("{{ cuerpo }}").font.color.rgb = TEXT_DARK

    add_section_heading(doc, "II. SÍNTESIS DE PUNTOS CLAVE Y CONCLUSIONES")
    pc = doc.add_paragraph()
    pc.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pc.paragraph_format.line_spacing = 1.15
    pc.add_run("{{ conclusiones }}").font.color.rgb = TEXT_DARK

    add_section_heading(doc, "III. OBSERVACIONES Y RECOMENDACIONES DE SEGUIMIENTO")
    pr = doc.add_paragraph()
    pr.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pr.paragraph_format.line_spacing = 1.15
    pr.add_run("{{ recomendaciones }}").font.color.rgb = TEXT_DARK

    add_lawyer_signature_block(doc, include_art290=False)

    out = BASE_DIR / "plantilla_transcripcion.docx"
    doc.save(str(out))
    return out


# ============================================================================
# 4. ESCRITO JUDICIAL — CUMPLIMIENTO / ALCANCE (plantilla_escrito_cumplimiento.docx)
# ============================================================================
def build_escrito_cumplimiento_template() -> Path:
    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21.0), Cm(29.7)
    s.top_margin, s.bottom_margin = Cm(2.0), Cm(2.0)
    s.left_margin, s.right_margin = Cm(3.0), Cm(2.3)
    s.header_distance, s.footer_distance = Cm(0.9), Cm(0.9)
    doc.styles["Normal"].font.name = "Arial"
    doc.styles["Normal"].font.size = Pt(11)

    apply_institutional_header_footer(doc, "Abogados Asociados · Escrito Judicial")

    # Bloque superior de sumilla judicial (igual a FORMATOS)
    sumilla_tbl = doc.add_table(rows=4, cols=2)
    sumilla_tbl.alignment = WD_TABLE_ALIGNMENT.RIGHT
    remove_table_borders(sumilla_tbl)
    sumilla_rows = [
        ("Expediente", ": {{ nro_expediente }}"),
        ("Especialista", ": {{ especialista }}"),
        ("Escrito", ": {{ nro_escrito }}"),
        ("Solicito", ": {{ sumilla }}"),
    ]
    for i, (k, v) in enumerate(sumilla_rows):
        c0, c1 = sumilla_tbl.rows[i].cells
        c0.width = Cm(3.2)
        c1.width = Cm(7.5)
        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_after = Pt(1)
        r0 = p0.add_run(k)
        r0.bold = True
        r0.font.size = Pt(10.5)
        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_after = Pt(1)
        r1 = p1.add_run(v)
        r1.bold = (i == 3)
        r1.font.size = Pt(10.5)

    p_juez = doc.add_paragraph()
    p_juez.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_juez.paragraph_format.space_before = Pt(12)
    p_juez.paragraph_format.space_after = Pt(8)
    rj = p_juez.add_run("SEÑOR JUEZ / AUTORIDAD COMPETENTE:\n{{ juzgado_sala_upper }}")
    rj.bold = True
    rj.font.size = Pt(11)

    p_comp = doc.add_paragraph()
    p_comp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_comp.paragraph_format.line_spacing = 1.15
    p_comp.paragraph_format.space_after = Pt(8)
    p_comp.add_run(
        "{{ solicitante }}, en los seguidos contra {{ parte_contraria }} sobre {{ detalle_caso }} "
        "(Registro N.° {{ nro_registro }}); a Ud., atentamente digo:"
    ).font.size = Pt(11)

    p_cuerpo = doc.add_paragraph()
    p_cuerpo.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_cuerpo.paragraph_format.line_spacing = 1.15
    p_cuerpo.paragraph_format.space_after = Pt(8)
    p_cuerpo.add_run("{{ conclusiones }}").font.size = Pt(11)

    p_exp = doc.add_paragraph()
    p_exp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_exp.paragraph_format.space_before = Pt(6)
    p_exp.paragraph_format.space_after = Pt(4)
    rexp = p_exp.add_run("Por lo expuesto:")
    rexp.bold = True
    rexp.font.size = Pt(11)

    p_pet = doc.add_paragraph()
    p_pet.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_pet.paragraph_format.space_after = Pt(8)
    p_pet.add_run("Sírvase Ud. tener presente lo expuesto y disponer conforme a ley.").font.size = Pt(11)

    p_anx_t = doc.add_paragraph()
    p_anx_t.paragraph_format.space_after = Pt(3)
    rat = p_anx_t.add_run("ANEXOS Y FUNDAMENTACIÓN COMPLEMENTARIA:")
    rat.bold = True
    rat.font.size = Pt(10.5)

    p_anx = doc.add_paragraph()
    p_anx.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_anx.paragraph_format.line_spacing = 1.15
    p_anx.paragraph_format.space_after = Pt(10)
    p_anx.add_run("{{ recomendaciones }}").font.size = Pt(10.5)

    add_lawyer_signature_block(doc, include_art290=True)

    out = BASE_DIR / "plantilla_escrito_cumplimiento.docx"
    doc.save(str(out))
    return out


# ============================================================================
# 5. ESCRITO FUNDAMENTADO / APELACIÓN (plantilla_escrito_apelacion.docx)
# ============================================================================
def build_escrito_apelacion_template() -> Path:
    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21.0), Cm(29.7)
    s.top_margin, s.bottom_margin = Cm(2.2), Cm(2.2)
    s.left_margin, s.right_margin = Cm(3.0), Cm(2.3)
    s.header_distance, s.footer_distance = Cm(0.9), Cm(0.9)
    doc.styles["Normal"].font.name = "Arial"
    doc.styles["Normal"].font.size = Pt(11)

    apply_institutional_header_footer(doc, "Abogados Asociados · Defensa Técnica")

    sumilla_tbl = doc.add_table(rows=4, cols=2)
    sumilla_tbl.alignment = WD_TABLE_ALIGNMENT.RIGHT
    remove_table_borders(sumilla_tbl)
    for i, (k, v) in enumerate([
        ("Expediente", ": {{ nro_expediente }}"),
        ("Especialista", ": {{ especialista }}"),
        ("Escrito", ": {{ nro_escrito }}"),
        ("Solicita", ": {{ sumilla }}"),
    ]):
        c0, c1 = sumilla_tbl.rows[i].cells
        c0.width = Cm(3.2)
        c1.width = Cm(7.5)
        r0 = c0.paragraphs[0].add_run(k)
        r0.bold = True
        r0.font.size = Pt(10.5)
        r1 = c1.paragraphs[0].add_run(v)
        r1.bold = (i == 3)
        r1.font.size = Pt(10.5)

    p_juez = doc.add_paragraph()
    p_juez.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_juez.paragraph_format.space_before = Pt(12)
    p_juez.paragraph_format.space_after = Pt(8)
    rj = p_juez.add_run("{{ juzgado_sala_upper }}")
    rj.bold = True
    rj.font.size = Pt(11)

    p_comp = doc.add_paragraph()
    p_comp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_comp.paragraph_format.space_after = Pt(8)
    p_comp.add_run(
        "{{ solicitante }}, en autos seguidos contra {{ parte_contraria }} sobre {{ detalle_caso }}; "
        "a Ud., atentamente digo:"
    ).font.size = Pt(11)

    add_section_heading(doc, "I. PETITORIO Y EXPOSICIÓN DE HECHOS")
    p_h = doc.add_paragraph()
    p_h.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_h.paragraph_format.line_spacing = 1.15
    p_h.add_run("{{ cuerpo }}").font.size = Pt(10.8)

    add_section_heading(doc, "II. FUNDAMENTOS DE LA DEFENSA Y ANÁLISIS PROCESAL")
    p_f = doc.add_paragraph()
    p_f.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_f.paragraph_format.line_spacing = 1.15
    p_f.add_run("{{ conclusiones }}").font.size = Pt(10.8)

    add_section_heading(doc, "III. FUNDAMENTACIÓN JURÍDICA Y PRETENSIÓN CONCRETA")
    p_j = doc.add_paragraph()
    p_j.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_j.paragraph_format.line_spacing = 1.15
    p_j.add_run("{{ recomendaciones }}").font.size = Pt(10.8)

    p_exp = doc.add_paragraph()
    p_exp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_exp.paragraph_format.space_before = Pt(8)
    rexp = p_exp.add_run("Por lo expuesto:\nA Ud. solicito resolver conforme a derecho.")
    rexp.bold = True
    rexp.font.size = Pt(10.8)

    add_lawyer_signature_block(doc, include_art290=True)

    out = BASE_DIR / "plantilla_escrito_apelacion.docx"
    doc.save(str(out))
    return out


def build_all() -> None:
    paths = [
        build_informe_template(),
        build_contradocumento_template(),
        build_transcripcion_template(),
        build_escrito_cumplimiento_template(),
        build_escrito_apelacion_template(),
    ]
    for p in paths:
        print("Plantilla creada:", p)


if __name__ == "__main__":
    build_all()
