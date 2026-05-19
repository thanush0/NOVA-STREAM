from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pyrogram import Client
from pyrogram.errors import FloodWait, FileIdInvalid
import os
import re
import json
import asyncio
import logging
import tempfile
import hashlib
import time
import shutil
import subprocess
from pathlib import Path
from typing import Optional
from contextlib import asynccontextmanager

# ─────────────────────────────────────────────
# 🔐 CONFIGURATION (use env vars in production)
# ─────────────────────────────────────────────
API_ID       = int(os.environ.get("TG_API_ID", "0"))
API_HASH     = os.environ.get("TG_API_HASH", "")
BOT_TOKEN    = os.environ.get("TG_BOT_TOKEN", "")

# Safety limits
MAX_FILE_SIZE_BYTES  = 4 * 1024 * 1024 * 1024   # 4 GB hard cap
CHUNK_SIZE           = 1024 * 1024               # 1 MB per read chunk
MAX_RANGE_SIZE       = 100 * 1024 * 1024         # 100 MB max per Range request
RATE_LIMIT_REQUESTS  = 30                        # non-range requests per window
RANGE_RATE_LIMIT_REQUESTS = 240                  # range requests per window for active playback
RATE_LIMIT_WINDOW    = 60                        # seconds
ALLOWED_HOSTS        = ["*"]                     # restrict in production e.g. ["yourdomain.com"]
DOWNLOAD_DIR         = Path(tempfile.gettempdir()) / "tg_stream_cache"
MOVIES_JSON          = Path("movies.json")
FFMPEG_BIN           = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg")

# ─────────────────────────────────────────────
# 🗺️  MIME TYPE MAP  (no conversion needed!)
# ─────────────────────────────────────────────
MIME_MAP = {
    ".mp4":  "video/mp4",
    ".mkv":  "video/x-matroska",
    ".webm": "video/webm",
    ".avi":  "video/x-msvideo",
    ".mov":  "video/quicktime",
    ".ts":   "video/mp2t",
    ".flv":  "video/x-flv",
    ".wmv":  "video/x-ms-wmv",
    ".m4v":  "video/mp4",
    ".3gp":  "video/3gpp",
    ".ogv":  "video/ogg",
    ".mpeg": "video/mpeg",
    ".mpg":  "video/mpeg",
}

# ─────────────────────────────────────────────
# 📋 LOGGING
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("stream_server")

# ─────────────────────────────────────────────
# 🔒 RATE LIMITER  (in-memory, per IP)
# ─────────────────────────────────────────────
_rate_store: dict[str, list[float]] = {}

def check_rate_limit(ip: str, file_id: str, is_range_request: bool) -> None:
    now = time.time()
    bucket = f"{ip}:{file_id if is_range_request else 'non_range'}"
    window = _rate_store.setdefault(bucket, [])
    _rate_store[bucket] = [t for t in window if now - t < RATE_LIMIT_WINDOW]
    limit = RANGE_RATE_LIMIT_REQUESTS if is_range_request else RATE_LIMIT_REQUESTS
    if len(_rate_store[bucket]) >= limit:
        raise HTTPException(status_code=429, detail="Too many requests. Slow down.")
    _rate_store[bucket].append(now)

# ─────────────────────────────────────────────
# ✅ INPUT VALIDATORS
# ─────────────────────────────────────────────
FILE_ID_RE = re.compile(r"^[A-Za-z0-9_\-]{10,100}$")

def validate_file_id(file_id: str) -> str:
    if not FILE_ID_RE.match(file_id):
        raise HTTPException(status_code=400, detail="Invalid file_id format.")
    return file_id

def validate_range_header(range_header: Optional[str], file_size: int) -> tuple[int, int]:
    """Parse and validate a Range header. Returns (start, end) byte offsets."""
    start, end = 0, file_size - 1

    if range_header:
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip())
        if not match:
            raise HTTPException(status_code=416, detail="Invalid Range header format.")

        raw_start, raw_end = match.group(1), match.group(2)

        if raw_start:
            start = int(raw_start)
        if raw_end:
            end = int(raw_end)

        # Clamp end
        end = min(end, file_size - 1)

        if start > end or start >= file_size:
            raise HTTPException(
                status_code=416,
                detail=f"Range Not Satisfiable: bytes {start}-{end}/{file_size}",
                headers={"Content-Range": f"bytes */{file_size}"},
            )

        # Enforce max chunk size per request
        if end - start + 1 > MAX_RANGE_SIZE:
            end = start + MAX_RANGE_SIZE - 1

    return start, end

