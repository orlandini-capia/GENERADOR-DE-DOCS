"""
Servicio de catálogo dinámico de campos por plantilla y procesamiento masivo de archivos Excel (.xlsx).

Soporta:
  1. Esquema exacto de campos por cada una de las 5 plantillas Word oficiales (para formularios dinámicos).
  2. Lectura de cualquier archivo .xlsx (hoja 'Datos' o primera hoja activa) con N filas (ej. 10, 50 filas).
  3. Detección automática del tipo de plantilla según las columnas del Excel.
  4. Construcción de metadatos y contexto Jinja2 listo para renderizar en < 0.05s por documento con docxtpl.
"""

from __future__ import annotations

import io
import unicodedata
from typing import Any

import openpyxl

ARCHIVO_DOCX_POR_CLAVE: dict[str, str] = {
    "VEH": "01_plantilla_minuta_compraventa_vehicular.docx",
    "CN": "02_plantilla_carta_notarial_requerimiento.docx",
    "JUD": "03_plantilla_escrito_judicial_apelacion.docx",
    "ARR": "04_plantilla_contrato_arrendamiento_inmueble.docx",
    "ADM": "05_plantilla_solicitud_administrativa_entidad.docx",
}

ARCHIVO_EXCEL_POR_CLAVE: dict[str, str] = {
    "VEH": "01_datos_minuta_compraventa_vehicular.xlsx",
    "CN": "02_datos_carta_notarial_requerimiento.xlsx",
    "JUD": "03_datos_escrito_judicial_apelacion.xlsx",
    "ARR": "04_datos_contrato_arrendamiento_inmueble.xlsx",
    "ADM": "05_datos_solicitud_administrativa_entidad.xlsx",
}

NOMBRE_PLANTILLA_POR_CLAVE: dict[str, str] = {
    "VEH": "Minuta de Compraventa Vehicular",
    "CN": "Carta Notarial de Requerimiento",
    "JUD": "Escrito Judicial de Apelación",
    "ARR": "Contrato de Arrendamiento de Inmueble",
    "ADM": "Solicitud Administrativa ante Entidad",
}

