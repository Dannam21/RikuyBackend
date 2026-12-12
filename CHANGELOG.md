# Registro de cambios

## 0.5.0 — Comunidad Rikuy

### Rutas nuevas (todas privadas)

| Ruta | Éxito | Errores propios |
| --- | --- | --- |
| `GET /api/community/posts` | 200 página de `Post` | 422 `invalid_ubigeo` |
| `POST /api/community/posts` | 201 `Post` (`published` o `pending`) | 404 `profile_not_found`, 422 `content_not_allowed`, 429 `rate_limited` |
| `POST /api/community/posts/{id}/like` | 200 `{likes, liked}` | 404 `post_not_found` |
| `DELETE /api/community/posts/{id}` | 204 | 403 `not_author`, 404 `post_not_found` |
| `GET`/`POST /api/community/posts/{id}/comments` | 200 / 201 `Comment` | 404 `post_not_found`, 422 `content_not_allowed`, 429 `rate_limited` |
| `DELETE /api/community/comments/{id}` | 204 | 403 `not_author`, 404 `comment_not_found` |
| `GET /api/community/notices?ubigeo=` | 200 `Notice[]` | 422 `invalid_ubigeo` |
| `POST /api/community/notices` | 201 `Notice` | 403 `forbidden_role`/`forbidden_district` |
| `GET /api/community/stats` | 200 cifras (por distrito, < 5 = `null`) | 422 `invalid_ubigeo` |
| `POST /api/community/impact` | 204 | 422 `invalid_request` |
| `POST /api/community/join`, `GET /api/community/me` | 200 `Membership` | 404 `profile_not_found` |
| `GET /api/community/moderation` | 200 cola de pendientes | 403 `forbidden_role`/`forbidden_district` |
| `POST /api/community/moderation/{post\|comment}/{id}` | 204 | 403, 404 `item_not_found` |

### Qué se implementó

- Moderación en tres capas: reglas fijas, Gemma (`COMMUNITY_MODERATION_ENABLED`, `COMMUNITY_MODERATION_MODEL=gemma-4-26b-a4b-it`) que ignora las partes de razonamiento (`thought`), y revisión de autoridades por distrito.
- Rol nuevo `municipal` en `UserProfile`, con `municipal_ubigeo` en el documento del perfil (se asigna a mano en Firestore).
- Cifras agregadas en `community_stats/{ubigeo|global}`, actualizadas en transacción; supresión de celdas pequeñas (< 5) por distrito.
- Índices nuevos en `firestore.indexes.json` para publicaciones, comentarios y avisos.

### Pruebas

`tests/test_community.py`: 16 pruebas (crear y listar sin datos privados, like que alterna, solo el autor borra, 5 casos de rechazo, `health_note` en revisión, Gemma no útil o sin respuesta → revisión, cola y revisión por distrito, comentarios moderados, avisos solo con rol municipal de su distrito, supresión < 5, límite diario, parseo del veredicto). Suite completa: 154 aprobadas, 1 omitida (emulador de Firestore).

## 0.4.0 — Bloques 03 y 04, cierre de 03A y pendientes del Bloque 02

### Rutas nuevas y códigos de error

| Ruta | Éxito | Errores propios |
| --- | --- | --- |
| `POST /api/inspections/{id}/analyze` | 200 `AnalysisResponse` | 403 `consent_required`/`consent_changed`, 404 `inspection_not_found`, 409 `invalid_inspection_transition`/`invalid_inspection_mode`, 413 `image_too_large`, 415 `unsupported_media`, 502 `analysis_failed`, 503 `media_processing_disabled` |
| `POST /api/inspections/{id}/verify` | 200 `VerificationResponse` | Los mismos que `analyze` |
| `POST /api/inspections/{id}/complete` | 200 `Inspection` en `completed` | 404 `inspection_not_found`, 409 `invalid_inspection_transition`, 422 `invalid_request` |
| `POST /api/live/session` | 200 `{token, model, expires_at}` | 403 `consent_required`/`consent_changed`, 404 `inspection_not_found`, 409 `invalid_inspection_transition`/`invalid_inspection_mode`, 503 `live_unavailable` |
| `GET /api/dengue/districts?query=` | 200 hasta 20 distritos | 401, 422 `invalid_request` |
| `POST`/`PATCH /api/homes` con `ubigeo` | `district_code` y `district_status` | 422 `invalid_ubigeo` |
| Cualquier `/api` | — | 413 `payload_too_large` si `Content-Length` supera 1 MiB (fuera de `analyze`/`verify`) |

