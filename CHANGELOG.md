# Registro de cambios

## 0.4.0 — Bloque 03, análisis multimodal

- Se integró `google-genai==3.9.0` y se añadieron diagnósticos offline y sondas remotas opcionales. El catálogo oficial documenta `gemini-3.8-flash` para fotos y video estructurados y confirma `gemini-4-live` para sesiones Live. Los scripts remotos requieren configuración y autorización de cuota.
- Se implementaron carga multipart acotada, normalización de fotos sin EXIF, video MP4 silencioso en memoria, base de conocimiento oficial, cuatro clasificaciones, deduplicación, persistencia atómica y resumen. El servidor solo envía sus propias muestras sintéticas. `GEMINI_PRIVATE_MEDIA_ALLOWED` debe quedar en `false`.
- Con Python 3.14.3 y Pytest 9.0.3 se obtuvieron 120 pruebas aprobadas y 1 omitida por falta de emulador, sin advertencias. Se verificaron decodificación y recodificación con Pillow y PyAV, serialización del SDK sobre transporte simulado, revocación, exclusión concurrente, validación de salidas y ausencia de persistencia parcial. `pip check` y ambos diagnósticos offline pasaron.
- Con Gemini y Firebase deshabilitados, Uvicorn respondió HTTP 200 en `/`, `/health`, `/ready`, `/docs` y `/openapi.json`. Las rutas privadas comprobadas devolvieron 401 sin token. La sonda indicó Firestore deshabilitado.
- Quedan pendientes Firebase real, emulador de Firestore, disponibilidad de la clave en el proyecto, generación real de fotos y video, sesión Live y revisión de privacidad para multimedia privada. La sesión local carecía de `.env` y el diagnóstico informó ausencia de clave. No se realizaron peticiones a Gemini ni cambios externos.

## 0.3.0 — Bloque 02, autenticación y gestión de inspecciones

- Se incorporaron 23 operaciones protegidas por Firebase ID Tokens para perfiles, viviendas, ambientes, ubicación opcional, consentimientos e inspecciones. La verificación de sesión comprueba revocación y cuenta deshabilitada en cada petición. El backend reutiliza Firebase Admin y el cliente asíncrono de Firestore del `lifespan`.
- Se añadieron transacciones para creación idempotente de perfiles, operaciones dependientes de propiedad y consentimiento, y transiciones de inspecciones. Archivar una vivienda retira su ubicación. Revocar GPS borra las ubicaciones de la cuenta y una autorización nueva de multimedia requiere crear una inspección nueva. La supresión definitiva de los registros archivados y los procesadores multimedia quedan pendientes.
- Se verificaron las importaciones de Firebase Admin SDK 7.8.0 y Google Cloud Firestore 2.34.2 instalados. Pruebas locales con Python 3.14.3 y Pytest 9.0.3 dieron 78 aprobadas, 1 omitida por falta de emulador configurado y el aviso heredado de TestClient. `pip check` no encontró conflictos. Las pruebas comprobaron los módulos con dobles de Auth y persistencia, y armaron una consulta y una transacción con el SDK real sin operaciones de red.
- Uvicorn en loopback con Firebase deshabilitado devolvió 200 en `/`, `/health`, `/ready`, `/docs` y `/openapi.json`, y 401 sin token en perfiles, viviendas e inspecciones. `/ready` indicó `firestore: disabled`.
- La sesión carecía de `.env`, ruta ADC explícita y archivo estándar de ADC local. Quedan pendientes la sonda real, el flujo de Auth con tokens emitidos por Firebase, la integración con emulador operativo y la comprobación de las reglas e índices efectivos. El entorno aislado falló al iniciar PowerShell. Se ejecutaron los comandos locales con autorizaciones puntuales.
- El desarrollo y la revisión continúan en el único repositorio con Git y GitHub. Las referencias a copias de etapas anteriores en este registro describen hechos históricos.

## Parte 02.1 — Consolidación del backend

- Se verificó que los 34 archivos de `Rikuy_Backend_v02.zip` coincidían con la copia de la Parte 02. Se respaldaron los archivos afectados y se incorporaron 11 actualizaciones y una guía nueva en `D:\RIKUY\backend`. Se conservó la `.venv` original. La copia anterior queda reservada hasta que se autorice su eliminación.
- En el directorio activo, Python 3.14.3 ejecutó 47 pruebas con éxito, incluidas 13 de regresión. La integración con emulador se omitió y Starlette mantuvo la advertencia de TestClient con HTTPX. `pip check` pasó con los paquetes instalados.
- PyPI y su servidor de archivos resolvieron por DNS. La conexión TCP desde esta sesión devolvió `WinError 10013` antes de negociar TLS. Las versiones fijadas están publicadas para la versión de Python en uso. Su instalación e importación real siguen pendientes.
- En ese momento quedaron pendientes la validación de Firestore y la preparación del paquete `Rikuy_Backend_v02_1.zip`. Las reglas restrictivas quedaron en el archivo local de referencia.