CATALOGO_PLANTILLAS_DINAMICAS: list[dict[str, Any]] = [
    {
        "clave": "VEH",
        "nombre": "Minuta Vehicular",
        "prefijo": "VEH-2026-",
        "archivo_docx": ARCHIVO_DOCX_POR_CLAVE["VEH"],
        "archivo_excel_ejemplo": ARCHIVO_EXCEL_POR_CLAVE["VEH"],
        "etiqueta_seccion1": "Cláusula Segunda: Antecedentes, estado del vehículo y saneamiento",
        "etiqueta_seccion2": "Cláusula Tercera: Condiciones de pago y entrega",
        "placeholder_seccion1": "Ej. El vendedor declara bajo juramento que el vehículo se encuentra libre de gravámenes, medidas cautelares y papeletas impagas...",
        "placeholder_seccion2": "Ej. El pago es cancelado íntegramente al contado mediante transferencia bancaria, sirviendo el voucher como constancia y entregándose llaves y tarjeta...",
        "grupos": [
            {
                "grupo": "vendedor",
                "titulo": "Datos del Vendedor",
                "campos": [
                    {"key": "nombre", "label": "Nombre completo / Razón Social", "placeholder": "Nombre de ejemplo"},
                    {"key": "dni", "label": "DNI / RUC", "placeholder": "DNI de ejemplo"},
                    {"key": "estado_civil", "label": "Estado Civil / Tipo", "placeholder": "Soltero"},
                    {"key": "domicilio", "label": "Domicilio", "placeholder": "Dirección de ejemplo"},
                ],
            },
            {
                "grupo": "comprador",
                "titulo": "Datos del Comprador",
                "campos": [
                    {"key": "nombre", "label": "Nombre completo / Razón Social", "placeholder": "Nombre de ejemplo"},
                    {"key": "dni", "label": "DNI / RUC", "placeholder": "DNI de ejemplo"},
                    {"key": "estado_civil", "label": "Estado Civil", "placeholder": "Casado"},
                    {"key": "domicilio", "label": "Domicilio", "placeholder": "Dirección de ejemplo"},
                ],
            },
            {
                "grupo": "vehiculo",
                "titulo": "Características Registrales del Vehículo",
                "campos": [
                    {"key": "placa", "label": "Placa de Rodaje", "placeholder": "Placa de ejemplo"},
                    {"key": "partida", "label": "Partida Registral SUNARP", "placeholder": "Partida de ejemplo"},
                    {"key": "marca_modelo", "label": "Marca y Modelo", "placeholder": "TOYOTA / YARIS SEDAN"},
                    {"key": "anio", "label": "Año de Fabricación", "placeholder": "2022"},
                    {"key": "color", "label": "Color y Carrocería", "placeholder": "Plata Metálico / Sedán"},
                    {"key": "combustible", "label": "Combustible", "placeholder": "Gasolina"},
                    {"key": "motor", "label": "N.° de Motor", "placeholder": "Motor de ejemplo"},
                    {"key": "serie", "label": "N.° de Serie / VIN", "placeholder": "VIN de ejemplo"},
                ],
            },
            {
                "grupo": "operacion",
                "titulo": "Precio y Forma de Pago",
                "campos": [
                    {"key": "moneda", "label": "Moneda", "placeholder": "US$"},
                    {"key": "precio", "label": "Precio en números", "placeholder": "0.00"},
                    {"key": "precio_letras", "label": "Precio en letras", "placeholder": "Importe de ejemplo"},
                    {"key": "medio_pago", "label": "Medio de Pago Bancario", "placeholder": "Medio de pago de ejemplo"},
                    {"key": "asume_gastos", "label": "Quién asume gastos notariales", "placeholder": "EL COMPRADOR"},
                ],
            },
            {
                "grupo": "abogado",
                "titulo": "Autorización de Abogado y Lugar/Fecha",
                "campos": [
                    {"key": "nombre", "label": "Abogado que autoriza", "placeholder": "Nombre del abogado"},
                    {"key": "colegiatura", "label": "Colegiatura CAP", "placeholder": "Colegiatura de ejemplo"},
                ],
            },
        ],
    },
    {
        "clave": "CN",
        "nombre": "Carta Notarial",
        "prefijo": "CN-2026-",
        "archivo_docx": ARCHIVO_DOCX_POR_CLAVE["CN"],
        "archivo_excel_ejemplo": ARCHIVO_EXCEL_POR_CLAVE["CN"],
        "etiqueta_seccion1": "Exposición de hechos e incumplimiento",
        "etiqueta_seccion2": "Apercibimiento legal",
        "placeholder_seccion1": "Ej. Que habiendo vencido con exceso el plazo pactado el 15 de octubre de 2026 sin haberse cumplido con la devolución...",
        "placeholder_seccion2": "Ej. En caso de persistir en su negativa vencido el plazo concedido, procederemos a iniciar acción judicial por obligación de dar suma de dinero...",
        "grupos": [
            {
                "grupo": "destinatario",
                "titulo": "Destinatario Requerido",
                "campos": [
                    {"key": "nombre", "label": "Nombre / Empresa Destinataria", "placeholder": "Nombre de ejemplo"},
                    {"key": "direccion", "label": "Dirección de Notificación Notarial", "placeholder": "Dirección de ejemplo"},
                ],
            },
            {
                "grupo": "remitente",
                "titulo": "Remitente / Acreedor",
                "campos": [
                    {"key": "nombre", "label": "Nombre del Remitente", "placeholder": "Nombre de ejemplo"},
                    {"key": "documento", "label": "DNI / RUC", "placeholder": "DNI de ejemplo"},
                    {"key": "domicilio", "label": "Domicilio Real", "placeholder": "Dirección de ejemplo"},
                ],
            },
            {
                "grupo": "carta",
                "titulo": "Detalle del Requerimiento Notarial",
                "campos": [
                    {"key": "asunto", "label": "Asunto", "placeholder": "REQUERIMIENTO DE PAGO DE DEUDA VENCIDA"},
                    {"key": "referencia", "label": "Documento / Contrato de Referencia", "placeholder": "Contrato de ejemplo"},
                    {"key": "monto_obligacion", "label": "Obligación / Monto Requerido", "placeholder": "S/ 15,000.00 más intereses pactados"},
                    {"key": "plazo_dias", "label": "Plazo Perentorio Otorgado", "placeholder": "Cinco (05) días hábiles"},
                    {"key": "lugar_pago", "label": "Cuenta Bancaria / Lugar de Cumplimiento", "placeholder": "Cuenta de ejemplo"},
                ],
            },
            {
                "grupo": "abogado",
                "titulo": "Asesoría Legal",
                "campos": [
                    {"key": "nombre", "label": "Abogado Asesor", "placeholder": "Nombre del abogado"},
                    {"key": "colegiatura", "label": "Colegiatura CAP", "placeholder": "Colegiatura de ejemplo"},
                ],
            },
        ],
    },
    {
        "clave": "JUD",
        "nombre": "Escrito de Apelación",
        "prefijo": "JUD-2026-",
        "archivo_docx": ARCHIVO_DOCX_POR_CLAVE["JUD"],
        "archivo_excel_ejemplo": ARCHIVO_EXCEL_POR_CLAVE["JUD"],
        "etiqueta_seccion1": "Fundamentos de hecho y defensa técnica",
        "etiqueta_seccion2": "Fundamentación jurídica",
        "placeholder_seccion1": "Ej. 2.1. Que los agravios formulados por la parte apelante carecen de asidero fáctico por cuanto...",
        "placeholder_seccion2": "Ej. 3.1. Amparamos nuestra absolución en el artículo 139 numerales 3 y 5 de la Constitución Política...",
        "grupos": [
            {
                "grupo": "expediente",
                "titulo": "Identificación del Expediente Judicial",
                "campos": [
                    {"key": "numero", "label": "N.° de Expediente", "placeholder": "Expediente de ejemplo"},
                    {"key": "especialista", "label": "Especialista Legal", "placeholder": "Nombre del especialista"},
                    {"key": "num_escrito", "label": "N.° de Escrito", "placeholder": "7"},
                    {"key": "sumilla", "label": "Sumilla", "placeholder": "Absuelvo traslado de recurso de apelación"},
                ],
            },
            {
                "grupo": "destinatario",
                "titulo": "Órgano Jurisdiccional",
                "campos": [
                    {"key": "juzgado_sala", "label": "Sala / Juzgado Superior", "placeholder": "SEÑOR PRESIDENTE DE LA I SALA PENAL DE APELACIONES – SEDE CENTRAL PUNO"},
                ],
            },
            {
                "grupo": "partes",
                "titulo": "Partes Procesales y Materia",
                "campos": [
                    {"key": "solicitante", "label": "Patrocinado / Solicitante", "placeholder": "Nombre de ejemplo"},
                    {"key": "materia", "label": "Materia / Delito", "placeholder": "el delito de Lesiones Graves"},
                    {"key": "contraparte", "label": "Contraparte Procesal", "placeholder": "Contraparte de ejemplo"},
                ],
            },
            {
                "grupo": "apelacion",
                "titulo": "Resoluciones Materia de Grado",
                "campos": [
                    {"key": "res_concesorio", "label": "Resolución N.° (Concesorio)", "placeholder": "47"},
                    {"key": "fecha_concesorio", "label": "Fecha de Concesorio", "placeholder": "17 de noviembre de 2026"},
                    {"key": "res_impugnada", "label": "Resolución N.° (Impugnada)", "placeholder": "46"},
                    {"key": "fecha_impugnada", "label": "Fecha de Resolución Impugnada", "placeholder": "05 de noviembre de 2026"},
                ],
            },
            {
                "grupo": "abogado",
                "titulo": "Abogado Patrocinante",
                "campos": [
                    {"key": "nombre", "label": "Nombre del Abogado", "placeholder": "Nombre del abogado"},
                    {"key": "colegiatura", "label": "Colegiatura CAP", "placeholder": "Colegiatura de ejemplo"},
                ],
            },
        ],
    },
    {
        "clave": "ARR",
        "nombre": "Contrato de Arrendamiento",
        "prefijo": "ARR-2026-",
        "archivo_docx": ARCHIVO_DOCX_POR_CLAVE["ARR"],
        "archivo_excel_ejemplo": ARCHIVO_EXCEL_POR_CLAVE["ARR"],
        "etiqueta_seccion1": "Cláusula Segunda: Uso, servicios y obligaciones",
        "etiqueta_seccion2": "Cláusula Tercera: Penalidades, resolución y allanamiento",
        "placeholder_seccion1": "Ej. El inmueble será destinado exclusivamente a casa habitación familiar, quedando prohibido el subarrendamiento...",
        "placeholder_seccion2": "Ej. La falta de pago de dos mensualidades consecutivas faculta la resolución inmediata; el arrendatario se somete a la Ley N.° 30201...",
        "grupos": [
            {
                "grupo": "arrendador",
                "titulo": "Datos del Arrendador (Propietario)",
                "campos": [
                    {"key": "nombre", "label": "Nombre Completo", "placeholder": "Nombre de ejemplo"},
                    {"key": "dni", "label": "DNI / RUC", "placeholder": "DNI de ejemplo"},
                    {"key": "domicilio", "label": "Domicilio", "placeholder": "Dirección de ejemplo"},
                ],
            },
            {
                "grupo": "arrendatario",
                "titulo": "Datos del Arrendatario (Inquilino)",
                "campos": [
                    {"key": "nombre", "label": "Nombre / Razón Social", "placeholder": "Nombre de ejemplo"},
                    {"key": "dni", "label": "DNI / RUC", "placeholder": "DNI de ejemplo"},
                    {"key": "domicilio", "label": "Domicilio", "placeholder": "Dirección de ejemplo"},
                ],
            },
            {
                "grupo": "inmueble",
                "titulo": "Identificación del Inmueble",
                "campos": [
                    {"key": "direccion", "label": "Dirección Exacta del Inmueble", "placeholder": "Dirección de ejemplo"},
                    {"key": "partida", "label": "Partida Registral SUNARP", "placeholder": "Partida de ejemplo"},
                    {"key": "uso", "label": "Uso Exclusivo Autorizado", "placeholder": "Casa habitación familiar"},
                ],
            },
            {
                "grupo": "contrato",
                "titulo": "Plazo, Renta y Garantía",
                "campos": [
                    {"key": "plazo", "label": "Plazo de Vigencia", "placeholder": "12 meses forzosos"},
                    {"key": "fecha_inicio", "label": "Fecha de Inicio", "placeholder": "01 de enero de 2027"},
                    {"key": "fecha_fin", "label": "Fecha de Término", "placeholder": "31 de diciembre de 2027"},
                    {"key": "renta", "label": "Renta Mensual Pactada", "placeholder": "S/ 1,100.00 mensuales"},
                    {"key": "garantia", "label": "Garantía Entregada", "placeholder": "S/ 1,100.00 (1 mes de garantía)"},
                ],
            },
        ],
    },
    {
        "clave": "ADM",
        "nombre": "Solicitud Administrativa",
        "prefijo": "ADM-2026-",
        "archivo_docx": ARCHIVO_DOCX_POR_CLAVE["ADM"],
        "archivo_excel_ejemplo": ARCHIVO_EXCEL_POR_CLAVE["ADM"],
        "etiqueta_seccion1": "Petitorio y fundamentos de hecho",
        "etiqueta_seccion2": "Sustento legal y requerimiento",
        "placeholder_seccion1": "Ej. Que acudo ante su despacho solicitando la expedición del Certificado de Parámetros Urbanísticos y Edificatorios...",
        "placeholder_seccion2": "Ej. Amparo la presente solicitud en el derecho de petición administrativa consagrado en el artículo 117 del TUO de la Ley N.° 27444...",
        "grupos": [
            {
                "grupo": "entidad",
                "titulo": "Autoridad y Entidad Pública Destinataria",
                "campos": [
                    {"key": "cargo_destinatario", "label": "Cargo del Funcionario", "placeholder": "SEÑOR GERENTE DE DESARROLLO URBANO"},
                    {"key": "nombre_entidad", "label": "Nombre de la Entidad Pública", "placeholder": "MUNICIPALIDAD PROVINCIAL DE SAN ROMÁN – JULIACA"},
                ],
            },
            {
                "grupo": "administrado",
                "titulo": "Datos del Administrado Solicitante",
                "campos": [
                    {"key": "nombre", "label": "Nombres y Apellidos / Razón Social", "placeholder": "Nombre de ejemplo"},
                    {"key": "documento", "label": "DNI / RUC", "placeholder": "DNI de ejemplo"},
                    {"key": "domicilio", "label": "Domicilio Real", "placeholder": "Dirección de ejemplo"},
                    {"key": "telefono", "label": "Teléfono / Celular", "placeholder": "Teléfono de ejemplo"},
                    {"key": "correo", "label": "Correo Electrónico", "placeholder": "correo@ejemplo.com"},
                ],
            },
            {
                "grupo": "tramite",
                "titulo": "Sumilla, Referencia y Anexos",
                "campos": [
                    {"key": "sumilla", "label": "Sumilla del Trámite", "placeholder": "SOLICITO CERTIFICADO DE PARÁMETROS URBANÍSTICOS"},
                    {"key": "referencia", "label": "Expediente / Partida / Papeleta Ref.", "placeholder": "Partida de ejemplo"},
                    {"key": "anexo_1", "label": "Documento Anexo 1", "placeholder": "Copia simple del DNI y recibo de pago TUPA."},
                    {"key": "anexo_2", "label": "Documento Anexo 2", "placeholder": "Plano de ubicación y localización suscrito por profesional."},
                ],
            },
        ],
    },
]

