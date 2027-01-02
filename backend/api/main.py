"""docrag FastAPI uygulaması."""

import json
from time import perf_counter
from urllib.parse import quote
from fastapi.responses import Response, StreamingResponse

from typing import Any
from uuid import UUID

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
import tempfile

from fastapi import FastAPI, File, Form, Depends, HTTPException, Request, UploadFile, status

from backend.api.deps import get_current_user

from backend.api.schemas import (
    HealthResponse,
    LoginRequest,
    RegisterRequest,
    UserOut,
    DocumentOut,
    DocumentUpdateRequest,
    ChunkOut,
    IngestResponse,
    SearchHit,
    SearchRequest,
    SearchResponse,
    AskRequest,
    AskResponse,
    ConversationCreateRequest,
    ConversationAddDocumentsRequest,
    ConversationUpdateRequest,
    ConversationOut,
    MessageOut,
    ConversationAskRequest,
    ConversationAskResponse,
    TranscribeStatusResponse,
    TranscribeResponse
)

from backend.db import (
    init_db,
    create_user,
    get_user_by_email,
    delete_document,
    update_document_title,
    list_documents,
    get_document_chunks,
    get_document_file,
    document_exists_for_user,
    documents_exist_for_user,
    create_conversation,
    list_conversations,
    get_conversation,
    add_documents_to_conversation,
    update_conversation,
    delete_conversation,
    list_messages,
    add_message
)

