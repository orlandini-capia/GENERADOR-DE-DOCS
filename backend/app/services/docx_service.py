"""
Servicio de renderizado de documentos Word (.docx) mediante docxtpl + Jinja2.

Construye el contexto exacto para cada una de las 5 plantillas oficiales,
inserta texto.texto1 y texto.texto2 con Listing() para respetar saltos de línea,
preserva intacto el membrete (header/footer) y verifica que no queden etiquetas {{ sin sustituir.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any

from docxtpl import DocxTemplate, Listing

from app.core.config import settings

REQUIRED_CONTEXT_FIELDS: dict[str, dict[str, list[str]]] = {
    "VEH": {
        "vendedor": ["nombre", "dni", "estado_civil", "domicilio"],
        "comprador": ["nombre", "dni", "estado_civil", "domicilio"],
        "vehiculo": [
            "placa", "partida", "marca_modelo", "anio",
            "color", "combustible", "motor", "serie",
        ],
        "operacion": ["moneda", "precio", "precio_letras", "medio_pago", "asume_gastos"],
        "abogado": ["nombre", "colegiatura"],
        "__root__": ["lugar_fecha"],
    },
    "CN": {
        "destinatario": ["nombre", "direccion"],
        "carta": ["asunto", "referencia", "monto_obligacion", "plazo_dias", "lugar_pago"],
        "remitente": ["nombre", "documento", "domicilio"],
        "abogado": ["nombre", "colegiatura"],
        "__root__": ["lugar_fecha"],
    },
    "JUD": {
        "expediente": ["numero", "especialista", "num_escrito", "sumilla"],
        "destinatario": ["juzgado_sala"],
        "partes": ["solicitante", "materia", "contraparte"],
        "apelacion": [
            "res_concesorio", "fecha_concesorio", "res_impugnada", "fecha_impugnada"
        ],
        "abogado": ["nombre", "colegiatura"],
        "__root__": ["lugar_fecha"],
    },
    "ARR": {
        "arrendador": ["nombre", "dni", "domicilio"],
        "arrendatario": ["nombre", "dni", "domicilio"],
        "inmueble": ["direccion", "partida", "uso"],
        "contrato": ["plazo", "fecha_inicio", "fecha_fin", "renta", "garantia"],
        "__root__": ["lugar_fecha"],
    },
    "ADM": {
        "tramite": ["sumilla", "referencia", "anexo_1", "anexo_2"],
        "entidad": ["cargo_destinatario", "nombre_entidad"],
        "administrado": ["nombre", "documento", "domicilio", "telefono", "correo"],
        "__root__": ["lugar_fecha"],
    },
}


class DocxRenderError(Exception):
    """Se lanza cuando falla la carga de plantilla, falta un dato o quedan tags sin renderizar."""


def _normalizar_multilinea(texto: str) -> str:
    return texto.replace("\r\n", "\n").replace("\r", "\n").strip()


def construir_contexto_plantilla(
    tipo_clave: str,
    datos_especificos: dict[str, Any],
    lugar_fecha: str,
    abogado_responsable: str,
    colegiatura: str,
    texto1: str,
    texto2: str,
) -> dict[str, Any]:
    """Construye y valida el diccionario de contexto exacto para docxtpl."""
    if tipo_clave not in REQUIRED_CONTEXT_FIELDS:
        raise DocxRenderError(f"Tipo de plantilla desconocido: '{tipo_clave}'.")

    context: dict[str, Any] = {}
    for key, val in (datos_especificos or {}).items():
        if isinstance(val, dict):
            context[key] = dict(val)
        else:
            context[key] = val

    context.setdefault("lugar_fecha", lugar_fecha)
    if tipo_clave in {"VEH", "CN", "JUD"} and "abogado" not in context:
        context["abogado"] = {
            "nombre": abogado_responsable,
            "colegiatura": colegiatura,
        }

    # Validar campos requeridos según la plantilla
    schema = REQUIRED_CONTEXT_FIELDS[tipo_clave]
    for root_key in schema.get("__root__", []):
        if not str(context.get(root_key, "")).strip():
            raise DocxRenderError(
                f"Falta el campo '{root_key}' requerido para la plantilla '{tipo_clave}'."
            )

    for section, fields in schema.items():
        if section == "__root__":
            continue
        sec_dict = context.get(section)
        if not isinstance(sec_dict, dict):
            raise DocxRenderError(
                f"Falta la sección '{section}' en datos_especificos para la plantilla '{tipo_clave}'."
            )
        for field in fields:
            val = sec_dict.get(field)
            if val is None or str(val).strip() == "":
                raise DocxRenderError(
                    f"Falta el campo '{section}.{field}' para la plantilla '{tipo_clave}'."
                )

    # Envolver las dos secciones generadas con Listing() para respetar saltos de línea en Word
    context["texto"] = {
        "texto1": Listing(_normalizar_multilinea(texto1)),
        "texto2": Listing(_normalizar_multilinea(texto2)),
    }
    return context


def validar_docx_sin_etiquetas(ruta_docx: Path) -> None:
    """Verifica que el archivo .docx resultante no tenga marcadores Jinja2 sin sustituir."""
    if not ruta_docx.exists():
        raise DocxRenderError(f"El archivo generado no existe: {ruta_docx}")

    with zipfile.ZipFile(ruta_docx, "r") as zf:
        for name in zf.namelist():
            if name.startswith("word/") and name.endswith(".xml") and (
                "document" in name or "header" in name or "footer" in name
            ):
                xml_text = zf.read(name).decode("utf-8", errors="replace")
                if re.search(r"\{\{|\}\}|\{%|%\}", xml_text):
                    raise DocxRenderError(
                        f"El documento generado '{ruta_docx.name}' conserva etiquetas Jinja2 sin sustituir en {name}."
                    )


def renderizar_docx(
    codigo: str,
    tipo_clave: str,
    archivo_docx: str,
    datos_especificos: dict[str, Any],
    lugar_fecha: str,
    abogado_responsable: str,
    colegiatura: str,
    texto1: str,
    texto2: str,
    plantillas_dir: Path | None = None,
    output_dir: Path | None = None,
    nombre_archivo: str | None = None,
) -> Path:
    """
    Renderiza la plantilla .docx correspondiente e inserta las dos secciones con Listing().
    Verifica que no queden etiquetas {{ sin sustituir.
    """
    p_dir = (plantillas_dir or settings.PLANTILLAS_DIR).resolve()
    ruta_plantilla = (p_dir / archivo_docx).resolve()
    if not ruta_plantilla.exists():
        raise DocxRenderError(f"No se encontró la plantilla oficial: {ruta_plantilla}")

    o_dir = (output_dir or settings.OUTPUT_DIR).resolve()
    o_dir.mkdir(parents=True, exist_ok=True)
    salida_nombre = nombre_archivo or f"{codigo.strip().upper()}.docx"
    ruta_salida = (o_dir / salida_nombre).resolve()

    context = construir_contexto_plantilla(
        tipo_clave=tipo_clave,
        datos_especificos=datos_especificos,
        lugar_fecha=lugar_fecha,
        abogado_responsable=abogado_responsable,
        colegiatura=colegiatura,
        texto1=texto1,
        texto2=texto2,
    )

    try:
        tpl = DocxTemplate(str(ruta_plantilla))
        tpl.render(context)
        tpl.save(str(ruta_salida))
    except Exception as exc:
        raise DocxRenderError(
            f"Error al renderizar la plantilla '{archivo_docx}': {exc}"
        ) from exc

    validar_docx_sin_etiquetas(ruta_salida)
    return ruta_salida
