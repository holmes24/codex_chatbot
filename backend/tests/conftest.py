import os
import tempfile

# Isolated settings for tests: in-process mock of the documented department APIs, no LLM, temporary Qdrant.
os.environ["DEPARTMENT_API_MODE"] = "mock"
os.environ["OPENAI_API_KEY"] = ""
os.environ["QDRANT_URL"] = ""
os.environ["QDRANT_LOCAL_PATH"] = tempfile.mkdtemp(prefix="wb_qdrant_test_")
os.environ["CHAT_RATE_LIMIT_PER_MINUTE"] = "1000"

import pytest
from fastapi.testclient import TestClient

from app.main import app

# 1x1 JPEG header bytes are enough for magic-byte validation
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 200


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth(client):
    token = client.post("/api/v1/auth/session", json={"citizen_id": 5, "wallet_id": "WALLET-TEST"}).json()["token"]
    return {"Authorization": f"Bearer {token}"}