COLUMNAS_REQUERIDAS_EXCEL: dict[str, list[str]] = {
    "VEH": [
        "VENDEDOR_NOMBRE", "VENDEDOR_DNI", "VENDEDOR_ESTADO_CIVIL", "VENDEDOR_DOMICILIO",
        "COMPRADOR_NOMBRE", "COMPRADOR_DNI", "COMPRADOR_ESTADO_CIVIL", "COMPRADOR_DOMICILIO",
        "VEHICULO_PLACA", "VEHICULO_PARTIDA", "VEHICULO_MARCA_MODELO", "VEHICULO_ANIO",
        "VEHICULO_COLOR", "VEHICULO_COMBUSTIBLE", "VEHICULO_MOTOR", "VEHICULO_SERIE",
        "MONEDA", "PRECIO", "PRECIO_LETRAS", "MEDIO_PAGO", "ASUME_GASTOS",
        "LUGAR_FECHA", "ABOGADO_NOMBRE", "ABOGADO_COLEGIATURA",
    ],
    "CN": [
        "LUGAR_FECHA", "DESTINATARIO_NOMBRE", "DESTINATARIO_DIRECCION",
        "ASUNTO", "REFERENCIA", "REMITENTE_NOMBRE", "REMITENTE_DOCUMENTO",
        "REMITENTE_DOMICILIO", "MONTO_OBLIGACION", "PLAZO_DIAS", "LUGAR_PAGO",
        "ABOGADO_NOMBRE", "ABOGADO_COLEGIATURA",
    ],
    "JUD": [
        "EXPEDIENTE", "ESPECIALISTA", "NUM_ESCRITO", "SUMILLA", "JUZGADO_SALA",
        "SOLICITANTE", "MATERIA", "CONTRAPARTE", "RES_CONCESORIO", "FECHA_CONCESORIO",
        "RES_IMPUGNADA", "FECHA_IMPUGNADA", "LUGAR_FECHA", "ABOGADO_NOMBRE", "ABOGADO_COLEGIATURA",
    ],
    "ARR": [
        "ARRENDADOR_NOMBRE", "ARRENDADOR_DNI", "ARRENDADOR_DOMICILIO",
        "ARRENDATARIO_NOMBRE", "ARRENDATARIO_DNI", "ARRENDATARIO_DOMICILIO",
        "INMUEBLE_DIRECCION", "INMUEBLE_PARTIDA", "INMUEBLE_USO",
        "PLAZO", "FECHA_INICIO", "FECHA_FIN", "RENTA", "GARANTIA", "LUGAR_FECHA",
    ],
    "ADM": [
        "SUMILLA", "CARGO_DESTINATARIO", "NOMBRE_ENTIDAD",
        "ADMINISTRADO_NOMBRE", "ADMINISTRADO_DOCUMENTO", "ADMINISTRADO_DOMICILIO",
        "ADMINISTRADO_TELEFONO", "ADMINISTRADO_CORREO", "REFERENCIA",
        "ANEXO_1", "ANEXO_2", "LUGAR_FECHA",
    ],
}


