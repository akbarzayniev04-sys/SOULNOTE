from __future__ import annotations

import os
import re
import secrets

from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import quote

from dotenv import load_dotenv
from supabase import create_client

from fastapi import (
    FastAPI, Request, Form, UploadFile, File,
    HTTPException
)
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA = ROOT / "data"
BASE_URL = os.getenv("BASE_URL", "https://soulnote.onrender.com").rstrip("/")
MAX_MB = max(1, int(os.getenv("MAX_UPLOAD_MB", "20")))
MAX_BYTES = MAX_MB * 1024 * 1024

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY")
SUPABASE_BUCKET = os.getenv("SUPABASE_BUCKET", "soulnote-media")

if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
    raise RuntimeError("SUPABASE_URL yoki SUPABASE_SECRET_KEY topilmadi!")

supabase = create_client(SUPABASE_URL, SUPABASE_SECRET_KEY)

IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
AUDIO_TYPES = {"audio/mpeg", "audio/mp3", "audio/mp4", "audio/aac", "audio/ogg", "audio/wav", "audio/x-wav", "audio/webm"}
VIDEO_TYPES = {"video/mp4", "video/webm", "video/quicktime"}

ALLOWED_THEMES = {"rose", "night", "gold", "lavender"}
ALLOWED_TEMPLATES = {
    "classic", "romantic", "birthday", "minimal", "elegant",
    "love", "flowers", "night", "memory", "pink", "gold",
    "lavender", "thanks", "apology", "special"
}
ALLOWED_BACKGROUNDS = {
    "default", "rose", "stars", "flowers",
    "sunset", "night", "gold", "lavender"
}

DATA.mkdir(exist_ok=True)

app = FastAPI(title="SoulNote", docs_url=None, redoc_url=None)

app.mount(
    "/static",
    StaticFiles(directory=str(ROOT / "app" / "static")),
    name="static"
)

templates = Jinja2Templates(directory=str(ROOT / "app" / "templates"))


def safe_ext(name: str) -> str:
    ext = Path(name or "").suffix.lower()
    return ext if re.fullmatch(r"\.[a-z0-9]{1,8}", ext) else ""


def storage():
    return supabase.storage.from_(SUPABASE_BUCKET)


def storage_url(filename: str) -> str:
    return storage().get_public_url(filename)


async def save_upload(upload: UploadFile | None, allowed_types: set[str]) -> tuple[str, int] | None:
    if not upload or not upload.filename:
        return None

    if upload.content_type not in allowed_types:
        raise HTTPException(400, "Неподдерживаемый формат файла.")

    data = await upload.read(MAX_BYTES + 1)

    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"Размер файла не должен превышать {MAX_MB} МБ.")

    if not data:
        return None

    filename = secrets.token_hex(16) + safe_ext(upload.filename)

    storage().upload(
        filename,
        data,
        file_options={
            "content-type": upload.content_type or "application/octet-stream",
            "upsert": "true"
        }
    )

    return filename, len(data)


def save_media_record(token, filename, media_type, original_name, mime_type, size_bytes, position):
    supabase.table("letter_media").insert({
        "token": token,
        "filename": filename,
        "media_type": media_type,
        "original_name": original_name,
        "mime_type": mime_type,
        "size_bytes": size_bytes,
        "position": position,
        "created_at": datetime.now(timezone.utc).isoformat()
    }).execute()


def delete_storage_files(filenames: list[str]):
    if not filenames:
        return
    try:
        storage().remove(filenames)
    except Exception as error:
        print("STORAGE CLEANUP ERROR:", error)


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"base_url": BASE_URL}
    )


