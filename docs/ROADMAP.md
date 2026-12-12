# Roadmap de Rikuy

- [x] **Parte 01 — Configuración inicial.** FastAPI, configuración, Swagger y pruebas básicas.
- [x] **Parte 01.1 histórica.** Políticas de privacidad, seguridad e IA responsable y verificación de la base HTTP.
- [x] **Base Firebase.** SDK instalado, cliente asíncrono, readiness y reglas restrictivas locales.
- [x] **Bloque 02 local.** Firebase ID Tokens, perfiles, viviendas, ambientes, GPS opcional, consentimientos e inspecciones iniciales.
- [ ] **Integración del Bloque 02.** Confirmar Firestore en el emulador, readiness remota, autenticación real y reglas e índices del proyecto de destino. [Estado de verificación](../CHANGELOG.md)
- [x] **Bloque 03 local — Gemini multimodal.** Fotos y videos sintéticos en memoria, conocimiento oficial, detecciones, resumen y prueba simulada de análisis y persistencia.
- [ ] **Integración del Bloque 03.** Validar fotos y video con la clave autorizada, comprobar disponibilidad y sesión sintética de Gemini Live, y completar la revisión de privacidad antes de admitir multimedia privada. [Configuración de Gemini](GEMINI_SETUP.md)
- [ ] **Bloque 04 — Gemini Live.** WebSockets, alertas visuales y de voz, deduplicación, interrupciones y reconexión.
- [ ] **Bloque 05 — Datos abiertos y riesgos geográficos.** Fuentes oficiales, distritos, dengue, inundaciones, modo vivienda inundada y centros de salud.
- [ ] **Bloque 06 — Prevención y seguimiento.** Acciones, correcciones, historial, recordatorios, orientación sanitaria y agregados comunitarios.

## Aceptación obligatoria para futuras partes

Cada etapa debe incorporar y ejecutar las pruebas de privacidad y seguridad aplicables a sus cambios y registrar sus resultados. Los flujos futuros necesitan evidencia de minimización y validación de datos, autorización, limpieza y exclusión de multimedia, supervisión humana y controles de publicación según corresponda. Un control requerido sin verificar mantiene pendiente la funcionalidad afectada. [Matriz de pruebas](SECURITY.md#criterios-de-aceptación-para-futuras-etapas) · [Privacidad](PRIVACY.md) · [Uso responsable de IA](RESPONSIBLE_AI.md)
