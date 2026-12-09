"""Regresiones de autorización, transacciones y validación de obras y core."""

import os
import tempfile
import unittest
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SECRET_KEY", "test-secret-key-regresion-ads-minimo-32-chars")

from tests import test_auditoria_v5 as auditoria
from tests.fixtures_archivos import imagen_prueba, pdf_prueba
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlmodel import select
from starlette.datastructures import UploadFile

from app.core.asignaciones import asignacion_esta_vigente, filtro_asignacion_vigente
from app.core.storage import guardar_archivo_local, guardar_lote_archivos_locales
from app.main import app
from app.models_base import (
    AuditoriaLogs, CatTipoDocumentoPrevio, CatUnidadesMedida,
    ObrasAsignaciones, ObraDocumentosPrevios,
)


class TestAlmacenamientoContenido(unittest.TestCase):
    """Verifica archivos reales y que los rechazos no dejen residuos."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"UPLOADS_DIR": self.tmp.name})
        self.env.start()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.env.stop)

    def archivo(self, nombre, contenido):
        archivo = UploadFile(filename=nombre, file=BytesIO(contenido))
        self.addCleanup(archivo.file.close)
        return archivo

    def test_pdf_e_imagenes_reales_se_conservan(self):
        for nombre, contenido in [
            ("real.pdf", pdf_prueba()), ("real.jpg", imagen_prueba()),
            ("real.png", imagen_prueba("PNG")),
        ]:
            with self.subTest(nombre=nombre):
                ruta, _ = guardar_archivo_local(
                    self.archivo(nombre, contenido), "pruebas", {Path(nombre).suffix}
                )
                self.assertEqual((Path(self.tmp.name) / ruta).read_bytes(), contenido)

    def test_contenidos_falsos_y_extension_incompatible_se_rechazan(self):
        for nombre, contenido in [
            ("falso.pdf", b"texto"), ("truncado.pdf", b"%PDF-1.4 incompleto"),
            ("falso.jpg", b"texto"), ("incompatible.png", imagen_prueba()),
            ("falso.xlsx", b"PK\x03\x04incompleto"),
            ("mal.xml", b"<sin_cierre>"),
            ("entidades.xml", b'<!DOCTYPE x [<!ENTITY a "texto">]><x>&a;</x>'),
        ]:
            with self.subTest(nombre=nombre), self.assertRaises(HTTPException) as ctx:
                guardar_archivo_local(self.archivo(nombre, contenido), "pruebas", {Path(nombre).suffix})
            self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(list(Path(self.tmp.name).rglob("*")), [])

    def test_xml_valido_se_acepta(self):
        contenido = b'<?xml version="1.0"?><comprobante/>'
        ruta, _ = guardar_archivo_local(self.archivo("cfdi.xml", contenido), "xml", {".xml"})
        self.assertEqual((Path(self.tmp.name) / ruta).read_bytes(), contenido)

    def test_lote_revierte_archivos_si_falla_el_segundo(self):
        with self.assertRaises(HTTPException):
            guardar_lote_archivos_locales(
                [self.archivo("real.pdf", pdf_prueba()), self.archivo("falso.pdf", b"texto")],
                "lote", {".pdf"},
            )
        self.assertEqual([p for p in Path(self.tmp.name).rglob("*") if p.is_file()], [])

    def test_vacio_y_tope_de_tamano_no_escriben_archivos(self):
        for contenido in (b"", b"x" * (1024 * 1024 + 1)):
            with self.assertRaises(HTTPException) as ctx:
                guardar_archivo_local(self.archivo("limite.pdf", contenido), "pruebas", {".pdf"}, max_mb=1)
            self.assertEqual(ctx.exception.status_code, 400)


class TestRegresionesObrasCore(unittest.TestCase):
    """Cada prueba utiliza una BD en memoria y archivos temporales independientes."""

    def setUp(self):
        self.fixture = auditoria.TestAuditoriaV5()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.f = self.fixture
        self.obra, self.contrato = self.f._crear_obra_operativa_base()
        self.oid = self.obra.id_obra
        self.admin = auditoria._auth_header(self.f.admin)
        self.client = TestClient(app, raise_server_exceptions=False)
        self.addCleanup(self.client.close)

    def test_desvinculacion_revoca_detalle_y_listado_inmediatamente(self):
        supervisor = auditoria._auth_header(self.f.supervisor)
        asig = self.f.session.exec(select(ObrasAsignaciones).where(
            ObrasAsignaciones.id_obra == self.oid,
            ObrasAsignaciones.id_usuario == self.f.supervisor.id_usuario,
        )).first()
        url = f"/api/v1/obras-contratos/obras/{self.oid}"
        self.assertEqual(self.client.get(url, headers=supervisor).status_code, 200)
        r = self.client.patch(f"/api/v1/usuarios-accesos/asignaciones/{asig.id_asignacion}/desvincular", headers=self.admin)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.client.get(url, headers=supervisor).status_code, 403)
        listado = self.client.get("/api/v1/obras-contratos/obras", headers=supervisor)
        self.assertNotIn(self.oid, [o["id_obra"] for o in listado.json()])

    def test_vigencia_sql_y_python_coinciden_en_los_limites(self):
        hoy = date.today()
        filas = []
        for inicio, fin in [(hoy, None), (hoy, hoy), (hoy + timedelta(days=1), None),
                            (hoy - timedelta(days=1), hoy + timedelta(days=1))]:
            fila = ObrasAsignaciones(id_obra=self.oid, id_usuario=self.f.supervisor.id_usuario,
                fecha_inicio_asignacion=inicio, fecha_fin_asignacion=fin)
            self.f.session.add(fila)
            filas.append(fila)
        self.f.session.flush()
        ids_sql = {a.id_asignacion for a in self.f.session.exec(select(ObrasAsignaciones).where(filtro_asignacion_vigente(hoy))).all()}
        for fila in filas:
            self.assertEqual(asignacion_esta_vigente(fila, hoy), fila.id_asignacion in ids_sql)
        self.assertEqual([asignacion_esta_vigente(a, hoy) for a in filas], [True, False, False, True])

    def crear_concepto(self, inicio, fin):
        unidad = self.f.session.exec(select(CatUnidadesMedida)).first()
        return self.client.post(f"/api/v1/obras-contratos/obras/{self.oid}/catalogo", headers=self.admin,
            json=[{"id_unidad": unidad.id_unidad, "clave_concepto": "REG-01", "descripcion": "Concepto de regresión",
                   "cantidad_presupuestada": "1", "precio_unitario": "1",
                   "fecha_inicio_programada": inicio.isoformat() if inicio else None,
                   "fecha_fin_programada": fin.isoformat() if fin else None}])

    def test_alta_rechaza_fechas_fuera_del_contrato_e_invertidas(self):
        for inicio, fin in [
            (self.obra.fecha_fin + timedelta(days=1), self.obra.fecha_fin + timedelta(days=2)),
            (self.obra.fecha_inicio - timedelta(days=1), None),
            (self.obra.fecha_fin, self.obra.fecha_inicio),
        ]:
            with self.subTest(inicio=inicio, fin=fin):
                r = self.crear_concepto(inicio, fin)
                self.assertEqual(r.status_code, 400, r.text)

    def test_edicion_valida_intervalo_completo_y_conserva_datos_al_rechazar(self):
        r = self.crear_concepto(self.obra.fecha_inicio, self.obra.fecha_fin)
        self.assertEqual(r.status_code, 201, r.text)
        concepto = r.json()[0]
        r = self.client.patch(f"/api/v1/obras-contratos/conceptos/{concepto['id_obra_concepto']}", headers=self.admin,
            json={"fecha_fin_programada": (self.obra.fecha_fin + timedelta(days=1)).isoformat()})
        self.assertEqual(r.status_code, 400, r.text)
        listado = self.client.get(f"/api/v1/obras-contratos/obras/{self.oid}/conceptos", headers=self.admin).json()
        self.assertEqual(listado[0]["fecha_fin_programada"], self.obra.fecha_fin.isoformat())

    def subir_documento(self):
        tipo = self.f.session.exec(select(CatTipoDocumentoPrevio)).first()
        return self.client.post(f"/api/v1/obras-contratos/obras/{self.oid}/documentos-previos/upload", headers=self.admin,
            data={"id_tipo_doc": str(tipo.id_tipo_doc)}, files={"archivo": ("real.pdf", pdf_prueba(), "application/pdf")})

    def test_fallo_de_auditoria_revierte_registro_y_archivo(self):
        with patch("app.modules.obras_contratos.documento_service.AuditoriaService.registrar_evento", side_effect=RuntimeError("Fallo simulado")):
            r = self.subir_documento()
        self.assertEqual(r.status_code, 500)
        self.assertEqual(list(self.f.session.exec(select(ObraDocumentosPrevios)).all()), [])
        self.assertEqual(list(self.f.tmp_uploads.glob("obra_*/previos/*")), [])

    def test_fallo_de_commit_revierte_auditoria_registro_y_archivo(self):
        logs_antes = len(self.f.session.exec(select(AuditoriaLogs)).all())
        with patch.object(self.f.session, "commit", side_effect=RuntimeError("Commit fallido")):
            r = self.subir_documento()
        self.assertEqual(r.status_code, 500)
        self.assertEqual(list(self.f.session.exec(select(ObraDocumentosPrevios)).all()), [])
        self.assertEqual(len(self.f.session.exec(select(AuditoriaLogs)).all()), logs_antes)
        self.assertEqual(list(self.f.tmp_uploads.glob("obra_*/previos/*")), [])

    def test_upload_exitoso_conserva_registro_archivo_y_auditoria(self):
        logs_antes = len(self.f.session.exec(select(AuditoriaLogs)).all())
        r = self.subir_documento()
        self.assertEqual(r.status_code, 201, r.text)
        docs = self.f.session.exec(select(ObraDocumentosPrevios)).all()
        self.assertEqual(len(docs), 1)
        self.assertEqual((self.f.tmp_uploads / docs[0].ruta_archivo).read_bytes(), pdf_prueba())
        self.assertEqual(len(self.f.session.exec(select(AuditoriaLogs)).all()), logs_antes + 1)

    def test_patch_null_es_422_y_omision_conserva_campos(self):
        url = f"/api/v1/obras-contratos/obras/{self.oid}"
        for campo in ("fecha_inicio", "fecha_fin", "nombre_obra", "presupuesto_total"):
            with self.subTest(campo=campo):
                r = self.client.patch(url, headers=self.admin, json={campo: None})
                self.assertEqual(r.status_code, 422, r.text)
                self.assertIsInstance(r.json()["detail"], list)
        r = self.client.patch(url, headers=self.admin, json={})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["fecha_fin"], self.obra.fecha_fin.isoformat())

    def test_openapi_documenta_detail_como_lista_para_422(self):
        esquema = app.openapi()
        campo = esquema["components"]["schemas"]["ValidationErrorResponse"]["properties"]["detail"]
        self.assertEqual(campo["type"], "array")


if __name__ == "__main__":
    unittest.main()
