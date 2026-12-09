"""Archivos mínimos reales para probar cargas y descargas sin datos personales."""

from functools import lru_cache
from io import BytesIO

from PIL import Image
from pypdf import PdfWriter


@lru_cache
def pdf_prueba(etiqueta: str = "Documento de prueba") -> bytes:
    """Produce una página PDF válida y estable para comparaciones de descarga."""
    documento = PdfWriter()
    documento.add_blank_page(width=72, height=72)
    documento.add_metadata({"/Title": etiqueta})
    salida = BytesIO()
    documento.write(salida)
    return salida.getvalue()


@lru_cache
def imagen_prueba(formato: str = "JPEG") -> bytes:
    """Produce una imagen verificable por Pillow, sin depender de archivos externos."""
    salida = BytesIO()
    Image.new("RGB", (2, 2), color="white").save(salida, format=formato)
    return salida.getvalue()
