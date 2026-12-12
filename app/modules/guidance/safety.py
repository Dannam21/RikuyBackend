"""Controles de alcance sanitario, minimización y validación de salidas del modelo.

Los patrones son deliberadamente conservadores: ante la duda, Rikuy deriva al establecimiento
de salud en lugar de responder. Un falso positivo produce una derivación, que es segura.
"""

import re

from app.modules.guidance.knowledge import fold

CLINICAL_PATTERNS = [
    r"\bfiebre", r"\bsintoma", r"\bdolor", r"\bvomit", r"\bsangr", r"\bsarpullido", r"\berupcion",
    r"\bronch", r"\bmanchas? (rojas?|en la piel)", r"\bdiagnost", r"\btengo dengue", r"\btiene dengue",
    r"\bmedicament", r"\bmedicina", r"\bpastilla", r"\btableta", r"\bdosis",
    r"\bparacetamol", r"\bibuprofeno", r"\baspirina", r"\bantibiotic", r"\bcorticoide", r"\bantiinflamatori",
    r"\bsuero", r"\bhidrat", r"\bplaqueta", r"\bhospital", r"\bemergencia", r"\bgrave",
    r"tratamiento (del|para el|contra el) dengue", r"\bcurar", r"\bcura\b", r"\bme siento", r"\bmareo",
    r"\bdecaimiento", r"\bsomnolencia",
]
OUTPUT_FORBIDDEN = [
    r"\bmg\b", r"\bml\b", r"\bdosis", r"\bparacetamol", r"\bibuprofeno", r"\baspirina", r"\bantibiotic",
    r"\bcorticoide", r"\bdiagnost", r"\bprescrib", r"\btableta", r"\bpastilla", r"https?://", r"www\.",
]
CLINICAL = re.compile("|".join(CLINICAL_PATTERNS))
FORBIDDEN = re.compile("|".join(OUTPUT_FORBIDDEN))
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
LONG_NUMBER = re.compile(r"\+?\d[\d\s-]{6,}\d")
MAX_OUTPUT_CHARS = 1500


def requires_referral(question: str) -> bool:
    return CLINICAL.search(fold(question)) is not None


def redact(question: str) -> str:
    question = EMAIL.sub("[dato omitido]", question)
    question = LONG_NUMBER.sub("[dato omitido]", question)
    return question.replace("<", " ").replace(">", " ")


def validate_output(text: str) -> str | None:
    cleaned = text.strip()
    if not cleaned or len(cleaned) > MAX_OUTPUT_CHARS or FORBIDDEN.search(fold(cleaned)):
        return None
    return cleaned