def get_original_file_name(file_id: str) -> Optional[str]:
    try:
        movies = load_movies()
    except Exception as exc:
        log.warning(f"Failed to read movies metadata for {file_id[:12]}: {exc}")
        return None

    for movie in movies:
        if movie.get("file_id") == file_id:
            return movie.get("file_name")
    return None


def get_effective_extension(file_path: Path, original_file_name: Optional[str] = None) -> str:
    ext = file_path.suffix.lower()
    if ext and ext != ".temp":
        return ext
    if original_file_name:
        return Path(original_file_name).suffix.lower()
    return ext


def get_mime_type(file_path: Path, original_file_name: Optional[str] = None) -> str:
    ext = get_effective_extension(file_path, original_file_name)
    return MIME_MAP.get(ext, "application/octet-stream")


def needs_browser_remux(file_path: Path, original_file_name: Optional[str] = None) -> bool:
    return get_effective_extension(file_path, original_file_name) == ".mkv"


async def get_cached_or_downloaded_file(file_id: str) -> Path:
    safe_name = hashlib.sha256(file_id.encode()).hexdigest()[:32]
    cache_glob = list(DOWNLOAD_DIR.glob(f"{safe_name}.*"))

    if cache_glob:
        file_path = cache_glob[0]
        log.info(f"📂 Cache hit: {file_path.name}")
        return file_path

    log.info(f"📥 Downloading file_id: {file_id[:12]}...")
    try:
        for attempt in range(3):
            try:
                raw_path = await tg_client.download_media(
                    file_id,
                    file_name=str(DOWNLOAD_DIR / safe_name),
                )
                break
            except FloodWait as e:
                log.warning(f"FloodWait {e.value}s – waiting...")
                await asyncio.sleep(e.value)
        else:
            raise HTTPException(status_code=503, detail="Telegram rate limit hit. Try later.")

        if not raw_path:
            raise HTTPException(status_code=404, detail="File not found on Telegram.")

        return Path(raw_path)

    except FileIdInvalid:
        raise HTTPException(status_code=400, detail="Invalid or expired Telegram file_id.")
    except HTTPException:
        raise
    except Exception as e:
        log.error(f"Download error: {e}")
        raise HTTPException(status_code=502, detail="Failed to fetch file from Telegram.")


def stream_mkv_as_mp4(file_path: Path) -> StreamingResponse:
    if not FFMPEG_BIN:
        raise HTTPException(
            status_code=500,
            detail="MKV browser playback requires ffmpeg. Install ffmpeg or set FFMPEG_BIN.",
        )

    command = [
        FFMPEG_BIN,
        "-v",
        "error",
        "-i",
        str(file_path),
        "-map",
        "0:v:0?",
        "-map",
        "0:a:0?",
        "-c",
        "copy",
        "-movflags",
        "frag_keyframe+empty_moov+faststart",
        "-f",
        "mp4",
        "pipe:1",
    ]
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        bufsize=0,
    )

    def iter_remuxed():
        try:
            while True:
                chunk = process.stdout.read(CHUNK_SIZE)
                if not chunk:
                    break
                yield chunk
        finally:
            if process.stdout:
                process.stdout.close()
            if process.stderr:
                stderr_output = process.stderr.read().decode("utf-8", errors="ignore").strip()
                process.stderr.close()
                if stderr_output:
                    log.warning(f"ffmpeg stderr for {file_path.name}: {stderr_output}")
            if process.poll() is None:
                process.kill()
            process.wait()

    headers = {
        "Content-Type": "video/mp4",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    return StreamingResponse(iter_remuxed(), status_code=200, headers=headers)

# ─────────────────────────────────────────────
# 📦 MOVIES JSON LOADER
# ─────────────────────────────────────────────
def load_movies() -> list:
    if not MOVIES_JSON.exists():
        log.warning("movies.json not found, returning empty list.")
        return []
    with open(MOVIES_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        movies = data.get("movies", [])
        if not isinstance(movies, list):
            raise ValueError("movies.json field 'movies' must be a JSON array.")
        return movies
    if isinstance(data, list):
        return data
    raise ValueError("movies.json must be a JSON array or an object with a 'movies' array.")

# ─────────────────────────────────────────────
# 🤖 PYROGRAM CLIENT
# ─────────────────────────────────────────────
tg_client = Client(
    "stream_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
)

# ─────────────────────────────────────────────
# 🚀 LIFESPAN (replaces deprecated on_event)
# ─────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    await tg_client.start()
    log.info("✅ Pyrogram client started.")
    yield
    await tg_client.stop()
    log.info("🛑 Pyrogram client stopped.")

# ─────────────────────────────────────────────
# 🌐 FASTAPI APP
# ─────────────────────────────────────────────
app = FastAPI(
    title="Telegram Video Streamer",
    version="2.0.0",
    docs_url="/docs",
    lifespan=lifespan,
)

# CORS – tighten origins in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # e.g. ["https://yourfront.end"]
    allow_methods=["GET", "HEAD"],
    allow_headers=["Range"],
    expose_headers=["Content-Range", "Accept-Ranges", "Content-Length"],
)

# Reject requests with unexpected Host headers
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=ALLOWED_HOSTS,
)

