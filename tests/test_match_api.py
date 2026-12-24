PROFILE = {"skills": ["C#", ".NET", "SQL Server", "Vue.js", "Docker", "Git"], "years_experience": 1.5}


def test_match_endpoint_returns_analysis(client):
    payload = {
        "offer_text": "Desarrollador Junior con C#, .NET y SQL Server. Deseable Angular. Trabajo remoto.",
        "profile": PROFILE,
    }

    response = client.post("/match", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert set(body["matched_skills"]) == {"C#", ".NET", "SQL Server"}
    assert body["missing_skills"] == ["Angular"]
    assert body["seniority"] == "junior"
    assert 0 <= body["score"] <= 100


def test_match_rejects_short_offer(client):
    response = client.post("/match", json={"offer_text": "corto", "profile": PROFILE})

    assert response.status_code == 422


def test_match_saved_application_stores_score(client, sample_application):
    created = client.post("/applications", json=sample_application).json()

    match = client.post(f"/applications/{created['id']}/match", json=PROFILE)
    saved = client.get(f"/applications/{created['id']}").json()

    assert match.status_code == 200
    assert saved["match_score"] == match.json()["score"]
    assert client.get("/applications/stats").json()["average_match_score"] == float(match.json()["score"])


def test_match_saved_application_without_notes(client, sample_application):
    created = client.post("/applications", json={**sample_application, "notes": None}).json()

    response = client.post(f"/applications/{created['id']}/match", json=PROFILE)

    assert response.status_code == 422
