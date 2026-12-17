"""Pruebas unitarias para app.services.docx_service sobre las 5 plantillas oficiales."""

from pathlib import Path
import sys
import zipfile
import xml.etree.ElementTree as ET
import pytest

from app.core.config import PROJECT_ROOT
from app.services.docx_service import renderizar_docx

SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from seed_from_excel import cargar_desde_excels  # noqa: E402

ARCHIVO_POR_CLAVE = {
    "VEH": "01_plantilla_minuta_compraventa_vehicular.docx",
    "CN": "02_plantilla_carta_notarial_requerimiento.docx",
    "JUD": "03_plantilla_escrito_judicial_apelacion.docx",
    "ARR": "04_plantilla_contrato_arrendamiento_inmueble.docx",
    "ADM": "05_plantilla_solicitud_administrativa_entidad.docx",
}


def test_renderizar_cinco_plantillas_oficiales_sin_etiquetas_pendientes(tmp_path: Path) -> None:
    registros = cargar_desde_excels()
    por_clave: dict[str, dict] = {}
    for meta, _ in registros:
        if meta["tipo_clave"] not in por_clave:
            por_clave[meta["tipo_clave"]] = meta

    assert set(por_clave.keys()) == {"VEH", "CN", "JUD", "ARR", "ADM"}

    for clave, meta in por_clave.items():
        texto1 = (
            f"Primer párrafo de prueba para {clave} redactado formalmente en español.\n"
            f"Segundo párrafo con salto de línea verificado mediante Listing."
        )
        texto2 = (
            f"Cláusula o sección complementaria para {clave} conforme a ley.\n"
            f"Segundo párrafo de cierre y requerimiento legal."
        )
        salida = renderizar_docx(
            codigo=meta["codigo"],
            tipo_clave=clave,
            archivo_docx=ARCHIVO_POR_CLAVE[clave],
            datos_especificos=meta["datos_especificos"],
            lugar_fecha=meta["lugar_fecha"],
            abogado_responsable=meta["abogado_responsable"],
            colegiatura=meta["colegiatura"],
            texto1=texto1,
            texto2=texto2,
            output_dir=tmp_path,
        )

        assert salida.exists()
        assert salida.stat().st_size > 10000

        with zipfile.ZipFile(salida, "r") as zf:
            doc_xml = zf.read("word/document.xml").decode("utf-8")
            footer_xml = zf.read("word/footer1.xml").decode("utf-8")

        root = ET.fromstring(doc_xml)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        texto_plano = "".join(t.text or "" for t in root.findall(".//w:t", ns))

        assert "{{" not in doc_xml
        assert "}}" not in doc_xml
        assert f"Primer párrafo de prueba para {clave}" in texto_plano
        assert f"Cláusula o sección complementaria para {clave}" in texto_plano
