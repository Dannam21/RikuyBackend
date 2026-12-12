# Base preventiva oficial

La revisión del 12 de diciembre de 2026 seleccionó orientaciones de MINSA, DIGESA y OPS que pueden aplicarse a objetos observados en casa. `sources.json` identifica las fuentes. `dengue_prevention.json` detalla IDs, categorías, condiciones, acciones, procedencia, fecha de consulta y limitaciones. Una fecha de publicación nula indica que no se verificó una fecha exacta en el material consultado.

| Material | Uso en Rikuy |
| --- | --- |
| Orientación peruana sobre criaderos | Almacenamiento de agua y floreros. [MINSA](https://www.gob.pe/21594-dengue-que-son-los-criaderos) |
| Orientación para revisar la vivienda | Objetos en desuso, llantas, botellas y recipientes que acumulan agua. [MINSA](https://www.gob.pe/institucion/minsa/noticias/1341720-como-prevenir-en-el-hogar-la-aparicion-del-zancudo-que-transmite-el-dengue) |
| Cartilla ante lluvias | Canaletas y limpieza de bebederos. [DIGESA](https://www.digesa.minsa.gob.pe/Boletines/agua/CARTILLA_DENGUE.pdf) |
| Rotafolio sobre dengue | Desagües domésticos accesibles. [OPS](https://www.paho.org/sites/default/files/2024-01/rotafolio-dengue.pdf#page=7) |

Se usan paráfrasis aplicables a prevención ambiental. Los patios, azoteas, lavanderías y jardines son contextos del objeto visible. La base carece de información epidemiológica o cobertura para inundaciones, dosificaciones, control químico o tratamiento médico.

El contexto que recibe Gemini contiene una lista breve de medidas candidatas. Devuelve un ID permitido para la categoría o un valor nulo. El servidor comprueba que el ID exista, que la categoría corresponda y que la procedencia coincida con el catálogo registrado. Las frases para solicitar revisión o una toma nueva se generan localmente como indicaciones de uso.

Para actualizar la base, revisa la fuente original, registra fecha y alcance, conserva IDs usados en detecciones o documenta su sustitución y ejecuta las pruebas de referencias. Las detecciones conservan el texto y la referencia validados al guardar.
