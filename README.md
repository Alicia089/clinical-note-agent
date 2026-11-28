# Clinical Note Agent

A FastAPI service that analyzes unstructured clinical notes and extracts structured output
including SOAP format, ICD-10 code suggestions, and clinical risk flags — without logging
protected health information.

## What it does

POST a raw clinical note, receive:

- **SOAP note** (Subjective, Objective, Assessment, Plan)
- **ICD-10 codes** with confidence scores
- **Risk flags** (fall risk, medication concerns, follow-up urgency)
- **Follow-up recommendations**

PHI safety: raw note text is never written to logs. Only structured output and metadata
are recorded, and failures log the error type only, since exception messages can echo note text.

## How it works

The model is given three function-calling tools (`extract_soap`, `suggest_icd10`, `flag_risks`).
The agent loop executes each tool call, returns the results, and repeats until the model stops
calling tools. The loop is capped at 5 turns so a misbehaving model cannot run forever.

## Model backend

Model-agnostic. `app/llm.py` calls any OpenAI-compatible `/chat/completions` endpoint that
supports function calling, hosted or local. Configure `LLM_BASE_URL`, `LLM_API_KEY`, and
`LLM_MODEL`. Without them, `/analyze` returns 503. To use a different SDK, implement the
one-method `LLMClient` protocol.

## Stack

Python 3.11, FastAPI, Pydantic, Docker, GitHub Actions

## Run locally

```bash
cp .env.example .env
# set LLM_BASE_URL, LLM_API_KEY, LLM_MODEL
pip install -r requirements.txt
uvicorn app.main:app --reload
```

POST to `http://localhost:8000/analyze`:

```json
{
  "note_text": "Patient is a 58-year-old male presenting with 3-day history of chest pain..."
}
```

## Deploy

Docker image is built and pushed to ECR on every merge to main via GitHub Actions.