class ExcelImportError(Exception):
    """Error controlado durante la lectura o validación de un archivo Excel."""


def _norm_header(h: Any) -> str:
    raw = str(h or "").strip().upper()
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", raw) if unicodedata.category(c) != "Mn"
    )
    return sin_tildes.replace(" ", "_")


def _clean_val(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val).strip()


def _norm_dni(val: Any) -> str:
    s = _clean_val(val)
    if s.isdigit() and len(s) == 7:
        return s.zfill(8)
    return s


def detectar_tipo_desde_columnas(headers_set: set[str]) -> str:
    """Detecta automáticamente cuál de las 5 plantillas corresponde a las columnas del Excel."""
    if {"VEHICULO_PLACA", "VENDEDOR_NOMBRE"} & headers_set:
        return "VEH"
    if {"MONTO_OBLIGACION", "REMITENTE_NOMBRE"} & headers_set:
        return "CN"
    if {"RES_CONCESORIO", "JUZGADO_SALA"} & headers_set:
        return "JUD"
    if {"ARRENDADOR_NOMBRE", "INMUEBLE_DIRECCION"} & headers_set:
        return "ARR"
    if {"ADMINISTRADO_NOMBRE", "NOMBRE_ENTIDAD"} & headers_set:
        return "ADM"
    raise ExcelImportError(
        "No se pudo reconocer el tipo de plantilla a partir de las columnas del Excel. "
        "Descargue el Excel modelo de la plantilla seleccionada y verifique los encabezados."
    )


