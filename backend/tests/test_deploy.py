"""The files that build and ship Shelf (Dockerfile, ignore files) agree with the code."""

from backend.ai.embeddings import MODEL
from backend.config import BACKEND_DIR

REPO = BACKEND_DIR.parent


def test_the_image_bakes_in_the_model_the_code_uses():
    # The Dockerfile downloads the meaning model by name. If MODEL changes, so must it.
    assert f'\\"{MODEL}\\"' in (REPO / "Dockerfile").read_text()


def test_secrets_never_go_into_the_image_or_the_upload():
    for name in [".dockerignore", ".gcloudignore"]:
        lines = (REPO / name).read_text().splitlines()
        assert "**/.env" in lines, name
        assert "**/.env.*" in lines, name


def test_the_container_listens_where_cloud_run_says():
    start = (BACKEND_DIR / "start.sh").read_text()
    assert '--port "${PORT:-8080}"' in start
    assert "alembic upgrade head" in start
