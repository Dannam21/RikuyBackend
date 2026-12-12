# Preparación para Gemini Live

## Estado al 12 de diciembre de 2026

`gemini-4-live` es un identificador estable del catálogo oficial para WebSockets de Live API. El diagnóstico selecciona explícitamente el protocolo `v1beta` documentado para Live. Acepta texto, imágenes, fotogramas y audio, y admite function calling. La salida nativa usa audio y la transcripción es una capacidad aparte. El modelo no anuncia Structured Outputs de `generate_content` por JSON Schema. El Bloque 03 aporta un script de diagnóstico, contratos de detección y controles de autorización reutilizables. La sesión con la clave del equipo, su latencia y la cámara del navegador están pendientes. [Modelo](https://aistudio.google.com/docs/models/gemini-4-live) · [Capacidades](https://aistudio.google.com/docs/live-api/capabilities) · [Protocolo Live](https://aistudio.google.com/api-reference/live)

| Aspecto | Comportamiento documentado y decisión para Bloque 04 |
| --- | --- |
| Cámara | Live recibe JPEG o PNG individuales hasta 1 fotograma por segundo. Probar JPEG y un máximo interno inicial de 768 px por lado, con cola de un fotograma y reemplazo por el más reciente si se llena. La resolución es una decisión a medir de Rikuy. |
| Audio | PCM nativo de 16 bits little endian. Referencias de 16 kHz en entrada y 24 kHz en salida. Mantener el micrófono apagado en el flujo inicial. Usar síntesis del navegador sobre alertas validadas como alternativa a reproducir audio generado. |
| Sesiones | La guía publica 15 minutos para solo audio y 2 minutos con audio/video sin compresión. Diseñar episodios cortos. Si hay desconexión o aviso de cierre, liberar buffers y abrir una sesión nueva sin retransmitir contenido anterior. |
| Interrupción | Usar señales de interrupción para descartar audio y alertas obsoletas. Aislar el envío, la recepción y la entrega al navegador con límites y terminación conjunta. |
| Eventos | Declarar una función con campos de observación enumerados. Validar cada llamada con Pydantic y el catálogo local antes de emitir una alerta visual o guardar. Revisar el ciclo de turnos y la respuesta de herramienta según el nivel de razonamiento elegido. |
| Plan y latencia | Consultar elegibilidad y cuota activa en AI Studio. Medir inicio de sesión, tiempo a primer audio y tiempo a alerta con muestras sintéticas. El script mide el turno completo cuando se ejecute con autorización. |

[Formato, frecuencia y audio](https://aistudio.google.com/docs/live-api/capabilities) · [Sesiones y reconexión](https://aistudio.google.com/docs/live-api/session-management) · [Herramientas](https://aistudio.google.com/docs/live-api/tools) · [Cuotas](https://aistudio.google.com/docs/rate-limits#gemini-4-live)

## Flujo para implementar en el siguiente bloque

1. Abrir un WebSocket de FastAPI con origen explícito y TLS. Entregar el Firebase ID Token mediante un primer mensaje de autenticación acotado o un ticket efímero emitido por HTTPS. Evitar tokens en URLs, logs y mensajes de error.
2. Comprobar modo `live`, titular, vivienda, ambiente y `live_camera_analysis` antes de abrir Gemini. Mantener la clave de Gemini en el backend.
3. Recibir fotogramas con validación de formato, tamaño y frecuencia. Aplicar backpressure descartando fotogramas obsoletos. Habilitar tráfico privado solo tras aprobar tratamiento, transferencia y retención.
4. Convertir funciones validadas en eventos de alerta, reutilizar evidencia, categorías, fuentes y deduplicación. Revalidar permiso antes de emitir alertas o guardar.
5. Cerrar ambos extremos y descartar buffers ante cancelación, revocación o desconexión. Dejar desactivada la reanudación del proveedor. La guía indica que los identificadores de reanudación pueden conservar el estado de conversación hasta 24 horas. [Retención de Gemini](https://aistudio.google.com/docs/zdr)

Si `gemini-4-live` no está disponible para la clave, el catálogo describe `gemini-3.8-live` como alternativa previa. Validar cuota, ciclo de turnos y disponibilidad antes de sustituir el modelo. [Gemini 3.8 Live](https://aistudio.google.com/docs/models/gemini-3.8-live) · [Migración a Gemini 4 Live](https://aistudio.google.com/docs/models/gemini-4-live#migrating)
