import pytest
from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def get(**params):
    response = client.get("/api/companies", params=params)
    assert response.status_code == 200
    return response.json()


def test_health():
    assert client.get("/api/health").json() == {"status": "ok", "companies": 600}


def test_filter_options():
    data = client.get("/api/filters").json()
    assert len(data["states"]) == 10
    assert len(data["statuses"]) == 4


def test_search():
    data = get(q="kaveria tradng")
    assert data["results"][0]["name"].startswith("Kaveriya Trading")
    assert data["message"] is None


def test_filters_ignore_case():
    data = get(state="karnataka", status="ACTIVE")
    assert data["results"]
    assert all(r["state"] == "Karnataka" and r["status"] == "Active" for r in data["results"])


def test_empty_query_lists_everything_in_pages():
    first, last = get(), get(page=30)
    assert first["total"] == 600
    assert len(first["results"]) == 20 and first["has_more"]
    assert len(last["results"]) == 20 and not last["has_more"]
    assert get(page=31)["results"] == []


@pytest.mark.parametrize("q, kind", [
    ("k", "too_short"), ("!!!", "no_words"), ("Pvt Ltd", "too_general"),
])
def test_unusable_query_explains_why(q, kind):
    data = get(q=q)
    assert data["kind"] == kind and data["message"] and data["total"] == 0


def test_no_match():
    assert get(q="zzzzqqqq")["message"].startswith("No company matches")


def test_filters_hide_all_matches():
    number = "U63241UP2023PTC100000"  # this company is in Uttar Pradesh
    data = get(q=number, state="Kerala")
    assert data["total"] == 0 and data["hidden_by_filters"] == 1
    assert "filters" in data["message"]


def test_very_long_query_is_shortened():
    data = get(q="a" * 5000)
    assert data["query_shortened"] and len(data["query"]) == 100


@pytest.mark.parametrize("params", [
    {"page": 0}, {"page": -1}, {"page": "abc"}, {"state": "Atlantis"}, {"status": "Closed"},
])
def test_invalid_parameters(params):
    response = client.get("/api/companies", params=params)
    assert response.status_code == 422
    assert response.json()["error"]


@pytest.mark.parametrize("path", ["/", "/style.css", "/script.js"])
def test_page_is_served(path):
    assert client.get(path).status_code == 200


def test_shared_names_are_counted():
    result = get(q="Manthan Logistics Private Limited")["results"][0]
    assert result["same_name_count"] == 5