from backend.config import settings
from backend.parsers import SUPPORTED_EXTENSIONS
from backend.services import ASRNotReadyError, ASRService, LLMService, RAGService
from backend.services.auth_service import(
    create_access_token,
    hash_password,
    verify_password
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Sunucu açılışında DB şemasını (isteğe bağlı) doğrular ve servisleri yükler."""
    if settings.auto_init_db:
        init_db()
    app.state.rag = RAGService()
    app.state.llm = LLMService()
    app.state.asr = ASRService()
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
        embedding_model=settings.active_embedding_model,
        embedding_dim=settings.embedding_dim,
        max_upload_mb=settings.max_upload_mb,
    )


def _set_auth_cookie(response: Response, user_id: UUID) -> None:
    token = create_access_token(user_id)
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.jwt_expire_minutes * 60,
        path="/",
    )


@app.post("/api/auth/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, response: Response) -> UserOut:
    existing = get_user_by_email(payload.email)
    
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Bu e-posta adresiyle kayıtlı bir hesap zaten var.")

    clean_name = payload.full_name.strip()

    if len(clean_name) < 2:
        raise HTTPException(status_code=400, detail="Ad soyad en az 2 karakter olmalıdır")

    user = create_user(
        email=payload.email,
        full_name=clean_name,
        password_hash=hash_password(payload.password)
    )
    _set_auth_cookie(response, user["id"])
    
    return UserOut(**user)


@app.post("/api/auth/login", response_model=UserOut)
def login(payload: LoginRequest, response: Response) -> UserOut:
    user = get_user_by_email(payload.email)

    if user is None or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="E-posta veya parola hatalı.")

    _set_auth_cookie(response, user["id"])

    return UserOut(**user)


@app.post("/api/auth/logout")
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(
        key=settings.auth_cookie_name,
        path="/",
        secure=settings.cookie_secure,
        samesite="lax",
    )
    return {"logged_out": True}


@app.get("/api/auth/me", response_model=UserOut)
def me(current_user: dict[str, Any] = Depends(get_current_user)) -> UserOut:
    return UserOut(**current_user)


@app.post("/api/documents", response_model=IngestResponse)
def upload_document(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    current_user: dict[str, Any] = Depends(get_current_user)
) -> IngestResponse:
    ext = Path(file.filename).suffix.lower() if file.filename else ""
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Yalnızca {sorted(SUPPORTED_EXTENSIONS)} dosyaları desteklenmektedir.",
        )

    safe_name = Path(file.filename).name
    content = file.file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Boş dosya yüklenemez.")

    max_bytes = int(settings.max_upload_mb * 1024 * 1024)
    if len(content) > max_bytes:
        limit_label = (
            int(settings.max_upload_mb)
            if settings.max_upload_mb.is_integer()
            else settings.max_upload_mb
        )
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Dosya boyutu çok büyük (en fazla {limit_label} MB yüklenebilir).",
        )

    rag: RAGService = request.app.state.rag

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir) / safe_name
        tmp_path.write_bytes(content)
        try:
            result = rag.ingest_document(current_user["id"], tmp_path, title=title)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            if _is_rate_limit_error(exc):
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Embedding API hız limiti (RPM/RPD) aşıldı. 30–60 saniye bekleyip tekrar yükleyin.",
                ) from exc
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Belge işlenirken hata oluştu: {exc}",
            ) from exc

    return IngestResponse(**result)


@app.get("/api/documents", response_model=list[DocumentOut])
def get_documents(current_user: dict[str, Any] = Depends(get_current_user)) -> list[DocumentOut]:
    return [DocumentOut(**doc) for doc in list_documents(current_user["id"])]


@app.delete("/api/documents/{document_id}")
def remove_document(document_id: UUID, current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, bool | UUID]:
    deleted = delete_document(current_user["id"], document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Belge bulunamadı: id={document_id}")
    return {"deleted": True, "document_id": document_id}


@app.patch("/api/documents/{document_id}", response_model=DocumentOut)
def rename_document(document_id: UUID, payload: DocumentUpdateRequest, current_user: dict[str, Any] = Depends(get_current_user)) -> DocumentOut:
    
    clean_title = payload.title.strip()

    if not clean_title:
        raise HTTPException(status_code=400, detail="Belge başlığı boş olamaz.")

    updated = update_document_title(current_user["id"], document_id, clean_title)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Belge bulunamadı: id={document_id}")

    return DocumentOut(**updated)


@app.get("/api/documents/{document_id}/file")
def download_document_file(document_id: UUID, download: bool = False, current_user: dict[str, Any] = Depends(get_current_user)) -> Response:
    record = get_document_file(current_user["id"], document_id)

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
def get_doc_chunks(document_id: UUID, current_user: dict[str, Any] = Depends(get_current_user)) -> list[ChunkOut]:
    chunks = get_document_chunks(current_user["id"], document_id)

    if not chunks:
        raise HTTPException(status_code=404, detail=f"Belgeye ait parça bulunamadı: id={document_id}")
    
    return [ChunkOut(**c) for c in chunks]



@app.post("/api/search", response_model=SearchResponse)
def search_documents(request: Request, payload: SearchRequest, current_user: dict[str, Any] = Depends(get_current_user)) -> SearchResponse:
    rag: RAGService = request.app.state.rag
    hits = rag.search(
        user_id=current_user["id"],
        query=payload.query,
        top_k=payload.top_k,
        document_id=payload.document_id,
        mode=payload.search_mode
    )
    return SearchResponse(query=payload.query, count=len(hits), results=hits)


def _is_rate_limit_error(exc: Exception) -> bool:
    text = str(exc).lower()
    markers = (
        "429",
        "rate limit",
        "rate_limit",
        "too many requests",
        "quota",
        "resource_exhausted",
        "rpm",
        "rpd",
        "tpm",
    )
    return any(marker in text for marker in markers)


@app.post("/api/ask", response_model=AskResponse)
def ask_documents(request: Request, payload: AskRequest, current_user: dict[str, Any] = Depends(get_current_user)) -> AskResponse:
    rag: RAGService = request.app.state.rag
    llm: LLMService = request.app.state.llm

    hits = rag.search(
        user_id=current_user["id"],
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
        if _is_rate_limit_error(exc):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Model istek limiti (RPM/RPD) aşıldı: {exc}",
            ) from exc
        raise HTTPException(status_code=502, detail=f"LLM hatası: {exc}") from exc

    return AskResponse(
        query=payload.query,
        answer=answer,
        provider=used_provider,
        model=used_model,
        sources=hits,
    )


# --- Conversations ---

@app.get("/api/conversations", response_model=list[ConversationOut])
def get_conversations(current_user: dict[str, Any] = Depends(get_current_user)) -> list[ConversationOut]:
    return [ConversationOut(**c) for c in list_conversations(current_user["id"])]


@app.post("/api/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def start_conversation(payload: ConversationCreateRequest, current_user: dict[str, Any] = Depends(get_current_user)) -> ConversationOut:
    requested_doc_ids = (
        list(dict.fromkeys(payload.document_ids))
        if payload.document_ids
        else ([payload.document_id] if payload.document_id is not None else [])
    )

    if requested_doc_ids and not documents_exist_for_user(current_user["id"], requested_doc_ids):
        raise HTTPException(status_code=404, detail="Belge bulunamadı")

    conv = create_conversation(
        user_id=current_user["id"],
        document_ids=requested_doc_ids,
        title=payload.title or "Yeni sohbet",
    )
    return ConversationOut(**conv)


@app.post("/api/conversations/{conversation_id}/documents", response_model=ConversationOut)
def attach_conversation_documents(
    conversation_id: UUID,
    payload: ConversationAddDocumentsRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ConversationOut:
    user_id: UUID = current_user["id"]
    if not documents_exist_for_user(user_id, payload.document_ids):
        raise HTTPException(status_code=404, detail="Belge bulunamadı.")

    updated = add_documents_to_conversation(user_id, conversation_id, payload.document_ids)
    if updated is None:
        raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")

    return ConversationOut(**updated)


@app.get("/api/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def get_conversation_messages(conversation_id: UUID, current_user: dict[str, Any] = Depends(get_current_user)) -> list[MessageOut]:
    conv = get_conversation(current_user["id"], conversation_id)

    if conv is None:
        raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")

    return [MessageOut(**m) for m in list_messages(current_user["id"], conversation_id)]


@app.patch("/api/conversations/{conversation_id}", response_model=ConversationOut)
def edit_conversation(conversation_id: UUID, payload: ConversationUpdateRequest, current_user: dict[str, Any] = Depends(get_current_user)) -> ConversationOut:

    clean_title: str | None = None
    if payload.title is not None:
        clean_title = payload.title.strip()
        if not clean_title:
            raise HTTPException(status_code=400, detail="Sohbet başlığı boş olamaz.")

    update_doc = "document_id" in payload.model_fields_set
    if update_doc and payload.document_id is not None:
        if not document_exists_for_user(current_user["id"], payload.document_id):
            raise HTTPException(status_code=404, detail="Belge bulunamadı.")
    
    updated = update_conversation(
        user_id=current_user["id"],
        conversation_id=conversation_id,
        title=clean_title,
        document_id=payload.document_id,
        update_document_id=update_doc
    )

    if updated is None:
        raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")

    return ConversationOut(**updated)


@app.delete("/api/conversations/{conversation_id}")
def remove_conversation(
    conversation_id: UUID,
    current_user: dict[str, Any] = Depends(get_current_user)
) -> dict[str, bool | UUID]:
    deleted = delete_conversation(current_user["id"], conversation_id)

    if not deleted:
        raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")
    return {"deleted": True, "conversation_id": conversation_id}


def _sse_event(event: str, data: dict[str, Any]) -> str:
    """Server-Sent Events (SSE) çerçevesi üretir."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _resolve_conversation_scope(
    user_id: UUID,
    conv: dict[str, Any],
    payload: ConversationAskRequest,
) -> list[UUID] | None:
    """Sohbet kapsamı ve @ hedef belge kısıtlarını doğrular."""
    conv_doc_ids = list(conv.get("document_ids") or [])
    if not conv_doc_ids and conv.get("document_id") is not None:
        conv_doc_ids = [conv["document_id"]]

    if payload.target_document_ids:
        target_ids = list(dict.fromkeys(payload.target_document_ids))
        if not documents_exist_for_user(user_id, target_ids):
            raise HTTPException(status_code=404, detail="Hedef belge bulunamadı.")
        if conv_doc_ids and any(doc_id not in conv_doc_ids for doc_id in target_ids):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Yalnızca bu sohbetteki belgeler @ ile hedeflenebilir. Yeni belge eklemek için + menüsünü kullanın.",
            )
        return target_ids

    if payload.document_id is not None:
        if not document_exists_for_user(user_id, payload.document_id):
            raise HTTPException(status_code=404, detail="Belge bulunamadı.")
        if conv_doc_ids and payload.document_id not in conv_doc_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Yalnızca bu sohbetteki belgeler hedeflenebilir.",
            )
        return [payload.document_id]

    return conv_doc_ids if conv_doc_ids else None


