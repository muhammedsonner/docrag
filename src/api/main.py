"""docrag FastAPI uygulaması."""

from pydantic import HttpUrl
from h11._abnf import status_code
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
import tempfile

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile

from src.api.schemas import DocumentOut, IngestResponse, SearchRequest, SearchHit, SearchResponse, HealthResponse, AskRequest, AskResponse

from src.config import settings
from src.db import delete_document, init_db, list_documents
from src.services import RAGService, LLMService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
  """Sunucu açılışında DB şemasını doğrular ve EmbeddingGemma-2 modelini bir kez yükler."""

  init_db()
  app.state.rag = RAGService()
  app.state.llm = LLMService()
  yield


app = FastAPI(
        title="docrag API", 
        description="Yerel çalışan DOCX RAG motoru (EmbeddingGemma-2 + PostgreSQL/pgvector)", 
        version="0.1.0", 
        lifespan=lifespan
      )


@app.get("/api/healt", response_model=HealthResponse)
def healt() -> HealthResponse:
  return HealthResponse(
      status="ok",
      embedding_model=settings.embedding_model,
      embedding_dim=settings.embedding_dim
  )


@app.post("/api/document", response_model=IngestResponse)
def upload_document(request: Request, file: UploadFile = File(...), title:str | None = Form(default=None)) -> IngestResponse:
  if not file.filename or not file.filename.lower().endswith(".docx"):
    raise HTTPException(status_code=400, detail="Yalnızca .docx dosyaları desteklenmektedir.")

  safe_name = Path(file.filename).name
  rag: RAGService = request.app.state.rag

  with tempfile.TemporaryDirectory() as tmpdir:
    tmp_path = Path(tmpdir) / safe_name
    tmp_path.write_bytes(file.file.read())
    try:
      result = rag.ingest_docx(tmp_path, title=title)
    except ValueError as exc:
      raise HTTPException(status_code=400, detail=str(exc)) from exc

  return IngestResponse(**result)


@app.get("/api/documents", response_model=list[DocumentOut])
def get_documents() -> list[DocumentOut]:
  return [DocumentOut(**doc) for doc in list_documents()]


@app.delete("/api/documents({document_id})")
def remove_document(document_id: int) -> dict[str, bool | int]:
  deleted = delete_document(document_id)
  
  if not deleted:
    raise HTTPException(status_code=404, detail=f"Belge bulunamadı: id={document_id}")

  return {"deleted": True, "document_id": document_id}


@app.post("/api/search", response_model=SearchResponse)
def search_documents(request: Request, payload: SearchRequest) -> SearchResponse:
  rag: RAGService = request.app.state.rag
  hits = rag.search(
      query = payload.query,
      top_k = payload.top_k,
      document_id = payload.document_id
  )

  return SearchResponse(query=payload.query, count=len(hits), results=hits)


@app.post("/api/ask", response_model=AskResponse)
def ask_documents(request: Request, payload: AskRequest) -> AskResponse:
  rag: RAGService = request.app.state.rag
  llm: LLMService = request.app.state.llm

  hits = rag.search(
    query=payload.query,
    top_k=payload.top_k,
    document_id=payload.document_id
  )

  try:
    answer, used_model = llm.generate_answer(
      query=payload.query,
      hits=hits,
      model=payload.model
    )
  except Exception as exc:
    raise HTTPException(status_code=502, detail=f"LLM hatası: {exc}") from exc

  return AskResponse(
    query=payload.query,
    answer=answer,
    model=used_model,
    sources=hits
  )