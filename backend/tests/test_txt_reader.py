"""Pruebas unitarias para app.services.txt_reader."""

from pathlib import Path
import pytest

from app.services.txt_reader import (
    TxtEmptyError,
    TxtEncodingError,
    TxtInvalidCodeError,
    TxtNotFoundError,
    leer_txt,
)


def test_leer_txt_valido_utf8(tmp_path: Path) -> None:
    archivo = tmp_path / "VEH-2026-001.txt"
    archivo.write_text(
        "Transferencia vehicular con acentos y ñ: vehículo, Puno, artículo 1549°.",
        encoding="utf-8",
    )
    res = leer_txt("veh-2026-001", textos_dir=tmp_path)
    assert res.codigo == "VEH-2026-001"
    assert "vehículo" in res.contenido
    assert res.palabras == 10


def test_leer_txt_inexistente(tmp_path: Path) -> None:
    with pytest.raises(TxtNotFoundError):
        leer_txt("VEH-9999-999", textos_dir=tmp_path)


def test_leer_txt_vacio_cero_bytes(tmp_path: Path) -> None:
    (tmp_path / "CN-2026-VACIO.txt").write_bytes(b"")
    with pytest.raises(TxtEmptyError):
        leer_txt("CN-2026-VACIO", textos_dir=tmp_path)


def test_leer_txt_solo_espacios(tmp_path: Path) -> None:
    (tmp_path / "JUD-2026-ESP.txt").write_text("   \n\t\r\n   ", encoding="utf-8")
    with pytest.raises(TxtEmptyError):
        leer_txt("JUD-2026-ESP", textos_dir=tmp_path)


def test_leer_txt_encoding_corrupto(tmp_path: Path) -> None:
    (tmp_path / "ARR-2026-BAD.txt").write_bytes(b"Texto inv\xe1lido en Latin1 \xff\xfe")
    with pytest.raises(TxtEncodingError):
        leer_txt("ARR-2026-BAD", textos_dir=tmp_path)


def test_leer_txt_bytes_nulos(tmp_path: Path) -> None:
    (tmp_path / "ADM-2026-NULL.txt").write_bytes(b"Hola\x00Mundo")
    with pytest.raises(TxtEncodingError):
        leer_txt("ADM-2026-NULL", textos_dir=tmp_path)


def test_codigo_path_traversal_rechazado(tmp_path: Path) -> None:
    with pytest.raises(TxtInvalidCodeError):
        leer_txt("../etc/passwd", textos_dir=tmp_path)
