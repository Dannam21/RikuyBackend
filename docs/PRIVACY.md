# Privacidad y tratamiento de datos

## Estado de la Parte 01.1

El backend actual expone metadatos del servicio y salud del proceso. La revisión de esta parte introduce políticas de diseño. La recepción de archivos, el consentimiento, el almacenamiento de reportes y las integraciones externas quedan pendientes de implementación y verificación.

## Alcance de persistencia del Bloque 02

La API almacena alias de perfil, datos básicos de vivienda y ambiente, decisiones de consentimiento y metadatos de inspección. El GPS se almacena aparte con finalidad de futura resolución distrital y evaluación geográfica. El titular puede borrar su ubicación en cualquier momento. La revocación de ubicación elimina todas sus coordenadas en la misma transacción. El archivado de vivienda elimina su ubicación y conserva registros y referencias históricas. La supresión completa y el alcance del borrado en respaldos quedan pendientes. [Modelo de datos](FIRESTORE_SCHEMA.md)

## Política obligatoria de multimedia

La prohibición de almacenamiento persistente cubre fotografías, videos, audios y fotogramas de viviendas en inspecciones por fotos, videos grabados y cámara en tiempo real. Aplica también a verificaciones de correcciones. Quedan prohibidos Firestore, Firebase Cloud Storage, archivos permanentes, miniaturas, copias Base64, grabaciones de sesiones, logs, trazas, backups, ZIP y reportes técnicos como destinos de multimedia privada. Queda prohibido usar imágenes de usuarios para entrenar modelos propios.

- Procesar en memoria si es viable. Revisar también el almacenamiento intermedio que introduzcan el parser multipart, el SDK y la infraestructura.
- Cuando sea indispensable usar disco, crear un directorio temporal aislado por operación, con acceso restringido. Limitar bytes, duración y uso de recursos. Validar el contenido real y su formato antes del análisis, incluyendo los límites durante la recepción.
- Liberar buffers, cerrar sesiones y eliminar temporales de inmediato mediante `try/finally` o context managers. Cubrir éxito, error, cancelación y desconexión. Implementar una limpieza de residuos de procesos interrumpidos al arranque o mediante una tarea acotada a temporales propios, sin afectar operaciones activas.

## Consentimiento y minimización

El frontend debe informar la finalidad, el uso de IA, los destinatarios y los límites antes de solicitar autorización. El permiso del navegador y el consentimiento del usuario son controles distintos. El backend guarda la última decisión independiente por finalidad, la versión del aviso y las fechas correspondientes. Para participar en pruebas locales se usa la versión técnica `mvp-1`. El equipo debe aprobar el contenido del aviso y la base jurídica antes de admitir datos de hogares. [Contrato API](API_CONTRACT.md)

Orientar la captura hacia objetos y excluir rostros, documentos personales, menores y elementos ajenos a la prevención. Limitar el contenido enviado al proveedor a lo indispensable. Excluir nombres, correos, identificadores personales, geolocalización precisa y metadatos innecesarios de archivos, incluidos EXIF. Si el flujo no puede separar el material privado del contenido necesario, debe impedir su envío.

## Contrato de persistencia de inspecciones

Los esquemas Pydantic de persistencia usarán una lista explícita de campos, tipos y límites acordes con la finalidad, con rechazo de campos adicionales en la frontera de persistencia. La salida del modelo debe validarse y eliminar datos personales accidentales incluso dentro de campos permitidos. Las respuestas completas de Gemini quedan fuera del documento persistido. Aplicar autorización por propietario en cada lectura o escritura.

| Grupo | Información permitida en Firestore para inspecciones |
| --- | --- |
| Identificación | Identificadores de inspección, usuario autorizado y vivienda, ambiente, fecha y modalidad |
| Hallazgos | Objetos relevantes, clasificación, descripción preventiva, recomendaciones, fuentes oficiales y limitaciones del análisis |
| Seguimiento | Acciones pendientes, estado de correcciones e historial de reportes estructurados |
| Referencia temporal | Marcas numéricas aproximadas de video. El archivo original se elimina tras el análisis. |

El panel comunitario publicará únicamente agregados. Excluir multimedia, nombres, correos, direcciones, coordenadas exactas, identificadores de vivienda y reportes individuales identificables. Evaluar umbrales y supresión de celdas pequeñas, además de combinaciones de filtros que permitan inferir datos de un hogar. El umbral y su validación quedan pendientes.

## Gemini como proveedor externo

La revisión documental orienta los bloques 03 y 04. Revalidar las fuentes antes de integrar y registrar el producto, proyecto, modelo, región, configuración, acceso humano, retención y condiciones contractuales que se usarán realmente.

