# Arquitectura de Rikuy

Rikuy acompaña a las familias peruanas en la inspección preventiva de su vivienda, el registro de posibles criaderos y el seguimiento de acciones correctivas. La aplicación web responsive se desarrolla por separado con Next.js, React y TypeScript.

## Implementado en la Parte 01

FastAPI sirve `GET /`, `GET /health`, Swagger UI, ReDoc y OpenAPI. `app/main.py` compone la aplicación y el middleware CORS. `app/api/health.py` define el contrato del estado de proceso. `app/core/config.py` valida opciones de entorno. `app/__main__.py` aplica host y puerto al arrancar Uvicorn. Pytest ejercita los contratos HTTP y la configuración local.

## Decisiones vigentes desde la Parte 01.1

La multimedia se procesa de forma temporal. La persistencia de inspecciones en Firestore se limita a reportes estructurados validados. El procesamiento privado con Gemini queda condicionado a la comprobación documentada de proveedor, configuración y transferencias. Estas decisiones se aplicarán al implementar los módulos. [Privacidad](PRIVACY.md) · [Seguridad](SECURITY.md)

## Arquitectura actual y futura

Las líneas continuas representan flujos implementados localmente. El adaptador Gemini del Bloque 03 se verifica con dobles y admite únicamente muestras sintéticas. Las punteadas representan integraciones de bloques posteriores.

```mermaid
flowchart LR
    Browser["Frontend web Next.js"] -->|"HTTPS REST"| API["FastAPI"]
    Browser -->|"Registro e inicio de sesión"| Auth["Firebase Authentication"]
    API -->|"Validación y revocación"| Auth
    API -->|"Sonda y datos de negocio"| Firestore["Cloud Firestore"]
    Reports["Reportes validados con Pydantic"] -->|"Persistencia estructurada"| Firestore
    Browser -.->|"WebSocket de inspección"| Live["Sesiones en FastAPI"]
    API -->|"Fotos y videos sintéticos temporales"| Gemini["Gemini API"]
    Live -.->|"Fotogramas temporales"| GLive["Gemini Live API"]
    API --> Engine["Lógica compartida de inspección"]
    Live -.-> Engine
    Engine --> Reports
    Engine --> Knowledge["Base de conocimiento oficial"]
    API -.-> Geo["Datos abiertos y análisis geográfico"]
```

- **Identidad y persistencia.** FastAPI valida ID Tokens de Firebase Authentication antes de acceder a datos de negocio. Firebase Cloud Messaging se evaluará para recordatorios compatibles con el navegador.
- **Inspecciones.** Fotos y video de demo comparten el esquema, la clasificación, la validación y las recomendaciones. La cámara podrá reutilizar estos controles. Las observaciones se limitan al material recibido. [Arquitectura multimodal](AI_ARCHITECTURE.md)
- **Sesiones en vivo.** FastAPI mantendrá sesiones con Gemini Live y enviará eventos de inspección por WebSocket. El módulo controlará frecuencia, duplicados y liberación de recursos. La reconexión de multimedia privada iniciará una sesión nueva sin retransmitir fotogramas anteriores.
- **Conocimiento y datos abiertos.** La base de conocimiento recogerá fuentes oficiales con procedencia, actualización y cobertura. El agente consultará mediante herramientas con contratos y permisos explícitos. El módulo epidemiológico preservará la metodología de los datos distritales.
- **Ubicación.** La API acepta coordenadas opcionales del navegador o de una selección manual con consentimiento. El cruce con capas oficiales queda pendiente e incluirá procedencia, fecha, cobertura y limitaciones.
- **Multimedia y verificación.** Las fotos, videos, audios y fotogramas se procesarán preferentemente en memoria. Los temporales indispensables se eliminarán al terminar, también ante errores, cancelaciones y desconexiones. Para verificar una corrección se combinarán el hallazgo estructurado y la acción previa con una foto nueva temporal. Las comparaciones directas usarán dos fotos de una misma solicitud temporal.
- **Privacidad.** Los módulos privados limitarán el acceso por identidad y vivienda. El panel comunitario publicará agregados y deberá evaluar reidentificación en grupos pequeños o mediante filtros combinados. [Privacidad](PRIVACY.md) · [Uso responsable de IA](RESPONSIBLE_AI.md)
- **Separación de responsabilidades.** Los routers expondrán contratos Pydantic, los servicios aplicarán reglas de negocio, los repositorios encapsularán Firestore y los adaptadores encapsularán servicios externos. Las integraciones se incorporarán junto con sus pruebas. El posible despliegue en Cloud Run se evaluará en la etapa de entrega.

