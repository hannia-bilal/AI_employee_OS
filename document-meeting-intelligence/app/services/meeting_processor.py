import uuid
from datetime import datetime, timezone

from app.services import document_processor, transcription_service, vector_store

# Simple in-memory registry, mirroring document_processor's approach.
_meeting_registry: dict[str, dict] = {}


def process_meeting(file_path: str, filename: str, company_id: str, title: str) -> dict:
    transcript = transcription_service.transcribe_audio(file_path)
    intelligence = transcription_service.summarize_meeting(transcript)

    meeting_id = uuid.uuid4().hex

    # Index the transcript into the vector store too, so it's askable via /qa/ask
    chunks = document_processor.chunk_text(transcript)
    if chunks:
        vector_store.add_chunks(
            collection_name="meetings",
            doc_id=meeting_id,
            filename=title or filename,
            company_id=company_id,
            chunks=chunks,
            extra_metadata={"type": "meeting"},
        )

    record = {
        "meeting_id": meeting_id,
        "title": title or filename,
        "company_id": company_id or "default",
        "transcript": transcript,
        "summary": intelligence["summary"],
        "action_items": intelligence["action_items"],
        "deadlines_mentioned": intelligence["deadlines_mentioned"],
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    _meeting_registry[meeting_id] = record
    return record


def get_meeting(meeting_id: str) -> dict | None:
    return _meeting_registry.get(meeting_id)


def list_meetings(company_id: str | None = None) -> list[dict]:
    meetings = list(_meeting_registry.values())
    if company_id:
        meetings = [m for m in meetings if m["company_id"] == company_id]
    return meetings
