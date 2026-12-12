# Instrucciones para Codex en Rikuy

Rikuy es un proyecto del equipo D^2 para DevFest Lima. Ayuda a las familias a identificar posibles criaderos del mosquito transmisor del dengue y a dar seguimiento a acciones preventivas. Limita la orientación sanitaria a información oficial y derivación a establecimientos de salud. Quedan fuera del alcance el diagnóstico y la indicación de medicamentos o tratamientos.

## Desarrollo

- Desarrolla todas las etapas exclusivamente en `D:\RIKUY\backend`. Incorpora cada etapa al código existente. No crees directorios paralelos como `backend-parte03`, `backend-parte04`, `backend-final` o similares.
- Si hay problemas de permisos o escritura, detén la operación afectada e informa el bloqueo antes de crear directorios alternativos.
- Usa Git y GitHub para versionar el único backend. Excluye credenciales, archivos `.env`, entornos virtuales, cachés y multimedia privada.
- Revisa los archivos existentes, el entorno y la etapa autorizada antes de editar. Justifica los cambios sobre archivos existentes y respeta los proyectos ajenos.
- Implementa un bloque autorizado por vez. Avanza por sus etapas internas, ejecuta las pruebas, corrige los fallos, actualiza la documentación y registra los resultados reales. Espera autorización antes de iniciar el siguiente bloque.
- Usa Python 3.11 o superior según compatibilidad, FastAPI, Uvicorn, Pydantic, Pydantic Settings y Pytest. Integra las dependencias cuando las requiera la etapa. El frontend web utiliza Next.js, React y TypeScript.
- Usa Firestore como base de datos principal y Firebase Authentication como proveedor de identidad. Mantén las contraseñas exclusivamente en Firebase Authentication.
- Reutiliza el cliente asíncrono de Firestore del `lifespan` para operaciones de servidor. Mantén `/health` independiente de Firestore y usa `/ready` para sondear disponibilidad. Conserva las reglas iniciales de denegación para clientes directos hasta que se autorice otro diseño.
- Limita las pruebas de escritura al emulador local `demo-rikuy`, salvo autorización explícita para una base real aislada. Mantén los archivos de credenciales fuera del espacio de trabajo y prefiere la identidad de servicio con ADC en Cloud Run. Consulta [la guía de Firebase](docs/FIREBASE_SETUP.md).
- Usa Gemini API para fotos y videos, y Gemini Live API con WebSockets para cámara en tiempo real. Comparte contratos, validaciones y lógica de inspección entre adaptadores. Bloquea el envío de multimedia privada hasta verificar la compatibilidad del proveedor, la configuración y las transferencias.
- Limita el Bloque 03 a muestras sintéticas autorizadas por el servidor. Requiere autorización explícita antes de consumir cuota real y registra por separado diagnóstico offline, pruebas simuladas y experimentos con el proveedor.
- Mantén rutas, esquemas, servicios y persistencia separados según el tamaño de cada módulo. Usa nombres de código en inglés, anotaciones de tipo, validación con Pydantic y documentación del equipo en español.
- Conserva la procedencia, fecha y metodología de los datos oficiales. Documenta carencias de cobertura y evidencia. Evita inventar fuentes, cifras, hallazgos o estimaciones.
- Prohíbe conservar multimedia de viviendas en cualquier modalidad. Usa memoria o temporales aislados con limpieza garantizada y conserva solo reportes estructurados autorizados. Esta política prevalece sobre decisiones previas sobre evidencias.
- Protege credenciales, tokens, datos personales y ubicaciones precisas. Exclúyelos de logs, pruebas y archivos versionados. Verifica permisos y propiedad antes de acceder a datos privados o ejecutar herramientas del agente.
- Implementa y ejecuta las pruebas de privacidad y seguridad aplicables a cada etapa. Registra los resultados y mantén pendiente cualquier funcionalidad que carezca de un control obligatorio.
- Durante el flujo local, evita crear ramas, issues, commits o pushes. Solicita autorización antes de publicar código o desplegar servicios.

Antes de cada etapa, consulta [Arquitectura](docs/ARCHITECTURE.md), [Roadmap](docs/ROADMAP.md) y las políticas obligatorias de [Privacidad](docs/PRIVACY.md), [Uso responsable de IA](docs/RESPONSIBLE_AI.md) y [Seguridad](docs/SECURITY.md).