@app.post("/api/conversations/{conversation_id}/ask", response_model=ConversationAskResponse)
def ask_in_conversation(
    request: Request,
    conversation_id: UUID,
    payload: ConversationAskRequest,
    current_user: dict[str, Any] = Depends(get_current_user)
) -> ConversationAskResponse:
    user_id: UUID = current_user["id"]
    conv = get_conversation(user_id, conversation_id)

    if conv is None:
        raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")

    scope_doc_ids = _resolve_conversation_scope(user_id, conv, payload)

    rag: RAGService = request.app.state.rag
    llm: LLMService = request.app.state.llm

    hits = rag.search(
        user_id=user_id,
        query=payload.query,
        top_k=payload.top_k,
        document_ids=scope_doc_ids,
        mode=payload.search_mode
    )

    try:
        answer, used_provider, used_model = llm.generate_answer(
            query=payload.query,
            hits=hits,
            provider=payload.provider,
            model=payload.model
        )
    except Exception as exc:
        if _is_rate_limit_error(exc):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Model istek limiti (RPM/RPD) aşıldı: {exc}",
            ) from exc
        raise HTTPException(status_code=502, detail=f"LLM hatası: {exc}") from exc

    serialized_sources = [SearchHit(**h).model_dump(mode="json") for h in hits]

    user_msg = add_message(
        conversation_id=conversation_id,
        role="user",
        content=payload.query
    )

    assistant_msg = add_message(
        conversation_id=conversation_id,
        role="assistant",
        content=answer,
        provider=used_provider,
        model=used_model,
        search_mode=payload.search_mode,
        sources=serialized_sources
    )

    if conv["title"] == "Yeni sohbet":
        auto_title = payload.query.strip().replace("\n", " ")
        if len(auto_title) > 50:
            auto_title = auto_title[:50].rstrip() + "..."
        conv = update_conversation(user_id, conversation_id, title=auto_title) or conv
    else:
        conv = get_conversation(user_id, conversation_id) or conv

    return ConversationAskResponse(
        conversation=ConversationOut(**conv),
        user_message=MessageOut(**user_msg),
        assistant_message=MessageOut(**assistant_msg)
    )