- **Idoneidad del producto.** Verificar disponibilidad regional y alcance de las restricciones del proveedor para aplicaciones dirigidas a menores o con probabilidad de acceso por menores. Evaluar la audiencia real de Rikuy y documentar la decisión antes de habilitar el producto elegido. [Términos de Gemini API](https://ai.google.dev/gemini-api/terms)
- **Modalidad gratuita y de pago.** Los términos de servicios gratuitos prevén el uso de entradas y salidas para mejorar productos y posible revisión humana. Los servicios de pago excluyen ese uso para mejora según sus términos, pero contemplan registros por seguridad, detección de abuso y divulgaciones exigidas. La política general de monitoreo indica 55 días para prompts, contexto y resultados. Confirmar su alcance sobre cada carga y modalidad seleccionada. Los términos de pago también contemplan almacenamiento transitorio o caché en países donde operen Google o sus agentes. [Términos de Gemini API](https://ai.google.dev/gemini-api/terms) · [Monitoreo de abuso de Gemini API](https://ai.google.dev/gemini-api/docs/usage-policies)
- **Gemini Live.** La reanudación puede conservar estado de conversación, incluido audio y video, hasta 24 horas cuando se genera un identificador de sesión. Mantener desactivada la reanudación del proveedor para multimedia privada. Tras una desconexión, iniciar una sesión nueva sin reenviar fotogramas anteriores. Verificar retención del estado activo, monitoreo y caché para el modelo elegido. [Retención en Gemini Developer API](https://ai.google.dev/gemini-api/docs/zdr)
- **Files API.** Google documenta una caducidad automática de 48 horas y la eliminación manual. Preferir envío directo cuando sea compatible. Si se autoriza Files API, solicitar la eliminación remota inmediatamente al terminar, también ante error o cancelación. Registrar solo el estado mínimo de la limpieza, manejar fallos y reintentos y documentar el alcance del borrado. Borrar el archivo remoto y eliminar otros registros del proveedor son operaciones distintas. [Documentación de Files API](https://ai.google.dev/gemini-api/docs/files)
- **Caché y habilitación.** Evitar caché explícita, registros de contenido y persistencia remota innecesaria. Verificar caché implícita y configuraciones que conserven estado. Mantener bloqueado el procesamiento de multimedia privada hasta comprobar que la configuración, los términos, la retención y las transferencias son compatibles. Facturación activa y envío directo por sí solos resultan insuficientes para garantizar retención cero. Reservar la demostración para contenido sintético o preparado por el equipo sin información personal identificable ni confidencial. [Retención en Gemini Developer API](https://ai.google.dev/gemini-api/docs/zdr)

## Validación legal pendiente

La Ley N.º 29733 y el D.S. N.º 016-2024-JUS son el marco de revisión para el tratamiento de datos personales. Antes de habilitar datos de hogares, determinar responsables y encargados, finalidades, bases jurídicas, información a titulares, mecanismos para ejercer derechos y, cuando corresponda, el registro de bancos de datos. Definir plazos, supresión y alcance en copias de seguridad, y evaluar las obligaciones sobre incidentes. Para el flujo transfronterizo, identificar destinos, subencargados y garantías contractuales y documentar la evaluación de adecuación y las demás obligaciones aplicables. El trabajo de esta etapa deja identificados estos puntos para validación legal. [Ley N.º 29733](https://www.leyes.congreso.gob.pe/DetLeyNume_1p.aspx?xNorma=6&xNumero=29733&xTipoNorma=0) · [D.S. N.º 016-2024-JUS, texto oficial](https://www3.congreso.gob.pe/Docs/DGP/DIDP/files/ds_016-2024-jus.pdf)

## Fotos y Gemini Live (0.4.0)

- **Fotos.** Se reciben en Base64 dentro del cuerpo JSON y se procesan en memoria:
  - La validación y el reencodado con Pillow eliminan EXIF, GPS e ICC.
  - Se envían inline a Gemini, sin Files API ni caché explícita.
  - Las referencias se liberan al terminar, también ante errores.

  Firestore guarda solo el reporte estructurado. Las pruebas confirman que el repositorio y los logs no contienen la foto ni su Base64. El cuerpo JSON pasa por la memoria del servidor ASGI; no se escriben temporales.
- **Envío al proveedor.** `GEMINI_PRIVATE_MEDIA_ALLOWED=false` mantiene bloqueado el envío. Para la demo se activará solo con fotos preparadas por el equipo, sin personas ni datos identificables. La verificación de términos, retención y modalidad de pago sigue pendiente.
- **Gemini Live.** El navegador envía los fotogramas directo a Google con un token efímero de un uso. El backend no los recibe ni los guarda. La configuración fijada omite `session_resumption`, así que el proveedor no conserva una sesión reanudable. El token no se registra en logs.

## Orientación preventiva (Bloque 03A)

El backend no persiste la pregunta del usuario ni la escribe en los logs. Si se habilita Gemma, la pregunta se envía al proveedor con correos y números largos ocultos. El `ubigeo` opcional solo agrega contexto distrital agregado. Antes de habilitarlo hay que aplicar al texto de las preguntas la misma verificación de términos, retención y modalidad de pago que exige la sección de Gemini. Los agregados epidemiológicos derivan de datos abiertos y excluyen edad, sexo y localidad.
