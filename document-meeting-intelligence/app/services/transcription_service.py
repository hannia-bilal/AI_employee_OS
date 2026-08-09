"""
Meeting transcription + intelligence.

Transcription:
- If OPENAI_API_KEY is set, uses OpenAI's hosted Whisper API (fast, accurate, no local
  model download needed).
- Otherwise falls back to the local open-source `faster-whisper` package (free, runs on
  CPU/GPU, downloads a model file on first use).

Meeting intelligence (summary / action items / deadlines):
- Runs the transcript through Claude with a structured-output prompt.
"""

import json

import anthropic

from app.config import settings

_openai_client = None
_local_whisper_model = None


def _get_openai_client():
    global _openai_client
    if _openai_client is None:
        from openai import OpenAI

        _openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)
    return _openai_client


def _get_local_whisper_model():
    global _local_whisper_model
    if _local_whisper_model is None:
        from faster_whisper import WhisperModel

        _local_whisper_model = WhisperModel(
            settings.WHISPER_LOCAL_MODEL, device="cpu", compute_type="int8"
        )
    return _local_whisper_model


def transcribe_audio(file_path: str) -> str:
    """Returns the transcript text for an audio file."""
    if settings.OPENAI_API_KEY:
        client = _get_openai_client()
        with open(file_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
            )
        return transcript.text.strip()
    else:
        model = _get_local_whisper_model()
        segments, _info = model.transcribe(file_path, beam_size=5)
        return " ".join(segment.text.strip() for segment in segments).strip()


SUMMARY_SYSTEM_PROMPT = """You analyze meeting transcripts for a company's internal AI assistant.
Given a raw transcript, respond with ONLY a JSON object (no markdown, no preamble) in this exact shape:

{
  "summary": "2-4 sentence summary of what was discussed and decided",
  "action_items": ["short action item 1", "short action item 2", ...],
  "deadlines_mentioned": ["e.g. 'Report due Friday'", "e.g. 'Follow up with client by March 3'"]
}

If there are no clear action items or deadlines, return empty lists for those fields. Keep action \
items short and imperative (e.g. "Send updated proposal to client"), including the owner's name if \
mentioned in the transcript.
"""


def summarize_meeting(transcript: str) -> dict:
    """Returns {summary, action_items, deadlines_mentioned}."""
    if not settings.ANTHROPIC_API_KEY:
        raise RuntimeError(
            "ANTHROPIC_API_KEY is not set. Add it to your .env file to use meeting summarization."
        )

    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    response = client.messages.create(
        model=settings.CLAUDE_MODEL,
        max_tokens=1024,
        system=SUMMARY_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": f"Transcript:\n\n{transcript}"}],
    )

    raw_text = "".join(
        block.text for block in response.content if getattr(block, "type", None) == "text"
    ).strip()

    # Defensive parsing in case the model wraps the JSON in markdown fences despite instructions.
    cleaned = raw_text.replace("```json", "").replace("```", "").strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        # Fall back gracefully rather than crashing the request.
        parsed = {
            "summary": raw_text,
            "action_items": [],
            "deadlines_mentioned": [],
        }

    return {
        "summary": parsed.get("summary", ""),
        "action_items": parsed.get("action_items", []),
        "deadlines_mentioned": parsed.get("deadlines_mentioned", []),
    }
