import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.store import Store


@pytest.fixture()
def store():
    return Store(":memory:")


@pytest.fixture()
def client():
    return TestClient(create_app(":memory:"))
