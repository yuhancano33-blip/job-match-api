"""Rule-based matcher between a job offer and a candidate profile.

It works with Spanish and English offers: it detects technologies through a
catalogue of aliases, extracts the years of experience requested, guesses the
seniority and modality, and returns a 0-100 score with concrete advice.
No external services are called, so results are deterministic and testable.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# Canonical skill -> aliases as they appear in real offers (already normalized:
# lowercase, no accents).
SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "C#": ("c#", "csharp", "c sharp"),
    ".NET": (".net", "dotnet", "asp.net", "net core", ".net core", "net framework"),
    "Python": ("python",),
    "FastAPI": ("fastapi",),
    "Django": ("django",),
    "Flask": ("flask",),
    "Java": ("java", "spring boot", "spring"),
    "Node.js": ("node.js", "nodejs", "node", "express", "nestjs"),
    "JavaScript": ("javascript", "js", "ecmascript"),
    "TypeScript": ("typescript", "ts"),
    "Vue.js": ("vue", "vue.js", "vuejs", "nuxt"),
    "React": ("react", "react.js", "reactjs", "next.js", "nextjs"),
    "Angular": ("angular",),
    "Blazor": ("blazor",),
    "HTML/CSS": ("html", "css", "html5", "css3", "scss", "sass"),
    "SQL Server": ("sql server", "t-sql", "tsql", "mssql"),
    "PostgreSQL": ("postgresql", "postgres"),
    "MySQL": ("mysql", "mariadb"),
    "Oracle": ("oracle", "pl/sql", "plsql"),
    "MongoDB": ("mongodb", "mongo"),
    "Entity Framework": ("entity framework", "ef core"),
    "REST APIs": (
        "api rest",
        "apis rest",
        "rest api",
        "rest apis",
        "restful",
        "api restful",
        "servicios rest",
        "api",
        "apis",
        "web api",
    ),
    "GraphQL": ("graphql",),
    "Docker": ("docker", "contenedores", "containers"),
    "Kubernetes": ("kubernetes", "k8s"),
    "Azure": ("azure",),
    "AWS": ("aws", "amazon web services", "lambda", "ec2", "s3"),
    "GCP": ("gcp", "google cloud"),
    "Git": ("git", "github", "gitlab", "bitbucket"),
    "CI/CD": ("ci/cd", "integracion continua", "continuous integration", "github actions", "azure devops", "pipelines"),
    "Testing": (
        "pruebas unitarias",
        "unit tests",
        "unit testing",
        "pytest",
        "xunit",
        "jest",
        "tdd",
        "pruebas automatizadas",
    ),
    "Scrum": ("scrum", "agile", "agil", "agiles", "kanban"),
    "Generative AI": (
        "ia generativa",
        "inteligencia artificial generativa",
        "generative ai",
        "llm",
        "llms",
        "agentes de ia",
        "ai agents",
        "openai",
        "claude",
        "chatgpt",
        "copilot",
    ),
    "Power BI": ("power bi", "powerbi"),
    "Linux": ("linux", "bash"),
}

# Normalized forms of canonical names, so profile skills can be typed loosely.
_CANONICAL_LOOKUP: dict[str, str] = {}
for _canonical, _aliases in SKILL_ALIASES.items():
    for _alias in (_canonical, *_aliases):
        _CANONICAL_LOOKUP[_alias.lower()] = _canonical


def normalize(text: str) -> str:
    """Lowercase and strip accents, keeping symbols such as # . / +."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.lower()


def _alias_pattern(alias: str) -> re.Pattern[str]:
    # Word boundaries that also work for aliases with symbols (c#, .net, ci/cd).
    # A preceding "." is also excluded so "vue.js" is not read as "js".
    return re.compile(rf"(?<![a-z0-9.]){re.escape(alias)}(?![a-z0-9#+])")


# Phrases removed before testing a skill, to avoid false positives
# ("Azure DevOps" is a CI/CD tool, not Azure cloud experience).
_EXCLUSIONS: dict[str, tuple[str, ...]] = {"Azure": ("azure devops",)}

_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    canonical: [_alias_pattern(a) for a in aliases] for canonical, aliases in SKILL_ALIASES.items()
}