## 0.2.0 — Parte 02, Firebase y Cloud Firestore

- Se agregó configuración de Firebase Admin y un cliente asíncrono de Firestore administrado por el `lifespan`. Se contemplan modo deshabilitado, ADC, credenciales locales autorizadas y emulador con proyecto de demostración.
- `/health` conserva la salud del proceso y refleja la versión 0.2.0. `/ready` expone disponibilidad de Firestore mediante una lectura acotada, con caché breve y contratos OpenAPI para HTTP 200 y 503.
- Se incluyeron reglas de denegación para clientes directos, configuración de Firestore Emulator, prueba de integración optativa y guía manual. Las colecciones de negocio, los cambios en proyectos reales y Firebase Authentication corresponden a trabajos autorizados por separado.
- En Windows con Python 3.14.3, la suite de la copia de trabajo recolectó 48 casos. Aprobó 47, incluidas las 13 pruebas previas, y omitió una integración. Uvicorn devolvió HTTP 200 en `/`, `/health`, `/ready`, `/docs` y `/openapi.json` con Firebase deshabilitado. `pip check` fue satisfactorio para los paquetes instalados.
- Se fijaron `firebase-admin==7.8.0` y `google-cloud-firestore==2.34.2`. La conexión al índice de paquetes se rechazó con `WinError 10013`, por lo que la instalación y las importaciones reales quedan pendientes. Se revisaron las versiones y la API en las fuentes oficiales. La CLI de Firebase y el JAR del emulador estaban ausentes, y el Java disponible era 8. Queda pendiente el nivel de integración con el SDK y el emulador o un proyecto autorizado.
- Starlette 1.6.0 emite el aviso heredado cuando TestClient usa HTTPX 0.28.1. Se conserva como deuda técnica hasta poder probar la sustitución del cliente de pruebas con sus dependencias.
- Windows denegó la escritura directa en `D:\RIKUY\backend`. Los cambios finales de esta ejecución se verificaron en una copia de trabajo y se empaquetaron en `Rikuy_Backend_v02.zip` para su aplicación cuando se restablezca el acceso.

## Parte 01.1 — Privacidad, seguridad y uso responsable de IA

- Se actualizaron `AGENTS.md`, `README.md`, `docs/ARCHITECTURE.md` y `docs/ROADMAP.md`. Se incorporaron `docs/PRIVACY.md`, `docs/RESPONSIBLE_AI.md` y `docs/SECURITY.md`.
- Se retiró el almacenamiento de evidencias del diseño. Las futuras inspecciones conservarán únicamente reportes estructurados y las correcciones partirán del hallazgo previo. Se documentaron el uso temporal de multimedia, los requisitos del proveedor externo y los criterios de aceptación de privacidad y seguridad.
- Se ejecutó la suite existente en Windows con Python 3.14.3. Pasaron las 13 pruebas. `pip check` confirmó la consistencia de las dependencias. TestClient conservó el aviso de deprecación de HTTPX.
- La versión HTTP sigue siendo 0.1.0. Las integraciones, los controles de las próximas etapas y la validación legal quedan pendientes.

## 0.1.0 — Parte 01

- Se incorporaron `app/main.py`, `app/__main__.py`, `app/core/config.py`, `app/api/health.py` y los inicializadores de los paquetes.
- Se agregaron `.env.example`, `.gitignore`, `requirements.txt`, `requirements-dev.txt` y `pytest.ini`. El inicio local aplica el host y el puerto configurados.
- Se publicaron los contratos locales de `GET /` y `GET /health`, junto con `/docs`, `/redoc` y `/openapi.json`. CORS permite los dos orígenes de desarrollo configurados.
- Se añadieron `tests/test_health.py` e instrucciones para el equipo en `README.md`, `AGENTS.md`, `docs/ARCHITECTURE.md` y `docs/ROADMAP.md`.
- En Windows con Python 3.14.3 se ejecutaron 13 pruebas y se aprobaron las 13. `pip check` no detectó incompatibilidades. Starlette emitió un aviso de deprecación para HTTPX en TestClient.
- Con Uvicorn se verificaron las cinco rutas HTTP, la selección de un puerto mediante `API_PORT` y el preflight de CORS desde un origen permitido y uno ajeno. Se comprobó por HTTP el HTML que inicializa Swagger y ReDoc.
- La versión entrega la base HTTP. Firestore, autenticación, inspecciones, Gemini, WebSockets y procesamiento de datos corresponden a las próximas partes.