# ─────────────────────────────────────────────
# 📡 ENDPOINTS
# ─────────────────────────────────────────────

@app.get("/health")
async def health():
    """Simple liveness probe."""
    return {"status": "ok", "client_connected": tg_client.is_connected}


@app.get("/movies")
async def get_movies():
    """Return all movies from movies.json."""
    try:
        return JSONResponse(content=load_movies())
    except Exception as e:
        log.error(f"Failed to load movies: {e}")
        raise HTTPException(status_code=500, detail="Could not load movie list.")


@app.get("/stream/{file_id}")
async def stream_video(file_id: str, request: Request):
    """
    Stream a Telegram file by its file_id with full Range support.
    Works natively with MKV, WebM, MP4, AVI, MOV, and more — no conversion.
    """

    # 1️⃣  Rate limit by client IP and request type
    client_ip = request.client.host if request.client else "unknown"
    range_header = request.headers.get("range")
    check_rate_limit(client_ip, file_id, is_range_request=bool(range_header))

    # 2️⃣  Validate file_id
    validate_file_id(file_id)

    # 3️⃣  Fetch cached or download the media
    file_path = await get_cached_or_downloaded_file(file_id)
    original_file_name = get_original_file_name(file_id)

    # 4️⃣  Safety: file size cap
    file_size = file_path.stat().st_size
    if file_size == 0:
        raise HTTPException(status_code=500, detail="Downloaded file is empty.")
    if file_size > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds maximum allowed size.")

    # Browser video support for MKV is poor; remux to MP4 on the fly without re-encoding.
    if needs_browser_remux(file_path, original_file_name):
        display_name = original_file_name or file_path.name
        log.info(f"🎬 Remuxing {display_name} to MP4 for browser playback")
        return stream_mkv_as_mp4(file_path)

    # 5️⃣  Parse & validate Range header
    start, end = validate_range_header(range_header, file_size)
    content_length = end - start + 1

    # 6️⃣  Detect MIME type from extension — no conversion!
    mime_type = get_mime_type(file_path, original_file_name)
    display_name = original_file_name or file_path.name
    log.info(f"🎬 Serving {display_name} | {mime_type} | bytes {start}-{end}/{file_size}")

    # 7️⃣  Streaming generator
    def iterfile():
        try:
            with open(file_path, "rb") as f:
                f.seek(start)
                remaining = content_length
                while remaining > 0:
                    data = f.read(min(CHUNK_SIZE, remaining))
                    if not data:
                        break
                    yield data
                    remaining -= len(data)
        except OSError as exc:
            log.error(f"Read error during streaming: {exc}")
            # Cannot raise HTTP exceptions inside a generator; connection drops cleanly

    headers = {
        "Content-Range":  f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges":  "bytes",
        "Content-Length": str(content_length),
        "Content-Type":   mime_type,
        "Cache-Control":  "no-store",            # don't leak cached bytes to other users
        "X-Content-Type-Options": "nosniff",
    }

    status = 206 if range_header else 200
    return StreamingResponse(iterfile(), status_code=status, headers=headers)