Las rutas de Bloque 02 que consume el frontend mantienen sus contratos. `Home` agrega `district_status` y `Inspection` agrega `result` y `latest_report`; en documentos antiguos valen `"unresolved"`, `null` y `null`.

### Qué se implementó

- **Análisis de fotos (Bloque 03).** El orden de los controles es:
  1. Propiedad, estado, modo y mismo otorgamiento de `image_analysis`.
  2. Habilitación del proveedor.
  3. Base64 y límite de bytes.
  4. Formato real con Pillow, que debe coincidir con `mime_type`.
  5. Reencodado a JPEG sin EXIF ni ICC, con 1600 px como máximo y siempre en memoria.
  6. Gemini (`GEMINI_MODEL_IMAGE`) con `response_json_schema`.
  7. Validación con Pydantic y filtro de seguridad: medicamentos, dosis, diagnóstico, enlaces y afirmaciones de haber visto larvas o zancudos.
  8. Hasta `GEMINI_MAX_RETRIES` reintentos.
  9. Persistencia transaccional que repite los controles y guarda solo el reporte estructurado en `inspections/{id}/reports/{report_id}`, además de `latest_report` y `findings_count`.

  Con más de 6 hallazgos, el backend recorta tras ordenar por riesgo. La concurrencia está acotada por `GEMINI_MAX_CONCURRENT_REQUESTS`.
- **Bloqueo de multimedia privada.** Con `GEMINI_PRIVATE_MEDIA_ALLOWED=false` y sin modo demo, la respuesta es 503 `media_processing_disabled`. El modo demo devuelve resultados de ejemplo sin proveedor, con `"model": "demo"` y `"ai_generated": false`, y sí los persiste.
- **Verificación.** Ambas fotos van en una sola llamada temporal, con los hallazgos previos como contexto. Si la foto de después tiene algún hallazgo, `corrected` pasa a `needs_review`.
- **Completar inspecciones (Bloque 02).** La transición `in_progress → completed` es transaccional, con `completed_at` y `result` explícito o derivado de `findings_count`.
- **Gemini Live (Bloque 04).** Se usa `client.aio.auth_tokens.create` de `google-genai` 3.9.0 con API `v1beta`, según la guía de tokens efímeros que hoy redirige a aistudio.google.com/docs/live-api/ephemeral-tokens. La configuración es:
  - `uses: 1`, vencimiento a 15 minutos y `new_session_expire_time` de 1 minuto.
  - `live_connect_constraints` con `GEMINI_LIVE_MODEL`, `response_modalities: ["AUDIO"]`, `output_audio_transcription`, la instrucción de Rikuy y la herramienta `reportar_criadero`.
  - `lock_additional_fields: []` y sin `session_resumption`.

  Los tipos del SDK validaron esa configuración. El token no se registra y la clave no sale del backend.
- **Distrito de la vivienda y buscador.** `ubigeo` se valida contra los 662 distritos del dataset. El buscador es privado, como el resto de `/api`.
- **Emulador de Auth.** `FIREBASE_AUTH_EMULATOR_HOST` solo se admite en `development` o `test`, con host loopback y emulador de Firestore. Únicamente en ese caso se aceptan tokens sin firma (`xxx.yyy.`). En `production` la configuración se rechaza y los tokens sin firma reciben 401.
- **Límite de cuerpo por `Content-Length`.** Se verifica antes de leer: para `analyze` y `verify` es el total de imágenes en Base64 más 64 KiB.
- **Versión y dependencias.** `APP_VERSION` es `0.4.0` y `/health` lo refleja. Nuevas dependencias de ejecución: `google-genai==3.9.0` y `pillow==13.0.0`, con sus transitivas fijadas (`httpx2`, `httpcore2`, `truststore`, `websockets`, `tenacity`, `distro`, `sniffio`). Una instalación limpia en un entorno nuevo pasó `pip check`.

