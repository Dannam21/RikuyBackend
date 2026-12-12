# Modelo de datos de Firestore

El backend usa Cloud Firestore Standard y toma la base de `FIREBASE_DATABASE_ID`. FastAPI verifica la identidad y aplica los permisos antes de devolver datos. Las reglas locales deniegan todo acceso directo. El SDK servidor usa IAM. [Seguridad](SECURITY.md)

| Ruta de documento | Clave, relaciones y campos |
| --- | --- |
| `users/{uid}` | UID de Firebase. Alias `display_name`, `role`, `status` y timestamps. El rol inicial es `resident`. El correo y las contraseñas quedan en Firebase Authentication. |
| `homes/{home_id}` | UUID hexadecimal. `owner_uid`, `name`, `housing_type`, `household_size` opcional, `district_code` (ubigeo validado contra el dataset o nulo), `district_status` (`resolved` o `unresolved`), `status` y timestamps. |
| `homes/{home_id}/rooms/{room_id}` | UUID hexadecimal. `home_id`, `name`, `room_type`, `status` y timestamps. La propiedad se deriva de la vivienda activa. |
| `users/{uid}/consents/{purpose}` | Clave fija por finalidad. Guarda `uid`, `purpose`, `granted`, `notice_version`, `granted_at`, `revoked_at` y `grant_id` interno. Esta colección puede existir antes de que se cree el perfil. |
| `users/{uid}/private_locations/current` | Mapa privado `homes` indexado por UUID de vivienda **dentro del documento**. Cada entrada tiene coordenadas exactas, precisión opcional, fuente, fecha de captura y distrito pendiente. Límite de 50 ubicaciones por UID para mantener acotadas las lecturas y el tamaño del documento. |
| `inspections/{inspection_id}` | UUID hexadecimal. `owner_uid`, `home_id`, `room_id` opcional, `mode`, `status`, `grant_id` interno, `created_at`, `started_at`, `completed_at`, `updated_at`, `findings_count` inicialmente cero, `result` (`clean` o `pending_actions` al completar) y `latest_report` (copia del último análisis). |
| `inspections/{inspection_id}/reports/{report_id}` | Id de 32 hex ordenable por tiempo. `kind` (`analysis` o `verification`), `context`, `result`, `findings` (objeto, estado, explicación, caja), `summary`, `model` y `created_at`. Sin imágenes, Base64, prompts ni respuestas crudas. |
| `_rikuy_system/readiness` | Lectura de sonda con máscara `probe`. El documento puede estar ausente. |

La API administra UID, identificadores, relaciones del documento, roles, estados y timestamps de escritura en UTC. `captured_at` puede indicar la fecha declarada por el navegador. Los esquemas de salida excluyen `grant_id`. Las coordenadas exactas solo salen por la ruta de ubicación de su titular con consentimiento vigente. Quedan fuera de viviendas, inspecciones y agregados.

## Consultas e índices

- Viviendas activas por `owner_uid` y `status`. `firestore.indexes.json` declara el índice compuesto correspondiente.
- Ambientes activos bajo una vivienda por `status` e inspecciones por `owner_uid`. Esos filtros usan índices de un campo.
- Viviendas, ambientes e inspecciones ordenan por `__name__` ascendente. El cursor usa la referencia al documento dentro de la colección y funciona aunque ese documento ya no exista. Se leen como máximo `limit + 1` documentos por página.
- Consentimientos recorren hasta cuatro documentos de la cuenta. Las coordenadas se leen por referencia directa. El archivo de índices declara la exención del mapa `private_locations.homes` y sus subcampos.
- Versionar los índices permite revisarlos junto con las consultas. La comprobación y aplicación en el proyecto de destino requiere la autorización del equipo.

## Concurrencia, archivo y revocaciones

- La creación idempotente de perfiles usa una transacción sobre el documento del UID. Las operaciones dependientes de una vivienda comprueban en la misma transacción su propietario y estado. Las mutaciones con consentimiento comprueban la decisión vigente en esa transacción.
- Archivar una vivienda actualiza `status`, retira su ubicación y bloquea el acceso operativo a sus ambientes. Archivar un ambiente bloquea su uso en nuevas inspecciones. Las inspecciones existentes siguen visibles y cancelables por su titular. Las viviendas y ambientes archivados se conservan y sus referencias históricas siguen existiendo. La supresión definitiva de documentos relacionados y su política de retención quedan pendientes.
- Revocar GPS borra físicamente el documento de ubicaciones de la cuenta en la misma transacción que registra la decisión. La API permite quitar solo la ubicación de una vivienda. El almacenamiento en un documento por cuenta hace que la revocación sea atómica. Evita consultar ese documento para funciones ajenas al GPS.
- La decisión vigente conserva la última entrega o revocación por finalidad. Cada nuevo otorgamiento cambia `grant_id`. Una inspección creada bajo un permiso revocado o sustituido queda inhabilitada para iniciar o continuar tratamiento, incluso si más tarde se otorga de nuevo. El estado histórico puede seguir en `created` o `in_progress` hasta que la persona cancele. En este bloque, `in_progress` registra un estado y carece de procesadores activos.
- Los futuros procesadores deberán consultar `InspectionService.require_processing` antes de iniciar o continuar el tratamiento y en la misma transacción antes de guardar resultados. Así podrán detectar revocación, cambio de aviso, archivado o cancelación. Quedan pendientes los mecanismos que aborten trabajo activo y liberen buffers o sesiones al detectar esos cambios.
- Firestore almacena metadatos estructurados. Fotos, videos, audio, fotogramas, Base64 y respuestas crudas de modelos quedan excluidos. La política de retención y eliminación en copias autorizadas requiere definición antes de operar con datos de hogares. [Privacidad](PRIVACY.md)
