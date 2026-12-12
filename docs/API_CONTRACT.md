# Contrato API para el frontend

Base local `http://127.0.0.1:8000`. Los orígenes permitidos por defecto son `http://localhost:3000` y `http://127.0.0.1:3000`. Configura `CORS_ORIGINS` como arreglo JSON de orígenes explícitos. La API admite `GET`, `POST`, `PATCH`, `PUT` y `DELETE` con `Authorization` y `Content-Type`. Los preflights `OPTIONS` los atiende FastAPI. Las respuestas privadas incluyen `Cache-Control: no-store`.

## Autenticación en el frontend (Vite + React + TypeScript)

Inicializa el SDK cliente `firebase` con el objeto de configuración de la app web registrada en Firebase. Usa `createUserWithEmailAndPassword` para el registro o `signInWithEmailAndPassword` para iniciar sesión. Firebase gestiona las contraseñas. Cada petición privada envía el ID Token del usuario actual en `Authorization: Bearer <ID_TOKEN>`. Usa `getIdToken()` para obtenerlo. Si la sesión sigue vigente y el backend devuelve `token_expired`, prueba una sola renovación con `getIdToken(true)`. Ante `token_revoked`, solicita un nuevo inicio de sesión. [Configuración del proyecto y del proveedor](FIREBASE_SETUP.md#11-preparar-firebase-authentication) · [SDK web de Firebase](https://firebase.google.com/docs/auth/web/password-auth)

```typescript
import { getAuth } from "firebase/auth"

export async function rikuy(path: string, options: RequestInit = {}) {
  const user = getAuth().currentUser
  if (!user) throw new Error("Inicia sesión")
  const headers = new Headers(options.headers)
  headers.set("Authorization", "Bearer " + await user.getIdToken())
  if (options.body) headers.set("Content-Type", "application/json")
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
| `POST /api/homes` | `{name, housing_type, household_size?, ubigeo?}` | 201 `Home` |
| `GET /api/homes` | `limit?`, `cursor?` | 200 página de `Home` activas propias |
| `GET /api/homes/{home_id}` | — | 200 `Home` |
| `PATCH /api/homes/{home_id}` | Uno o más campos de creación. `ubigeo: null` retira el distrito | 200 `Home` |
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
| `POST /api/inspections/{inspection_id}/complete` | Sin cuerpo, `{}` o `{"result":"clean"\|"pending_actions"}` | 200 `Inspection` en `completed` |
| `POST /api/inspections/{inspection_id}/analyze` | `{image_base64, mime_type, context?}` | 200 `AnalysisResponse` |
| `POST /api/inspections/{inspection_id}/verify` | `{before_image_base64, after_image_base64, mime_type}` | 200 `VerificationResponse` |
| `POST /api/live/session` | `{inspection_id}` | 200 `LiveSession` |
| `GET /api/dengue/districts` | `query` de 2 a 50 caracteres | 200 lista de hasta 20 `DistrictMatch` |
| `GET /api/community/posts` | `kind=tip\|post`, `ubigeo?`, `limit?`, `cursor?` | 200 `{items: Post[], next_cursor}`, las más nuevas primero. Incluye arriba las propias en revisión |
| `POST /api/community/posts` | `{kind, title?: 3-80, text: 3-500, ubigeo?}` | 201 `Post` con `status` `published` o `pending` |
| `POST /api/community/posts/{id}/like` | — | 200 `{likes, liked}` (alterna; uno por persona) |
| `DELETE /api/community/posts/{id}` | — | 204, solo el autor (403 `not_author`) |
| `GET /api/community/posts/{id}/comments` | — | 200 `Comment[]` publicados y los propios en revisión |
| `POST /api/community/posts/{id}/comments` | `{text: 3-300}` | 201 `Comment` (misma moderación) |
| `DELETE /api/community/comments/{id}` | — | 204, solo el autor |
| `GET /api/community/notices` | `ubigeo` | 200 `Notice[]` vigentes, por fecha |
| `POST /api/community/notices` | `{ubigeo, type: cleanup\|fumigation\|brigade\|other, date, sector: ≤60, text: ≤300}` | 201 `Notice`. Rol `municipal` de ese distrito o `admin`; si no, 403 `forbidden_role`/`forbidden_district` |
| `GET /api/community/stats` | `ubigeo?` | 200 `{members, posts, homes_with_clean_room, criaderos_eliminados, updated_at}`. Por distrito, valores < 5 = `null` |
| `POST /api/community/impact` | `{ubigeo?, criaderos_delta: 0-20, clean_rooms: 0-20}` | 204. Solo números; tope diario de 40 criaderos por persona |
| `POST /api/community/join` | `{ubigeo?}` | 200 `Membership` |
| `GET /api/community/me` | — | 200 `{member, role, can_moderate, moderation_ubigeo}` |
| `GET /api/community/moderation` | `ubigeo?` | 200 `{items: PendingItem[]}`. Solo `municipal` (su distrito) o `admin` |
| `POST /api/community/moderation/{post\|comment}/{id}` | `{decision: approve\|reject}` | 204 |

Una página tiene forma `{"items":[],"next_cursor":null}`. `limit` admite de 1 a 50 y vale 20 por defecto. Conserva el tamaño y la ruta en la siguiente solicitud, por ejemplo `GET /api/homes?limit=20&cursor=<next_cursor>`. Cuando `next_cursor` es `null` se llegó al final. El orden es por identificador ascendente.

Los nombres y alias aceptan de 1 a 100 caracteres tras quitar espacios de los extremos. Usa nombres y alias sin datos como direcciones. `housing_type` admite `house`, `apartment` y `other`. `household_size` admite enteros de 1 a 100 o `null` para retirar el dato. `room_type` admite `kitchen`, `bathroom`, `bedroom`, `living_room`, `patio`, `garden`, `laundry`, `rooftop`, `water_storage` y `other`.

Para ubicación, usa números finitos entre −90 y 90 para `latitude` y entre −180 y 180 para `longitude`. `accuracy_meters` admite números finitos desde 0 o `null`. `source` es `gps` o `manual`. Envía `captured_at` en ISO 8601 con zona horaria o deja que el servidor lo asigne. El distrito de la vivienda se envía como `ubigeo` (6 dígitos) en `POST` o `PATCH /api/homes`. Se valida contra los distritos del dataset de vigilancia y se devuelve como `district_code` con `district_status: "resolved"`. Sin distrito, `district_code` es `null` y `district_status` es `"unresolved"`. El dataset solo contiene distritos con casos notificados entre 2000 y 2025, así que un distrito real sin casos registrados responde `invalid_ubigeo`.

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
| 413 | `image_too_large` (fotos o cuerpo de `analyze`/`verify`), `payload_too_large` (otros cuerpos mayores a 1 MiB) |
| 415 | `unsupported_media`: el contenido real no es JPEG, PNG o WebP, no coincide con `mime_type` o el Base64 es inválido |
| 404 | `profile_not_found`, `home_not_found`, `room_not_found`, `location_not_found`, `inspection_not_found`, `district_not_found`, `route_not_found` |
| 405 | `method_not_allowed` |
| 409 | `notice_version_mismatch`, `location_limit_reached`, `invalid_inspection_transition`, `invalid_inspection_mode` |
| 422 | `invalid_request`, `invalid_ubigeo` |
| 500 | `invalid_response` si el servidor detecta un contrato de salida inválido |
| 502 | `analysis_failed`: Gemini no devolvió una salida válida y segura tras los reintentos |
| 503 | `auth_unavailable`, `firestore_unavailable`, `media_processing_disabled`, `live_unavailable` |

## Flujo de registro a inspección

1. Crea una cuenta o inicia sesión con el SDK web. Obtén el ID Token y envíalo en cada solicitud privada.
2. Envía `POST /api/users/me/profile` con `{"display_name":"Alias de prueba"}`. Recupera el perfil con `GET /api/users/me`.
3. Envía `POST /api/homes` con `{"name":"Vivienda de prueba","housing_type":"house"}`. Guarda el `id` recibido.
4. Opcionalmente envía `POST /api/homes/{home_id}/rooms` con `{"name":"Patio","room_type":"patio"}`.
5. Consulta `GET /api/users/me/consents` para conocer `current_notice_version`. Muestra el aviso correspondiente. Si la persona autoriza ubicación, envía `PUT /api/users/me/consents/location_processing` con `{"granted":true,"notice_version":"mvp-1"}`, luego `PUT /api/homes/{home_id}/location` con `{"latitude":0.125,"longitude":-0.125,"source":"manual"}`. Este paso es opcional.
6. Según la modalidad elegida, registra el consentimiento correspondiente con `PUT /api/users/me/consents/{purpose}`. Usa `image_analysis` para `images`, `video_analysis` para `video` o `live_camera_analysis` para `live`.
7. Envía `POST /api/inspections` con el identificador real devuelto, por ejemplo `{"home_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","mode":"images"}`. Envía `room_id` si se eligió un ambiente de esa vivienda. La respuesta incluye `id` y `status`.
8. `start` cambia el estado a `in_progress` si siguen vigentes la vivienda, el ambiente y el mismo otorgamiento. `cancel` permite cancelar desde `created` o `in_progress`. Una revocación se envía con `{"granted":false}`. Si se otorga de nuevo, crea una inspección nueva.

Con la versión 0.4.0, una inspección `images` en `in_progress` puede analizar fotos (`analyze`), verificar correcciones (`verify`) y completarse (`complete`). Una inspección `live` en `in_progress` obtiene un token efímero en `POST /api/live/session`. El análisis de video y los riesgos geográficos siguen pendientes. [Swagger local](http://127.0.0.1:8000/docs) · [Roadmap](ROADMAP.md)

## Orientación preventiva (Bloque 03A)

| Método y ruta | Entrada | Respuesta |
| --- | --- | --- |
| `POST /api/guidance/ask` | `{"question": "3-500 caracteres", "ubigeo": "6 dígitos, opcional"}` | `GuidanceAnswer` |
| `GET /api/dengue/districts/{ubigeo}` | — | `DistrictStats` o 404 `district_not_found` |

`GuidanceAnswer.mode` puede tomar estos valores:

- `generated`: respuesta redactada por IA a partir de las fuentes.
- `extractive`: fragmentos oficiales literales.
- `referral`: derivación al establecimiento de salud ante síntomas o medicamentos.
- `no_coverage`: la base no cubre la pregunta.

El frontend debe identificar como IA las respuestas con `ai_generated: true`, mostrar `sources` (código, sección y páginas) y mostrar siempre `notice`. `model_status` toma los valores `disabled`, `used`, `unavailable`, `rejected_output` o `not_needed`. `district` resume los casos notificados del último año y del anterior, con la metodología y las limitaciones del dataset.


## Análisis con Gemini, verificación y Live (0.4.0)

Todos los ejemplos son sintéticos.

### `POST /api/inspections/{inspection_id}/analyze`

Requiere una inspección propia en `in_progress`, con modo `images` y el mismo otorgamiento vigente de `image_analysis`. Envía la foto en Base64, sin el prefijo `data:`.

```json
{"image_base64": "/9j/4AAQSkZJRgABAQ...", "mime_type": "image/jpeg", "context": "inspection"}
```

`context` es `inspection` (por defecto) o `flood` (después de lluvias o una inundación). Respuesta 200:

```json
{
  "findings": [
    {"id": "f1", "object": "Balde azul", "status": "with_water", "explanation": "Se ve agua dentro y no tiene tapa.", "box": [330, 120, 980, 560]},
    {"id": "f2", "object": "Florero", "status": "uncovered", "explanation": "Está destapado y puede juntar agua.", "box": [200, 640, 520, 820]}
  ],
  "summary": "En este ambiente hay un recipiente con agua que puede ser criadero del zancudo. Vacíalo, escobíllalo y tápalo.",
  "model": "gemini-3.8-flash",
  "ai_generated": true
}
```

Reglas de la respuesta:

- **`findings`:** máximo 6, ordenados por riesgo (`with_water`, `uncovered`, `uncertain`), con ids `f1` a `f6`.
- **`box`:** opcional, en formato `[ymin, xmin, ymax, xmax]` con valores de 0 a 1000. Para dibujarla, multiplica por `alto/1000` y `ancho/1000` de la foto mostrada.
- **Modo demo** (`GEMINI_DEMO_MODE=true`): devuelve este mismo ejemplo con `"model": "demo"` y `"ai_generated": false`.
- **Persistencia:** cada análisis guarda el reporte estructurado, suma los hallazgos a `findings_count` y actualiza `Inspection.latest_report`.

### `POST /api/inspections/{inspection_id}/verify`

Tiene los mismos requisitos que `analyze`. Ambas fotos van en una sola solicitud temporal. El backend usa como contexto los hallazgos del último análisis guardado en la inspección.

```json
{"before_image_base64": "/9j/4AAQ...", "after_image_base64": "/9j/4AAQ...", "mime_type": "image/jpeg"}
```

```json
{"result": "corrected", "findings": [], "summary": "En la foto de después ya no se ve agua en el recipiente.", "model": "gemini-3.8-flash", "ai_generated": true}
```

`result` es `corrected`, `not_corrected` o `needs_review`. Si la foto de después tiene algún hallazgo, incluso `uncertain`, el backend convierte `corrected` en `needs_review`.

### `POST /api/inspections/{inspection_id}/complete`

Envía `{}` o `{"result": "pending_actions"}`. Sin `result`, el backend usa `pending_actions` si `findings_count > 0` y `clean` en caso contrario. Respuesta: `Inspection` con `"status": "completed"`, `completed_at` y `result`. Desde un estado distinto de `in_progress` responde 409 `invalid_inspection_transition`.

`Inspection` incluye ahora dos campos más:

```json
{"result": "pending_actions", "latest_report": {"id": "0006127a1b2c3d4e9f8e7d6c5b4a3921", "kind": "analysis", "context": "inspection", "result": null, "findings": [{"id": "f1", "object": "Balde azul", "status": "with_water", "explanation": "Se ve agua dentro y no tiene tapa.", "box": [330, 120, 980, 560]}], "summary": "Hay un balde con agua.", "model": "gemini-3.8-flash", "created_at": "2026-12-12T15:00:00Z"}}
```

### `POST /api/live/session`

Requiere una inspección propia en `in_progress`, con modo `live` y el consentimiento `live_camera_analysis` vigente.

```json
{"inspection_id": "cccccccccccccccccccccccccccccccc"}
```

```json
{"token": "auth_tokens/abc123sintetico", "model": "gemini-4-live", "expires_at": "2026-12-12T15:15:00Z"}
```

El token sirve para una sola conexión:

- La conexión debe abrirse durante el primer minuto.
- El token vence a los 15 minutos.
- El backend fija la configuración: modelo, audio con transcripción, instrucción de Rikuy y herramienta `reportar_criadero`. No hay reanudación de sesión; si se corta, pide un token nuevo.

Uso orientativo en el navegador con `@google/genai`. Confirma los nombres de métodos en la versión del SDK que use el frontend:

```typescript
import { GoogleGenAI, Modality } from "@google/genai"

const { token, model } = await rikuy("/api/live/session", { method: "POST", body: JSON.stringify({ inspection_id }) })
const ai = new GoogleGenAI({ apiKey: token, httpOptions: { apiVersion: "v1beta" } })
const session = await ai.live.connect({
  model,
  config: { responseModalities: [Modality.AUDIO] },
  callbacks: {
    onmessage: (message) => {
      // message.toolCall?.functionCalls → { name: "reportar_criadero", args: { objeto, estado, consejo } }
      // responde con session.sendToolResponse({ functionResponses: [{ id, name, response: { ok: true } }] })
    },
  },
})
// Envía 1 fotograma JPEG por segundo con session.sendRealtimeInput({ video: { data: base64, mimeType: "image/jpeg" } })
```

Errores:

- 403 `consent_required` o `consent_changed`.
- 404 `inspection_not_found`.
- 409 `invalid_inspection_transition` o `invalid_inspection_mode`.
- 503 `live_unavailable` (Gemini deshabilitado o el proveedor rechazó el token).

### `GET /api/dengue/districts?query=piura`

```json
[{"ubigeo": "200101", "district": "PIURA", "province": "PIURA", "department": "PIURA"}]
```

Devuelve hasta 20 coincidencias: primero los distritos que empiezan con el texto, luego los que lo contienen y al final las coincidencias por provincia o departamento. La búsqueda ignora tildes. Es privada, como el resto de `/api` (`SECURITY.md`).

## Comunidad (moderación con Gemma y autoridades)

Todas las rutas son privadas. Nunca devuelven `uid`, correo ni ubicación: solo `author_alias` (el `display_name`).

**Moderación de publicaciones y comentarios:**
1. Reglas fijas: medicamentos, dosis, enlaces, correos o teléfonos → 422 `content_not_allowed`.
2. Síntomas, remedios, repelentes "naturales", cura o tratamiento → `flags: ["health_note"]` y `status: "pending"`.
3. Gemma (`COMMUNITY_MODERATION_MODEL`, por defecto `gemma-4-26b-a4b-it`) decide si sirve a la comunidad. Si sirve y no tiene marca → `published`; si no sirve o el modelo no responde → `pending`.
4. Las autoridades (`role: "municipal"` con `municipal_ubigeo`, o `admin`) revisan la cola con `GET /api/community/moderation` y aprueban o rechazan.
5. Límites: 10 publicaciones y 30 comentarios por persona al día → 429 `rate_limited`.

Ejemplos:

```json
// POST /api/community/posts → 201
{"id": "fffe2b6c3e8a91d07c1f3a9e2b4d5c6a", "kind": "tip", "title": "Vacía los platos de las macetas",
 "text": "Cada semana, para que no críen zancudos.", "author_alias": "Danna", "created_at": "2026-12-12T21:00:00Z",
 "likes": 0, "liked_by_me": false, "comments": 0, "flags": [], "status": "published", "mine": true}

// POST /api/community/posts/{id}/like → 200
{"likes": 1, "liked": true}

// GET /api/community/notices?ubigeo=150132 → 200
[{"id": "fffe2b6c...", "ubigeo": "150132", "type": "cleanup", "date": "2026-12-19", "sector": "Sector 2",
  "text": "Saquen sus inservibles a la puerta desde las 7 a. m.", "author_alias": "Municipalidad SJL",
  "created_at": "2026-12-12T21:00:00Z"}]

// GET /api/community/stats?ubigeo=150132 → 200 (valores < 5 suprimidos)
{"members": 12, "posts": 7, "homes_with_clean_room": null, "criaderos_eliminados": 31, "updated_at": "2026-12-12T21:00:00Z"}

// GET /api/community/moderation → 200
{"items": [{"id": "fffe2b6c...", "type": "post", "kind": "post", "title": null, "text": "La citronela es un repelente natural",
  "author_alias": "Vecino", "created_at": "2026-12-12T21:00:00Z", "flags": ["health_note"], "ubigeo": "150132",
  "ai_reason": "Habla de salud o remedios: lo revisan las autoridades."}]}
```

**Firestore:** `community_posts/{id}` (+ `likes/{uid}`), `community_comments/{id}`, `community_notices/{id}`,
`community_stats/{ubigeo|global}`, `community_members/{uid}`. Los ids ordenan de la más nueva a la más antigua.
Las reglas siguen negando el acceso directo de clientes.
