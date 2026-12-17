import pytest

from app import VOICES, __version__
from app.api.client import QueueFull, WorkerUnavailable
from app.voices.catalog import ReplayError


def test_catalog_and_schema(client):
    assert client.get("/healthz").json() == {"status": "ok", "modes": len(VOICES)}
    assert client.get("/").status_code == 200
    assert client.get("/docs/openapi.json").json()["info"]["version"] == __version__
    found = {row["id"]: row for row in client.get("/api/voices").json()}
    assert found.keys() == VOICES.keys()
    assert found["boris"]["speed"] == [80, 128, 218]


def test_wav_and_defaults(client, worker):
    response = client.post("/api/synthesize", json={"text": "Привет"})
    assert response.status_code == 200 and response.content == b"RIFF-test"
    assert response.headers["content-type"] == "audio/wav"
    assert response.headers["cache-control"] == "no-store"
    worker.request.assert_awaited_once_with(dict(text="Привет", voice="boris", speed=None, pitch=None))


@pytest.mark.parametrize(
    "payload",
    [[], {}, {"text": 1}, {"text": "a", "voice": []}, {"text": "a", "path": "x"}, {"text": "a", "speed": True}],
)
def test_bad_request(client, worker, payload):
    assert client.post("/api/synthesize", json=payload).status_code == 400
    worker.request.assert_not_awaited()


def test_reject_cross_origin(client, worker):
    response = client.post("/api/synthesize", json={"text": "x"}, headers={"Origin": "http://example.org"})
    assert response.status_code == 403
    worker.request.assert_not_awaited()


def test_request_size_limit(client, worker):
    assert client.post("/api/synthesize", json={"text": "a" * 150000}).status_code == 413
    worker.request.assert_not_awaited()


@pytest.mark.parametrize(
    "error,status", [(WorkerUnavailable(), 503), (QueueFull(), 429), (ReplayError("bad mode"), 422)]
)
def test_worker_failures(client, worker, error, status):
    worker.request.side_effect = error
    response = client.post("/api/synthesize", json={"text": "test"})
    assert response.status_code == status and "error" in response.json()


def test_health_requires_matching_worker(client, worker):
    worker.ready.return_value = False
    assert client.get("/healthz").status_code == 503
