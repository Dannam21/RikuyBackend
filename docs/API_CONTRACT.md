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

El Bloque 02 registra inspecciones de las tres modalidades y sus cambios de estado. El análisis, la finalización con hallazgos, el transporte multimedia, los riesgos geográficos y el distrito oficial se incorporarán en bloques posteriores. [Swagger local](http://127.0.0.1:8000/docs) · [Roadmap](ROADMAP.md)
