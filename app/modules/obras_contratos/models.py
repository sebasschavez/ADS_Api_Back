"""Esquemas Pydantic/SQLModel de entrada y salida para el módulo `obras_contratos`.

Contexto del módulo:
    Define los contratos de datos para empresas contratistas, obras públicas, contratos,
    anticipos, pólizas, catálogo maestro y de obra, importación Excel, expediente documental,
    repositorio previo al inicio, tablero directivo, alertas, reportes gerenciales y finiquito.

Grupos de clases contenidas:
    - Contratistas y obras: `Contratista*`, `Obra*`, `Contrato*`, `Poliza*`.
    - Catálogo y presupuesto: `ConceptoMaestro*`, `ConceptoCatalogo*`,
      `ConceptoExtraordinarioInyeccion`, `ImportacionExcelObraPublic`, `ResumenPresupuestoObraPublic`.
    - Expediente y directivo: `DocumentoObraPublic`, `ObraDocumentoPrevio*`, `DashboardObraItem`,
      `ActividadCriticaItem`, `AlertaInternaPublic`, `ReporteGerencialFinanciero`, `FiniquitoSolicitud`,
      `ActaFiniquitoResumen`.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional
from sqlmodel import Field, SQLModel
from pydantic import field_validator


# =====================================================================
# 1. EMPRESA CONTRATISTA (Tabla: Contratistas en 3NF)
# =====================================================================
class ContratistaCreate(SQLModel):
    """Datos de entrada para registrar una empresa contratista y sus referencias fiscales."""
    rfc: str = Field(min_length=12, max_length=13)
    razon_social: str = Field(max_length=255)
    registro_iva: Optional[str] = Field(default=None, max_length=100)
    registro_cmic: Optional[str] = Field(default=None, max_length=100)
    registro_padron: Optional[str] = Field(default=None, max_length=100)


class ContratistaUpdate(SQLModel):
    """Campos opcionales para modificar los datos y la vigencia de una empresa."""
    razon_social: Optional[str] = Field(default=None, max_length=255)
    registro_iva: Optional[str] = Field(default=None, max_length=100)
    registro_cmic: Optional[str] = Field(default=None, max_length=100)
    registro_padron: Optional[str] = Field(default=None, max_length=100)
    activo: Optional[bool] = None


class ContratistaPublic(SQLModel):
    """Representación pública del contratista con su identificador y estado activo."""
    id_contratista: int
    rfc: str
    razon_social: str
    registro_iva: Optional[str] = None
    registro_cmic: Optional[str] = None
    registro_padron: Optional[str] = None
    activo: bool


# =====================================================================
# 2. OBRA PÚBLICA (RF-ADM-04)
# =====================================================================
class ObraCreate(SQLModel):
    """Datos requeridos para dar de alta una obra: nombre, presupuesto y plazo contractual."""
    nombre_obra: str = Field(max_length=255)
    lugar_obra: Optional[str] = Field(default=None, max_length=255)
    presupuesto_total: Decimal = Field(gt=0)
    fecha_inicio: date
    fecha_fin: date


class ObraUpdate(SQLModel):
    """Actualización parcial de obra; omitir conserva el valor y null no vacía campos obligatorios."""
    nombre_obra: Optional[str] = Field(default=None, max_length=255)
    lugar_obra: Optional[str] = Field(default=None, max_length=255)
    presupuesto_total: Optional[Decimal] = Field(default=None, gt=0)
    fecha_inicio: Optional[date] = None
    fecha_fin: Optional[date] = None

    @field_validator("nombre_obra", "presupuesto_total", "fecha_inicio", "fecha_fin", mode="before")
    @classmethod
    def rechazar_nulos_explicitos(cls, valor):
        """Permite omitir un campo, pero impide vaciar columnas obligatorias."""
        if valor is None:
            raise ValueError("Este campo no admite null; omítalo para conservar su valor.")
        return valor


class ObraPublic(SQLModel):
    """Respuesta de obra con presupuesto, fechas y referencia a su estado operativo."""
    id_obra: int
    id_estatus: int
    clave_estatus: Optional[str] = None
    nombre_obra: str
    lugar_obra: Optional[str] = None
    presupuesto_total: Decimal
    fecha_inicio: date
    fecha_fin: date


# =====================================================================
# 3. CONTRATO LEGAL, ANTICIPOS POR EJERCICIO Y PÓLIZAS DE FIANZA (RF-ADM-04)
# =====================================================================
class ContratoCreate(SQLModel):
    """Entrada para vincular una obra y contratista con su contrato, montos y documento."""
    id_obra: int
    id_contratista: int
    numero_contrato: str = Field(max_length=100)
    fecha_contrato: Optional[date] = None
    numero_adendum: Optional[str] = Field(default=None, max_length=100)
    fecha_adendum: Optional[date] = None
    monto_contrato: Decimal = Field(gt=0)
    monto_anticipo: Decimal = Field(default=Decimal("0.00"), ge=0)
    archivo_contrato: Optional[str] = Field(default=None, max_length=255)


class ContratoUpdate(SQLModel):
    """Cambios parciales del contrato sujetos a las validaciones de línea base del servicio."""
    id_contratista: Optional[int] = None
    numero_contrato: Optional[str] = Field(default=None, max_length=100)
    fecha_contrato: Optional[date] = None
    numero_adendum: Optional[str] = Field(default=None, max_length=100)
    fecha_adendum: Optional[date] = None
    monto_contrato: Optional[Decimal] = Field(default=None, gt=0)
    monto_anticipo: Optional[Decimal] = Field(default=None, ge=0)
    archivo_contrato: Optional[str] = Field(default=None, max_length=255)


class ContratoPublic(SQLModel):
    """Respuesta contractual con importes, fechas y referencia al archivo del contrato."""
    id_contrato: int
    id_obra: int
    id_contratista: int
    id_estatus: int
    numero_contrato: str
    fecha_contrato: Optional[date] = None
    numero_adendum: Optional[str] = None
    fecha_adendum: Optional[date] = None
    monto_contrato: Decimal
    monto_anticipo: Decimal = Decimal("0.00")
    archivo_contrato: Optional[str] = None


class ContratoAnticipoCreate(SQLModel):
    """
    Anticipo contractual por ejercicio fiscal.
    IMPORTANTE: `porcentaje_amortizacion_default` se expresa como fracción decimal en [0, 1]
    (ej. 0.1000 = 10%, 0.3000 = 30%), NO como entero porcentual (10 o 30).
    """
    ejercicio_fiscal: int = Field(ge=2000)
    monto_anticipo: Decimal = Field(gt=0)
    porcentaje_amortizacion_default: Decimal = Field(
        default=Decimal("0.1000"),
        ge=0,
        le=1,
        description="Fracción decimal entre 0 y 1 (ej. 0.1000 representa 10%, 0.3000 representa 30%).",
    )


class ContratoAnticipoPublic(SQLModel):
    """Anticipo de un ejercicio fiscal y su porcentaje de amortización predeterminado."""
    id_anticipo: int
    id_contrato: int
    ejercicio_fiscal: int
    monto_anticipo: Decimal
    porcentaje_amortizacion_default: Decimal = Field(
        description="Fracción decimal entre 0 y 1 (ej. 0.1000 = 10%)."
    )


class PolizaCreate(SQLModel):
    """Datos de registro de una garantía contractual, con tipo, vigencia y archivo PDF."""
    id_contrato: int
    id_tipo_poliza: int
    numero_poliza: str = Field(max_length=100)
    fecha_emision: Optional[date] = None
    fecha_vencimiento: date
    archivo_poliza: str = Field(max_length=255)


class PolizaUpdate(SQLModel):
    """Campos editables del documento y las fechas al renovar una póliza."""
    fecha_emision: Optional[date] = None
    fecha_vencimiento: Optional[date] = None
    archivo_poliza: Optional[str] = Field(default=None, max_length=255)


class PolizaPublic(SQLModel):
    """Respuesta pública de una póliza asociada a un contrato y tipo de garantía."""
    id_poliza: int
    id_contrato: int
    id_tipo_poliza: int
    numero_poliza: str
    fecha_emision: Optional[date] = None
    fecha_vencimiento: date
    archivo_poliza: str


# =====================================================================
# 4. CATÁLOGO MAESTRO GENERAL Y CONCEPTOS POR OBRA (RF-SUPT-01, RF-RES-04)
# =====================================================================
class ConceptoMaestroCreate(SQLModel):
    """Entrada para definir un concepto reutilizable en el catálogo institucional."""
    id_unidad: int
    partida: str = Field(default="GENERAL", max_length=120)
    subpartida: str = Field(default="GENERAL", max_length=120)
    clave_concepto: str = Field(max_length=100)
    descripcion: str
    precio_referencia: Optional[Decimal] = Field(default=None, gt=0)


class ConceptoMaestroPublic(SQLModel):
    """Concepto maestro con etiquetas legibles de partida, subpartida y unidad."""
    id_concepto_maestro: int
    id_subpartida: int
    partida: str
    subpartida: str
    id_unidad: int
    unidad: str
    clave_concepto: str
    descripcion: str
    precio_referencia: Optional[Decimal] = None
    activo: bool


class ConceptoCatalogoCreate(SQLModel):
    """Concepto ordinario por obra, nuevo o tomado del maestro, con volumen y precio pactados."""
    id_obra: Optional[int] = None
    id_concepto_maestro: Optional[int] = None
    id_unidad: Optional[int] = None
    partida: str = Field(default="GENERAL", max_length=120)
    subpartida: str = Field(default="GENERAL", max_length=120)
    clave_concepto: Optional[str] = Field(default=None, max_length=100)
    descripcion: Optional[str] = None
    cantidad_presupuestada: Decimal = Field(ge=0)
    precio_unitario: Decimal = Field(gt=0)
    fecha_inicio_programada: Optional[date] = None
    fecha_fin_programada: Optional[date] = None


class ConceptoCatalogoUpdate(SQLModel):
    """Cambios parciales del concepto por obra antes del congelamiento de su línea base."""
    id_unidad: Optional[int] = None
    partida: Optional[str] = Field(default=None, max_length=120)
    subpartida: Optional[str] = Field(default=None, max_length=120)
    clave_concepto: Optional[str] = Field(default=None, max_length=100)
    descripcion: Optional[str] = None
    cantidad_presupuestada: Optional[Decimal] = Field(default=None, ge=0)
    precio_unitario: Optional[Decimal] = Field(default=None, gt=0)
    fecha_inicio_programada: Optional[date] = None
    fecha_fin_programada: Optional[date] = None


class ConceptoExtraordinarioInyeccion(SQLModel):
    """RF-RES-04: Inyección de concepto extraordinario con dictamen APU y firma electrónica SAT del Residente."""
    id_obra: int
    id_unidad: int
    partida: str = Field(default="EXTRAORDINARIOS", max_length=120)
    subpartida: str = Field(default="EXTRAORDINARIOS", max_length=120)
    clave_concepto: str = Field(max_length=100)
    descripcion: str
    cantidad_presupuestada: Decimal = Field(gt=0)
    precio_unitario: Decimal = Field(gt=0)
    fecha_inicio_programada: Optional[date] = None
    fecha_fin_programada: Optional[date] = None
    dictamen_apu_url: str = Field(max_length=255)
    correo_confirmacion: str
    password_confirmacion: str = Field(min_length=1)


class ConceptoCatalogoPublic(SQLModel):
    """Vista del concepto de obra con información del maestro, presupuesto y autorización APU."""
    id_obra_concepto: int
    id_concepto_maestro: int
    id_obra: int
    id_tipo_concepto: int
    clave_tipo_concepto: Optional[str] = None
    id_unidad: int
    id_subpartida: int
    partida: str
    subpartida: str
    clave_concepto: str
    descripcion: str
    precio_referencia: Optional[Decimal] = None
    cantidad_presupuestada: Decimal
    cantidad_adicional_autorizada: Decimal
    precio_unitario: Decimal
    fecha_inicio_programada: Optional[date] = None
    fecha_fin_programada: Optional[date] = None
    dictamen_apu_url: Optional[str] = None
    autorizado_por_residente: bool


class ImportacionExcelObraPublic(SQLModel):
    """Resultado de una importación con conteos de conceptos nuevos, reutilizados y vinculados."""
    reutilizados_maestro: int
    nuevos_en_maestro: int
    vinculados_a_obra: int
    conceptos: List[ConceptoCatalogoPublic] = Field(default_factory=list)


class SubtotalSubpartidaPublic(SQLModel):
    """Importe agregado de una subpartida para presentar el presupuesto de la obra."""
    subpartida: str
    cantidad_conceptos: int
    importe_subtotal: Decimal


class SubtotalPartidaPublic(SQLModel):
    """Agrupación presupuestal por partida con sus subpartidas y subtotal."""
    partida: str
    cantidad_conceptos: int
    importe_subtotal: Decimal
    subpartidas: List[SubtotalSubpartidaPublic] = []


class ResumenPresupuestoObraPublic(SQLModel):
    """Resumen del catálogo de obra organizado por partidas y total presupuestado."""
    id_obra: int
    nombre_obra: str
    total_conceptos: int
    total_presupuesto_calculado: Decimal
    presupuesto_tope_obra: Decimal
    saldo_disponible_catalogo: Decimal
    partidas: List[SubtotalPartidaPublic] = []


# =====================================================================
# 5. TABLERO DIRECTIVO, CORTES DE AVANCE, REPORTES Y FINIQUITO
# =====================================================================
class AvanceFisicoPublic(SQLModel):
    """Corte registrado de avance físico y financiero real de una obra."""
    id_avance: int
    id_obra: int
    id_reporte: Optional[int] = None
    fecha_corte: date
    porcentaje_fisico: Decimal
    porcentaje_financiero_real: Decimal


class DashboardObraItem(SQLModel):
    """Indicadores por obra para distinguir avances programados, reales, autorizados y pagados."""
    id_obra: int
    nombre_obra: str
    estado_general: str
    presupuesto_total: Decimal
    monto_contrato: Decimal
    fecha_inicio: date
    fecha_fin: date
    avance_fisico_programado_pct: Decimal
    avance_fisico_real_pct: Decimal
    avance_financiero_autorizado_pct: Decimal
    avance_financiero_pagado_pct: Decimal
    avance_financiero_real_pct: Decimal
    cumple_candado_fisico_financiero: bool
    alertas_plazo_revision: List[str] = []


class ActividadCriticaItem(SQLModel):
    """Datos de seguimiento de un concepto frente a sus volúmenes y fechas programadas."""
    id_obra_concepto: int
    clave_concepto: str
    descripcion: str
    fecha_inicio_programada: Optional[date] = None
    fecha_fin_programada: Optional[date] = None
    cantidad_presupuestada: Decimal
    cantidad_aprobada: Decimal
    porcentaje_ejecutado: Decimal
    vencida_con_atraso: bool
    dias_atraso: int


class AlertaInternaPublic(SQLModel):
    """Notificación operativa calculada para el usuario, con severidad y referencia de origen."""
    tipo: str
    severidad: Literal["AMARILLA", "ROJA"]
    id_obra: int
    nombre_obra: str
    mensaje: str
    referencia_id: Optional[int] = None


CategoriaDocumento = Literal[
    "CONTRATO",
    "POLIZA",
    "FACTURA_PDF",
    "FACTURA_XML",
    "PRUEBA_CALIDAD",
    "DICTAMEN_APU",
    "EVIDENCIA",
    "DOCUMENTO_PREVIO",
]


class DocumentoObraPublic(SQLModel):
    """Elemento del expediente consolidado, identificado por categoría y enlace de descarga."""
    id_documento: int
    categoria: CategoriaDocumento
    nombre_archivo: str
    tipo_documento: str
    fecha_carga: Optional[datetime] = None
    usuario_registro: Optional[str] = None
    download_url: str


class TipoDocumentoPrevioPublic(SQLModel):
    """Tipo de documento del checklist previo, con bloque y carácter recomendado."""
    id_tipo_doc: int
    clave: str
    nombre: str
    bloque: Literal["PLANEACION", "CONTRATACION", "INICIO_OPERATIVO"]
    obligatorio_recomendado: bool
    activo: bool


class ObraDocumentoPrevioPublic(SQLModel):
    """Documento previo enriquecido con su clasificación, autor y enlace de descarga."""
    id_doc_previo: int
    id_obra: int
    id_tipo_doc: int
    clave_tipo_doc: str
    nombre_tipo_doc: str
    bloque: str
    obligatorio_recomendado: bool
    id_usuario_carga: int
    usuario_carga: Optional[str] = None
    nombre_original: str
    observaciones: Optional[str] = None
    fecha_carga: datetime
    activo: bool
    download_url: str


class ChecklistTipoDocumentoPrevioItem(SQLModel):
    """Estado de carga de un tipo documental dentro del checklist informativo de una obra."""
    id_tipo_doc: int
    clave: str
    nombre: str
    bloque: str
    obligatorio_recomendado: bool
    cargado: bool
    cantidad_archivos: int


class ChecklistDocumentosPreviosResumen(SQLModel):
    """Totales, porcentaje de completitud y faltantes del repositorio previo."""
    total_recomendados: int
    recomendados_cargados: int
    recomendados_faltantes: int
    porcentaje_completitud: Decimal
    tipos_faltantes: List[str] = Field(default_factory=list)
    detalle_checklist: List[ChecklistTipoDocumentoPrevioItem] = Field(default_factory=list)


class ObraDocumentosPreviosRespuesta(SQLModel):
    """Respuesta que reúne el checklist informativo y los documentos previos de una obra."""
    id_obra: int
    resumen_checklist: ChecklistDocumentosPreviosResumen
    documentos: List[ObraDocumentoPrevioPublic] = Field(default_factory=list)


class ReporteGerencialFinanciero(SQLModel):
    """Resumen financiero de obra con presupuesto, amortización, autorización, pagos y saldos."""
    id_obra: int
    nombre_obra: str
    numero_contrato: Optional[str] = None
    contratista: Optional[str] = None
    presupuesto_total_contratado: Decimal
    monto_bruto_estimado: Decimal
    amortizacion_anticipo_descontada: Decimal
    monto_neto_autorizado: Decimal
    monto_efectivamente_liquidado: Decimal
    saldo_pendiente_por_ejercer: Decimal
    avance_fisico_real_pct: Decimal
    avance_financiero_real_pct: Decimal
    fecha_generacion: date


class FiniquitoSolicitud(SQLModel):
    """Confirmación de identidad y observaciones para solicitar el finiquito firmado del Residente."""
    correo_confirmacion: str
    password_confirmacion: str = Field(min_length=1)
    observaciones_finiquito: Optional[str] = None


class ActaFiniquitoResumen(SQLModel):
    """Resultado del finiquito: estados finales, desglose de montos y sello del Residente."""
    id_obra: int
    nombre_obra: str
    numero_contrato: str
    estado_obra: str
    estado_contrato: str
    monto_original_contratado: Decimal
    monto_ejercido_ordinario: Decimal
    monto_ejercido_adicionales: Decimal
    monto_ejercido_extraordinarios: Decimal
    monto_total_ejercido: Decimal
    total_anticipo_amortizado: Decimal
    saldo_final_liquidado: Decimal
    sello_digital_residente: str
