# Registro de cambios

## Parte 02.1 — Consolidación del backend

- Se verificó que los 34 archivos de `Rikuy_Backend_v02.zip` coincidían con la copia de la Parte 02. Se respaldaron los archivos afectados y se incorporaron 11 actualizaciones y una guía nueva en `D:\RIKUY\backend`. Se conservó la `.venv` original. La copia anterior queda reservada hasta que se autorice su eliminación.
- En el directorio activo, Python 3.14.3 ejecutó 47 pruebas con éxito, incluidas 13 de regresión. La integración con emulador se omitió y Starlette mantuvo la advertencia de TestClient con HTTPX. `pip check` pasó con los paquetes instalados.
- PyPI y su servidor de archivos resolvieron por DNS. La conexión TCP desde esta sesión devolvió `WinError 10013` antes de negociar TLS. Las versiones fijadas están publicadas para la versión de Python en uso. Su instalación e importación real siguen pendientes.
- La validación de Firestore queda pendiente de un emulador operativo o un proyecto de desarrollo autorizado. Las reglas restrictivas están en el archivo local de referencia. La generación de `Rikuy_Backend_v02_1.zip` queda condicionada a la validación de esta etapa.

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
