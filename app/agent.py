import json
import uuid
from datetime import datetime, timezone

from .llm import LLMClient
from .phi_logger import PHISafeLogger
from .schemas import ICD10Code, NoteAnalysis, RiskFlag, SOAPNote

logger = PHISafeLogger(__name__)

TOOLS = [
    {
        "name": "extract_soap",
        "description": "Extract SOAP format from the clinical note text.",
        "parameters": {
            "type": "object",
            "properties": {
                "subjective": {"type": "string"},
                "objective": {"type": "string"},
                "assessment": {"type": "string"},
                "plan": {"type": "string"},
            },
            "required": ["subjective", "objective", "assessment", "plan"],
        },
    },
    {
        "name": "suggest_icd10",
        "description": "Suggest ICD-10 codes based on the clinical assessment.",
        "parameters": {
            "type": "object",
            "properties": {
                "codes": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "code": {"type": "string"},
                            "description": {"type": "string"},
                            "confidence": {"type": "number"},
                        },
                        "required": ["code", "description", "confidence"],
                    },
                }
            },
            "required": ["codes"],
        },
    },
    {
        "name": "flag_risks",
        "description": "Identify clinical risk indicators and follow-up recommendations.",
        "parameters": {
            "type": "object",
            "properties": {
                "risks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "risk_type": {"type": "string"},
                            "severity": {"type": "string", "enum": ["low", "medium", "high"]},
                            "description": {"type": "string"},
                        },
                        "required": ["risk_type", "severity", "description"],
                    },
                },
                "follow_up_recommendations": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["risks", "follow_up_recommendations"],
        },
    },
]

SYSTEM = (
    "You are a clinical documentation assistant. Analyze the clinical note and use all "
    "three tools: extract_soap, suggest_icd10, and flag_risks. Never include raw patient "
    "text in tool outputs."
)


MAX_TURNS = 5


def analyze_note(note_text: str, client: LLMClient, max_turns: int = MAX_TURNS) -> NoteAnalysis:
    """Run the tool-calling loop until the model stops calling tools, capped at max_turns."""
    note_id = str(uuid.uuid4())[:8]
    logger.info("analysis_started", note_id=note_id, note_length=len(note_text))

    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Analyze this clinical note:\n\n{note_text}"},
    ]
    soap: SOAPNote | None = None
    icd10_codes: list[ICD10Code] = []
    risk_flags: list[RiskFlag] = []
    follow_up: list[str] = []

    for _ in range(max_turns):
        message = client.chat(messages, TOOLS)
        tool_calls = message.get("tool_calls") or []
        if not tool_calls:
            break

        messages.append({"role": "assistant", "content": message.get("content"), "tool_calls": tool_calls})
        for call in tool_calls:
            name = call["function"]["name"]
            args = json.loads(call["function"]["arguments"])
            if name == "extract_soap":
                soap = SOAPNote(**args)
            elif name == "suggest_icd10":
                icd10_codes = [ICD10Code(**c) for c in args["codes"]]
            elif name == "flag_risks":
                risk_flags = [RiskFlag(**r) for r in args["risks"]]
                follow_up = args["follow_up_recommendations"]
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": "processed"})
    else:
        raise RuntimeError(f"Model did not finish within {max_turns} turns")

    if soap is None:
        raise ValueError("Model did not call extract_soap")

    logger.info("analysis_complete", note_id=note_id, icd10_count=len(icd10_codes), risk_count=len(risk_flags))
    return NoteAnalysis(
        soap=soap,
        icd10_codes=icd10_codes,
        risk_flags=risk_flags,
        follow_up_recommendations=follow_up,
        note_id=note_id,
        processed_at=datetime.now(timezone.utc).isoformat(),
    )
