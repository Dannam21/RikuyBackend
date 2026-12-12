# Uso responsable de IA

## Estado actual

La Parte 01.1 documenta requisitos. La aplicación actual carece de modelos, agente y análisis de multimedia. Las evaluaciones de calidad se harán con casos sintéticos o preparados por el equipo sin datos personales identificables.

## Requisitos obligatorios

| Principio | Aplicación en Rikuy |
| --- | --- |
| Transparencia | Identificar los análisis realizados con IA. Explicar propósito, alcance observado, límites y participación del proveedor antes de usar la función. |
| Privacidad y consentimiento | Minimizar la captura, excluir personas y datos ajenos a la finalidad y solicitar autorización informada antes de cámara, archivos o ubicación. Aplicar la política de privacidad. |
| Supervisión humana | Permitir a los usuarios revisar, corregir o rechazar hallazgos. Exigir revisión humana para las decisiones sensibles. Registrar la confirmación explícita del usuario de forma diferenciada de una verificación por IA. |
| No discriminación | Evaluar factores ambientales relevantes. Queda prohibido clasificar personas por apariencia, nivel económico, origen, género, etnia o condiciones de vivienda. |
| Explicabilidad | Describir qué se observó, dónde cuando sea posible, cómo se relaciona con la recomendación y qué fuente oficial la respalda. |
| Incertidumbre | Expresar evidencia insuficiente y evitar porcentajes de precisión o confianza inventados. La presencia de larvas requiere evidencia verificable. Limitar cualquier ausencia de riesgo visible a la zona examinada. |
| Seguridad sanitaria | Limitar Rikuy a prevención ambiental. Excluir el diagnóstico, las prescripciones y la sustitución de la atención profesional. Una eventual orientación sanitaria se basará en fuentes oficiales verificadas y su diseño se revisará antes de incorporar IA en ese flujo. |

Las instrucciones en imágenes, archivos, texto recuperado y respuestas del modelo se tratan como datos no confiables. La lógica del backend valida esquemas y autorización antes de ejecutar herramientas o persistir hallazgos. Las recomendaciones deberán estar respaldadas por referencias verificables y admitir revisión humana. [Privacidad](PRIVACY.md) · [Seguridad](SECURITY.md)

## Verificación de correcciones

Recuperar el hallazgo estructurado y la acción recomendada con autorización por propietario. Recibir temporalmente una foto nueva y evaluar si lo visible es compatible con la corrección. Actualizar la acción cuando la evidencia sea suficiente o registrar por separado la confirmación explícita del usuario. Liberar la imagen incluso ante fallos y guardar solo el resultado estructurado. Ante evidencia insuficiente, conservar la incertidumbre y evitar afirmar que el objeto es el mismo. Si se pide una comparación visual directa, ambas fotografías deberán llegar en la misma solicitud temporal y eliminarse al finalizar.

## Marco normativo y clasificación pendiente

La Ley N.º 31814 y su reglamento establecen el marco peruano para IA. La evaluación del riesgo debe contrastar la finalidad de prevención ambiental, los datos tratados, las personas afectadas y las decisiones reales con los supuestos del reglamento, incluidos los artículos 23 y 24. Revisar posibles cambios al introducir orientación sanitaria, herramientas del agente o panel comunitario. Documentar obligaciones aplicables y la justificación funcional con validación legal. La Parte 01.1 deja abierta la clasificación y cualquier declaración de cumplimiento. [Ley N.º 31814, texto oficial](https://leyes.congreso.gob.pe/Documentos/2021_2026/ADLP/Texto_Consolidado/31814-TXM.pdf) · [D.S. N.º 115-2025-PCM, El Peruano](https://busquedas.elperuano.pe/dispositivo/NL/2436426-1) · [Ficha oficial del reglamento](https://www.gob.pe/institucion/pcm/normas-legales/7133522-115-2025-)

La revisión inicial identificó tres supuestos que deben contrastarse con la implementación real.

| Funcionalidad prevista | Punto de evaluación |
| --- | --- |
| Inspección ambiental y correcciones | La finalidad es identificar objetos y condiciones ambientales. Evaluar el impacto de omisiones o falsas alarmas, exposición de terceros y capacidad del usuario para corregir o descartar resultados. |
| Orientación sanitaria | Si el alcance pasara a evaluar síntomas, sugerir diagnósticos, priorizar atención o determinar acceso a servicios de salud, revisar expresamente los supuestos sanitarios del artículo 24 y las restricciones de Gemini para el uso clínico y el consejo médico. |
| Panel comunitario | Evaluar posibles impactos si los indicadores llegaran a usarse para focalizar hogares o priorizar el acceso a programas o servicios. El diseño actual limita la publicación a agregados. |

[Reglamento publicado en El Peruano](https://busquedas.elperuano.pe/dispositivo/NL/2436426-1) · [Términos de Gemini API](https://ai.google.dev/gemini-api/terms)

## DevFest Lima

Gemini será el componente central de las inspecciones multimodales. Al incorporar modelos y herramientas, registrar su versión y finalidad, modalidades, integraciones, funcionamiento del agente, fuentes y licencias, limitaciones, decisiones técnicas, medidas de seguridad y resultados comprobados de uso responsable. Las demostraciones usarán material sintético o preparado, sin datos personales identificables ni información confidencial.

El anuncio oficial de la edición 2026 identifica el evento y menciona Gemini entre sus temas. Las reglas específicas sobre desarrollo previo, reutilización y entregables quedan por confirmar con la organización antes de hacer afirmaciones de elegibilidad. Conservar el inventario de componentes ya existentes, incluida la base HTTP de la Parte 01 y estas políticas de la Parte 01.1, para su eventual declaración. [Evento oficial de GDG Lima](https://gdg.community.dev/events/details/google-gdg-lima-presents-hackathon-devfest-lima-2026/)

## Análisis visual y Live (0.4.0)

- **Transparencia.** Las respuestas reales llevan `ai_generated: true` y el modelo usado. El modo demo se identifica con `model: "demo"`.
- **Incertidumbre.** Las fotos oscuras o lejanas se marcan como `uncertain`. Rikuy nunca afirma ver larvas ni zancudos; el filtro rechaza esas afirmaciones. Una verificación con cualquier hallazgo restante no confirma la corrección (`needs_review`).
- **Alcance.** Solo se reportan recipientes y agua. Se ignoran personas, rostros y documentos. En Live, ante síntomas, Rikuy deriva al establecimiento de salud.
- **Supervisión humana.** La persona decide cuándo completar la inspección y puede declarar `result`.

## Bloque 03A — Orientación preventiva

- **Alcance.** El módulo responde solo sobre prevención ambiental, protección frente a picaduras y participación comunitaria. Usa extractos literales de la NTS N.° 211. Las preguntas sobre síntomas, diagnóstico o medicamentos reciben una derivación fija al establecimiento de salud, a la gratuidad de la atención y a la Central 113, sin evaluación ni priorización.
- **Modelo.** Gemma (`gemma-3-27b-it` por defecto) solo redacta. El backend elige las fuentes y las citas, valida la salida y vuelve al texto oficial si la salida falla o es insegura. Está desactivado por defecto.
- **Pendiente antes de habilitarlo:**
  - Revisión del equipo de los extractos y de los mensajes de derivación.
  - Contraste con el artículo 24 del reglamento de la Ley N.º 31814.
  - Evaluación con preguntas sintéticas reales.
  - Verificación de los términos del proveedor para uso relacionado con salud.
  - Ampliación de los patrones de derivación, que hoy son léxicos y conservadores.
