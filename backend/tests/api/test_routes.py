from app.main import app


def test_routes_registered_in_openapi() -> None:
    schema = app.openapi()
    paths = schema.get("paths", {})

    assert "/api/v1/health" in paths
    assert "/api/v1/internships" in paths
    assert "/api/v1/internships/{internship_id}" in paths
    assert "/api/v1/companies" in paths
    assert "/api/v1/companies/{company_id}" in paths
    assert "/api/v1/crawl-runs" in paths
    assert "/api/v1/overview" in paths
    assert "/api/v1/pipeline" in paths


def test_cors_configuration() -> None:
    middleware_names = [m.cls.__name__ for m in app.user_middleware]
    assert "CORSMiddleware" in middleware_names
