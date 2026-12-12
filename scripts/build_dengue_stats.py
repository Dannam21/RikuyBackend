"""Genera agregados distritales a partir del CSV de vigilancia de dengue.

Uso: .venv/bin/python scripts/build_dengue_stats.py [csv] [salida_json]

El CSV contiene una fila por caso notificado con edad, sexo y localidad. La salida
conserva solo conteos por distrito (ubigeo), año y semana epidemiológica. Edad, sexo,
localidad y código de localidad se descartan durante la lectura.
"""

import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = ROOT / "knowledge" / "datos_abiertos_vigilancia_dengue_2000_2025_0.csv"
DEFAULT_OUTPUT = ROOT / "app" / "modules" / "guidance" / "data" / "dengue_district_stats.json"
WEEKLY_YEARS = 3
EXPECTED_COLUMNS = [
    "departamento", "provincia", "distrito", "localidad", "enfermedad", "ano", "semana",
    "diagnostic", "tipo_dx", "diresa", "ubigeo", "localcod", "edad", "tipo_edad", "sexo",
]
CLASSIFICATION = {
    "DENGUE SIN SIGNOS DE ALARMA": "without_warning_signs",
    "DENGUE CON SIGNOS DE ALARMA": "with_warning_signs",
    "DENGUE GRAVE": "severe",
}
CASE_TYPE = {"C": "confirmed", "P": "probable"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def build(csv_path: Path) -> dict:
    yearly: dict[str, dict[int, Counter]] = defaultdict(lambda: defaultdict(Counter))
    weekly: dict[str, dict[int, Counter]] = defaultdict(lambda: defaultdict(Counter))
    names: dict[str, Counter] = defaultdict(Counter)
    rejected: Counter = Counter()
    accepted = 0
    max_week: dict[int, int] = {}

    with csv_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != EXPECTED_COLUMNS:
            raise ValueError(f"Columnas inesperadas: {reader.fieldnames}")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                rejected["column_count"] += 1
                continue
            ubigeo, year_text, week_text = row["ubigeo"], row["ano"], row["semana"]
            if not re.fullmatch(r"[0-9]{6}", ubigeo):
                rejected["ubigeo"] += 1
                continue
            if not re.fullmatch(r"(19|20)[0-9]{2}", year_text):
                rejected["year"] += 1
                continue
            if not re.fullmatch(r"[0-9]{1,2}", week_text) or not 1 <= int(week_text) <= 53:
                rejected["week"] += 1
                continue
            classification = CLASSIFICATION.get(row["enfermedad"])
            case_type = CASE_TYPE.get(row["tipo_dx"])
            if classification is None or case_type is None:
                rejected["category"] += 1
                continue
            year, week = int(year_text), int(week_text)
            counts = yearly[ubigeo][year]
            counts["total"] += 1
            counts[classification] += 1
            counts[case_type] += 1
            weekly[ubigeo][year][week] += 1
            names[ubigeo][(row["departamento"], row["provincia"], row["distrito"])] += 1
            max_week[year] = max(max_week.get(year, 0), week)
            accepted += 1

    if not accepted:
        raise ValueError("El CSV no contiene filas válidas")
    years = sorted(max_week)
    weekly_years = years[-WEEKLY_YEARS:]
    districts = {}
    for ubigeo in sorted(yearly):
        department, province, district = names[ubigeo].most_common(1)[0][0]
        districts[ubigeo] = {
            "department": department,
            "province": province,
            "district": district,
            "yearly": [
                {"year": year, **{key: counts.get(key, 0) for key in (
                    "total", "confirmed", "probable", "without_warning_signs", "with_warning_signs", "severe"
                )}}
                for year, counts in sorted(yearly[ubigeo].items())
            ],
            "weekly": [
                {"year": year, "weeks": [weekly[ubigeo][year].get(week, 0) for week in range(1, max_week[year] + 1)]}
                for year in weekly_years if year in weekly[ubigeo]
            ],
        }
    return {
        "schema_version": 1,
        "dataset": {
            "name": "Datos abiertos de vigilancia de dengue 2000-2025",
            "local_file": f"knowledge/{csv_path.name}",
            "file_sha256": sha256(csv_path),
            "processed_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "rows_accepted": accepted,
            "rows_rejected": dict(rejected),
            "year_range": [years[0], years[-1]],
            "last_week_by_year": {str(year): max_week[year] for year in years[-WEEKLY_YEARS:]},
            "methodology": (
                "Conteo de filas del CSV (casos notificados) por ubigeo de la columna 'ubigeo', año ('ano') "
                "y semana ('semana'). 'confirmed' y 'probable' provienen de tipo_dx C y P. La clasificación "
                "proviene de 'enfermedad'. Se descartan edad, sexo, localidad y código de localidad."
            ),
            "limitations": (
                "El publicador, la URL de descarga, la fecha de corte y el diccionario de datos están pendientes "
                "de registrar por el equipo. Se asume que el ubigeo corresponde al lugar asignado por la vigilancia "
                "y que la semana es epidemiológica; ambas interpretaciones deben confirmarse con el diccionario. "
                "Los datos del último año pueden estar incompletos o sujetos a reclasificación."
            ),
        },
        "districts": districts,
    }


def main() -> int:
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CSV
    output = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUTPUT
    result = build(csv_path)
    output.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    dataset = result["dataset"]
    print(f"{len(result['districts'])} distritos, {dataset['rows_accepted']} filas, rechazadas {dataset['rows_rejected']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
