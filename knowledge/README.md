# Fuentes oficiales de Rikuy

Esta carpeta guarda los archivos fuente originales. Git los excluye por su tamaño. Versiona solo este README y los derivados de `app/modules/guidance/data/`.

| Archivo | Fuente | SHA-256 | Uso |
| --- | --- | --- | --- |
| `7497.pdf` | NTS N.° 211-MINSA/DGIESP-2024, aprobada por R.M. N.° 175-2024-MINSA, octubre de 2024. Versión digital: https://bvs.minsa.gob.pe/local/MINSA/7497.pdf | `1b52fbb11c8318a9bdf073ec10a33c85868f993c6b7daba826b3076fbd4a0725` | Extractos literales de prevención en `knowledge_base.json` |
| `datos_abiertos_vigilancia_dengue_2000_2025_0.csv` | Datos abiertos de vigilancia de dengue 2000-2025. **Pendiente:** publicador, URL y fecha de descarga | `7865e8b2f5a7aef1e8dce159444891f2c2e59b311d574f28c55aaca5a9abb8ba` | Agregados por distrito en `dengue_district_stats.json` |

## Obtener los archivos

- **PDF:** descárgalo de la versión digital oficial (enlace de la tabla) en `knowledge/7497.pdf` y comprueba el hash con `shasum -a 256 knowledge/7497.pdf`.
- **CSV:** descárgalo del portal de datos abiertos de donde lo obtuvo el equipo (pendiente de registrar) en `knowledge/` con el mismo nombre y comprueba el hash.

No van a Git: el CSV pesa 128 MB, por encima del límite de 100 MB por archivo de GitHub, y el PDF pesa 9 MB. Los derivados versionados (`knowledge_base.json`, de 16 KB, y `dengue_district_stats.json`, de 1 MB) bastan para ejecutar el backend.

## Regenerar y verificar

```bash
.venv/bin/python scripts/verify_knowledge.py      # cada fragmento curado debe aparecer literal en el PDF
.venv/bin/python scripts/build_dengue_stats.py    # recalcula agregados; descarta edad, sexo y localidad
```

## Pendientes

- **CSV:** registrar el publicador, la URL, la fecha de descarga, la fecha de corte y el diccionario de datos. También hay que confirmar el significado de `tipo_dx` (C/P), `semana` y `ubigeo`.
- **Páginas de gob.pe** (`/es/n/1331031`, `/es/p/21594`, `/es/p/63165`): el sitio bloqueó la lectura automatizada (HTTP 418). Hay que guardarlas aquí como PDF o texto y curarlas con el mismo procedimiento.
- **Revisión del equipo:** validar la selección de extractos de la NTS antes de usarlos en una demostración pública.