def extraer_metadatos_desde_contexto(
    tipo_clave: str,
    codigo: str,
    datos_especificos: dict[str, Any],
    lugar_fecha: str,
    abogado_nombre: str = "",
    abogado_colegiatura: str = "",
) -> dict[str, Any]:
    """Deriva las columnas maestras de PostgreSQL (documentos) a partir de datos_especificos."""
    abg_dict = datos_especificos.get("abogado") if isinstance(datos_especificos.get("abogado"), dict) else {}
    abg_nom = abogado_nombre or abg_dict.get("nombre") or "Abogado responsable"
    abg_col = abogado_colegiatura or abg_dict.get("colegiatura") or "Colegiatura de ejemplo"
    lf = lugar_fecha or str(datos_especificos.get("lugar_fecha") or "Ciudad, fecha")

    if tipo_clave == "VEH":
        veh = datos_especificos.get("vehiculo", {})
        ven = datos_especificos.get("vendedor", {})
        com = datos_especificos.get("comprador", {})
        titulo = f"Minuta de Compraventa Vehicular - Placa {veh.get('placa', '')} ({veh.get('marca_modelo', '')})"
        solicitante = ven.get("nombre", "")
        contraparte = com.get("nombre", "")
    elif tipo_clave == "CN":
        carta = datos_especificos.get("carta", {})
        rem = datos_especificos.get("remitente", {})
        dest = datos_especificos.get("destinatario", {})
        titulo = carta.get("asunto", "Carta Notarial de Requerimiento")
        solicitante = rem.get("nombre", "")
        contraparte = dest.get("nombre", "")
    elif tipo_clave == "JUD":
        exp = datos_especificos.get("expediente", {})
        partes = datos_especificos.get("partes", {})
        titulo = f"{exp.get('sumilla', 'Escrito Judicial')} - Exp. {exp.get('numero', '')}"
        solicitante = partes.get("solicitante", "")
        contraparte = partes.get("contraparte", "")
    elif tipo_clave == "ARR":
        inm = datos_especificos.get("inmueble", {})
        arr = datos_especificos.get("arrendador", {})
        arrend = datos_especificos.get("arrendatario", {})
        titulo = f"Contrato de Arrendamiento - {inm.get('direccion', '')}"
        solicitante = arr.get("nombre", "")
        contraparte = arrend.get("nombre", "")
    else:  # ADM
        tram = datos_especificos.get("tramite", {})
        adm = datos_especificos.get("administrado", {})
        ent = datos_especificos.get("entidad", {})
        titulo = tram.get("sumilla", "Solicitud Administrativa")
        solicitante = adm.get("nombre", "")
        contraparte = ent.get("nombre_entidad", "")

    return {
        "codigo": codigo.strip().upper(),
        "tipo_clave": tipo_clave,
        "tipo_nombre": NOMBRE_PLANTILLA_POR_CLAVE[tipo_clave],
        "archivo_docx": ARCHIVO_DOCX_POR_CLAVE[tipo_clave],
        "titulo_asunto": str(titulo)[:250],
        "solicitante": str(solicitante)[:200],
        "contraparte_destinatario": str(contraparte)[:200],
        "abogado_responsable": str(abg_nom)[:160],
        "colegiatura": str(abg_col)[:40],
        "lugar_fecha": str(lf)[:120],
        "datos_especificos": {**datos_especificos, "lugar_fecha": lf},
    }


