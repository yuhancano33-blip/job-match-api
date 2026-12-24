import pytest

from app.services.matcher import (
    analyze,
    canonical_skill,
    detect_modality,
    detect_seniority,
    extract_required_years,
    extract_skills,
)

DOTNET_OFFER = """
Buscamos Desarrollador Full Stack Semi Senior con mínimo 2 años de experiencia.
Stack: C#, ASP.NET Core, Entity Framework, SQL Server y Vue.js con TypeScript.
Deseable Docker y Azure DevOps. Modalidad: 100% remoto. Trabajamos con Scrum.
"""


def test_extracts_skills_with_aliases_and_accents():
    skills = extract_skills(DOTNET_OFFER)

    for expected in [
        "C#",
        ".NET",
        "Entity Framework",
        "SQL Server",
        "Vue.js",
        "TypeScript",
        "Docker",
        "CI/CD",
        "Scrum",
    ]:
        assert expected in skills


def test_vue_js_is_not_read_as_javascript_and_azure_devops_is_not_azure():
    skills = extract_skills("Frontend en Vue.js, pipelines en Azure DevOps")

    assert "Vue.js" in skills and "CI/CD" in skills
    assert "JavaScript" not in skills and "Azure" not in skills


def test_detects_api_integration_wording():
    assert "REST APIs" in extract_skills("Deseable: desarrollo e integración de API y servicios")


def test_java_is_not_detected_inside_javascript():
    skills = extract_skills("Experiencia en JavaScript y HTML")

    assert "JavaScript" in skills
    assert "Java" not in skills


@pytest.mark.parametrize(
    ("text", "years"),
    [
        ("Experiencia mínima de 3 años en desarrollo", 3),
        ("Requisitos: 4 a 5 años como desarrollador", 4),
        ("At least 5+ years of experience", 5),
        ("Sin experiencia previa", None),
        ("Fundada hace 120 años", None),
    ],
)
def test_extracts_required_years(text, years):
    assert extract_required_years(text) == years


def test_seniority_prefers_semi_senior_over_senior():
    assert detect_seniority("Desarrollador Semi Senior .NET", None) == "semi senior"


def test_seniority_ignores_principal_in_spanish_prose():
    assert detect_seniority("Funciones principales del cargo", 1) == "junior"


def test_seniority_falls_back_to_years():
    assert detect_seniority("Desarrollador backend", 6) == "senior"


@pytest.mark.parametrize(
    ("text", "modality"),
    [("Trabajo 100% remoto", "remote"), ("Modalidad híbrida en Medellín", "hybrid"), ("Presencial y remoto", "hybrid")],
)
def test_detects_modality(text, modality):
    assert detect_modality(text) == modality


def test_canonical_skill_accepts_loose_names():
    assert canonical_skill("csharp") == "C#"
    assert canonical_skill("dotnet") == ".NET"
    assert canonical_skill("Rust") == "Rust"


def test_high_score_when_profile_covers_the_offer():
    result = analyze(
        DOTNET_OFFER,
        ["C#", ".NET", "Entity Framework", "SQL Server", "Vue.js", "TypeScript", "Docker", "Azure DevOps", "Scrum"],
        years_experience=1.5,
    )

    assert result.missing_skills == []
    assert result.years_gap == 0.5
    assert result.score >= 90
    assert result.verdict.startswith("Alta coincidencia")
    assert result.seniority == "semi senior"
    assert result.modality == "remote"


def test_years_gap_lowers_the_score():
    offer = "Desarrollador Python con FastAPI y PostgreSQL. Mínimo 5 años de experiencia."

    result = analyze(offer, ["Python", "FastAPI", "PostgreSQL"], years_experience=1)

    assert result.matched_skills == ["Python", "FastAPI", "PostgreSQL"]
    assert result.score == 52  # 100% coverage minus 4 years * 12
    assert any("Piden 5 años" in tip for tip in result.advice)


def test_offer_without_known_skills():
    result = analyze("Buscamos una persona responsable y con buena actitud para el equipo.", ["C#"], 2)

    assert result.score == 0
    assert result.required_skills == []
    assert "manualmente" in result.verdict
