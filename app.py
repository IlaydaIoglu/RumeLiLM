from __future__ import annotations

import io
import os
import pickle
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from storage import save_upload, save_version, load_version, find_upload_ext, load_upload
from history import log_event, get_user_history

# Local mode: Fixed user ID
LOCAL_USER_ID = "local-user"



BASE_DIR = Path(__file__).resolve().parent
load_dotenv()

from excel_ops import (  # noqa: E402
    list_sheets,
    read_excel_sheet,
    preview,
    apply_command,
    df_to_excel_bytes,
    CommandError,
    read_csv_bytes,
    df_to_csv_bytes,
)

app = FastAPI(title="RumeLİLM", version="0.1.0")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


# MVP state: Stored in RAM. (Resets on EC2 restart)
# file_id -> {"sheet": str, "version": int, "max_version": int, "pending": {"df": bytes, "explanation": str} | None}
STATE: dict[str, dict] = {}


class LoadSheetRequest(BaseModel):
    file_id: str
    sheet_name: str


class ChatRequest(BaseModel):
    file_id: str
    message: str
    mode: str = "edit"  # "analyze" or "edit"


class ConfirmRequest(BaseModel):
    file_id: str
    action: str  # "apply" or "reject"


class UndoRequest(BaseModel):
    file_id: str



def _dump_df(df) -> bytes:
    return pickle.dumps(df, protocol=pickle.HIGHEST_PROTOCOL)


def _load_df(blob: bytes):
    return pickle.loads(blob)


@app.get("/health")
def health():
    return {"ok": True, "app": "RumeLİLM", "assistant": "Pivot Paşa"}


@app.get("/")
async def home(request: Request):
    """Home page - local mode, authentication disabled"""
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/upload")
async def upload_excel(
    file: UploadFile = File(...),
):
    start_time = time.time()
    user_id = LOCAL_USER_ID  # Local mode: fixed user ID
    
    try:
        if not file.filename:
            raise HTTPException(status_code=400, detail="Dosya adı boş.")
        if file.filename.lower().endswith(".xlsx"):
            ext = ".xlsx"
        elif file.filename.lower().endswith(".csv"):
            ext = ".csv"
        else:
            raise HTTPException(status_code=400, detail="Sadece .xlsx veya .csv destekleniyor (MVP).")

        contents = await file.read()
        ref = save_upload(user_id, contents, ext=ext, filename=file.filename)

        if ext == ".xlsx":
            sheets = list_sheets(contents)
            if not sheets:
                raise HTTPException(status_code=400, detail="Excel içinde sheet bulunamadı.")
            active_sheet = sheets[0]
            df = read_excel_sheet(contents, sheet_name=active_sheet)
        else:  # .csv
            sheets = ["CSV"]
            active_sheet = "CSV"
            df = read_csv_bytes(contents)

        save_version(user_id, ref.file_id, _dump_df(df), version_no=0)
        STATE[ref.file_id] = {"user_id": user_id, "sheet": active_sheet, "version": 0, "max_version": 0, "ext": ext, "pending": None}
        
        # Log successful upload
        print("DEBUG: About to call log_event for upload")
        log_event(
            user_id=user_id,
            action="upload",
            command=f"Uploaded file: {file.filename}",
            file_id=ref.file_id,
            status="ok",
            summary=f"{len(df)} rows, {len(df.columns)} columns",
            latency_ms=int((time.time() - start_time) * 1000),
        )

        return {
            "file_id": ref.file_id,
            "sheets": sheets,
            "active_sheet": active_sheet,
            "version": 0,
            "max_version": 0,
            "preview": preview(df),
        }
    except Exception as e:
        # Log failed upload
        log_event(
            user_id=user_id,
            action="upload",
            command=f"Failed upload: {file.filename if file.filename else 'unknown'}",
            status="error",
            error_message=str(e),
            latency_ms=int((time.time() - start_time) * 1000),
        )
        raise


