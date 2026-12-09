# Revisión de obras y core

Esta entrega corrige cinco fallos reproducidos en `app/core` y
`app/modules/obras_contratos`, añade pruebas de regresión y actualiza los comentarios
y la documentación de ejecución. La referencia de partida es
`b7c8f1d52b58e9d0b9f1e10476dfa4d1b493d1cf`.

## Comentarios

Se corrigen los nombres de funciones de almacenamiento y sembrado citados en sus
encabezados, el límite de lote de 60 a 150 MB y la descripción de bcrypt como hash.
Los helpers nuevos documentan sus reglas, resultados y efectos. La documentación
del JWT distingue expiración absoluta de renovación condicionada; el temporizador
de inactividad del navegador es otro control.

La revisión de comentarios también completa las descripciones de los auxiliares
de catálogo, almacenamiento, firma y reportes, así como de cada esquema de entrada
y salida. Los 18 archivos Python de obras y core, sus 47 clases y sus 133 funciones
o métodos cuentan con docstrings que explican su propósito. Esta cifra incluye las
descripciones que ya existían y las añadidas o corregidas durante la revisión.
Se verificó por AST que la ampliación final de comentarios no cambia la lógica.

## Fallos corregidos y pruebas

| Hallazgo | Comportamiento corregido | Evidencia en `test_revision_obras_core.py` |
| --- | --- | --- |
| Acceso después de desvincular | Corte exclusivo, compartido por autorización, listados y evaluación de vigencia | `test_desvinculacion_revoca_detalle_y_listado_inmediatamente`, `test_vigencia_sql_y_python_coinciden_en_los_limites` |
| Registro con archivo eliminado al fallar auditoría | Documento y auditoría se confirman juntos; el fallo revierte ambos y el router elimina el archivo | `test_fallo_de_auditoria_revierte_registro_y_archivo`, `test_fallo_de_commit_revierte_auditoria_registro_y_archivo`, `test_upload_exitoso_conserva_registro_archivo_y_auditoria` |
| Conceptos fuera del contrato | Alta, edición y extraordinarios validan orden y pertenencia de las fechas al plazo | `test_alta_rechaza_fechas_fuera_del_contrato_e_invertidas`, `test_edicion_valida_intervalo_completo_y_conserva_datos_al_rechazar` |
| Extensión válida con contenido falso | Validación de estructura antes de escribir, independiente del MIME enviado por el cliente | Cinco pruebas de `TestAlmacenamientoContenido` |
| `PATCH` con fecha nula devuelve 500 | Campos obligatorios aceptan omisión, pero `null` explícito produce 422 | `test_patch_null_es_422_y_omision_conserva_campos` |
| OpenAPI declara mal el cuerpo 422 | `detail` se documenta como una lista de errores de validación | `test_openapi_documenta_detail_como_lista_para_422` |

Las 35 pruebas anteriores se conservan. Sus archivos de prueba pasan a ser PDF e
imágenes reales: ya no bastan cabeceras o bytes ficticios para que una carga sea
válida. La suite nueva añade 14 métodos, incluyendo casos negativos y positivos.

## Política de asignaciones

La vigencia usa el intervalo **[fecha de inicio, fecha de corte)**. Una asignación
con fecha final igual a hoy ya no autoriza acceso hoy. Una asignación futura no
se presenta como activa. El mismo criterio se utiliza en los listados y las
consultas relacionadas de usuarios y estimaciones; por eso hay ajustes pequeños
en esos módulos, aunque el trabajo principal corresponde a obras y core.

No se modifica el esquema SQL. Antes de integrar, revisar asignaciones programadas
que se hubieran capturado suponiendo que la fecha final era el último día activo.
Esta política coincide con el criterio exclusivo que ya utilizaba la presentación
de asignaciones, y elimina la contradicción con la autorización inclusiva anterior.

## Transacciones y archivos

`AuditoriaService.registrar_evento(confirmar=False)` hace `flush` sin confirmar;
el servicio llamante controla el commit de la unidad completa. El comportamiento
predeterminado conserva compatibilidad con los demás llamantes.

El alta y la baja lógica de documentos previos y el alta de extraordinarios agrupan
el cambio y la auditoría. Las respuestas se construyen antes del commit para evitar
que un fallo al construirlas active la eliminación de un archivo ya referenciado
por una operación confirmada. Ante excepciones se revierte la sesión. El router
de carga conserva su limpieza compensatoria de archivos. `get_session` también
revierte cambios pendientes si una petición falla.

Esta entrega no convierte todos los servicios históricos a una sola unidad de
trabajo: quedan por revisar los commits independientes en otras operaciones.

## Validación documental

Se mantienen 25 MB por archivo, seis archivos y 150 MB por lote.

- PDF: cabecera, lectura estructural, al menos una página y sin cifrado.
- JPG y PNG: formato correspondiente a la extensión e integridad mediante Pillow.
- XML: documento bien formado; se rechazan DTD y entidades declaradas.
- XLSX en almacenamiento: contenedor ZIP con las entradas de libro; la importación
  de conceptos realiza adicionalmente su lectura con openpyxl.

La comprobación ocurre antes de escribir. Un error de lote elimina los archivos
que ya se hubieran guardado en esa solicitud. La validación no sustituye un
antivirus ni verifica la autenticidad fiscal de un CFDI. Los PDF cifrados y los
archivos dañados que antes se aceptaban por su extensión ahora se rechazan.

## Ejecución de pruebas

Consultar el README para instalar `requirements-dev.txt` y definir las variables
de prueba. Desde la raíz:

```bash
python -m compileall -q app tests
python -m coverage run --branch --source=app/core,app/modules/obras_contratos -m unittest discover -s tests -p 'test*.py' -v
python -m coverage report -m
```

La suite usa SQLite en memoria, directorios temporales y mocks HTTP del SAT.
`test_04b` se omite cuando el simulador no está dentro de la carpeta del backend.
El workflow de GitHub Actions ejecuta las comprobaciones en Python 3.12 y 3.14 y
conserva un artefacto XML de cobertura. El resultado local y las versiones usadas
se registran en `evidencia_obras_core.txt`; no implican validación en PostgreSQL.

## Pendientes para siguientes entregas

1. Integración con PostgreSQL: claves foráneas, restricciones y concurrencia real.
2. Importación Excel: hojas, encabezados, filas inválidas, duplicados y rollback.
3. Aislamiento del catálogo maestro compartido frente a la edición de otra obra.
4. Ampliar atomicidad a los demás servicios que confirman antes de auditar.
5. Pruebas del SAT contra el servicio independiente, además de sus mocks.
6. Medición de rendimiento, límites operativos y carga concurrente.
7. Registrar un conjunto de dependencias verificado por plataforma antes de desplegar.

Estos pendientes se mantienen separados de las correcciones comprobadas.
