"""
Script opcional de carga masiva (ETL) del inventario real de expedientes
desde FORMATOS/INVENTARIO DE LOS EXPEDIENTES DEL ESTUDIO JURIDICO.xlsx hacia PostgreSQL.
"""

import os
from pathlib import Path
import openpyxl
import psycopg
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / "backend" / ".env")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/informes_estudio",
)
EXCEL_PATH = BASE_DIR / "FORMATOS" / "INVENTARIO DE LOS EXPEDIENTES DEL ESTUDIO JURIDICO.xlsx"

ABOGADOS_CONOCIDOS = {"LMPP", "DCM", "MCV", "EMQ", "MCM", "WLJH"}


def normalizar_abogado(raw: str | None) -> str | None:
    if not raw:
        return None
    limpio = raw.strip().upper().replace("LMMP", "LMPP").replace("EQM", "EMQ").replace("EMP", "EMQ")
    for parte in limpio.replace("/", "-").split("-"):
        token = parte.strip()
        if token in ABOGADOS_CONOCIDOS:
            return token
    return None


def main() -> None:
    if not EXCEL_PATH.exists():
        raise FileNotFoundError(f"No se encontró el archivo Excel: {EXCEL_PATH}")

    wb = openpyxl.load_workbook(EXCEL_PATH, read_only=True)
    ws = wb.active

    insertados = 0
    omitidos = 0

    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            for row in ws.iter_rows(min_row=2, values_only=True):
                nro_item = row[0]
                nro_registro = str(row[1]).strip() if row[1] else None
                patrocinado = str(row[2]).strip() if row[2] else None
                celular = str(row[3]).strip() if row[3] else None
                abg_raw = str(row[4]).strip() if row[4] else None
                parte_contraria = str(row[5]).strip() if row[5] else None
                detalle_caso = str(row[6]).strip() if row[6] else None
                carpeta = str(row[7]).strip() if row[7] else None
                expediente = str(row[8]).strip() if row[8] else None
                observaciones = str(row[9]).strip() if row[9] else None

                if not nro_registro or not patrocinado:
                    omitidos += 1
                    continue

                if nro_registro.upper().startswith("NO SE ENCUENTRA"):
                    nro_registro = f"SIN-REG-{nro_item}"

                codigo_abg = normalizar_abogado(abg_raw)
                detalle = detalle_caso or "PROCESO JUDICIAL EN TRÁMITE"

                cur.execute(
                    """
                    INSERT INTO expedientes (
                        nro_registro, patrocinado, celular_patrocinado, codigo_abg,
                        parte_contraria, detalle_caso, carpeta_fiscal, nro_expediente, observaciones
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (nro_registro) DO NOTHING
                    """,
                    (
                        nro_registro[:40],
                        patrocinado[:200],
                        celular[:40] if celular else None,
                        codigo_abg,
                        parte_contraria[:200] if parte_contraria else None,
                        detalle[:250],
                        carpeta[:60] if carpeta else None,
                        expediente[:80] if expediente else None,
                        observaciones[:100] if observaciones else None,
                    ),
                )
                if cur.rowcount > 0:
                    insertados += 1
                else:
                    omitidos += 1
        conn.commit()

    print(f"ETL completado: {insertados} expedientes nuevos insertados, {omitidos} omitidos/ya existentes.")


if __name__ == "__main__":
    main()
