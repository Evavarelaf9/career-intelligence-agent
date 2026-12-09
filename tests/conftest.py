import json
from datetime import date
from pathlib import Path

import pytest

from app.config import load_yaml
from app.sources.base import Company

FIX = Path(__file__).parent / "fixtures"
TODAY = date(2026, 12, 8)


def fixture(name: str):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


@pytest.fixture
def rules():
    return load_yaml("scoring.yaml")


@pytest.fixture
def profile():
    return load_yaml("profile.yaml")


@pytest.fixture
def company():
    return Company(name="Exemplo", ats="greenhouse", board="exemplo", status="verificado", prioridade=1)
