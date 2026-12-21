import json
from pathlib import Path

import pytest

from app.modules.agent.providers import FakeProvider

cases = json.loads(Path(__file__).with_name("golden.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", cases, ids=[c["id"] for c in cases])
def test_fixture_intent_tool(case):
    result = FakeProvider().classify(case["question"], 1)
    assert result.plan.intent == case["intent"]
    assert result.plan.tool == case["tool"]