_YEARS_RE = re.compile(
    r"(?:minimo|al menos|mas de|over|at least|minimum)?\s*(\d{1,2})\s*(?:\+|a\s*\d{1,2}|-\s*\d{1,2})?\s*"
    r"(?:anos|ano|years|year|yrs)\b"
)
_SENIORITY_RULES = (
    ("semi senior", ("semi senior", "semisenior", "semi-senior", "ssr", "mid-level", "mid level", "middle")),
    ("senior", ("senior", "sr", "tech lead", "lead", "lider tecnico", "arquitecto", "principal engineer")),
    ("junior", ("junior", "jr", "trainee", "practicante", "aprendiz", "recien graduado", "entry level", "entry-level")),
)
_MODALITY_RULES = (
    ("hybrid", ("hibrido", "hibrida", "hybrid", "presencial y remoto")),
    ("remote", ("remoto", "remote", "teletrabajo", "desde casa", "home office", "work from home")),
    ("onsite", ("presencial", "on-site", "onsite", "en sitio", "in-office")),
)


@dataclass(frozen=True)
class Analysis:
    score: int
    verdict: str
    required_skills: list[str]
    matched_skills: list[str]
    missing_skills: list[str]
    extra_skills: list[str]
    required_years: int | None
    years_gap: float
    seniority: str
    modality: str | None
    advice: list[str]


def extract_skills(text: str) -> list[str]:
    """Canonical skills mentioned in a text, in catalogue order."""
    norm = normalize(text)
    found = []
    for skill, patterns in _PATTERNS.items():
        haystack = norm
        for phrase in _EXCLUSIONS.get(skill, ()):
            haystack = haystack.replace(phrase, " ")
        if any(p.search(haystack) for p in patterns):
            found.append(skill)
    return found


def canonical_skill(name: str) -> str:
    """Map a free-typed profile skill to its canonical name (unknown ones are kept)."""
    key = normalize(name).strip()
    return _CANONICAL_LOOKUP.get(key, name.strip())


def extract_required_years(text: str) -> int | None:
    """Highest plausible number of years requested in the offer."""
    values = [int(m.group(1)) for m in _YEARS_RE.finditer(normalize(text))]
    values = [v for v in values if 0 < v <= 15]
    return max(values) if values else None


def _contains_any(norm: str, keys: tuple[str, ...]) -> bool:
    return any(_alias_pattern(k.strip()).search(norm) for k in keys)


def detect_seniority(text: str, required_years: int | None) -> str:
    norm = normalize(text)
    for level, keys in _SENIORITY_RULES:
        if _contains_any(norm, keys):
            return level
    if required_years is None:
        return "unspecified"
    if required_years <= 1:
        return "junior"
    if required_years <= 3:
        return "semi senior"
    return "senior"


def detect_modality(text: str) -> str | None:
    norm = normalize(text)
    for modality, keys in _MODALITY_RULES:
        if _contains_any(norm, keys):
            return modality
    return None


def analyze(offer_text: str, profile_skills: list[str], years_experience: float) -> Analysis:
    required = extract_skills(offer_text)
    profile = {canonical_skill(s) for s in profile_skills}

    matched = [s for s in required if s in profile]
    missing = [s for s in required if s not in profile]
    extra = sorted(profile - set(required))

    coverage = len(matched) / len(required) if required else 0.0
    required_years = extract_required_years(offer_text)
    years_gap = max(0.0, (required_years or 0) - years_experience)

    # Each missing year costs 12 points, up to 48.
    penalty = min(48, round(years_gap * 12))
    score = max(0, min(100, round(coverage * 100) - penalty))

    if not required:
        verdict = "No se detectaron tecnologías en la oferta: revísala manualmente."
    elif score >= 70:
        verdict = "Alta coincidencia: postúlate."
    elif score >= 45:
        verdict = "Coincidencia media: postúlate destacando lo que sí tienes."
    else:
        verdict = "Coincidencia baja: probablemente no sea para ti ahora."

    advice: list[str] = []
    if matched:
        advice.append(f"Destaca en tu carta: {', '.join(matched[:5])}.")
    if missing:
        advice.append(
            f"Te falta o no lo muestras: {', '.join(missing[:5])}. Si lo conoces, agrégalo a la hoja de vida."
        )
    if years_gap >= 1:
        advice.append(
            f"Piden {required_years} años y tienes {years_experience:g}: compénsalo con proyectos y logros medibles."
        )
    seniority = detect_seniority(offer_text, required_years)
    if seniority == "senior" and years_experience < 3:
        advice.append("La vacante es senior: postúlate solo si cumples casi todo lo demás.")

    return Analysis(
        score=score,
        verdict=verdict,
        required_skills=required,
        matched_skills=matched,
        missing_skills=missing,
        extra_skills=extra,
        required_years=required_years,
        years_gap=round(years_gap, 1),
        seniority=seniority,
        modality=detect_modality(offer_text),
        advice=advice,
    )
