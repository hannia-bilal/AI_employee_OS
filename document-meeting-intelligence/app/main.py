from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import documents, knowledge_base, meetings, qa
from app.utils.file_utils import ensure_dirs


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_dirs()
    yield


app = FastAPI(
    title="Document & Meeting Intelligence",
    description=(
        "AI Employee OS module: OCR, document search, company knowledge base, "
        "document Q&A, and meeting transcription/summarization."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Permissive CORS for now; tighten this once the platform's shared auth/gateway is in place.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(knowledge_base.router)
app.include_router(qa.router)
app.include_router(meetings.router)


@app.get("/", tags=["Health"])
async def root():
    return {"status": "ok", "service": "document-meeting-intelligence"}


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "healthy"}
