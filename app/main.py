from __future__ import annotations

import os
import re
import secrets
import sqlite3

from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import quote

from dotenv import load_dotenv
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
UPLOADS = DATA / "uploads"
DB = DATA / "soulnote.db"

BASE_URL = os.getenv(
    "BASE_URL",
    "https://soulnote.onrender.com"
).rstrip("/")

MAX_MB = max(1, int(os.getenv("MAX_UPLOAD_MB", "20")))
MAX_BYTES = MAX_MB * 1024 * 1024

IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif"
}

AUDIO_TYPES = {
    "audio/mpeg",
    "audio/mp3",
    "audio/mp4",
    "audio/aac",
    "audio/ogg",
    "audio/wav",
    "audio/x-wav",
    "audio/webm"
}

VIDEO_TYPES = {
    "video/mp4",
    "video/webm",
    "video/quicktime"
}

ALLOWED_THEMES = {
    "rose", "night", "gold", "lavender"
}

ALLOWED_TEMPLATES = {
    "classic", "romantic", "birthday", "minimal",
    "elegant", "love", "flowers", "night",
    "memory", "pink", "gold", "lavender",
    "thanks", "apology", "special"
}

ALLOWED_BACKGROUNDS = {
    "default", "rose", "stars", "flowers",
    "sunset", "night", "gold", "lavender"
}


DATA.mkdir(exist_ok=True)
UPLOADS.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="SoulNote",
    docs_url=None,
    redoc_url=None
)

app.mount(
    "/static",
    StaticFiles(directory=str(ROOT / "app" / "static")),
    name="static"
)

app.mount(
    "/uploads",
    StaticFiles(directory=str(UPLOADS)),
    name="uploads"
)

templates = Jinja2Templates(
    directory=str(ROOT / "app" / "templates")
)


