"""Filtro de salidas del análisis visual."""

import re

from app.modules.guidance.knowledge import fold
from app.modules.guidance.safety import FORBIDDEN

# Afirmaciones de haber visto larvas, pupas o zancudos ("se ven larvas", "hay zancudos", "con larvas").
SIGHTING = re.compile(
    r"\b(se ven?|veo|vemos|hay|observ\w*|con|tiene|tienen|contiene\w*|presencia de|detect\w*)\s+"
    r"(\w+\s+){0,2}(larvas?|pupas?|zancudos?|mosquitos?)\b"
)


def unsafe(texts: list[str]) -> bool:
    joined = fold(" ".join(texts))
    return FORBIDDEN.search(joined) is not None or SIGHTING.search(joined) is not None