@app.post("/api/conversations/{conversation_id}/ask/stream")
def ask_in_conversation_stream(
    request: Request,
    conversation_id: UUID,
    payload: ConversationAskRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> StreamingResponse:
    """Sohbet sorusunu SSE (Server-Sent Events) üzerinden token token yanıtlar."""
    user_id: UUID = current_user["id"]
    conv = get_conversation(user_id, conversation_id)

    if conv is None:
        raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")

    scope_doc_ids = _resolve_conversation_scope(user_id, conv, payload)
    rag: RAGService = request.app.state.rag
    llm: LLMService = request.app.state.llm

    def event_stream():
        nonlocal conv
        try:
            yield _sse_event(
                "status",
                {"stage": "searching", "message": "Kaynaklar taranıyor ve yeniden sıralanıyor..."},
            )

            hits = rag.search(
                user_id=user_id,
                query=payload.query,
                top_k=payload.top_k,
                document_ids=scope_doc_ids,
                mode=payload.search_mode,
            )
            serialized_sources = [SearchHit(**h).model_dump(mode="json") for h in hits]

            yield _sse_event(
                "sources",
                {"sources": serialized_sources, "search_mode": payload.search_mode},
            )
            yield _sse_event(
                "status",
                {"stage": "generating", "message": "Yanıt hazırlanıyor..."},
            )

            final_data: dict[str, Any] | None = None
            for kind, data in llm.stream_answer(
                query=payload.query,
                hits=hits,
                provider=payload.provider,
                model=payload.model,
            ):
                if kind == "meta":
                    yield _sse_event("meta", data)
                elif kind == "token":
                    yield _sse_event("token", {"delta": data})
                elif kind == "done":
                    final_data = data

            if final_data is None:
                raise RuntimeError("Model akışı tamamlanmadan sonlandı.")

            user_msg = add_message(
                conversation_id=conversation_id,
                role="user",
                content=payload.query,
            )
            assistant_msg = add_message(
                conversation_id=conversation_id,
                role="assistant",
                content=final_data["answer"],
                provider=final_data["provider"],
                model=final_data["model"],
                search_mode=payload.search_mode,
                sources=serialized_sources,
            )

            if conv["title"] == "Yeni sohbet":
                auto_title = payload.query.strip().replace("\n", " ")
                if len(auto_title) > 50:
                    auto_title = auto_title[:50].rstrip() + "..."
                conv = update_conversation(user_id, conversation_id, title=auto_title) or conv
            else:
                conv = get_conversation(user_id, conversation_id) or conv

            done_response = ConversationAskResponse(
                conversation=ConversationOut(**conv),
                user_message=MessageOut(**user_msg),
                assistant_message=MessageOut(**assistant_msg),
            )
            yield _sse_event("done", done_response.model_dump(mode="json"))
        except Exception as exc:
            if _is_rate_limit_error(exc):
                yield _sse_event(
                    "error",
                    {
                        "status": status.HTTP_429_TOO_MANY_REQUESTS,
                        "detail": f"Model istek limiti (RPM/RPD) aşıldı: {exc}",
                    },
                )
            else:
                yield _sse_event(
                    "error",
                    {
                        "status": status.HTTP_502_BAD_GATEWAY,
                        "detail": f"LLM hatası: {exc}",
                    },
                )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# --- Speech-to-Text (Dikte / TinyASR ONNX) ---

@app.get("/api/transcribe/status", response_model=TranscribeStatusResponse)
def get_transcribe_status(
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> TranscribeStatusResponse:
    _ = current_user
    asr: ASRService = request.app.state.asr
    return TranscribeStatusResponse(**asr.status_info())


@app.post("/api/transcribe", response_model=TranscribeResponse)
async def transcribe_audio(
    request: Request,
    file: UploadFile = File(...),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> TranscribeResponse:
    """Tarayıcıdan gelen 16 kHz mono WAV ses kaydını yerel TinyASR (ONNX) ile metne çevirir."""
    _ = current_user
    asr: ASRService = request.app.state.asr

    if not asr.enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Dikte özelliği sunucuda devre dışı (ASR_ENABLED=false).",
        )

    if not asr.is_ready:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Dikte modeli henüz indirilmedi. TinyASR (tr-az) modelini .hf_cache/tinyasr-onnx içine indirin.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Boş ses kaydı gönderildi.")

    max_bytes = settings.asr_max_audio_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Ses dosyası çok büyük (üst sınır: {settings.asr_max_audio_mb} MB).",
        )

    suffix = Path(file.filename or "recording.wav").suffix.lower() or ".wav"
    if suffix not in {".wav", ".webm", ".ogg", ".mp3", ".m4a"}:
        suffix = ".wav"

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        t0 = perf_counter()
        text = asr.transcribe_file(tmp_path)
        elapsed_ms = int((perf_counter() - t0) * 1000)
    except ASRNotReadyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ses metne çevrilirken hata oluştu: {exc}",
        ) from exc
    finally:
        tmp_path.unlink(missing_ok=True)

    return TranscribeResponse(
        text=text,
        model=asr.model_label,
        duration_ms=elapsed_ms,
    )
