"""Consulta de agregados distritales de vigilancia de dengue precalculados."""

import json
from functools import cache
from pathlib import Path
from typing import Any

from app.modules.guidance.knowledge import DATA_DIR, fold
from app.modules.guidance.schemas import DatasetSource, DistrictMatch, DistrictStats, DistrictSummary

STATS_FILE = DATA_DIR / "dengue_district_stats.json"


@cache
def load_stats(path: Path = STATS_FILE) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def is_known_district(ubigeo: str) -> bool:
    return len(ubigeo) == 6 and ubigeo.isdigit() and ubigeo in load_stats()["districts"]


def search_districts(query: str, limit: int = 20) -> list[DistrictMatch]:
    """Coincidencias por nombre de distrito (primero las que empiezan igual), provincia o departamento."""
    needle = fold(query).strip()
    ranked = []
    for ubigeo, district in load_stats()["districts"].items():
        name = fold(district["district"])
        place = fold(f"{district['province']} {district['department']}")
        if name.startswith(needle):
            ranked.append((0, name, ubigeo, district))
        elif needle in name:
            ranked.append((1, name, ubigeo, district))
        elif needle in place:
            ranked.append((2, name, ubigeo, district))
    ranked.sort(key=lambda item: item[:2])
    return [
        DistrictMatch(ubigeo=ubigeo, district=d["district"], province=d["province"], department=d["department"])
        for _, _, ubigeo, d in ranked[:limit]
    ]


def dataset_source(stats: dict[str, Any]) -> DatasetSource:
    return DatasetSource.model_validate(stats["dataset"])


def district_stats(ubigeo: str, stats: dict[str, Any] | None = None) -> DistrictStats | None:
    stats = stats if stats is not None else load_stats()
    district = stats["districts"].get(ubigeo)
    if district is None:
        return None
    return DistrictStats(ubigeo=ubigeo, dataset=dataset_source(stats), **district)


def district_summary(ubigeo: str, stats: dict[str, Any] | None = None) -> DistrictSummary | None:
    stats = stats if stats is not None else load_stats()
    detail = district_stats(ubigeo, stats)
    if detail is None:
        return None
    latest_year = stats["dataset"]["year_range"][1]
    by_year = {entry.year: entry.total for entry in detail.yearly}
    return DistrictSummary(
        ubigeo=ubigeo,
        department=detail.department,
        province=detail.province,
        district=detail.district,
        latest_year=latest_year,
        latest_year_total=by_year.get(latest_year, 0),
        previous_year_total=by_year.get(latest_year - 1, 0),
        dataset=detail.dataset,
    )


def describe(summary: DistrictSummary) -> str:
    year = summary.latest_year
    return (
        f"Distrito {summary.district} ({summary.province}, {summary.department}): "
        f"{summary.latest_year_total} casos de dengue notificados en {year} y "
        f"{summary.previous_year_total} en {year - 1} según los datos abiertos de vigilancia. "
        "Las cifras del último año pueden estar incompletas."
    )
