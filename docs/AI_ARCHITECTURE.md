# Arquitectura multimodal del Bloque 03

```mermaid
flowchart LR
    Web["Next.js y Firebase Auth"] --> API["FastAPI: identidad, ámbito y consentimiento"]
    API --> Media["Multipart acotado y preparación en memoria"]
    Media --> Gemini["Gemini Developer API: generate_content"]
    Gemini --> Schema["Pydantic y base oficial de recomendaciones"]
    Schema --> FS["Firestore: detecciones y estado en una transacción"]
    FS --> Web
```

- `app/ai/client.py` compone el cliente asíncrono compartido en el `lifespan` y lo cierra al detener FastAPI. Configura un plazo total, reintentos limitados para red y fallos transitorios de servidor, y respeta `Retry-After` dentro de ese plazo. Cuota, credenciales y respuestas inválidas requieren intervención del cliente o del equipo. `/ready` indica `gemini: configured` cuando hay inicialización local, `unavailable` si Gemini está habilitado y falta un recurso local, y omite la dependencia cuando está deshabilitada. La sonda no realiza llamadas de pago.
- `app/ai/media.py` usa el parser incremental de multipart sobre `Request.stream()`, sin `UploadFile` ni spooling. Cuenta bytes reales incluso sin `Content-Length` y descarta los buffers al terminar. La aplicación recibe un cuerpo solo tras verificar identidad, propietario, modo, estado, consentimiento y capacidad local. El filtro permite únicamente bytes de muestras de servidor. La imagen se valida con Pillow, se normaliza a JPEG sin metadatos y se reduce a un máximo de 1600 píxeles por lado. PyAV decodifica un MP4 acotado y recodifica solo video H.264 sin audio ni metadatos de origen, hasta 960 píxeles por lado y 6 fotogramas por segundo. Los timestamps son aproximados sobre el fragmento procesado.
- `app/ai/schemas.py` y `response_validator.py` acotan el modelo a valores enumerados, referencias registradas e índices o tiempos verificables. El backend genera el texto visible a partir de esas enumeraciones y de recomendaciones oficiales seleccionadas por categoría. Así se excluyen texto libre del proveedor, datos personales accidentales, afirmaciones médicas y razonamiento interno del documento persistido.
- `app/modules/inspections/analysis.py` acepta inspecciones `created` o `in_progress` del modo solicitado. `start` sigue disponible. Tras validar el archivo se reclama un intento con vencimiento. El intento se verifica antes de cada llamada, durante una espera prolongada y después del resultado. La transacción final relee vivienda, ambiente, consentimiento, estado e intento, y guarda todas las detecciones junto con `completed`. La llamada a Gemini queda fuera de la transacción. Una revocación o cancelación invalida resultados en vuelo. Se cancela la tarea local al detectarla. Una llamada que ya llegó a Google puede seguir bajo sus condiciones.
- La deduplicación compara categoría, clasificación, evidencia y región del mismo ambiente e inspección. En fotos requiere el mismo índice y en videos tiempos a no más de dos segundos. Si falta región o tiempo de video, conserva filas independientes. Dos objetos parecidos en la misma región pueden confundirse. No hay seguimiento visual entre fotogramas o fotografías.

## Límites internos

| Control | Valor de referencia |
| --- | --- |
| Fotos | JPEG, PNG, WEBP estáticos. 1 a 5 archivos, 5 MiB individual, 10 MiB total, máximo 18 megapíxeles y 6144 px por lado al decodificar. |
| Video | Un MP4, máximo 12 MiB y 60 s. Hasta 1920 px en el lado mayor y 1920 × 1080 píxeles de entrada. Códecs H.264, HEVC o MPEG-4 aceptados por el validador. |
| Recepción | 20 s, máximo adicional de 32 KiB para multipart, hasta 4 KiB de encabezados por parte. |
| Análisis | 30 s de plazo total por proveedor, hasta dos reintentos transitorios, máximo 20 observaciones. |
| Capacidad | Dos solicitudes activas por proceso, una activa por UID, seis admisiones por minuto por UID. Los límites de proceso reinician con el worker. La exclusión por inspección y la escritura final usan Firestore y aplican entre workers. |

Los valores configurables figuran en `.env.example`. Los logs técnicos del flujo registran modalidad, resultado y tiempo sin UID ni cargas privadas. El punto de entrada del futuro despliegue debe validar límites de proxy y evitar el almacenamiento de cuerpos y trazas. No se verificó el comportamiento de proxies, cuotas de la cuenta o red desplegada en este bloque.
