# Contrato API para el frontend

Base local `http://127.0.0.1:8000`. Los orígenes permitidos por defecto son `http://localhost:3000` y `http://127.0.0.1:3000`. Configura `CORS_ORIGINS` como arreglo JSON de orígenes explícitos. La API admite `GET`, `POST`, `PATCH`, `PUT` y `DELETE` con `Authorization` y `Content-Type`. Los preflights `OPTIONS` los atiende FastAPI. Las respuestas privadas incluyen `Cache-Control: no-store`.

## Autenticación en Next.js

Inicializa el SDK cliente `firebase` con el objeto de configuración de la app web registrada en Firebase. Usa `createUserWithEmailAndPassword` para el registro o `signInWithEmailAndPassword` para iniciar sesión. Firebase gestiona las contraseñas. Cada petición privada envía el ID Token del usuario actual en `Authorization: Bearer <ID_TOKEN>`. Usa `getIdToken()` para obtenerlo. Si la sesión sigue vigente y el backend devuelve `token_expired`, prueba una sola renovación con `getIdToken(true)`. Ante `token_revoked`, solicita un nuevo inicio de sesión. [Configuración del proyecto y del proveedor](FIREBASE_SETUP.md#11-preparar-firebase-authentication) · [SDK web de Firebase](https://firebase.google.com/docs/auth/web/password-auth)

```typescript
import { getAuth } from "firebase/auth"

export async function rikuy(path: string, options: RequestInit = {}) {
  const user = getAuth().currentUser
  if (!user) throw new Error("Inicia sesión")
  const headers = new Headers(options.headers)
  headers.set("Authorization", "Bearer " + await user.getIdToken())
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json")
  }
  const response = await fetch("http://127.0.0.1:8000" + path, { ...options, headers })
  if (response.status === 204) return undefined
  const result = await response.json()
  if (!response.ok) throw new Error(result.detail?.code ?? "request_failed")
  return result
}
```

## Operaciones HTTP

Envía cuerpos en JSON. Los campos de entrada son los que figuran en esta tabla y sus contratos. Los identificadores de viviendas, ambientes e inspecciones tienen 32 caracteres hexadecimales en minúscula. Los timestamps devueltos son UTC y usan formato ISO 8601.

| Método y ruta | Entrada | Respuesta |
| --- | --- | --- |
| `GET /` | — | 200 con `name`, `version`, `description` y `docs` |
| `GET /health` | — | 200 con `status`, `service` y `version` |
| `GET /ready` | — | 200 con `status: "ready"` y `dependencies.firestore` en `"available"` o `"disabled"`. 503 con `"not_ready"` y `"unavailable"` |
| `GET /docs`, `GET /redoc` | — | 200 HTML |
| `GET /openapi.json` | — | 200 JSON OpenAPI |
| `GET /api/users/me` | — | 200 `UserProfile` |
| `POST /api/users/me/profile` | `{display_name}` | 200 `UserProfile`, devuelve el perfil existente al repetir |
| `PATCH /api/users/me/profile` | `{display_name}` | 200 `UserProfile` |
| `POST /api/homes` | `{name, housing_type, household_size?}` | 201 `Home` |
| `GET /api/homes` | `limit?`, `cursor?` | 200 página de `Home` activas propias |
| `GET /api/homes/{home_id}` | — | 200 `Home` |
| `PATCH /api/homes/{home_id}` | Uno o más campos de creación | 200 `Home` |
| `DELETE /api/homes/{home_id}` | — | 204, archiva la vivienda y borra su ubicación |
| `POST /api/homes/{home_id}/rooms` | `{name, room_type}` | 201 `Room` |
| `GET /api/homes/{home_id}/rooms` | `limit?`, `cursor?` | 200 página de `Room` activas de esa vivienda |
| `GET /api/homes/{home_id}/rooms/{room_id}` | — | 200 `Room` |
| `PATCH /api/homes/{home_id}/rooms/{room_id}` | Uno o ambos campos de creación | 200 `Room` |
| `DELETE /api/homes/{home_id}/rooms/{room_id}` | — | 204, archiva el ambiente |
| `PUT /api/homes/{home_id}/location` | `{latitude, longitude, source, accuracy_meters?, captured_at?}` | 200 `Location` |
| `GET /api/homes/{home_id}/location` | — | 200 `Location` |
| `DELETE /api/homes/{home_id}/location` | — | 204, borra la ubicación sin exigir consentimiento vigente |
| `GET /api/users/me/consents` | — | 200 `{current_notice_version, items}`. Los elementos son `Consent` |
| `PUT /api/users/me/consents/{purpose}` | `{granted, notice_version?}`. La versión vigente es obligatoria al otorgar | 200 `Consent` |
| `POST /api/inspections` | `{home_id, room_id?, mode}` | 201 `Inspection` en `created` |
| `GET /api/inspections` | `limit?`, `cursor?` | 200 página de `Inspection` propias |
| `GET /api/inspections/{inspection_id}` | — | 200 `Inspection` |
| `POST /api/inspections/{inspection_id}/start` | Sin cuerpo o `{}` | 200 `Inspection` en `in_progress` |
| `POST /api/inspections/{inspection_id}/cancel` | Sin cuerpo o `{}` | 200 `Inspection` en `cancelled` |

Una página tiene forma `{"items":[],"next_cursor":null}`. `limit` admite de 1 a 50 y vale 20 por defecto. Conserva el tamaño y la ruta en la siguiente solicitud, por ejemplo `GET /api/homes?limit=20&cursor=<next_cursor>`. Cuando `next_cursor` es `null` se llegó al final. El orden es por identificador ascendente.

Los nombres y alias aceptan de 1 a 100 caracteres tras quitar espacios de los extremos. Usa nombres y alias sin datos como direcciones. `housing_type` admite `house`, `apartment` y `other`. `household_size` admite enteros de 1 a 100 o `null` para retirar el dato. `room_type` admite `kitchen`, `bathroom`, `bedroom`, `living_room`, `patio`, `garden`, `laundry`, `rooftop`, `water_storage` y `other`.

Para ubicación, usa números finitos entre −90 y 90 para `latitude` y entre −180 y 180 para `longitude`. `accuracy_meters` admite números finitos desde 0 o `null`. `source` es `gps` o `manual`. Envía `captured_at` en ISO 8601 con zona horaria o deja que el servidor lo asigne. Envía `district_code` solo después de que el contrato futuro habilite su resolución oficial. El Bloque 02 devuelve `district_code: null` y `district_status: "pending"`.

## Respuestas de negocio

Ejemplos sintéticos. Los cuerpos de entrada se construyen con los campos de la tabla.

```json
{"uid":"demo-uid","display_name":"Alias de prueba","role":"resident","status":"active","created_at":"2026-01-01T00:00:00Z","updated_at":"2026-01-01T00:00:00Z"}
```

```json
{"id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","owner_uid":"demo-uid","name":"Vivienda de prueba","housing_type":"house","district_code":null,"household_size":null,"status":"active","created_at":"2026-01-01T00:00:00Z","updated_at":"2026-01-01T00:00:00Z"}
```

```json
{"id":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","home_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","name":"Patio","room_type":"patio","status":"active","created_at":"2026-01-01T00:00:00Z","updated_at":"2026-01-01T00:00:00Z"}
```

```json
{"latitude":0.125,"longitude":-0.125,"accuracy_meters":null,"source":"manual","district_code":null,"district_status":"pending","captured_at":"2026-01-01T00:00:00Z"}
```

```json
{"uid":"demo-uid","purpose":"image_analysis","granted":true,"notice_version":"mvp-1","granted_at":"2026-01-01T00:00:00Z","revoked_at":null}
```

```json
{"id":"cccccccccccccccccccccccccccccccc","owner_uid":"demo-uid","home_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","room_id":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","mode":"images","status":"created","created_at":"2026-01-01T00:00:00Z","started_at":null,"completed_at":null,"updated_at":"2026-01-01T00:00:00Z","findings_count":0}
```

## Errores

Las rutas privadas usan `{"detail":{"code":"consent_required"}}` como forma general.

| Código HTTP | Códigos de aplicación |
| --- | --- |
| 400 o 422 | `invalid_request`, cuerpo ilegible, campo inválido, adicional o faltante |
| 401 | `authentication_required`, `invalid_token`, `token_expired`, `token_revoked` |
| 403 | `user_disabled`, `consent_required`, `consent_changed` |
| 404 | `profile_not_found`, `home_not_found`, `room_not_found`, `location_not_found`, `inspection_not_found`, `route_not_found` |
| 405 | `method_not_allowed` |
| 409 | `notice_version_mismatch`, `location_limit_reached`, `invalid_inspection_transition` |
| 500 | `invalid_response` si el servidor detecta un contrato de salida inválido |
| 503 | `auth_unavailable`, `firestore_unavailable` |

## Flujo de registro a inspección

1. Crea una cuenta o inicia sesión con el SDK web. Obtén el ID Token y envíalo en cada solicitud privada.
2. Envía `POST /api/users/me/profile` con `{"display_name":"Alias de prueba"}`. Recupera el perfil con `GET /api/users/me`.
3. Envía `POST /api/homes` con `{"name":"Vivienda de prueba","housing_type":"house"}`. Guarda el `id` recibido.
4. Opcionalmente envía `POST /api/homes/{home_id}/rooms` con `{"name":"Patio","room_type":"patio"}`.
5. Consulta `GET /api/users/me/consents` para conocer `current_notice_version`. Muestra el aviso correspondiente. Si la persona autoriza ubicación, envía `PUT /api/users/me/consents/location_processing` con `{"granted":true,"notice_version":"mvp-1"}`, luego `PUT /api/homes/{home_id}/location` con `{"latitude":0.125,"longitude":-0.125,"source":"manual"}`. Este paso es opcional.
6. Según la modalidad elegida, registra el consentimiento correspondiente con `PUT /api/users/me/consents/{purpose}`. Usa `image_analysis` para `images`, `video_analysis` para `video` o `live_camera_analysis` para `live`.
7. Envía `POST /api/inspections` con el identificador real devuelto, por ejemplo `{"home_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","mode":"images"}`. Envía `room_id` si se eligió un ambiente de esa vivienda. La respuesta incluye `id` y `status`.
8. `start` cambia el estado a `in_progress` si siguen vigentes la vivienda, el ambiente y el mismo otorgamiento. `cancel` permite cancelar desde `created` o `in_progress`. Una revocación se envía con `{"granted":false}`. Si se otorga de nuevo, crea una inspección nueva.

El Bloque 03 añade generación de detecciones para fotos y video sintéticos. Live, la resolución oficial de distritos y los riesgos geográficos se desarrollarán en bloques posteriores. [Swagger local](http://127.0.0.1:8000/docs) · [Roadmap](ROADMAP.md)

## Análisis multimodal del Bloque 03

| Método y ruta | Entrada | Respuesta |
| --- | --- | --- |
| `POST /api/inspections/{inspection_id}/analyze/images` | `multipart/form-data` con una parte `images` por archivo | 200 `InspectionSummary` |
| `POST /api/inspections/{inspection_id}/analyze/video` | `multipart/form-data` con una parte `video` | 200 `InspectionSummary` |
| `GET /api/inspections/{inspection_id}/detections` | `limit?` y `cursor?` | 200 página de `Detection` |
| `GET /api/inspections/{inspection_id}/detections/{detection_id}` | — | 200 `Detection` |
| `GET /api/inspections/{inspection_id}/summary` | — | 200 `InspectionSummary` |
| `GET /api/ai/demo/{sample}` | `photo`, `alternate` o `video` | 200 cuerpo binario sintético en modo demo |

Todas requieren Firebase ID Token. El ejemplo de `fetch` deja que el navegador forme el boundary. El modo demo se habilita desde el backend y acepta bytes exactos de `/api/ai/demo/{sample}`. Las cargas de hogares permanecen bloqueadas. Fotos y video están implementados y probados localmente con dobles. Su ejecución con el proveedor y la clave del equipo sigue pendiente. La cámara no tiene endpoint en esta versión.

Límites por defecto de fotos: 1 a 5 archivos JPEG, PNG o WEBP estáticos, 5 MiB por archivo y 10 MiB en total. Límites de video: un MP4 de hasta 12 MiB y 60 segundos. `image_index` comienza en cero y corresponde al orden de partes `images`. `timestamp_seconds` es un número aproximado sobre el fragmento o `null`. `timestamp_is_approximate` vale `true` cuando hay tiempo localizado.

Una inspección en `created` o `in_progress` puede analizarse con el mismo consentimiento vigente con el que se creó. `start` es opcional antes de `analyze`. La validación de carga ocurre antes de reclamar el intento. Una respuesta aprobada cambia el estado a `completed`. La cancelación termina el intento y el resultado tardío queda descartado. Un fallo del proveedor o de validación de la respuesta marca `failed` cuando Firestore permite actualizar el estado. Si hay timeout del navegador, consulta `summary` antes de volver a solicitar la operación. Para recuperar un error terminal, crea una inspección nueva.

### Ejemplo TypeScript

Usa la función `rikuy` de la sección de autenticación para las rutas JSON. Para demostrar el flujo, obtiene los bytes sintéticos del backend. El navegador no envía su cámara al servidor.

```typescript
type Mode = "images" | "video"
type Sample = "photo" | "alternate" | "video"

async function synthetic(sample: Sample) {
  const user = getAuth().currentUser
  if (!user) throw new Error("Inicia sesión")
  const response = await fetch("http://127.0.0.1:8000/api/ai/demo/" + sample, {
    headers: { Authorization: "Bearer " + await user.getIdToken() },
  })
  if (!response.ok) throw new Error("Muestra de demo no disponible")
  return response.blob()
}

async function createInspection(homeId: string, mode: Mode, roomId?: string) {
  return rikuy("/api/inspections", {
    method: "POST",
    body: JSON.stringify({ home_id: homeId, room_id: roomId, mode }),
  })
}

async function sendPhotos(inspectionId: string, signal?: AbortSignal) {
  const form = new FormData()
  form.append("images", await synthetic("photo"), "demo-photo.png")
  form.append("images", await synthetic("alternate"), "demo-alternate.png")
  return rikuy("/api/inspections/" + inspectionId + "/analyze/images", {
    method: "POST", body: form, signal,
  })
}

async function sendVideo(inspectionId: string, signal?: AbortSignal) {
  const form = new FormData()
  form.append("video", await synthetic("video"), "demo-video.mp4")
  return rikuy("/api/inspections/" + inspectionId + "/analyze/video", {
    method: "POST", body: form, signal,
  })
}

const detections = (id: string, cursor?: string) =>
  rikuy("/api/inspections/" + id + "/detections?limit=10" +
    (cursor ? "&cursor=" + encodeURIComponent(cursor) : ""))
const summary = (id: string) => rikuy("/api/inspections/" + id + "/summary")
const cancel = (id: string) => rikuy("/api/inspections/" + id + "/cancel", { method: "POST" })
```

Deshabilita el botón de iniciar mientras esperas. Presenta un estado de carga sin estimación de porcentaje inventada. Para cancelar, envía `cancel(id)` y usa un `AbortController` para liberar la espera local. Si el servidor ya registró un estado terminal, consulta `summary(id)`. Presenta las recomendaciones como orientación y deja visibles sus fuentes y limitaciones.

### Detecciones y resumen

`Detection` incluye `id`, `inspection_id`, `home_id`, `room_id`, `classification`, `category`, `object_name`, `observation`, `visible_evidence`, `priority`, `uncertainty_reason`, `recommendation`, `knowledge_source_ids`, `image_index`, `timestamp_seconds`, `timestamp_is_approximate`, `region`, `created_at`, `model_version` y `prompt_version`. Una recomendación contiene `kind`, `text`, `knowledge_id`, `source_id`, `source_institution` y `source_url`. Estos cuatro últimos pueden ser nulos en indicaciones de revisión, reconocimiento o nueva captura.

Categorías admitidas: `water_storage_container`, `bucket`, `tire`, `flowerpot`, `vase`, `bottle`, `animal_water_container`, `gutter`, `standing_water`, `uncovered_container`, `covered_container`, `discarded_object`, `drainage` y `other`. El enum de prioridad admite `high`, `medium`, `low` y `not_applicable`. Las prioridades describen acciones preventivas.

Ejemplos sintéticos abreviados de cuatro detecciones. Representan el contrato y no inspecciones ejecutadas.

```json
[
  {"classification":"potential_breeding_site","category":"bucket","object_name":"Balde","observation":"Se aprecia una posible acumulación de agua.","priority":"high","recommendation":{"kind":"preventive_action","text":"Si almacenas agua en ese recipiente, lávalo, escobíllalo y mantenlo bien tapado.","knowledge_id":"wash_cover_storage","source_id":"minsa_criaderos","source_url":"https://www.gob.pe/21594-dengue-que-son-los-criaderos"},"image_index":0,"timestamp_seconds":null},
  {"classification":"needs_review","category":"tire","object_name":"Llanta","observation":"El interior queda fuera de vista.","priority":"medium","recommendation":{"kind":"review","text":"Revisa el objeto desde un ángulo más cercano y seguro."},"image_index":0,"timestamp_seconds":null},
  {"classification":"no_visible_risk","category":"covered_container","object_name":"Recipiente con tapa","observation":"La abertura parece cubierta en la toma.","priority":"not_applicable","recommendation":{"kind":"positive","text":"Mantén la condición favorable y vuelve a revisar el área."},"image_index":1,"timestamp_seconds":null},
  {"classification":"insufficient_evidence","category":"other","object_name":"Área u objeto sin identificar","observation":"La iluminación limita la revisión.","priority":"not_applicable","recommendation":{"kind":"capture_again","text":"Obtén una toma más clara, cercana y bien iluminada."},"image_index":1,"timestamp_seconds":null}
]
```

Ejemplo de consulta de resumen antes del análisis. En `completed`, las observaciones prioritarias son hasta cinco detecciones de prioridad alta o media y las recomendaciones se devuelven sin duplicados.

```json
{"inspection_id":"cccccccccccccccccccccccccccccccc","home_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","room_id":null,"mode":"images","status":"created","created_at":"2026-12-12T10:00:00Z","completed_at":null,"total_findings":0,"potential_breeding_sites_count":0,"needs_review_count":0,"no_visible_risk_count":0,"insufficient_evidence_count":0,"priority_observations":[],"recommendations":[],"limitations":[]}
```

### Errores adicionales

Se conserva el formato `{"detail":{"code":"..."}}`.

| HTTP | Códigos adicionales |
| --- | --- |
| 400 | `invalid_multipart` |
| 403 | `private_media_blocked` |
| 404 | `detection_not_found`, `demo_not_available` |
| 408 | `upload_timeout` |
| 409 | `inspection_mode_mismatch`, `inspection_cancelled`, `inspection_already_processed`, `analysis_in_progress`, `analysis_attempt_expired`, `analysis_disconnected` |
| 413 | `media_too_large`, `too_many_files`, `image_dimensions_exceeded`, `video_dimensions_exceeded`, `video_duration_exceeded` |
| 415 | `multipart_required`, `unsupported_image`, `unsupported_video` |
| 422 | `empty_media`, `unexpected_media_field`, `invalid_image`, `invalid_video`, `gemini_safety_blocked` |
| 429 | `analysis_busy`, `analysis_user_busy`, `analysis_rate_limited`, `gemini_quota_exhausted` |
| 502 | `gemini_invalid_response`, `gemini_unknown_source`, `gemini_provider_error` |
| 503 | `gemini_disabled`, `gemini_key_missing`, `gemini_model_unavailable`, `gemini_invalid_credentials`, `gemini_unavailable`, `gemini_network_error` |
| 504 | `gemini_timeout` |
