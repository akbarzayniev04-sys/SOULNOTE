from __future__ import annotations
import os, re, secrets, sqlite3, mimetypes
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import quote
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Form, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
DATA = ROOT / "data"
UPLOADS = DATA / "uploads"
DB = DATA / "soulnote.db"
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8010").rstrip("/")
MAX_MB = max(1, int(os.getenv("MAX_UPLOAD_MB", "20")))
ALLOWED = {
    "image/jpeg", "image/png", "image/webp", "image/gif",
    "audio/mpeg", "audio/mp3", "audio/mp4", "audio/aac",
    "audio/ogg", "audio/wav", "audio/x-wav", "audio/webm"
}
DATA.mkdir(exist_ok=True)
UPLOADS.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="SoulNote", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=str(ROOT / "app" / "static")), name="static")
app.mount("/uploads", StaticFiles(directory=str(UPLOADS)), name="uploads")
templates = Jinja2Templates(directory=str(ROOT / "app" / "templates"))
(ROOT / "app" / "templates").mkdir(exist_ok=True)

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS letters (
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
        )""")
init_db()

def safe_ext(name: str) -> str:
    ext = Path(name or "").suffix.lower()
    return ext if re.fullmatch(r"\.[a-z0-9]{1,8}", ext) else ""

async def save_upload(upload: UploadFile | None, kinds: set[str]) -> str | None:
    if not upload or not upload.filename:
        return None
    if upload.content_type not in kinds:
        raise HTTPException(400, "Файл формати қўллаб-қувватланмайди.")
    data = await upload.read((MAX_MB * 1024 * 1024) + 1)
    if len(data) > MAX_MB * 1024 * 1024:
        raise HTTPException(413, f"Файл {MAX_MB} MB дан катта бўлмаслиги керак.")
    if not data:
        return None
    ext = safe_ext(upload.filename)
    name = secrets.token_hex(16) + ext
    (UPLOADS / name).write_bytes(data)
    return name

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context={"base_url": BASE_URL})

@app.post("/create")
async def create_letter(
    recipient: str = Form(...), sender: str = Form(""),
    kind: str = Form("love"), theme: str = Form("rose"),
    title: str = Form(...), message: str = Form(...),
    image: UploadFile | None = File(None), audio: UploadFile | None = File(None)
):
    recipient, sender, title, message = recipient.strip(), sender.strip(), title.strip(), message.strip()
    if not recipient or not title or not message:
        raise HTTPException(400, "Қабул қилувчи, сарлавҳа ва хат матнини тўлдиринг.")
    if len(message) > 12000 or len(title) > 120:
        raise HTTPException(400, "Матн ёки сарлавҳа жуда узун.")
    img = await save_upload(image, {"image/jpeg", "image/png", "image/webp", "image/gif"})
    aud = await save_upload(audio, {"audio/mpeg", "audio/mp3", "audio/mp4", "audio/aac", "audio/ogg", "audio/wav", "audio/x-wav", "audio/webm"})
    token = secrets.token_urlsafe(18)
    now = datetime.now(timezone.utc).isoformat()
    with db() as con:
        con.execute("""INSERT INTO letters
        (token,recipient,sender,kind,theme,title,message,image,audio,audio_name,created_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (token, recipient, sender or "Меҳр билан", kind, theme, title, message, img, aud,
         audio.filename if aud and audio else None, now))
    return RedirectResponse(f"/created/{token}", status_code=303)

@app.get("/created/{token}", response_class=HTMLResponse)
async def created(request: Request, token: str):
    with db() as con:
        row = con.execute("SELECT token,title,recipient FROM letters WHERE token=?", (token,)).fetchone()
    if not row:
        raise HTTPException(404, "Хат топилмади")
    link = f"{BASE_URL}/l/{token}"
    return templates.TemplateResponse("created.html", {"request": request, "row": row, "link": link, "tg": "https://t.me/share/url?url="+quote(link)+"&text="+quote("Сен учун махсус хат ❤️")})

@app.get("/l/{token}", response_class=HTMLResponse)
async def read_letter(request: Request, token: str):
    with db() as con:
        row = con.execute("SELECT * FROM letters WHERE token=?", (token,)).fetchone()
    if not row:
        raise HTTPException(404, "Бу ҳавола бўйича хат топилмади. Ҳаволани текширинг.")
    return templates.TemplateResponse(request=request, name="letter.html", context={"letter": row})

@app.get("/health")
async def health():
    return {"status": "ok", "service": "SoulNote"}

@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return templates.TemplateResponse(request=request, name="error.html", context={"message": str(exc.detail)}, status_code=exc.status_code)