@app.post("/load_sheet")
def load_sheet(
    req: LoadSheetRequest,
):
    user_id = LOCAL_USER_ID
    
    # Get file extension from S3
    try:
        ext = find_upload_ext(user_id, req.file_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Dosya bulunamadı. (file_id yanlış olabilir)")

    if ext == ".csv":
        raise HTTPException(status_code=400, detail="CSV dosyasında sheet yok")

    # Load from S3
    xlsx_bytes = load_upload(user_id, req.file_id, ext)
    sheets = list_sheets(xlsx_bytes)

    if req.sheet_name not in sheets:
        raise HTTPException(status_code=400, detail=f"Sheet bulunamadı: {req.sheet_name}")

    df = read_excel_sheet(xlsx_bytes, sheet_name=req.sheet_name)

    save_version(user_id, req.file_id, _dump_df(df), version_no=0)
    STATE[req.file_id] = {"user_id": user_id, "sheet": req.sheet_name, "version": 0, "max_version": 0, "ext": ".xlsx", "pending": None}

    return {
        "file_id": req.file_id,
        "sheets": sheets,
        "active_sheet": req.sheet_name,
        "version": 0,
        "max_version": 0,
        "preview": preview(df),
    }


@app.post("/chat")
def chat(
    req: ChatRequest,
):
    start_time = time.time()
    user_id = LOCAL_USER_ID
    
    st = STATE.get(req.file_id)
    if not st:
        raise HTTPException(status_code=404, detail="Session bulunamadı. Tekrar upload et.")

    v = int(st["version"])
    
    # If there's a pending change, apply it first (new command means auto-approval)
    pending = st.get("pending")
    if pending:
        new_version = v + 1
        save_version(user_id, req.file_id, pending["df"], version_no=new_version)
        st["version"] = new_version
        st["max_version"] = new_version
        st["pending"] = None
        v = new_version  # Continue from new version
    
    df = _load_df(load_version(user_id, req.file_id, v))

    try:
        new_df, explanation = apply_command(df, req.message, mode=req.mode)
    except CommandError as e:
        # If command not understood, log event and return 200 with user message
        print("DEBUG: About to call log_event for chat CommandError")
        log_event(
            user_id=user_id,
            action="chat",
            command=req.message,
            file_id=req.file_id,
            status="error",
            error_message=str(e),
            latency_ms=int((time.time() - start_time) * 1000),
        )
        return JSONResponse(
            status_code=200,
            content={
                "file_id": req.file_id,
                "ok": False,
                "assistant": "Pivot Paşa",
                "message": str(e),
                "version": v,
                "preview": preview(df),
            },
        )
    except Exception as e:
        # Unexpected error
        print("DEBUG: About to call log_event for chat Exception")
        log_event(
            user_id=user_id,
            action="chat",
            command=req.message,
            file_id=req.file_id,
            status="error",
            error_message=str(e),
            latency_ms=int((time.time() - start_time) * 1000),
        )
        raise

    # In analyze mode, don't increment version, just show result
    if req.mode == "analyze":
        print("DEBUG: About to call log_event for chat analyze mode")
        log_event(
            user_id=user_id,
            action="chat",
            command=req.message,
            file_id=req.file_id,
            status="ok",
            summary=explanation[:120],
            latency_ms=int((time.time() - start_time) * 1000),
        )
        return {
            "file_id": req.file_id,
            "ok": True,
            "assistant": "Pivot Paşa",
            "message": explanation,
            "version": v,
            "max_version": st.get("max_version", v),
            "preview": preview(df),  # Orijinal tabloyu göster
            "needs_confirmation": False,
        }
    
    # In edit mode: Request confirmation if table actually changed
    table_changed = not df.equals(new_df)
    
    if table_changed:
        # Table changed - wait for confirmation
        st["pending"] = {
            "df": _dump_df(new_df),
            "explanation": explanation,
        }
        
        print("DEBUG: About to call log_event for chat table_changed")
        log_event(
            user_id=user_id,
            action="chat",
            command=req.message,
            file_id=req.file_id,
            status="ok",
            summary=explanation[:120],
            latency_ms=int((time.time() - start_time) * 1000),
        )

        return {
            "file_id": req.file_id,
            "ok": True,
            "assistant": "Pivot Paşa",
            "message": explanation,
            "version": v,
            "max_version": st.get("max_version", v),
            "preview": preview(new_df),  # Show modified table
            "needs_confirmation": True,  # Tell frontend confirmation is needed
        }
    else:
        # Table unchanged - just Q&A, show directly
        print("DEBUG: About to call log_event for chat no table change")
        log_event(
            user_id=user_id,
            action="chat",
            command=req.message,
            file_id=req.file_id,
            status="ok",
            summary=explanation[:120],
            latency_ms=int((time.time() - start_time) * 1000),
        )
        return {
            "file_id": req.file_id,
            "ok": True,
            "assistant": "Pivot Paşa",
            "message": explanation,
            "version": v,
            "max_version": st.get("max_version", v),
            "preview": preview(df),  # Show original table
            "needs_confirmation": False,
        }


@app.post("/confirm")
def confirm(
    req: ConfirmRequest,
):
    start_time = time.time()
    user_id = LOCAL_USER_ID
    
    st = STATE.get(req.file_id)
    if not st:
        raise HTTPException(status_code=404, detail="Session bulunamadı.")

    pending = st.get("pending")
    if not pending:
        raise HTTPException(status_code=400, detail="Bekleyen değişiklik yok.")

    v = int(st["version"])

    if req.action == "apply":
        # Apply and save the change
        new_version = v + 1
        save_version(user_id, req.file_id, pending["df"], version_no=new_version)
        st["version"] = new_version
        st["max_version"] = new_version
        st["pending"] = None  # Clear pending

        df = _load_df(pending["df"])
        
        # Log confirmation
        print("DEBUG: About to call log_event for confirm/apply")
        log_event(
            user_id=user_id,
            action="confirm_apply",
            command="Applied pending changes",
            file_id=req.file_id,
            status="ok",
            summary=pending['explanation'][:120],
            latency_ms=int((time.time() - start_time) * 1000),
        )
        
        return {
            "file_id": req.file_id,
            "ok": True,
            "assistant": "Pivot Paşa",
            "message": f"✅ Değişiklik uygulandı. {pending['explanation']}",
            "version": new_version,
            "max_version": new_version,
            "preview": preview(df),
        }
    
    elif req.action == "reject":
        # Cancel change, revert to previous state
        st["pending"] = None  # Clear pending
        df = _load_df(load_version(user_id, req.file_id, v))
        
        # Log rejection
        log_event(
            user_id=user_id,
            action="confirm_reject",
            command="Rejected pending changes",
            file_id=req.file_id,
            status="ok",
            summary="User rejected changes",
            latency_ms=int((time.time() - start_time) * 1000),
        )

        return {
            "file_id": req.file_id,
            "ok": True,
            "assistant": "Pivot Paşa",
            "message": "❌ Değişiklik iptal edildi.",
            "version": v,
            "max_version": st.get("max_version", v),
            "preview": preview(df),
        }
    
    else:
        raise HTTPException(status_code=400, detail="Geçersiz action. 'apply' veya 'reject' olmalı.")


@app.post("/undo")
def undo(
    req: UndoRequest,
):
    user_id = LOCAL_USER_ID
    
    st = STATE.get(req.file_id)
    if not st:
        raise HTTPException(status_code=404, detail="Session bulunamadı.")

    # Cancel pending change
    st["pending"] = None
    
    v = int(st["version"])
    if v <= 0:
        return {"file_id": req.file_id, "ok": False, "message": "Geri alınacak işlem yok.", "version": v}

    st["version"] = v - 1
    df = _load_df(load_version(user_id, req.file_id, v - 1))

    return {
        "file_id": req.file_id,
        "ok": True,
        "assistant": "Pivot Paşa",
        "message": f"Son işlemi geri aldım. Versiyon: {v-1}",
        "version": v - 1,
        "max_version": st.get("max_version", v),
        "preview": preview(df),
    }


@app.post("/redo")
def redo(
    req: UndoRequest,
):
    user_id = LOCAL_USER_ID
    
    st = STATE.get(req.file_id)
    if not st:
        raise HTTPException(status_code=404, detail="Session bulunamadı.")
    
    # Cancel pending change
    st["pending"] = None
    
    v = int(st["version"])
    max_v = int(st.get("max_version", v))
    
    if v >= max_v:
        return {"file_id": req.file_id, "ok": False, "message": "İleri alınacak işlem yok.", "version": v}

    st["version"] = v + 1
    df = _load_df(load_version(user_id, req.file_id, v + 1))

    return {
        "file_id": req.file_id,
        "ok": True,
        "assistant": "Pivot Paşa",
        "message": f"İşlemi ileri aldım. Versiyon: {v+1}",
        "version": v + 1,
        "max_version": max_v,
        "preview": preview(df),
    }


@app.get("/download/{file_id}")
def download(
    file_id: str,
):
    user_id = LOCAL_USER_ID
    
    st = STATE.get(file_id)
    if not st:
        raise HTTPException(status_code=404, detail="Session bulunamadı.")

    v = int(st["version"])
    sheet = st.get("sheet", "Sheet1")
    ext = st.get("ext", ".xlsx")

    df = _load_df(load_version(user_id, file_id, v))

    if ext == ".csv":
        csv_bytes = df_to_csv_bytes(df)
        return StreamingResponse(
            io.BytesIO(csv_bytes),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="rumelilm_{file_id}_v{v}.csv"'},
        )


    xlsx = df_to_excel_bytes(df, sheet_name=sheet)
    return StreamingResponse(
        io.BytesIO(xlsx),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="rumelilm_{file_id}_v{v}.xlsx"'},
    )


@app.get("/history")
def history(
    limit: int = 50,
):
    """Returns user's event history"""
    user_id = LOCAL_USER_ID
    events = get_user_history(user_id, limit=limit)
    return {"ok": True, "events": events}