### Pruebas ejecutadas

- **Suite:** en macOS con Python 3.14.2 y Pytest 9.0.3, **138 aprobadas y 1 omitida** (integración con emulador de Firestore, sin `RIKUY_TEST_FIRESTORE_EMULATOR_HOST`). `pip check` no encontró conflictos. El aviso de deprecación de TestClient ya no aparece con `httpx2` instalado.
- **`tests/test_block03_04.py` (32 casos):** usa dobles de Gemini y del SDK, nunca el proveedor real. Cubre:
  - Orden por riesgo, recorte, persistencia sin Base64 ni imagen, eliminación de EXIF y GPS sintéticos.
  - Respuestas 415 y 413, reintentos, 502, filtro de seguridad, modo demo y 503.
  - Acceso cruzado 404, modo incorrecto 409, `consent_required` y `consent_changed`.
  - Logs sin multimedia ni token, verificación con dos imágenes, `complete`, configuración del token Live y errores del SDK ocultos.
  - `ubigeo`, buscador, emulador de Auth y límites de cuerpo.
- **Pruebas existentes actualizadas con justificación:** 30 operaciones en `/api` (antes 25), versión 0.4.0, campos de configuración nuevos, `complete` desde `created` con 409 en lugar de 404 (la ruta ahora existe), y la variable del emulador de Auth sin emulador de Firestore ahora invalida la configuración.

### Probado contra servicios reales

- **Firebase `rikuy-55955` con la cuenta de servicio del `.env`, solo lectura:**
  - `/ready` dio 503 en el primer sondeo en frío (la conexión gRPC superó el plazo de 5 s; el resultado negativo se guarda 2 s) y luego 200 `available`. Una lectura directa de `_rikuy_system/readiness` respondió que el documento no existe.
  - Las consultas de listado de `homes` y `inspections` con un UID inexistente respondieron sin error.
  - **Reglas efectivas:** coinciden con `firestore.rules` (todo denegado), con la versión publicada el 2026-12-12T16:00:58Z.
  - **Índices efectivos:** no hay índices compuestos desplegados y la exención de `private_locations.homes` no está aplicada (`usesAncestorConfig: true`). Las consultas actuales funcionan sin el índice compuesto. Desplegar `firestore.indexes.json` sigue pendiente y requiere autorización.
- **Uvicorn en el puerto 8001:** el 8000 lo ocupaba un servidor de una sesión anterior. Las rutas nuevas devolvieron 401 sin token y un token sin firma devolvió 401 sin emulador.

### No probado contra servicios reales

- **Gemini (análisis, verificación y token Live) y Gemma:** `GEMINI_API_KEY` y `GUIDANCE_MODEL_API_KEY` están vacías en `.env`. Encender Gemma da el error exacto: `ValidationError: GUIDANCE_MODEL_ENABLED requiere GUIDANCE_MODEL_API_KEY o GEMINI_API_KEY`. La orientación sigue en modo `extractive`. No hay mediciones de latencia ni de `model_status: "used"`.
- **Flujo completo con Firebase real (registro → … → `complete`):** no se ejecutó. Faltan la clave web (API key del SDK cliente) para obtener ID tokens, la clave de Gemini y las fotos preparadas por el equipo. No se crearon usuarios ni se escribieron datos en el proyecto real.

### Variables nuevas en `.env.example`