@app.post("/create")
async def create_letter(
    recipient: str = Form(...),
    sender: str = Form(""),
    kind: str = Form("love"),
    theme: str = Form("rose"),
    title: str = Form(...),
    message: str = Form(...),
    template: str = Form("classic"),
    background: str = Form("default"),
    opening_style: str = Form("envelope"),
    images: list[UploadFile] = File(default=[]),
    video: UploadFile | None = File(None),
    audio: UploadFile | None = File(None)
):
    recipient = recipient.strip()
    sender = sender.strip()
    title = title.strip()
    message = message.strip()

    if not recipient or not title or not message:
        raise HTTPException(400, "Заполните имя получателя, заголовок и текст письма.")
    if len(recipient) > 80:
        raise HTTPException(400, "Имя получателя слишком длинное.")
    if len(sender) > 80:
        raise HTTPException(400, "Имя отправителя слишком длинное.")
    if len(title) > 120 or len(message) > 12000:
        raise HTTPException(400, "Слишком длинный текст письма.")
    if len(images) > 10:
        raise HTTPException(400, "Можно добавить не более 10 фотографий.")

    if theme not in ALLOWED_THEMES:
        theme = "rose"
    if template not in ALLOWED_TEMPLATES:
        template = "classic"
    if background not in ALLOWED_BACKGROUNDS:
        background = "default"
    if opening_style not in {"envelope", "simple"}:
        opening_style = "envelope"

    token = secrets.token_urlsafe(18)
    now = datetime.now(timezone.utc).isoformat()

    uploaded_files = []
    saved_images = []
    saved_video = None
    saved_audio = None

    try:
        for upload in images:
            result = await save_upload(upload, IMAGE_TYPES)
            if result:
                saved_images.append((upload, result))
                uploaded_files.append(result[0])

        if video and video.filename:
            saved_video = await save_upload(video, VIDEO_TYPES)
            if saved_video:
                uploaded_files.append(saved_video[0])

        if audio and audio.filename:
            saved_audio = await save_upload(audio, AUDIO_TYPES)
            if saved_audio:
                uploaded_files.append(saved_audio[0])

        first_image = saved_images[0][1][0] if saved_images else None
        audio_filename = saved_audio[0] if saved_audio else None

        supabase.table("letters").insert({
            "token": token,
            "recipient": recipient,
            "sender": sender or "С теплом",
            "kind": kind,
            "theme": theme,
            "title": title,
            "message": message,
            "image": first_image,
            "audio": audio_filename,
            "audio_name": audio.filename if saved_audio and audio else None,
            "created_at": now,
            "template": template,
            "background": background,
            "opening_style": opening_style
        }).execute()

        position = 0

        for upload, result in saved_images:
            filename, size = result
            save_media_record(token, filename, "image", upload.filename or "", upload.content_type or "", size, position)
            position += 1

        if saved_video and video:
            filename, size = saved_video
            save_media_record(token, filename, "video", video.filename or "", video.content_type or "", size, position)
            position += 1

        if saved_audio and audio:
            filename, size = saved_audio
            save_media_record(token, filename, "audio", audio.filename or "", audio.content_type or "", size, position)

    except Exception as error:
        print("CREATE LETTER ERROR:", repr(error))
        delete_storage_files(uploaded_files)

        try:
            supabase.table("letter_media").delete().eq("token", token).execute()
            supabase.table("letters").delete().eq("token", token).execute()
        except Exception as cleanup_error:
            print("DATABASE CLEANUP ERROR:", cleanup_error)

        raise HTTPException(500, "Не удалось сохранить письмо. Попробуйте ещё раз.")

    return RedirectResponse(f"/created/{token}", status_code=303)


@app.get("/created/{token}", response_class=HTMLResponse)
async def created(request: Request, token: str):
    response = (
        supabase.table("letters")
        .select("token,title,recipient")
        .eq("token", token)
        .limit(1)
        .execute()
    )
    rows = response.data or []

    if not rows:
        raise HTTPException(404, "Письмо не найдено.")

    row = rows[0]
    link = f"{BASE_URL}/l/{token}"
    tg = "https://t.me/share/url?url=" + quote(link) + "&text=" + quote("Для тебя особенное письмо ❤️")

    return templates.TemplateResponse(
        request=request,
        name="created.html",
        context={"row": row, "link": link, "tg": tg}
    )


@app.get("/uploads/{filename}")
async def media_redirect(filename: str):
    if not re.fullmatch(r"[a-f0-9]{32}(?:\.[a-z0-9]{1,8})?", filename):
        raise HTTPException(404, "Файл не найден.")
    return RedirectResponse(storage_url(filename), status_code=307)


@app.get("/l/{token}", response_class=HTMLResponse)
async def read_letter(request: Request, token: str):
    letter_response = (
        supabase.table("letters")
        .select("*")
        .eq("token", token)
        .limit(1)
        .execute()
    )
    letters = letter_response.data or []

    if not letters:
        raise HTTPException(404, "Письмо по этой ссылке не найдено.")

    row = letters[0]

    media_response = (
        supabase.table("letter_media")
        .select("*")
        .eq("token", token)
        .order("position")
        .order("id")
        .execute()
    )
    media = media_response.data or []

    return templates.TemplateResponse(
        request=request,
        name="letter.html",
        context={"letter": row, "media": media}
    )


@app.get("/health")
async def health():
    try:
        supabase.table("letters").select("id").limit(1).execute()
        return {
            "status": "ok",
            "service": "SoulNote",
            "database": "connected",
            "storage": SUPABASE_BUCKET
        }
    except Exception as error:
        print("HEALTH ERROR:", error)
        raise HTTPException(503, "Supabase connection error.")


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return templates.TemplateResponse(
        request=request,
        name="error.html",
        context={"message": str(exc.detail)},
        status_code=exc.status_code
    )