from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.models.schemas import MeetingDetail, MeetingListItem, MeetingUploadResponse
from app.services import meeting_processor
from app.utils.file_utils import save_upload_file

router = APIRouter(prefix="/meetings", tags=["Meetings"])


@router.post("/upload", response_model=MeetingUploadResponse)
async def upload_meeting(
    file: UploadFile = File(...),
    company_id: str = Form("default"),
    title: str = Form(""),
):
    """Upload a meeting recording. Transcribes it, generates a summary, extracts action
    items and deadlines, and indexes the transcript into the knowledge base."""
    try:
        saved_path = save_upload_file(file, subdir="meetings")
        record = meeting_processor.process_meeting(
            file_path=saved_path,
            filename=file.filename,
            company_id=company_id,
            title=title,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))

    return MeetingUploadResponse(
        meeting_id=record["meeting_id"],
        title=record["title"],
        company_id=record["company_id"],
        transcript=record["transcript"],
        summary=record["summary"],
        action_items=record["action_items"],
        deadlines_mentioned=record["deadlines_mentioned"],
    )


@router.get("", response_model=list[MeetingListItem])
async def list_meetings(company_id: str | None = None):
    meetings = meeting_processor.list_meetings(company_id=company_id)
    return [
        MeetingListItem(
            meeting_id=m["meeting_id"],
            title=m["title"],
            company_id=m["company_id"],
            uploaded_at=m["uploaded_at"],
        )
        for m in meetings
    ]


@router.get("/{meeting_id}", response_model=MeetingDetail)
async def get_meeting(meeting_id: str):
    meeting = meeting_processor.get_meeting(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return MeetingDetail(**meeting)