def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with db() as con:

        con.execute("""
            CREATE TABLE IF NOT EXISTS letters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token TEXT UNIQUE NOT NULL,
                recipient TEXT NOT NULL,
                sender TEXT NOT NULL,
                kind TEXT NOT NULL,
                theme TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                image TEXT,
                audio TEXT,
                audio_name TEXT,
                created_at TEXT NOT NULL
            )
        """)

        columns = {
            row["name"]
            for row in con.execute(
                "PRAGMA table_info(letters)"
            ).fetchall()
        }

        additions = {
            "template": "TEXT NOT NULL DEFAULT 'classic'",
            "background": "TEXT NOT NULL DEFAULT 'default'",
            "opening_style": "TEXT NOT NULL DEFAULT 'envelope'"
        }

        for name, definition in additions.items():
            if name not in columns:
                con.execute(
                    f"ALTER TABLE letters ADD COLUMN {name} {definition}"
                )

        con.execute("""
            CREATE TABLE IF NOT EXISTS letter_media (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token TEXT NOT NULL,
                filename TEXT NOT NULL,
                media_type TEXT NOT NULL,
                original_name TEXT,
                mime_type TEXT,
                size_bytes INTEGER DEFAULT 0,
                position INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)

        con.execute("""
            CREATE INDEX IF NOT EXISTS idx_letter_media_token
            ON letter_media(token)
        """)


init_db()


def safe_ext(name: str) -> str:
    ext = Path(name or "").suffix.lower()

    if re.fullmatch(r"\.[a-z0-9]{1,8}", ext):
        return ext

    return ""


async def save_upload(
    upload: UploadFile | None,
    allowed_types: set[str]
) -> tuple[str, int] | None:

    if not upload or not upload.filename:
        return None

    if upload.content_type not in allowed_types:
        raise HTTPException(
            400,
            "Неподдерживаемый формат файла."
        )

    data = await upload.read(MAX_BYTES + 1)

    if len(data) > MAX_BYTES:
        raise HTTPException(
            413,
            f"Размер файла не должен превышать {MAX_MB} МБ."
        )

    if not data:
        return None

    name = secrets.token_hex(16) + safe_ext(upload.filename)

    (UPLOADS / name).write_bytes(data)

    return name, len(data)


def save_media_record(
    con,
    token: str,
    filename: str,
    media_type: str,
    original_name: str,
    mime_type: str,
    size_bytes: int,
    position: int
):
    con.execute("""
        INSERT INTO letter_media (
            token,
            filename,
            media_type,
            original_name,
            mime_type,
            size_bytes,
            position,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        token,
        filename,
        media_type,
        original_name,
        mime_type,
        size_bytes,
        position,
        datetime.now(timezone.utc).isoformat()
    ))


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "base_url": BASE_URL
        }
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
        raise HTTPException(
            400,
            "Заполните имя получателя, заголовок и текст письма."
        )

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

    saved_images = []
    saved_video = None
    saved_audio = None

    try:

        for upload in images:
            result = await save_upload(upload, IMAGE_TYPES)

            if result:
                saved_images.append((upload, result))

        if video and video.filename:
            saved_video = await save_upload(video, VIDEO_TYPES)

        if audio and audio.filename:
            saved_audio = await save_upload(audio, AUDIO_TYPES)

        first_image = (
            saved_images[0][1][0]
            if saved_images
            else None
        )

        audio_filename = (
            saved_audio[0]
            if saved_audio
            else None
        )

        with db() as con:

            con.execute("""
                INSERT INTO letters (
                    token,
                    recipient,
                    sender,
                    kind,
                    theme,
                    title,
                    message,
                    image,
                    audio,
                    audio_name,
                    created_at,
                    template,
                    background,
                    opening_style
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                token,
                recipient,
                sender or "С теплом",
                kind,
                theme,
                title,
                message,
                first_image,
                audio_filename,
                audio.filename if saved_audio and audio else None,
                now,
                template,
                background,
                opening_style
            ))

            position = 0

            for upload, result in saved_images:
                filename, size = result

                save_media_record(
                    con,
                    token,
                    filename,
                    "image",
                    upload.filename,
                    upload.content_type or "",
                    size,
                    position
                )

                position += 1

            if saved_video and video:
                filename, size = saved_video

                save_media_record(
                    con,
                    token,
                    filename,
                    "video",
                    video.filename,
                    video.content_type or "",
                    size,
                    position
                )

                position += 1

            if saved_audio and audio:
                filename, size = saved_audio

                save_media_record(
                    con,
                    token,
                    filename,
                    "audio",
                    audio.filename,
                    audio.content_type or "",
                    size,
                    position
                )

    except Exception:
        for _, result in saved_images:
            (UPLOADS / result[0]).unlink(missing_ok=True)

        if saved_video:
            (UPLOADS / saved_video[0]).unlink(missing_ok=True)

        if saved_audio:
            (UPLOADS / saved_audio[0]).unlink(missing_ok=True)

        raise

    return RedirectResponse(
        f"/created/{token}",
        status_code=303
    )


@app.get("/created/{token}", response_class=HTMLResponse)
async def created(request: Request, token: str):

    with db() as con:
        row = con.execute(
            "SELECT token, title, recipient FROM letters WHERE token=?",
            (token,)
        ).fetchone()

    if not row:
        raise HTTPException(404, "Письмо не найдено.")

    link = f"{BASE_URL}/l/{token}"

    tg = (
        "https://t.me/share/url?url="
        + quote(link)
        + "&text="
        + quote("Для тебя особенное письмо ❤️")
    )

    return templates.TemplateResponse(
        request=request,
        name="created.html",
        context={
            "row": row,
            "link": link,
            "tg": tg
        }
    )


@app.get("/l/{token}", response_class=HTMLResponse)
async def read_letter(request: Request, token: str):

    with db() as con:

        row = con.execute(
            "SELECT * FROM letters WHERE token=?",
            (token,)
        ).fetchone()

        if not row:
            raise HTTPException(
                404,
                "Письмо по этой ссылке не найдено."
            )

        media = con.execute("""
            SELECT *
            FROM letter_media
            WHERE token=?
            ORDER BY position ASC, id ASC
        """, (token,)).fetchall()

    return templates.TemplateResponse(
        request=request,
        name="letter.html",
        context={
            "letter": row,
            "media": media
        }
    )


@app.get("/health")
async def health():

    return {
        "status": "ok",
        "service": "SoulNote"
    }


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):

    return templates.TemplateResponse(
        request=request,
        name="error.html",
        context={
            "message": str(exc.detail)
        },
        status_code=exc.status_code
    )

