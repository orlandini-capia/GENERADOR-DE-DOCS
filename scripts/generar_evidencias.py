"""
Script generador de evidencias oficiales:
  - Modo entregable1 (USE_AI=false): genera 3 documentos de muestra en evidencias/entregable1/
  - Modo entregable2 (USE_AI=true): genera 5 documentos completos (1 por cada tipo de plantilla)
    en evidencias/entregable2/ usando Qwen/Qwen3-1.7B.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(ROOT_DIR / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT_DIR / "scripts"))

from app.core.config import settings
from app.services.docx_service import renderizar_docx
from app.services.llm_service import generar_secciones_base, llm_service
from app.services.txt_reader import leer_txt

CODIGOS_ENTREGABLE1 = ["VEH-2026-001", "CN-2026-001", "JUD-2026-001"]
CODIGOS_ENTREGABLE2 = [
    "VEH-2026-001",
    "CN-2026-001",
    "JUD-2026-001",
    "ARR-2026-001",
    "ADM-2026-001",
]

ARCHIVO_POR_CLAVE = {
    "VEH": "01_plantilla_minuta_compraventa_vehicular.docx",
    "CN": "02_plantilla_carta_notarial_requerimiento.docx",
    "JUD": "03_plantilla_escrito_judicial_apelacion.docx",
    "ARR": "04_plantilla_contrato_arrendamiento_inmueble.docx",
    "ADM": "05_plantilla_solicitud_administrativa_entidad.docx",
}

NOMBRE_POR_CLAVE = {
    "VEH": "Minuta de Compraventa Vehicular",
    "CN": "Carta Notarial de Requerimiento",
    "JUD": "Escrito Judicial de Apelación",
    "ARR": "Contrato de Arrendamiento de Inmueble",
    "ADM": "Solicitud Administrativa ante Entidad",
}


def _obtener_datos_desde_db(codigos: list[str]) -> list[dict]:
    from app.db.database import SessionLocal
    from app.repositories.documento_repo import obtener_documento_con_plantilla

    db = SessionLocal()
    try:
        items = []
        for codigo in codigos:
            row = obtener_documento_con_plantilla(db, codigo)
            if row is None:
                raise RuntimeError(f"El código {codigo} no existe en PostgreSQL.")
            doc, tpl = row
            items.append(
                {
                    "codigo": doc.codigo,
                    "tipo_clave": tpl.clave,
                    "tipo_nombre": tpl.nombre,
                    "archivo_docx": tpl.archivo_docx,
                    "titulo_asunto": doc.titulo_asunto,
                    "solicitante": doc.solicitante,
                    "contraparte_destinatario": doc.contraparte_destinatario,
                    "abogado_responsable": doc.abogado_responsable,
                    "colegiatura": doc.colegiatura,
                    "lugar_fecha": doc.lugar_fecha,
                    "datos_especificos": doc.datos_especificos,
                }
            )
        return items
    finally:
        db.close()


def _obtener_datos_desde_excel(codigos: list[str]) -> list[dict]:
    from seed_from_excel import cargar_desde_excels

    mapa = {meta["codigo"]: meta for meta, _ in cargar_desde_excels()}
    items = []
    for codigo in codigos:
        meta = mapa[codigo]
        clave = meta["tipo_clave"]
        items.append(
            {
                **meta,
                "tipo_nombre": NOMBRE_POR_CLAVE[clave],
                "archivo_docx": ARCHIVO_POR_CLAVE[clave],
            }
        )
    return items


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Genera las evidencias .docx para Entregable 1 (sin IA) o Entregable 2 (con IA)."
    )
    parser.add_argument(
        "--modo",
        choices=["entregable1", "entregable2"],
        required=True,
        help="entregable1 = 3 muestras sin IA; entregable2 = 5 muestras (1 por plantilla) con Qwen3-1.7B.",
    )
    parser.add_argument(
        "--fuente",
        choices=["db", "excel"],
        default="db",
        help="Origen de metadatos (db = PostgreSQL; excel = respaldo offline desde plantillas/datos_excel).",
    )
    args = parser.parse_args()

    usar_ia = args.modo == "entregable2"
    codigos = CODIGOS_ENTREGABLE2 if usar_ia else CODIGOS_ENTREGABLE1
    out_dir = ROOT_DIR / "evidencias" / args.modo
    out_dir.mkdir(parents=True, exist_ok=True)

    registros = (
        _obtener_datos_desde_db(codigos)
        if args.fuente == "db"
        else _obtener_datos_desde_excel(codigos)
    )

    if usar_ia:
        llm_service.load_model()

    for item in registros:
        txt = leer_txt(item["codigo"], textos_dir=settings.TEXTOS_DIR)
        if usar_ia:
            texto1, texto2 = llm_service.generar_dos_secciones(
                doc_ctx=item,
                tipo_clave=item["tipo_clave"],
                cuerpo_txt=txt.contenido,
            )
            nombre_archivo = f"{item['codigo']}_{item['tipo_clave']}_IA.docx"
        else:
            texto1, texto2 = generar_secciones_base(
                doc_ctx=item,
                tipo_clave=item["tipo_clave"],
                cuerpo_txt=txt.contenido,
            )
            nombre_archivo = f"{item['codigo']}_{item['tipo_clave']}_BASE.docx"

        salida = renderizar_docx(
            codigo=item["codigo"],
            tipo_clave=item["tipo_clave"],
            archivo_docx=item["archivo_docx"],
            datos_especificos=item["datos_especificos"],
            lugar_fecha=item["lugar_fecha"],
            abogado_responsable=item["abogado_responsable"],
            colegiatura=item["colegiatura"],
            texto1=texto1,
            texto2=texto2,
            plantillas_dir=settings.PLANTILLAS_DIR,
            output_dir=out_dir,
            nombre_archivo=nombre_archivo,
        )
        print(f"[OK] {salida.relative_to(ROOT_DIR)} ({salida.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