def _mapear_fila_excel(
    tipo_clave: str, row: dict[str, Any], row_index: int
) -> dict[str, Any]:
    raw_code = _clean_val(row.get("CODIGO"))
    codigo = raw_code.upper() if raw_code else f"{tipo_clave}-LOTE-{row_index:03d}"

    t1 = _clean_val(row.get("TEXTO1") or row.get("TEXTO1_INSTRUCCION") or row.get("SECCION1"))
    t2 = _clean_val(row.get("TEXTO2") or row.get("TEXTO2_INSTRUCCION") or row.get("SECCION2"))

    if tipo_clave == "VEH":
        datos = {
            "vendedor": {
                "nombre": _clean_val(row.get("VENDEDOR_NOMBRE")),
                "dni": _norm_dni(row.get("VENDEDOR_DNI")),
                "estado_civil": _clean_val(row.get("VENDEDOR_ESTADO_CIVIL")),
                "domicilio": _clean_val(row.get("VENDEDOR_DOMICILIO")),
            },
            "comprador": {
                "nombre": _clean_val(row.get("COMPRADOR_NOMBRE")),
                "dni": _norm_dni(row.get("COMPRADOR_DNI")),
                "estado_civil": _clean_val(row.get("COMPRADOR_ESTADO_CIVIL")),
                "domicilio": _clean_val(row.get("COMPRADOR_DOMICILIO")),
            },
            "vehiculo": {
                "placa": _clean_val(row.get("VEHICULO_PLACA")),
                "partida": _clean_val(row.get("VEHICULO_PARTIDA")),
                "marca_modelo": _clean_val(row.get("VEHICULO_MARCA_MODELO")),
                "anio": _clean_val(row.get("VEHICULO_ANIO")),
                "color": _clean_val(row.get("VEHICULO_COLOR")),
                "combustible": _clean_val(row.get("VEHICULO_COMBUSTIBLE")),
                "motor": _clean_val(row.get("VEHICULO_MOTOR")),
                "serie": _clean_val(row.get("VEHICULO_SERIE")),
            },
            "operacion": {
                "moneda": _clean_val(row.get("MONEDA")),
                "precio": _clean_val(row.get("PRECIO")),
                "precio_letras": _clean_val(row.get("PRECIO_LETRAS")),
                "medio_pago": _clean_val(row.get("MEDIO_PAGO")),
                "asume_gastos": _clean_val(row.get("ASUME_GASTOS")),
            },
            "abogado": {
                "nombre": _clean_val(row.get("ABOGADO_NOMBRE")),
                "colegiatura": _clean_val(row.get("ABOGADO_COLEGIATURA")),
            },
            "lugar_fecha": _clean_val(row.get("LUGAR_FECHA")),
        }
    elif tipo_clave == "CN":
        datos = {
            "lugar_fecha": _clean_val(row.get("LUGAR_FECHA")),
            "destinatario": {
                "nombre": _clean_val(row.get("DESTINATARIO_NOMBRE")),
                "direccion": _clean_val(row.get("DESTINATARIO_DIRECCION")),
            },
            "carta": {
                "asunto": _clean_val(row.get("ASUNTO")),
                "referencia": _clean_val(row.get("REFERENCIA")),
                "monto_obligacion": _clean_val(row.get("MONTO_OBLIGACION")),
                "plazo_dias": _clean_val(row.get("PLAZO_DIAS")),
                "lugar_pago": _clean_val(row.get("LUGAR_PAGO")),
            },
            "remitente": {
                "nombre": _clean_val(row.get("REMITENTE_NOMBRE")),
                "documento": _norm_dni(row.get("REMITENTE_DOCUMENTO")),
                "domicilio": _clean_val(row.get("REMITENTE_DOMICILIO")),
            },
            "abogado": {
                "nombre": _clean_val(row.get("ABOGADO_NOMBRE")),
                "colegiatura": _clean_val(row.get("ABOGADO_COLEGIATURA")),
            },
        }
    elif tipo_clave == "JUD":
        datos = {
            "expediente": {
                "numero": _clean_val(row.get("EXPEDIENTE")),
                "especialista": _clean_val(row.get("ESPECIALISTA")),
                "num_escrito": _clean_val(row.get("NUM_ESCRITO")),
                "sumilla": _clean_val(row.get("SUMILLA")),
            },
            "destinatario": {
                "juzgado_sala": _clean_val(row.get("JUZGADO_SALA")),
            },
            "partes": {
                "solicitante": _clean_val(row.get("SOLICITANTE")),
                "materia": _clean_val(row.get("MATERIA")),
                "contraparte": _clean_val(row.get("CONTRAPARTE")),
            },
            "apelacion": {
                "res_concesorio": _clean_val(row.get("RES_CONCESORIO")),
                "fecha_concesorio": _clean_val(row.get("FECHA_CONCESORIO")),
                "res_impugnada": _clean_val(row.get("RES_IMPUGNADA")),
                "fecha_impugnada": _clean_val(row.get("FECHA_IMPUGNADA")),
            },
            "abogado": {
                "nombre": _clean_val(row.get("ABOGADO_NOMBRE")),
                "colegiatura": _clean_val(row.get("ABOGADO_COLEGIATURA")),
            },
            "lugar_fecha": _clean_val(row.get("LUGAR_FECHA")),
        }
    elif tipo_clave == "ARR":
        datos = {
            "arrendador": {
                "nombre": _clean_val(row.get("ARRENDADOR_NOMBRE")),
                "dni": _norm_dni(row.get("ARRENDADOR_DNI")),
                "domicilio": _clean_val(row.get("ARRENDADOR_DOMICILIO")),
            },
            "arrendatario": {
                "nombre": _clean_val(row.get("ARRENDATARIO_NOMBRE")),
                "dni": _norm_dni(row.get("ARRENDATARIO_DNI")),
                "domicilio": _clean_val(row.get("ARRENDATARIO_DOMICILIO")),
            },
            "inmueble": {
                "direccion": _clean_val(row.get("INMUEBLE_DIRECCION")),
                "partida": _clean_val(row.get("INMUEBLE_PARTIDA")),
                "uso": _clean_val(row.get("INMUEBLE_USO")),
            },
            "contrato": {
                "plazo": _clean_val(row.get("PLAZO")),
                "fecha_inicio": _clean_val(row.get("FECHA_INICIO")),
                "fecha_fin": _clean_val(row.get("FECHA_FIN")),
                "renta": _clean_val(row.get("RENTA")),
                "garantia": _clean_val(row.get("GARANTIA")),
            },
            "lugar_fecha": _clean_val(row.get("LUGAR_FECHA")),
        }
    else:  # ADM
        datos = {
            "tramite": {
                "sumilla": _clean_val(row.get("SUMILLA")),
                "referencia": _clean_val(row.get("REFERENCIA")),
                "anexo_1": _clean_val(row.get("ANEXO_1")),
                "anexo_2": _clean_val(row.get("ANEXO_2")),
            },
            "entidad": {
                "cargo_destinatario": _clean_val(row.get("CARGO_DESTINATARIO")),
                "nombre_entidad": _clean_val(row.get("NOMBRE_ENTIDAD")),
            },
            "administrado": {
                "nombre": _clean_val(row.get("ADMINISTRADO_NOMBRE")),
                "documento": _norm_dni(row.get("ADMINISTRADO_DOCUMENTO")),
                "domicilio": _clean_val(row.get("ADMINISTRADO_DOMICILIO")),
                "telefono": _clean_val(row.get("ADMINISTRADO_TELEFONO")),
                "correo": _clean_val(row.get("ADMINISTRADO_CORREO")),
            },
            "lugar_fecha": _clean_val(row.get("LUGAR_FECHA")),
        }

    meta = extraer_metadatos_desde_contexto(
        tipo_clave=tipo_clave,
        codigo=codigo,
        datos_especificos=datos,
        lugar_fecha=_clean_val(row.get("LUGAR_FECHA")),
    )
    txt_body = (
        f"DOCUMENTO: {meta['codigo']} ({meta['tipo_nombre']})\n"
        f"Asunto: {meta['titulo_asunto']}\n"
        f"Solicitante: {meta['solicitante']} | Contraparte/Destinatario: {meta['contraparte_destinatario']}\n"
        f"Lugar y Fecha: {meta['lugar_fecha']}\n\n"
        f"DIRECTRIZ SECCIÓN 1:\n{t1 or 'Redacción formal correspondiente a la primera sección del documento.'}\n\n"
        f"DIRECTRIZ SECCIÓN 2:\n{t2 or 'Redacción formal correspondiente a la segunda sección del documento.'}\n"
    )
    return {
        **meta,
        "fila_excel": row_index,
        "texto1_input": t1,
        "texto2_input": t2,
        "txt_body": txt_body,
    }


