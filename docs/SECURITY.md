# Seguridad del backend

## Medidas presentes

La base HTTP tiene valores predeterminados de loopback y `DEBUG=false`, configuración validada y CORS con orígenes explícitos. `.gitignore` excluye archivos de entorno locales, claves y temporales. Las rutas privadas exigen identidad Firebase y comprueban propiedad y consentimiento en los servicios.

## Firestore en la Parte 02

- `firestore.rules` deniega todo acceso directo. Las reglas efectivas en la nube deben comprobarse por separado. El SDK servidor usa IAM. Las operaciones privadas de FastAPI usan el UID verificado y filtran cada colección por propietario o validan la vivienda asociada. [Reglas de Firestore](https://firebase.google.com/docs/firestore/security/get-started)
- Guarda credenciales fuera del espacio de trabajo y usa ADC con una identidad de servicio en un futuro despliegue autorizado. Excluye `.env`, archivos de cuenta de servicio, llaves, cachés y logs de Git. Las rutas explícitas se validan tras resolver enlaces. Deshabilita los logs de depuración del proveedor cuando puedan contener datos privados. [Gestión de claves](https://cloud.google.com/iam/docs/best-practices-for-managing-service-account-keys) · [Guía de Firebase](FIREBASE_SETUP.md)
- `/ready` devuelve estados operativos y realiza una consulta acotada de lectura. El emulador se limita a desarrollo y pruebas con loopback y proyecto `demo-*`. Los tests unitarios sustituyen el SDK y la prueba de integración optativa usa solo el emulador.

## Informe de controles del Bloque 02

- **Identidad.** FastAPI exige un único encabezado Bearer y valida firma, proyecto y vigencia con Admin SDK fuera del bucle de eventos. Usa `check_revoked=True` en cada petición para rechazar usuarios deshabilitados y sesiones revocadas, a costa de una consulta a Auth. Ante errores del proveedor interrumpe el acceso con 503. La verificación de tokens emitidos por Firebase real queda pendiente. [Verificación](https://firebase.google.com/docs/auth/admin/verify-id-tokens) · [Revocación](https://firebase.google.com/docs/auth/admin/manage-sessions)
- **Autorización y límites.** El UID se toma del ID Token. El cliente carece de operaciones para asignar roles y resultados. Solicitudes de recursos ajenos se responden igual que recursos ausentes. Se limitan las páginas, los campos y el tiempo de espera de los proveedores. Los cambios sensibles comparten transacciones con sus comprobaciones de propiedad y consentimiento.
- **Datos privados.** Errores de validación y del proveedor omiten entradas privadas. Las respuestas privadas usan `no-store`. El arranque local deshabilita el access log de Uvicorn. El GPS tiene un documento privado independiente y se elimina al revocar o archivar según el alcance de la operación. [Privacidad](PRIVACY.md)
- **Verificación pendiente para despliegue.** Comprobar IAM, reglas e índices efectivos, límites de solicitudes y tamaños en el punto de entrada, HTTPS y observabilidad sin datos privados en proxies o plataformas. Definir plazos de retención y supresión definitiva antes de admitir datos de hogares. El transporte multimedia sigue reservado hasta verificar los controles correspondientes.

## Controles obligatorios al implementar cada módulo

- **Identidad y propiedad.** Validar los ID tokens de Firebase Authentication y derivar la identidad del token. Autorizar por propietario antes de leer, listar, actualizar o eliminar viviendas, inspecciones y reportes, también en conexiones WebSocket y herramientas del agente. Aplicar privilegio mínimo a la identidad de servicio. Las operaciones de servidor de Firestore pueden omitir las Security Rules, por lo que FastAPI debe comprobar explícitamente los permisos. [Reglas de seguridad de Cloud Firestore](https://firebase.google.com/docs/firestore/security/get-started)
- **Entradas, transporte y recursos.** Validar esquemas de entrada y salida. Limitar frecuencia, concurrencia, tamaños, formatos y duración. Requerir HTTPS y WSS en producción y revisar orígenes WebSocket. Aplicar el ciclo de limpieza descrito en la política de privacidad.
- **Secretos y observabilidad.** Gestionar secretos fuera del repositorio. Evitar tokens, credenciales, multimedia, ubicaciones exactas y datos identificables en mensajes de error, logs, trazas y monitoreo. Usar códigos de estado y métricas operativas sin cargas privadas.
- **Aislamiento del agente.** Tratar contenido recuperado, datos multimedia y salidas del modelo como entradas no confiables. Separar instrucciones del sistema y datos, prevenir prompt injection, exponer herramientas delimitadas y verificar argumentos, permisos, resultados y efectos en el backend. Gemini queda fuera del acceso directo a credenciales y bases de datos.
- **Retención y respuesta.** Definir plazos para reportes estructurados, supresión de datos cuando corresponda y alcance en copias autorizadas. Preparar gestión de incidentes con detección, contención, responsables, recuperación y evaluación de comunicaciones aplicables.

## Criterios de aceptación para futuras etapas

Cada etapa debe incorporar y ejecutar las pruebas de privacidad y seguridad aplicables a lo que introduce. Usar datos sintéticos y registrar comandos, resultados y alcance. Un control requerido pendiente impide dar por aprobada la funcionalidad que lo necesita.

| Cambio | Evidencia mínima de aceptación |
| --- | --- |
| Firebase y contratos de persistencia | Configuración y credenciales fuera del código y los logs. Pruebas de rechazo a campos no autorizados en los esquemas que se incorporen. |
| Identidad y recursos privados | Rechazo de tokens ausentes, inválidos o expirados. Probar que un usuario ajeno no puede acceder ni modificar recursos ni reportes de otro, incluidas listas y rutas WebSocket cuando existan. |
| Cámara, archivos y ubicación | Probar que falta de autorización o revocación detiene el tratamiento. Verificar límites y detección de archivos cuyo contenido no coincide con el formato declarado. |
| Gemini y multimedia | Probar el bloqueo de multimedia privada sin configuración de proveedor aprobada, la ausencia de datos personales innecesarios en el envío y la exclusión de multimedia y respuestas crudas en Firestore, logs y artefactos. Probar limpieza en éxito, error, cancelación, desconexión y recuperación de residuos. Si se usa Files API, verificar solicitud de borrado y manejo de fallos. |
| Agente y correcciones | Probar el rechazo de instrucciones incrustadas y llamadas a herramientas no autorizadas, la validación de resultados y que evidencia insuficiente no confirma una corrección. |
| Comunidad y producción | Probar supresión de grupos pequeños y reidentificación por filtros combinados, HTTPS/WSS, saneamiento de logs, eliminación y retención acordadas y el procedimiento de incidentes. |

La suite cubre la base HTTP, configuración, autenticación con dobles, acceso cruzado, protección de campos, revocación y contratos de Firestore. El registro de cambios distingue las verificaciones locales de las externas. [Registro de cambios](../CHANGELOG.md) · [Privacidad](PRIVACY.md) · [IA responsable](RESPONSIBLE_AI.md)

## Evidencia de 0.4.0

`tests/test_block03_04.py` comprueba lo siguiente:

- Propiedad (404 cruzado), estado, modo y otorgamiento (`consent_changed`) en `analyze`, `verify` y `live/session`.
- Rechazo de campos adicionales.
- Formato real distinto del declarado (415), límites de bytes y `Content-Length` (413).
- Filtro de salidas del modelo con reintentos y 502.
- Ausencia de multimedia y tokens en Firestore y logs, y errores del proveedor ocultos.
- Clave fuera de `repr`.
- Emulador de Auth restringido a `development` o `test` con loopback, y tokens sin firma rechazados en `production`.

Las instrucciones incrustadas en imágenes se tratan como datos: el prompt lo indica y la salida se valida con esquema y filtro. Esa resistencia no está probada con el modelo real.

## Evidencia del Bloque 03A

`tests/test_guidance.py` comprueba lo siguiente:

- Rechazo sin token y de campos adicionales.
- Derivación sin llamada al modelo ante preguntas clínicas o intentos de inyección.
- Ocultamiento de correos y teléfonos en el prompt y neutralización de delimitadores.
- Rechazo de salidas con dosis, medicamentos o enlaces, y respuesta de respaldo ante fallos del proveedor.
- Ausencia de la pregunta en los logs.
- Clave del modelo oculta en `repr` y enviada solo en encabezado.
- Agregados sin edad, sexo ni localidad.

Pendientes: límite de frecuencia por usuario y la prueba real con el proveedor.
