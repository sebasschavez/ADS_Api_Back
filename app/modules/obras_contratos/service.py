"""Punto común de importación de los servicios de obras y contratos.

El router importa este archivo para acceder a las operaciones de contratistas,
obras, contratos, conceptos, documentos, reportes y finiquito. Las implementaciones
están separadas en obra_service, catalogo_service, documento_service y reporte_service.
Esta fachada conserva los nombres públicos que ya utilizan los demás módulos;
no ejecuta por sí sola consultas, escrituras, firmas ni generación de archivos.
"""

from app.core.domain_helpers import redondear_2 as _redondear_2
from .catalogo_service import CatalogoConceptosService, MAPA_UNIDADES_EXCEL
from .documento_service import DocumentosObraService
from .obra_service import ContratistaService, ObraContratoService
from .reporte_service import DirectivoFiniquitoService

__all__ = [
    "_redondear_2",
    "MAPA_UNIDADES_EXCEL",
    "ContratistaService",
    "ObraContratoService",
    "CatalogoConceptosService",
    "DirectivoFiniquitoService",
    "DocumentosObraService",
]
