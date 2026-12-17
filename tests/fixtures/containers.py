"""Run the actual Compose stack via Testcontainers, without reusing the developer's services."""

from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from testcontainers.compose import DockerCompose

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def replay_stack(tmp_path_factory):
    project = "sapi4-test-" + uuid4().hex[:12]
    # Exercise non-default Granian and published ports. Use a unique project
    # name explicitly so even a failed test cannot take down a local stack.
    settings = tmp_path_factory.mktemp("stack") / "test.env"
    settings.write_text("REPLAY_PORT=0\nAPI_PORT=17863\nHEALTH_INTERVAL=2s\nREPLAY_TAG=test\n", encoding="utf-8")
    stack = DockerCompose(
        ROOT, compose_file_name="compose.yaml", env_file=[".env.example", str(settings)], build=True, wait=True
    )
    stack.compose_command_property.extend(["--project-name", project])
    with pytest.MonkeyPatch.context() as environment:
        for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#"):
                environment.delenv(line.split("=", 1)[0], raising=False)
        try:
            stack.start()
            yield stack
        finally:
            stack.stop()


@pytest.fixture(scope="session")
def api_client(replay_stack):
    port = replay_stack.get_service_port("api", 17863)
    assert port
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=60) as client:
        yield client


@pytest.fixture(scope="session")
def live_voices(api_client):
    return {entry["id"]: entry for entry in api_client.get("/api/voices").raise_for_status().json()}
