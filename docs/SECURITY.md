# Seguridad del backend

## Medidas presentes

La base HTTP tiene valores predeterminados de loopback y `DEBUG=false`, configuración validada, CORS con orígenes explícitos y pruebas de aceptación y rechazo de orígenes. `.gitignore` excluye archivos de entorno locales, claves y temporales. CORS regula solicitudes desde navegadores. La autenticación y la autorización de recursos requerirán controles propios.

## Firestore en la Parte 02

- `firestore.rules` deniega el acceso directo a todos los documentos. Es una política local de referencia. Verifica las reglas efectivas en la consola y publica cualquier cambio con autorización. El SDK de servidor se rige por IAM y las futuras rutas privadas deberán verificar identidad, roles, permisos y propiedad en FastAPI. [Reglas de Firestore](https://firebase.google.com/docs/firestore/security/get-started)
- Guarda las credenciales fuera del espacio de trabajo y usa una identidad de servicio con ADC en Cloud Run. Excluye `.env`, archivos de cuenta de servicio, llaves, cachés y logs de los ZIP. Las rutas explícitas se validan tras resolver enlaces. Deshabilita los logs de depuración del proveedor cuando puedan contener credenciales, identificadores o cargas privadas. [Gestión de claves](https://cloud.google.com/iam/docs/best-practices-for-managing-service-account-keys) · [Guía de Firebase](FIREBASE_SETUP.md)
- `/ready` devuelve estados operativos y realiza una consulta acotada de lectura. El emulador se limita a desarrollo y pruebas con loopback y proyecto `demo-*`. Los tests unitarios sustituyen el SDK y la prueba de integración optativa usa solo el emulador.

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

Estos controles se implementan al llegar a su etapa. La suite verifica la base HTTP, la configuración local y los contratos de Firestore con dobles del SDK. [Privacidad](PRIVACY.md) · [IA responsable](RESPONSIBLE_AI.md)
