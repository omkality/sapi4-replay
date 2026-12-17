from unittest.mock import AsyncMock

import pytest
from litestar.testing import TestClient

from app.api.client import Worker
from app.main import create_app


@pytest.fixture
def worker():
    instance = AsyncMock(spec=Worker)
    instance.ready.return_value = True
    instance.request.return_value = b"RIFF-test"
    return instance


@pytest.fixture
def client(worker):
    with TestClient(create_app(worker)) as http:
        yield http