## Integración en la Parte 02

El código y el entorno virtual de desarrollo se usan desde `D:\RIKUY\backend`. Git y GitHub conservan el historial de los bloques. [Flujo de desarrollo](../AGENTS.md)

Cada `lifespan` de FastAPI administra un `FirebaseRuntime`. Con Firebase habilitado, un hilo de trabajo prepara credenciales y construye una aplicación de Firebase con nombre propio y un cliente asíncrono para el ID de base configurado. El cliente ejecuta sus operaciones de red en el bucle de FastAPI. `get_firestore_client()` devuelve la misma instancia a los servicios del proceso. La inicialización concurrente del mismo runtime se serializa. Al terminar, se cierra el transporte gRPC si fue creado y se elimina la aplicación Firebase que pertenece a ese runtime. Cada reinicio, worker y contexto de pruebas inicia su propio ciclo. La referencia interna al transporte perezoso se concentra en `client.py` y debe revisarse al actualizar el cliente de Firestore. [Referencia del cliente asíncrono](https://firebase.google.com/docs/reference/admin/python/firebase_admin.firestore_async)

La configuración deshabilitada evita importar e inicializar el SDK. Pydantic detiene el arranque ante una configuración inválida, incluida la combinación de Firebase obligatorio y deshabilitado. Si la configuración es válida y el SDK falla al inicializarse, un despliegue obligatorio interrumpe el arranque y uno opcional conserva el proceso con `/ready` en HTTP 503 hasta reiniciar. Tras una inicialización satisfactoria, una indisponibilidad remota degrada `/ready` y el proceso sigue sirviendo `/health`.

La sonda hace `get()` de `_rikuy_system/readiness` con una máscara de un campo. Una respuesta válida indicando que el documento está ausente también confirma conectividad y permiso de lectura. Acota la operación con el plazo del RPC y un límite `asyncio`, deshabilita reintentos del SDK y reutiliza resultados positivos y negativos durante dos segundos por proceso. Las solicitudes simultáneas comparten la lectura mediante un bloqueo asíncrono. Los errores públicos y los logs de la aplicación omiten mensajes del proveedor. [Lectura asíncrona](https://docs.cloud.google.com/python/docs/reference/firestore/latest/google.cloud.firestore_v1.async_document.AsyncDocumentReference)

El modo emulador usa credenciales anónimas, un proyecto `demo-*` y una dirección loopback. Durante la construcción del cliente se asigna temporalmente `FIRESTORE_EMULATOR_HOST` para que el SDK capture el destino. Un bloqueo entre inicializaciones de Rikuy protege la asignación y se restaura el valor anterior. Si otros componentes del proceso construyen clientes Firestore por su cuenta, deben evitar hacerlo durante esa inicialización. El modo remoto rechaza una variable de emulador presente en el proceso. Producción queda preparada para ADC mediante identidad de servicio. [Guía de configuración](FIREBASE_SETUP.md)

## Datos de negocio del Bloque 02

`app/api/dependencies.py` conecta la identidad verificada, la configuración y el repositorio al cliente administrado por el `lifespan`. Los routers de `app/modules` definen entradas y respuestas Pydantic. Los servicios aplican reglas de propiedad, dependencia de la vivienda, consentimiento y transiciones. `app/infrastructure/firestore/repository.py` implementa lecturas paginadas y transacciones asíncronas. [API](API_CONTRACT.md) · [Modelo de datos](FIRESTORE_SCHEMA.md)

Las colecciones futuras incorporarán esquemas y permisos al implementar sus flujos.

| Colección | Finalidad |
| --- | --- |
| `actions` | Acciones preventivas |
| `verifications` | Resultados de correcciones |
| `districts` | Información territorial |
| `dengue_cases` | Datos epidemiológicos |
| `risk_assessments` | Evaluaciones de exposición y riesgo |
| `flood_zones` | Referencias geográficas |
| `weather_alerts` | Alertas oficiales |
| `knowledge_base` | Conocimiento preventivo |
| `health_centers` | Establecimientos de salud |
| `notifications` | Recordatorios |

Usar identificadores únicos, propietario explícito donde corresponda y timestamps de servidor en UTC. Validar los documentos con Pydantic, paginar consultas, agregar índices conforme a los patrones de acceso y usar operaciones atómicas para cambios relacionados. Aplicar autorización por recurso y roles, minimización, eliminación y retención, con versionado de esquemas cuando se requiera migrar documentos. [Privacidad](PRIVACY.md) · [Seguridad](SECURITY.md)
