import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))


@pytest.fixture(scope="session")
def scenarios():
    return json.loads((ROOT / "data/scenario-fixtures.json").read_text("utf-8"))


@pytest.fixture
def base_request(scenarios):
    return copy.deepcopy(scenarios["baseRequest"])


@pytest.fixture
def sites():
    from planner.store import load_bundled

    return load_bundled()


@pytest.fixture
def site(sites):
    return sites["courtyard-01"]
