"""Lector robusto de archivos de texto (.txt) por código de documento."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings

CODIGO_PATTERN = re.compile(r"^[A-Za-z0-9_-]{3,30}$")
MAX_FILE_BYTES = 512 * 1024  # 512 KB


class TxtError(Exception):
    """Excepción base para errores de lectura de archivos .txt."""


class TxtInvalidCodeError(TxtError):
    """El código de documento tiene formato inválido o intenta salir del directorio."""


class TxtNotFoundError(TxtError):
    """No existe el archivo {codigo}.txt en TEXTOS_DIR."""


class TxtEmptyError(TxtError):
    """El archivo {codigo}.txt existe pero está vacío o contiene solo espacios."""


class TxtEncodingError(TxtError):
    """El archivo {codigo}.txt no tiene codificación UTF-8 válida o contiene bytes corruptos."""


@dataclass(frozen=True)
class TxtContent:
    codigo: str
    ruta: Path
    contenido: str
    caracteres: int
    palabras: int


def validar_codigo(codigo: str) -> str:
    """Normaliza y valida el código del documento evitando path traversal."""
    limpio = codigo.strip().upper()
    if not CODIGO_PATTERN.match(limpio):
        raise TxtInvalidCodeError(
            f"El código de documento '{codigo}' es inválido. Use letras, números y guiones (ej. VEH-2026-001)."
        )
    return limpio


def leer_txt(codigo: str, textos_dir: Path | None = None) -> TxtContent:
    """
    Lee y valida data/textos/{codigo}.txt.
    Lanza errores controlados ante: código inválido, inexistente, vacío o encoding inválido.
    """
    codigo_norm = validar_codigo(codigo)
    directorio = (textos_dir or settings.TEXTOS_DIR).resolve()
    ruta = (directorio / f"{codigo_norm}.txt").resolve()

    if ruta.parent != directorio:
        raise TxtInvalidCodeError("Ruta de archivo fuera del directorio permitido.")

    if not ruta.exists() or not ruta.is_file():
        raise TxtNotFoundError(
            f"No se encontró el archivo de cuerpo '{codigo_norm}.txt' en {directorio}."
        )

    tamano = ruta.stat().st_size
    if tamano == 0:
        raise TxtEmptyError(f"El archivo '{codigo_norm}.txt' está vacío (0 bytes).")
    if tamano > MAX_FILE_BYTES:
        raise TxtError(
            f"El archivo '{codigo_norm}.txt' excede el límite máximo ({MAX_FILE_BYTES} bytes)."
        )

    raw_bytes = ruta.read_bytes()
    if b"\x00" in raw_bytes:
        raise TxtEncodingError(
            f"El archivo '{codigo_norm}.txt' contiene bytes nulos y no es texto UTF-8 válido."
        )

    try:
        decodificado = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise TxtEncodingError(
            f"El archivo '{codigo_norm}.txt' posee codificación inválida (se requiere UTF-8): {exc}"
        ) from exc

    limpio = decodificado.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not limpio:
        raise TxtEmptyError(
            f"El archivo '{codigo_norm}.txt' contiene únicamente espacios o saltos de línea."
        )

    return TxtContent(
        codigo=codigo_norm,
        ruta=ruta,
        contenido=limpio,
        caracteres=len(limpio),
        palabras=len(limpio.split()),
    )
