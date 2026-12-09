"""Vigencia compartida de asignaciones: intervalo [inicio, fin), con fin opcional.

La fecha de corte es el primer día sin autorización. Así, una desvinculación con
corte hoy revoca el acceso inmediatamente y coincide con un relevo que inicia hoy.
Las filas históricas se conservan; no se requiere modificar el esquema de datos.
"""

from datetime import date
from typing import Optional

from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import and_, col, or_

from app.models_base import ObrasAsignaciones


def asignacion_esta_vigente(
    asignacion: ObrasAsignaciones, hoy: Optional[date] = None
) -> bool:
    """Evalúa vigencia temporal; la autenticación comprueba además usuario activo."""
    corte = hoy or date.today()
    return asignacion.fecha_inicio_asignacion <= corte and (
        asignacion.fecha_fin_asignacion is None
        or corte < asignacion.fecha_fin_asignacion
    )


def filtro_asignacion_vigente(hoy: Optional[date] = None) -> ColumnElement[bool]:
    """Expresa en SQL la misma política usada por autorización y presentaciones."""
    corte = hoy or date.today()
    return and_(
        col(ObrasAsignaciones.fecha_inicio_asignacion) <= corte,
        or_(
            col(ObrasAsignaciones.fecha_fin_asignacion).is_(None),
            col(ObrasAsignaciones.fecha_fin_asignacion) > corte,
        ),
    )
