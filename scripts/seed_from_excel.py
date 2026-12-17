"""
Script de carga inicial desde los 5 Excel oficiales en plantillas/datos_excel/.
  1. Lee las hojas 'Datos' de los 5 archivos .xlsx (15 registros totales).
  2. Normaliza DNIs numéricos de 7 dígitos (rellenando cero inicial con zfill(8)).
  3. Genera los 15 archivos UTF-8 en data/textos/{codigo}.txt.
  4. Realiza UPSERT en PostgreSQL (tipos_plantilla y documentos), salvo que se pase --solo-textos.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import openpyxl

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

EXCEL_DIR = ROOT_DIR / "plantillas" / "datos_excel"
TEXTOS_DIR = ROOT_DIR / "data" / "textos"

EXCEL_CONFIG: list[tuple[str, str, int]] = [
    ("01_datos_minuta_compraventa_vehicular.xlsx", "VEH", 1),
    ("02_datos_carta_notarial_requerimiento.xlsx", "CN", 2),
    ("03_datos_escrito_judicial_apelacion.xlsx", "JUD", 3),
    ("04_datos_contrato_arrendamiento_inmueble.xlsx", "ARR", 4),
    ("05_datos_solicitud_administrativa_entidad.xlsx", "ADM", 5),
]

PLANTILLAS_SEED = [
    (
        1,
        "VEH",
        "Minuta de Compraventa Vehicular",
        "01_plantilla_minuta_compraventa_vehicular.docx",
        "Abogado civilista y notarial peruano especialista en transferencia de bienes muebles registrables.",
        "Abogado civilista y notarial peruano especialista en pago bancarizado, entrega y transferencia de riesgo.",
    ),
    (
        2,
        "CN",
        "Carta Notarial de Requerimiento",
        "02_plantilla_carta_notarial_requerimiento.docx",
        "Abogado civilista y litigante peruano especialista en requerimientos notariales y mora.",
        "Abogado litigante peruano especialista en apercibimientos legales y resolución contractual.",
    ),
    (
        3,
        "JUD",
        "Escrito Judicial de Apelación",
        "03_plantilla_escrito_judicial_apelacion.docx",
        "Abogado procesalista peruano especialista en absolución de agravios y defensa técnica.",
        "Abogado procesalista peruano especialista en fundamentación jurídica constitucional y procesal.",
    ),
    (
        4,
        "ARR",
        "Contrato de Arrendamiento de Inmueble",
        "04_plantilla_contrato_arrendamiento_inmueble.docx",
        "Abogado inmobiliario peruano especialista en obligaciones de uso, servicios y mejoras.",
        "Abogado inmobiliario peruano especialista en penalidades, resolución y allanamiento Ley 30201.",
    ),
    (
        5,
        "ADM",
        "Solicitud Administrativa ante Entidad",
        "05_plantilla_solicitud_administrativa_entidad.docx",
        "Abogado administrativista peruano especialista en petitorios y fundamentos de hecho.",
        "Abogado administrativista peruano especialista en sustento legal bajo el TUO de la Ley N.° 27444.",
    ),
]


def _clean_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val).strip()


def _norm_doc_id(val: Any) -> str:
    s = _clean_str(val)
    if s.isdigit() and len(s) == 7:
        return s.zfill(8)
    return s


def _parse_row(clave: str, tipo_id: int, row: dict[str, Any]) -> tuple[dict[str, Any], str]:
    codigo = _clean_str(row["CODIGO"]).upper()

    if clave == "VEH":
        vendedor_dni = _norm_doc_id(row["VENDEDOR_DNI"])
        comprador_dni = _norm_doc_id(row["COMPRADOR_DNI"])
        anio = _clean_str(row["VEHICULO_ANIO"])
        datos = {
            "vendedor": {
                "nombre": _clean_str(row["VENDEDOR_NOMBRE"]),
                "dni": vendedor_dni,
                "estado_civil": _clean_str(row["VENDEDOR_ESTADO_CIVIL"]),
                "domicilio": _clean_str(row["VENDEDOR_DOMICILIO"]),
            },
            "comprador": {
                "nombre": _clean_str(row["COMPRADOR_NOMBRE"]),
                "dni": comprador_dni,
                "estado_civil": _clean_str(row["COMPRADOR_ESTADO_CIVIL"]),
                "domicilio": _clean_str(row["COMPRADOR_DOMICILIO"]),
            },
            "vehiculo": {
                "placa": _clean_str(row["VEHICULO_PLACA"]),
                "partida": _clean_str(row["VEHICULO_PARTIDA"]),
                "marca_modelo": _clean_str(row["VEHICULO_MARCA_MODELO"]),
                "anio": anio,
                "color": _clean_str(row["VEHICULO_COLOR"]),
                "combustible": _clean_str(row["VEHICULO_COMBUSTIBLE"]),
                "motor": _clean_str(row["VEHICULO_MOTOR"]),
                "serie": _clean_str(row["VEHICULO_SERIE"]),
            },
            "operacion": {
                "moneda": _clean_str(row["MONEDA"]),
                "precio": _clean_str(row["PRECIO"]),
                "precio_letras": _clean_str(row["PRECIO_LETRAS"]),
                "medio_pago": _clean_str(row["MEDIO_PAGO"]),
                "asume_gastos": _clean_str(row["ASUME_GASTOS"]),
            },
            "abogado": {
                "nombre": _clean_str(row["ABOGADO_NOMBRE"]),
                "colegiatura": _clean_str(row["ABOGADO_COLEGIATURA"]),
            },
            "lugar_fecha": _clean_str(row["LUGAR_FECHA"]),
        }
        doc_meta = {
            "codigo": codigo,
            "tipo_plantilla_id": tipo_id,
            "tipo_clave": clave,
            "titulo_asunto": f"Minuta de Compraventa Vehicular - Placa {datos['vehiculo']['placa']} ({datos['vehiculo']['marca_modelo']})",
            "solicitante": datos["vendedor"]["nombre"],
            "contraparte_destinatario": datos["comprador"]["nombre"],
            "abogado_responsable": datos["abogado"]["nombre"],
            "colegiatura": datos["abogado"]["colegiatura"],
            "lugar_fecha": datos["lugar_fecha"],
            "datos_especificos": datos,
        }
        txt_body = (
            f"EXPEDIENTE DE TRANSFERENCIA VEHICULAR: {codigo}\n"
            f"Vendedor: {datos['vendedor']['nombre']} (DNI/RUC {vendedor_dni}, {datos['vendedor']['estado_civil']}), domiciliado en {datos['vendedor']['domicilio']}.\n"
            f"Comprador: {datos['comprador']['nombre']} (DNI {comprador_dni}, {datos['comprador']['estado_civil']}), domiciliado en {datos['comprador']['domicilio']}.\n"
            f"Vehículo: {datos['vehiculo']['marca_modelo']} año {anio}, Placa {datos['vehiculo']['placa']}, Partida Registral {datos['vehiculo']['partida']}, "
            f"color {datos['vehiculo']['color']}, combustible {datos['vehiculo']['combustible']}, motor {datos['vehiculo']['motor']}, serie/VIN {datos['vehiculo']['serie']}.\n"
            f"Operación: {datos['operacion']['moneda']} {datos['operacion']['precio']} ({datos['operacion']['precio_letras']}), "
            f"mediante {datos['operacion']['medio_pago']}. Gastos notariales y registrales asumidos por {datos['operacion']['asume_gastos']}.\n\n"
            f"DIRECTRIZ SECCIÓN 1 (Antecedentes, Estado del Vehículo y Saneamiento):\n{_clean_str(row['TEXTO1_INSTRUCCION'])}\n\n"
            f"DIRECTRIZ SECCIÓN 2 (Pago, Constancia Bancaria y Entrega):\n{_clean_str(row['TEXTO2_INSTRUCCION'])}\n"
        )
        return doc_meta, txt_body

    if clave == "CN":
        rem_doc = _norm_doc_id(row["REMITENTE_DOCUMENTO"])
        datos = {
            "lugar_fecha": _clean_str(row["LUGAR_FECHA"]),
            "destinatario": {
                "nombre": _clean_str(row["DESTINATARIO_NOMBRE"]),
                "direccion": _clean_str(row["DESTINATARIO_DIRECCION"]),
            },
            "carta": {
                "asunto": _clean_str(row["ASUNTO"]),
                "referencia": _clean_str(row["REFERENCIA"]),
                "monto_obligacion": _clean_str(row["MONTO_OBLIGACION"]),
                "plazo_dias": _clean_str(row["PLAZO_DIAS"]),
                "lugar_pago": _clean_str(row["LUGAR_PAGO"]),
            },
            "remitente": {
                "nombre": _clean_str(row["REMITENTE_NOMBRE"]),
                "documento": rem_doc,
                "domicilio": _clean_str(row["REMITENTE_DOMICILIO"]),
            },
            "abogado": {
                "nombre": _clean_str(row["ABOGADO_NOMBRE"]),
                "colegiatura": _clean_str(row["ABOGADO_COLEGIATURA"]),
            },
        }
        doc_meta = {
            "codigo": codigo,
            "tipo_plantilla_id": tipo_id,
            "tipo_clave": clave,
            "titulo_asunto": datos["carta"]["asunto"],
            "solicitante": datos["remitente"]["nombre"],
            "contraparte_destinatario": datos["destinatario"]["nombre"],
            "abogado_responsable": datos["abogado"]["nombre"],
            "colegiatura": datos["abogado"]["colegiatura"],
            "lugar_fecha": datos["lugar_fecha"],
            "datos_especificos": datos,
        }
        txt_body = (
            f"CARTA NOTARIAL DE REQUERIMIENTO: {codigo}\n"
            f"Remitente: {datos['remitente']['nombre']} (DNI/RUC {rem_doc}), domicilio en {datos['remitente']['domicilio']}.\n"
            f"Destinatario: {datos['destinatario']['nombre']}, dirección {datos['destinatario']['direccion']}.\n"
            f"Asunto: {datos['carta']['asunto']}. Referencia: {datos['carta']['referencia']}.\n"
            f"Obligación requerida: {datos['carta']['monto_obligacion']}. Plazo otorgado: {datos['carta']['plazo_dias']}. "
            f"Lugar/Cuenta de cumplimiento: {datos['carta']['lugar_pago']}.\n\n"
            f"DIRECTRIZ SECCIÓN 1 (Exposición Formal de Hechos e Incumplimiento):\n{_clean_str(row['TEXTO1_INSTRUCCION'])}\n\n"
            f"DIRECTRIZ SECCIÓN 2 (Apercibimiento Legal Expreso):\n{_clean_str(row['TEXTO2_INSTRUCCION'])}\n"
        )
        return doc_meta, txt_body

    if clave == "JUD":
        datos = {
            "expediente": {
                "numero": _clean_str(row["EXPEDIENTE"]),
                "especialista": _clean_str(row["ESPECIALISTA"]),
                "num_escrito": _clean_str(row["NUM_ESCRITO"]),
                "sumilla": _clean_str(row["SUMILLA"]),
            },
            "destinatario": {
                "juzgado_sala": _clean_str(row["JUZGADO_SALA"]),
            },
            "partes": {
                "solicitante": _clean_str(row["SOLICITANTE"]),
                "materia": _clean_str(row["MATERIA"]),
                "contraparte": _clean_str(row["CONTRAPARTE"]),
            },
            "apelacion": {
                "res_concesorio": _clean_str(row["RES_CONCESORIO"]),
                "fecha_concesorio": _clean_str(row["FECHA_CONCESORIO"]),
                "res_impugnada": _clean_str(row["RES_IMPUGNADA"]),
                "fecha_impugnada": _clean_str(row["FECHA_IMPUGNADA"]),
            },
            "abogado": {
                "nombre": _clean_str(row["ABOGADO_NOMBRE"]),
                "colegiatura": _clean_str(row["ABOGADO_COLEGIATURA"]),
            },
            "lugar_fecha": _clean_str(row["LUGAR_FECHA"]),
        }
        doc_meta = {
            "codigo": codigo,
            "tipo_plantilla_id": tipo_id,
            "tipo_clave": clave,
            "titulo_asunto": f"{datos['expediente']['sumilla']} - Exp. {datos['expediente']['numero']}",
            "solicitante": datos["partes"]["solicitante"],
            "contraparte_destinatario": datos["partes"]["contraparte"],
            "abogado_responsable": datos["abogado"]["nombre"],
            "colegiatura": datos["abogado"]["colegiatura"],
            "lugar_fecha": datos["lugar_fecha"],
            "datos_especificos": datos,
        }
        txt_body = (
            f"ESCRITO JUDICIAL DE APELACIÓN: {codigo}\n"
            f"Expediente: {datos['expediente']['numero']} | Especialista: {datos['expediente']['especialista']} | Escrito N.° {datos['expediente']['num_escrito']}.\n"
            f"Órgano Jurisdiccional: {datos['destinatario']['juzgado_sala']}.\n"
            f"Solicitante/Patrocinado: {datos['partes']['solicitante']} | Materia: {datos['partes']['materia']} | Contraparte: {datos['partes']['contraparte']}.\n"
            f"Resolución Concesorio N.° {datos['apelacion']['res_concesorio']} ({datos['apelacion']['fecha_concesorio']}) "
            f"sobre Resolución Impugnada N.° {datos['apelacion']['res_impugnada']} ({datos['apelacion']['fecha_impugnada']}).\n\n"
            f"DIRECTRIZ SECCIÓN 1 (Fundamentos de Hecho y Defensa Técnica):\n{_clean_str(row['TEXTO1_INSTRUCCION'])}\n\n"
            f"DIRECTRIZ SECCIÓN 2 (Fundamentación Jurídica):\n{_clean_str(row['TEXTO2_INSTRUCCION'])}\n"
        )
        return doc_meta, txt_body

    if clave == "ARR":
        arr_dni = _norm_doc_id(row["ARRENDADOR_DNI"])
        arrend_dni = _norm_doc_id(row["ARRENDATARIO_DNI"])
        datos = {
            "arrendador": {
                "nombre": _clean_str(row["ARRENDADOR_NOMBRE"]),
                "dni": arr_dni,
                "domicilio": _clean_str(row["ARRENDADOR_DOMICILIO"]),
            },
            "arrendatario": {
                "nombre": _clean_str(row["ARRENDATARIO_NOMBRE"]),
                "dni": arrend_dni,
                "domicilio": _clean_str(row["ARRENDATARIO_DOMICILIO"]),
            },
            "inmueble": {
                "direccion": _clean_str(row["INMUEBLE_DIRECCION"]),
                "partida": _clean_str(row["INMUEBLE_PARTIDA"]),
                "uso": _clean_str(row["INMUEBLE_USO"]),
            },
            "contrato": {
                "plazo": _clean_str(row["PLAZO"]),
                "fecha_inicio": _clean_str(row["FECHA_INICIO"]),
                "fecha_fin": _clean_str(row["FECHA_FIN"]),
                "renta": _clean_str(row["RENTA"]),
                "garantia": _clean_str(row["GARANTIA"]),
            },
            "lugar_fecha": _clean_str(row["LUGAR_FECHA"]),
        }
        doc_meta = {
            "codigo": codigo,
            "tipo_plantilla_id": tipo_id,
            "tipo_clave": clave,
            "titulo_asunto": f"Contrato de Arrendamiento - {datos['inmueble']['direccion']}",
            "solicitante": datos["arrendador"]["nombre"],
            "contraparte_destinatario": datos["arrendatario"]["nombre"],
            "abogado_responsable": "Abogado responsable",
            "colegiatura": "Colegiatura",
            "lugar_fecha": datos["lugar_fecha"],
            "datos_especificos": datos,
        }
        txt_body = (
            f"CONTRATO DE ARRENDAMIENTO DE INMUEBLE: {codigo}\n"
            f"Arrendador: {datos['arrendador']['nombre']} (DNI {arr_dni}), domicilio {datos['arrendador']['domicilio']}.\n"
            f"Arrendatario: {datos['arrendatario']['nombre']} (DNI/RUC {arrend_dni}), domicilio {datos['arrendatario']['domicilio']}.\n"
            f"Inmueble: {datos['inmueble']['direccion']}, Partida Registral N.° {datos['inmueble']['partida']}, uso: {datos['inmueble']['uso']}.\n"
            f"Plazo: {datos['contrato']['plazo']} (del {datos['contrato']['fecha_inicio']} al {datos['contrato']['fecha_fin']}). "
            f"Renta: {datos['contrato']['renta']}. Garantía: {datos['contrato']['garantia']}.\n\n"
            f"DIRECTRIZ SECCIÓN 1 (Uso, Servicios y Obligaciones de las Partes):\n{_clean_str(row['TEXTO1_INSTRUCCION'])}\n\n"
            f"DIRECTRIZ SECCIÓN 2 (Penalidades, Resolución y Allanamiento Futuro):\n{_clean_str(row['TEXTO2_INSTRUCCION'])}\n"
        )
        return doc_meta, txt_body

    # ADM
    adm_doc = _norm_doc_id(row["ADMINISTRADO_DOCUMENTO"])
    datos = {
        "tramite": {
            "sumilla": _clean_str(row["SUMILLA"]),
            "referencia": _clean_str(row["REFERENCIA"]),
            "anexo_1": _clean_str(row["ANEXO_1"]),
            "anexo_2": _clean_str(row["ANEXO_2"]),
        },
        "entidad": {
            "cargo_destinatario": _clean_str(row["CARGO_DESTINATARIO"]),
            "nombre_entidad": _clean_str(row["NOMBRE_ENTIDAD"]),
        },
        "administrado": {
            "nombre": _clean_str(row["ADMINISTRADO_NOMBRE"]),
            "documento": adm_doc,
            "domicilio": _clean_str(row["ADMINISTRADO_DOMICILIO"]),
            "telefono": _clean_str(row["ADMINISTRADO_TELEFONO"]),
            "correo": _clean_str(row["ADMINISTRADO_CORREO"]),
        },
        "lugar_fecha": _clean_str(row["LUGAR_FECHA"]),
    }
    doc_meta = {
        "codigo": codigo,
        "tipo_plantilla_id": tipo_id,
        "tipo_clave": clave,
        "titulo_asunto": datos["tramite"]["sumilla"],
        "solicitante": datos["administrado"]["nombre"],
        "contraparte_destinatario": datos["entidad"]["nombre_entidad"],
        "abogado_responsable": "Abogado responsable",
        "colegiatura": "Colegiatura",
        "lugar_fecha": datos["lugar_fecha"],
        "datos_especificos": datos,
    }
    txt_body = (
        f"SOLICITUD ADMINISTRATIVA: {codigo}\n"
        f"Entidad: {datos['entidad']['cargo_destinatario']} - {datos['entidad']['nombre_entidad']}.\n"
        f"Administrado: {datos['administrado']['nombre']} (DNI/RUC {adm_doc}), domicilio {datos['administrado']['domicilio']}, "
        f"teléfono {datos['administrado']['telefono']}, correo {datos['administrado']['correo']}.\n"
        f"Sumilla: {datos['tramite']['sumilla']}. Referencia: {datos['tramite']['referencia']}.\n"
        f"Anexos: (1) {datos['tramite']['anexo_1']} (2) {datos['tramite']['anexo_2']}.\n\n"
        f"DIRECTRIZ SECCIÓN 1 (Petitorio y Fundamentos de Hecho):\n{_clean_str(row['TEXTO1_INSTRUCCION'])}\n\n"
        f"DIRECTRIZ SECCIÓN 2 (Sustento Legal y Requerimiento Administrativo):\n{_clean_str(row['TEXTO2_INSTRUCCION'])}\n"
    )
    return doc_meta, txt_body


def cargar_desde_excels() -> list[tuple[dict[str, Any], str]]:
    """Lee los 5 Excel oficiales y devuelve los 15 registros procesados."""
    registros: list[tuple[dict[str, Any], str]] = []
    for filename, clave, tipo_id in EXCEL_CONFIG:
        xlsx_path = EXCEL_DIR / filename
        if not xlsx_path.exists():
            raise FileNotFoundError(f"No se encontró el archivo Excel: {xlsx_path}")

        wb = openpyxl.load_workbook(xlsx_path, data_only=True)
        ws = wb["Datos"]
        rows = list(ws.iter_rows(values_only=True))
        headers = [str(h).strip() for h in rows[0]]
        for values in rows[1:]:
            if not values or values[0] is None:
                continue
            row_dict = dict(zip(headers, values))
            registros.append(_parse_row(clave, tipo_id, row_dict))
    return registros


def generar_archivos_txt(registros: list[tuple[dict[str, Any], str]]) -> list[Path]:
    """Escribe los 15 archivos UTF-8 en data/textos/{codigo}.txt."""
    TEXTOS_DIR.mkdir(parents=True, exist_ok=True)
    generados: list[Path] = []
    for meta, txt_body in registros:
        txt_path = TEXTOS_DIR / f"{meta['codigo']}.txt"
        txt_path.write_text(txt_body, encoding="utf-8")
        generados.append(txt_path)
    return generados


def insertar_en_postgresql(registros: list[tuple[dict[str, Any], str]]) -> None:
    """Hace UPSERT de las 5 plantillas y los 15 documentos en PostgreSQL."""
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    from app.db.database import Base, SessionLocal, engine
    from app.db.models import Documento, TipoPlantilla

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for tid, clave, nombre, archivo_docx, p1, p2 in PLANTILLAS_SEED:
            stmt = (
                pg_insert(TipoPlantilla)
                .values(
                    id=tid,
                    clave=clave,
                    nombre=nombre,
                    archivo_docx=archivo_docx,
                    prompt_seccion1_rol=p1,
                    prompt_seccion2_rol=p2,
                )
                .on_conflict_do_update(
                    index_elements=["clave"],
                    set_={
                        "nombre": nombre,
                        "archivo_docx": archivo_docx,
                        "prompt_seccion1_rol": p1,
                        "prompt_seccion2_rol": p2,
                    },
                )
            )
            db.execute(stmt)

        for meta, _ in registros:
            stmt = (
                pg_insert(Documento)
                .values(
                    codigo=meta["codigo"],
                    tipo_plantilla_id=meta["tipo_plantilla_id"],
                    titulo_asunto=meta["titulo_asunto"],
                    solicitante=meta["solicitante"],
                    contraparte_destinatario=meta["contraparte_destinatario"],
                    abogado_responsable=meta["abogado_responsable"],
                    colegiatura=meta["colegiatura"],
                    lugar_fecha=meta["lugar_fecha"],
                    datos_especificos=meta["datos_especificos"],
                )
                .on_conflict_do_update(
                    index_elements=["codigo"],
                    set_={
                        "tipo_plantilla_id": meta["tipo_plantilla_id"],
                        "titulo_asunto": meta["titulo_asunto"],
                        "solicitante": meta["solicitante"],
                        "contraparte_destinatario": meta["contraparte_destinatario"],
                        "abogado_responsable": meta["abogado_responsable"],
                        "colegiatura": meta["colegiatura"],
                        "lugar_fecha": meta["lugar_fecha"],
                        "datos_especificos": meta["datos_especificos"],
                    },
                )
            )
            db.execute(stmt)

        db.commit()
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Carga los 15 registros desde plantillas/datos_excel/ a PostgreSQL y data/textos/."
    )
    parser.add_argument(
        "--solo-textos",
        action="store_true",
        help="Genera únicamente los 15 archivos data/textos/{codigo}.txt sin conectar a PostgreSQL.",
    )
    args = parser.parse_args()

    registros = cargar_desde_excels()
    archivos = generar_archivos_txt(registros)
    print(f"[OK] {len(archivos)} archivos .txt generados en {TEXTOS_DIR}")

    if not args.solo_textos:
        insertar_en_postgresql(registros)
        print(f"[OK] {len(registros)} documentos sincronizados en PostgreSQL.")


if __name__ == "__main__":
    main()