def parsear_excel_bytes(
    excel_bytes: bytes, tipo_clave_forzado: str | None = None
) -> tuple[str, list[dict[str, Any]]]:
    """
    Lee un archivo .xlsx en memoria y devuelve (tipo_clave, lista_de_registros).
    Soporta cualquier número de filas (ej. 3, 10, 50 documentos).
    """
    if not excel_bytes:
        raise ExcelImportError("El archivo Excel subido está vacío.")

    try:
        wb = openpyxl.load_workbook(io.BytesIO(excel_bytes), data_only=True)
    except Exception as exc:
        raise ExcelImportError(f"No se pudo abrir el archivo como Excel (.xlsx): {exc}") from exc

    ws = wb["Datos"] if "Datos" in wb.sheetnames else wb.active
    raw_rows = list(ws.iter_rows(values_only=True))
    if len(raw_rows) < 2:
        raise ExcelImportError(
            "El archivo Excel debe contener una fila de encabezados y al menos una fila de datos."
        )

    headers = [_norm_header(h) for h in raw_rows[0]]
    headers_set = {h for h in headers if h}

    if tipo_clave_forzado and tipo_clave_forzado.upper() not in {"", "AUTO"}:
        tipo_clave = tipo_clave_forzado.strip().upper()
        if tipo_clave not in COLUMNAS_REQUERIDAS_EXCEL:
            raise ExcelImportError(f"Tipo de plantilla no válido: '{tipo_clave}'.")
    else:
        tipo_clave = detectar_tipo_desde_columnas(headers_set)

    faltantes = [c for c in COLUMNAS_REQUERIDAS_EXCEL[tipo_clave] if c not in headers_set]
    if faltantes:
        raise ExcelImportError(
            f"El Excel no coincide con la plantilla '{tipo_clave}'. "
            f"Faltan las columnas: {', '.join(faltantes[:8])}."
        )

    registros: list[dict[str, Any]] = []
    codigos_vistos: set[str] = set()
    for idx, values in enumerate(raw_rows[1:], start=2):
        if not values or all(v is None or str(v).strip() == "" for v in values):
            continue
        row_dict = dict(zip(headers, values))
        parsed = _mapear_fila_excel(tipo_clave, row_dict, row_index=idx)
        base_code = parsed["codigo"]
        if base_code in codigos_vistos:
            parsed["codigo"] = f"{base_code}-{idx}"
        codigos_vistos.add(parsed["codigo"])
        registros.append(parsed)

    if not registros:
        raise ExcelImportError("El archivo Excel no contiene filas con datos válidos.")

    return tipo_clave, registros
