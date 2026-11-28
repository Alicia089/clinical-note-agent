import json
from unittest.mock import MagicMock

import pytest

from app.agent import analyze_note
from app.schemas import NoteAnalysis


def _tool_call(name: str, call_id: str, args: dict) -> dict:
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


def _make_client() -> MagicMock:
    first = {
        "content": None,
        "tool_calls": [
            _tool_call(
                "extract_soap",
                "call_1",
                {
                    "subjective": "Headache for 3 days",
                    "objective": "Alert, BP 120/80, afebrile",
                    "assessment": "Tension headache",
                    "plan": "Ibuprofen 400mg PRN, return if worsens",
                },
            ),
            _tool_call(
                "suggest_icd10",
                "call_2",
                {"codes": [{"code": "G44.2", "description": "Tension headache", "confidence": 0.92}]},
            ),
            _tool_call(
                "flag_risks",
                "call_3",
                {
                    "risks": [{"risk_type": "pain", "severity": "low", "description": "Recurring headache pattern"}],
                    "follow_up_recommendations": ["Return if symptoms worsen or vision changes"],
                },
            ),
        ],
    }
    second = {"content": "Done.", "tool_calls": None}

    mock_client = MagicMock()
    mock_client.chat.side_effect = [first, second]
    return mock_client


def test_analyze_note_returns_note_analysis():
    result = analyze_note("Patient with headache.", _make_client())
    assert isinstance(result, NoteAnalysis)


def test_analyze_note_soap_content():
    result = analyze_note("Patient with headache.", _make_client())
    assert result.soap.assessment == "Tension headache"
    assert "Ibuprofen" in result.soap.plan


def test_analyze_note_icd10_code():
    result = analyze_note("Patient with headache.", _make_client())
    assert result.icd10_codes[0].code == "G44.2"
    assert result.icd10_codes[0].confidence == 0.92


def test_analyze_note_risk_severity():
    result = analyze_note("Patient with headache.", _make_client())
    assert result.risk_flags[0].severity == "low"


def test_analyze_note_follow_up():
    result = analyze_note("Patient with headache.", _make_client())
    assert len(result.follow_up_recommendations) == 1


def test_analyze_note_has_id_and_timestamp():
    result = analyze_note("Patient with headache.", _make_client())
    assert len(result.note_id) == 8
    assert "T" in result.processed_at


def test_tool_results_are_sent_back_to_model():
    client = _make_client()
    analyze_note("Patient with headache.", client)
    second_call_messages = client.chat.call_args_list[1].args[0]
    tool_messages = [m for m in second_call_messages if m["role"] == "tool"]
    assert [m["tool_call_id"] for m in tool_messages] == ["call_1", "call_2", "call_3"]


def test_loop_stops_at_max_turns():
    endless = {"content": None, "tool_calls": [_tool_call("flag_risks", "c", {
        "risks": [], "follow_up_recommendations": []})]}
    client = MagicMock()
    client.chat.return_value = endless
    with pytest.raises(RuntimeError, match="did not finish within 3 turns"):
        analyze_note("Patient with headache.", client, max_turns=3)
    assert client.chat.call_count == 3


def test_missing_soap_raises():
    client = MagicMock()
    client.chat.return_value = {"content": "No tools used.", "tool_calls": None}
    with pytest.raises(ValueError, match="extract_soap"):
        analyze_note("Patient with headache.", client)
