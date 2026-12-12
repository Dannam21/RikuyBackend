# Roadmap de Rikuy

- [x] **Parte 01 — Configuración inicial.** FastAPI, configuración, Swagger y pruebas básicas.
- [x] **Parte 01.1 histórica.** Políticas de privacidad, seguridad e IA responsable y verificación de la base HTTP.
- [x] **Base Firebase.** SDK instalado, cliente asíncrono, readiness y reglas restrictivas locales.
- [x] **Bloque 02 local.** Firebase ID Tokens, perfiles, viviendas, ambientes, GPS opcional, consentimientos e inspecciones iniciales.
- [x] **Completar inspecciones (0.4.0).** `POST /api/inspections/{id}/complete` con transacción.
- [ ] **Integración del Bloque 02.** Avance 0.4.0: lectura real de Firestore, reglas efectivas confirmadas, emulador de Auth admitido. Pendiente: flujo con tokens reales y despliegue de índices. Confirmar Firestore en el emulador, readiness remota, autenticación real y reglas e índices del proyecto de destino. [Estado de verificación](../CHANGELOG.md)
- [x] **Bloque 03A local — Conocimiento oficial y orientación preventiva.** Extractos verificados de la NTS 211, agregados distritales de vigilancia y agente de orientación con Gemma opcional y desactivado. Pendientes: fuente del CSV, páginas de gob.pe, revisión del equipo y habilitación del proveedor. [Registro](../CHANGELOG.md)
- [x] **Bloque 03 local — Fotos y verificación (0.4.0).** `analyze` y `verify` con salida estructurada, saneamiento en memoria, filtro de seguridad, modo demo y bloqueo de multimedia privada. Pendiente: prueba con el proveedor real y video.
- [ ] **Bloque 03 — Gemini multimodal (resto).** Fotos y videos temporales, conocimiento oficial de MINSA, salidas validadas y recomendaciones. Verificar tratamiento y retención antes de enviar multimedia privada.
- [x] **Bloque 04 local — Token efímero (0.4.0).** `POST /api/live/session` con configuración fijada y sin reanudación. Pendiente: token real y cliente del navegador.
- [ ] **Bloque 04 — Gemini Live (resto).** WebSockets, alertas visuales y de voz, deduplicación, interrupciones y reconexión.
- [ ] **Bloque 05 — Datos abiertos y riesgos geográficos.** Fuentes oficiales, distritos, dengue, inundaciones, modo vivienda inundada y centros de salud.
- [ ] **Bloque 06 — Prevención y seguimiento.** Acciones, correcciones, historial, recordatorios, orientación sanitaria y agregados comunitarios.

## Aceptación obligatoria para futuras partes

Cada etapa debe incorporar y ejecutar las pruebas de privacidad y seguridad aplicables a sus cambios y registrar sus resultados. Los flujos futuros necesitan evidencia de minimización y validación de datos, autorización, limpieza y exclusión de multimedia, supervisión humana y controles de publicación según corresponda. Un control requerido sin verificar mantiene pendiente la funcionalidad afectada. [Matriz de pruebas](SECURITY.md#criterios-de-aceptación-para-futuras-etapas) · [Privacidad](PRIVACY.md) · [Uso responsable de IA](RESPONSIBLE_AI.md)
