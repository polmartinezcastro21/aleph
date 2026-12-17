from tests.test_api_portfolios import client  # noqa: F401


def test_cuenta_las_visitas(client):  # noqa: F811
    for page in ["funds", "funds", "home"]:
        assert client.post("/api/usage", json={"page": page}).status_code == 204
    assert client.get("/api/usage").json() == [
        {"page": "funds", "visits": 2, "days": 1},
        {"page": "home", "visits": 1, "days": 1},
    ]
    assert client.post("/api/usage", json={"page": "<script>"}).status_code == 422