`FIREBASE_AUTH_EMULATOR_HOST`, `GEMINI_ENABLED`, `GEMINI_API_KEY`, `GEMINI_MODEL_IMAGE`, `GEMINI_MODEL_VIDEO`, `GEMINI_LIVE_MODEL`, `GEMINI_TIMEOUT_SECONDS`, `GEMINI_MAX_RETRIES`, `GEMINI_MAX_IMAGE_BYTES`, `GEMINI_MAX_IMAGES_PER_REQUEST`, `GEMINI_MAX_TOTAL_IMAGE_BYTES`, `GEMINI_MAX_VIDEO_BYTES`, `GEMINI_MAX_VIDEO_SECONDS`, `GEMINI_MAX_CONCURRENT_REQUESTS`, `GEMINI_PRIVATE_MEDIA_ALLOWED`, `GEMINI_DEMO_MODE` y, del Bloque 03A, `GUIDANCE_MODEL_*`. `GUIDANCE_MODEL_API_KEY` puede quedar vacía si existe `GEMINI_API_KEY`. `GEMINI_MODEL_VIDEO`, `GEMINI_MAX_VIDEO_*` y `GEMINI_MAX_IMAGES_PER_REQUEST` se validan, pero todavía no tienen uso.

### Pendientes

- Llamadas reales a Gemma y Gemini con clave: latencia, salida estructurada, token Live y conexión del navegador.
- Flujo completo con Firebase real.
- Despliegue de índices y de la exención de campo.
- Verificar los términos, la retención y la modalidad de pago antes de `GEMINI_PRIVATE_MEDIA_ALLOWED=true` con algo distinto de fotos preparadas por el equipo.
- Límite de frecuencia por usuario.
- Análisis de video.
- Publicador y URL del CSV y páginas de gob.pe (ver `knowledge/README.md`).
- Distritos sin casos en el dataset no se pueden asignar a una vivienda (`invalid_ubigeo`); hace falta un catálogo oficial completo de ubigeos.
- El frontend real es Vite + React. `AGENTS.md` y `docs/ARCHITECTURE.md` todavía dicen Next.js.

## Bloque 03A — Conocimiento oficial y orientación preventiva (integrado en 0.4.0)

- Se añadió `app/modules/guidance` con `POST /api/guidance/ask` y `GET /api/dengue/districts/{ubigeo}`, ambos protegidos por Firebase ID Token. El backend orquesta dos herramientas con contrato fijo: recuperación sobre la base curada y agregados distritales. Gemma solo redacta a partir de los fragmentos entregados y no recibe herramientas ni acceso a datos.
- `knowledge_base.json` contiene 14 extractos literales de la NTS N.° 211-MINSA/DGIESP-2024 sobre criaderos, protección personal, participación comunitaria y derivación. Se excluyeron definiciones de caso, manejo clínico, hidratación terapéutica, medicamentos y dosis. `scripts/verify_knowledge.py` confirmó el SHA-256 del PDF y la coincidencia literal de todas las líneas. Una alteración deliberada fue detectada.
- `scripts/build_dengue_stats.py` procesó el CSV de vigilancia (1 065 274 filas aceptadas, 0 rechazadas, 662 distritos, 2000-2025) y conservó solo conteos por año y las series semanales de 2023-2025. Edad, sexo, localidad y código de localidad se descartan al leer. El publicador y la URL del CSV quedan pendientes.
- Controles: las preguntas sobre síntomas, diagnóstico o medicamentos reciben una derivación fija con fuentes oficiales y sin llamar al modelo. Las preguntas sin cobertura tampoco llaman al modelo. Antes de enviar la pregunta se ocultan correos y números largos y se neutralizan delimitadores. La salida del modelo se rechaza si menciona dosis, medicamentos, diagnóstico o enlaces, o si supera el límite de longitud, y se usa la respuesta extractiva. Las fuentes citadas las determina el backend.
- `GUIDANCE_MODEL_ENABLED=false` por defecto. El adaptador usa la REST de Gemini API con el modelo `gemma-3-27b-it` configurable, clave en encabezado, plazo y concurrencia acotados. La llamada real al proveedor no se probó. Quedan pendientes la verificación de términos, la retención y la modalidad de pago antes de habilitarlo.
- `httpx` pasó a dependencia de ejecución y `pypdf==7.3.1` se agregó para la curación. En macOS con Python 3.14.2: 106 pruebas aprobadas, 1 omitida (emulador) y el aviso heredado de TestClient. `pip check` sin conflictos. Se actualizaron dos pruebas existentes por las 2 operaciones y los 5 campos de configuración nuevos. Uvicorn devolvió 401 sin token en las rutas nuevas.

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
