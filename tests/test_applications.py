def test_create_returns_201_with_location(client, sample_application):
    response = client.post("/applications", json=sample_application)

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["company"] == "Alluxi"
    assert response.headers["location"] == f"/applications/{body['id']}"


def test_create_rejects_inverted_salary_range(client, sample_application):
    sample_application.update(salary_min=3000, salary_max=1000)

    response = client.post("/applications", json=sample_application)

    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["title"] == "Validation failed"


def test_create_requires_company(client, sample_application):
    sample_application.pop("company")

    response = client.post("/applications", json=sample_application)

    assert response.status_code == 422
    assert any(e["field"] == "company" for e in response.json()["detail"])


def test_get_missing_returns_problem_404(client):
    response = client.get("/applications/999")

    assert response.status_code == 404
    assert response.json()["status"] == 404
    assert response.json()["instance"] == "/applications/999"


def test_list_filters_and_paginates(client, sample_application):
    for i in range(12):
        client.post(
            "/applications",
            json={**sample_application, "company": f"Empresa {i}", "platform": "Indeed" if i % 2 else "LinkedIn"},
        )

    first = client.get("/applications", params={"page": 1, "page_size": 5}).json()
    indeed = client.get("/applications", params={"platform": "indeed"}).json()
    search = client.get("/applications", params={"q": "empresa 1"}).json()

    assert first["total"] == 12 and len(first["items"]) == 5
    assert indeed["total"] == 6
    assert {item["company"] for item in search["items"]} == {"Empresa 1", "Empresa 10", "Empresa 11"}


def test_list_rejects_page_size_over_limit(client):
    assert client.get("/applications", params={"page_size": 500}).status_code == 422


def test_patch_updates_only_sent_fields(client, sample_application):
    created = client.post("/applications", json=sample_application).json()

    response = client.patch(f"/applications/{created['id']}", json={"status": "interview"})

    assert response.status_code == 200
    assert response.json()["status"] == "interview"
    assert response.json()["company"] == "Alluxi"


def test_patch_rejects_salary_below_existing_minimum(client, sample_application):
    created = client.post("/applications", json=sample_application).json()

    response = client.patch(f"/applications/{created['id']}", json={"salary_max": 100})

    assert response.status_code == 422


def test_delete_then_get_returns_404(client, sample_application):
    created = client.post("/applications", json=sample_application).json()

    assert client.delete(f"/applications/{created['id']}").status_code == 204
    assert client.get(f"/applications/{created['id']}").status_code == 404


def test_stats_counts_and_response_rate(client, sample_application):
    for status in ["sent", "sent", "interview", "rejected", "draft"]:
        client.post("/applications", json={**sample_application, "status": status})

    stats = client.get("/applications/stats").json()

    assert stats["total"] == 5
    assert stats["by_status"]["sent"] == 2
    assert stats["by_status"]["offer"] == 0
    # 1 interview out of 4 submitted (drafts excluded)
    assert stats["response_rate"] == 0.25
    assert stats["by_platform"] == {"Get on Board": 5}


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}
