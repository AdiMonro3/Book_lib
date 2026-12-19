from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)

# /docs is drawn from this JSON, which FastAPI builds from your code.
openapi = client.get("/openapi.json").json()


def test_docs_list_every_endpoint():
    assert list(openapi["paths"]) == [
        "/api/health",
        "/api/genres",
        "/api/books",
        "/api/books/{book_id}",
        "/api/books/{book_id}/chapters",
        "/api/books/{book_id}/chapters/{position}",
        "/api/auth/register",
        "/api/auth/login",
        "/api/auth/logout",
        "/api/auth/me",
        "/api/me/shelf",
        "/api/me/shelf/{book_id}",
        "/api/me/shelves",
        "/api/me/shelves/{shelf_id}",
        "/api/me/shelves/{shelf_id}/books/{book_id}",
        "/api/publisher/books",
        "/api/publisher/books/{book_id}/cover",
        "/api/covers/{filename}",
        "/api/me/publisher-application",
        "/api/me/publisher-application/books",
        "/api/admin/applications",
        "/api/admin/applications/{application_id}/approve",
        "/api/admin/applications/{application_id}/reject",
        "/api/uploads",
        "/api/uploads/{upload_id}",
        "/api/uploads/{upload_id}/chapters/{position}",
        "/api/uploads/{upload_id}/submit",
        "/api/admin/uploads",
        "/api/admin/uploads/{upload_id}/publish",
        "/api/admin/uploads/{upload_id}/reject",
        "/api/me/reading",
        "/api/me/reading/{book_id}",
        "/api/me/bookmarks",
        "/api/me/bookmarks/{bookmark_id}",
        "/api/books/{book_id}/ask",
        "/api/books/{book_id}/recap",
        "/api/books/{book_id}/lore",
        "/api/books/{book_id}/lore/{key}",
    ]


def test_every_endpoint_has_a_description():
    missing = []
    for path, methods in openapi["paths"].items():
        for method, endpoint in methods.items():
            if not endpoint.get("description"):
                missing.append(f"{method.upper()} {path}")
    assert missing == []


def test_every_parameter_has_a_description():
    missing = []
    for path, methods in openapi["paths"].items():
        for endpoint in methods.values():
            for parameter in endpoint.get("parameters", []):
                if not parameter.get("description"):
                    missing.append(f"{parameter['name']} in {path}")
    assert missing == []
