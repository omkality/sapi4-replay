import hashlib

import pytest

from app.voices import catalog

pytestmark = [pytest.mark.integration, pytest.mark.containers]


def test_granian_health_and_docs(api_client):
    assert api_client.get("/healthz").json() == {"status": "ok", "modes": 152}
    assert api_client.get("/docs").status_code == 200
    schema = api_client.get("/docs/openapi.json").json()
    assert "/api/synthesize" in schema["paths"]


def test_all_modes(live_voices, api_client, assert_pcm):
    packs = catalog.load_packs(extended=True)
    assert set(live_voices) == {key for pack in packs.values() for key in pack.voices}
    for key, voice in live_voices.items():
        data = {"voice": key, "text": voice["example"], "speed": voice["speed"][1], "pitch": voice["pitch"][1]}
        response = api_client.post("/api/synthesize", json=data)
        assert response.status_code == 200, (key, response.content[:200])
        assert response.headers["content-type"] == "audio/wav"
        assert_pcm(response.content)


def test_reference(api_client, boris_reference):
    data, digest = boris_reference
    result = api_client.post("/api/synthesize", json=data).raise_for_status()
    assert hashlib.sha256(result.content).hexdigest() == digest


def test_invalid_mode(api_client):
    response = api_client.post("/api/synthesize", json={"text": "Hello", "voice": "missing"})
    assert response.status_code == 422
