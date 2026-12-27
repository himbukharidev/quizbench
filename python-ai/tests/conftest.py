import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from service.main import app

    with TestClient(app) as test_client:
        yield test_client
