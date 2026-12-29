"""docrag FastAPI uygulaması."""

from urllib.parse import quote
from fastapi.responses import Response

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
import tempfile

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile

from backend.api.schemas import (
    AskRequest,
    AskResponse,
    DocumentOut,
    DocumentUpdateRequest,
    ChunkOut,
    HealthResponse,
    IngestResponse,
    SearchRequest,
    SearchResponse,
)
from backend.config import settings
from backend.db import delete_document, update_document_title, init_db, list_documents, get_document_chunks, get_document_file
from backend.parsers import SUPPORTED_EXTENSIONS
from backend.services import LLMService, RAGService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Sunucu açılışında DB şemasını doğrular ve EmbeddingGemma-2 modelini bir kez yükler."""
    init_db()
    app.state.rag = RAGService()
    app.state.llm = LLMService()
    yield


app = FastAPI(
    title="docrag API",
    description="Yerel çalışan DOCX/PDF RAG motoru (EmbeddingGemma-2 + PostgreSQL/pgvector)",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        embedding_model=settings.embedding_model,
        embedding_dim=settings.embedding_dim,
    )


@app.post("/api/documents", response_model=IngestResponse)
def upload_document(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
) -> IngestResponse:
    ext = Path(file.filename).suffix.lower() if file.filename else ""
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Yalnızca {sorted(SUPPORTED_EXTENSIONS)} dosyaları desteklenmektedir.",
        )

    safe_name = Path(file.filename).name
    rag: RAGService = request.app.state.rag

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir) / safe_name
        tmp_path.write_bytes(file.file.read())
        try:
            result = rag.ingest_document(tmp_path, title=title)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return IngestResponse(**result)


@app.get("/api/documents", response_model=list[DocumentOut])
def get_documents() -> list[DocumentOut]:
    return [DocumentOut(**doc) for doc in list_documents()]


@app.delete("/api/documents/{document_id}")
def remove_document(document_id: int) -> dict[str, bool | int]:
    deleted = delete_document(document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Belge bulunamadı: id={document_id}")
    return {"deleted": True, "document_id": document_id}


@app.patch("/api/documents/{document_id}", response_model=DocumentOut)
def rename_document(document_id: int, payload: DocumentUpdateRequest) -> DocumentOut:
    
    clean_title = payload.title.strip()

    if not clean_title:
        raise HTTPException(status_code=400, detail="Belge başlığı boş olamaz.")

    updated = update_document_title(document_id, clean_title)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Belge bulunamadı: id={document_id}")

    return DocumentOut(**updated)


@app.get("/api/documents/{document_id}/file")
def download_document_file(document_id: int, download: bool = False) -> Response:
    record = get_document_file(document_id)

    if record is None:
        raise HTTPException(status_code=404, detail=f"Bu belge için saklanmış orijinal dosya bulunamadı: id={document_id}")

    disposition = "attachment" if download else "inline"
    encoded_name = quote(record["filename"])

    return Response(
        content=bytes(record["file_data"]),
        media_type=record["mime_type"] or "application/octet-stream",
        headers={"Content-Disposition": f"{disposition}; filename*=UTF-8''{encoded_name}"}
    )

@app.get("/api/documents/{document_id}/chunks", response_model=list[ChunkOut])
def get_doc_chunks(document_id: int) -> list[ChunkOut]:
    chunks = get_document_chunks(document_id)

    if not chunks:
        raise HTTPException(status_code=404, detail=f"Belgeye ait parça bulunamadı: id={document_id}")
    
    return [ChunkOut(**c) for c in chunks]



@app.post("/api/search", response_model=SearchResponse)
def search_documents(request: Request, payload: SearchRequest) -> SearchResponse:
    rag: RAGService = request.app.state.rag
    hits = rag.search(
        query=payload.query,
        top_k=payload.top_k,
        document_id=payload.document_id,
        mode=payload.search_mode
    )
    return SearchResponse(query=payload.query, count=len(hits), results=hits)


@app.post("/api/ask", response_model=AskResponse)
def ask_documents(request: Request, payload: AskRequest) -> AskResponse:
    rag: RAGService = request.app.state.rag
    llm: LLMService = request.app.state.llm

    hits = rag.search(
        query=payload.query,
        top_k=payload.top_k,
        document_id=payload.document_id,
        mode=payload.search_mode
    )

    try:
        answer, used_provider, used_model = llm.generate_answer(
            query=payload.query,
            hits=hits,
            provider=payload.provider,
            model=payload.model,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"LLM hatası: {exc}") from exc

    return AskResponse(
        query=payload.query,
        answer=answer,
        provider=used_provider,
        model=used_model,
        sources=hits,
    )
