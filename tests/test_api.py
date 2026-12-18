from fastapi.testclient import TestClient

from reg_copilot.api import app, serve, state
from reg_copilot.config import config

# Without `with`, the lifespan does not run, so nothing loads from the registry: these need no MLflow server (Session 06).
client = TestClient(app)
QUESTION = {"question": "From when does Article 26 apply to deployers of high-risk AI systems?", "as_of": "2026-10-13"}


# Alive is not ready: until a model is loaded, /health answers and /ready and /ask refuse.
def test_not_ready():
    state["model_version"] = None
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 503
    assert client.post("/ask", json=QUESTION).status_code == 503


# Once a model is loaded, every answer names the model version that gave it.
def test_ready():
    serve("local")
    version = f"local/v{config['kaggle_version']}"
    assert client.get("/ready").json()["model_version"] == version
    answer = client.post("/ask", json=QUESTION)
    assert answer.status_code == 200
    assert answer.json()["model_version"] == version

