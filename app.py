import os, uuid, shutil, subprocess, tempfile, threading, time
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
WORK = Path(os.getenv("WORK_DIR", "/tmp/kyy-ultra-hd"))
WORK.mkdir(parents=True, exist_ok=True)
MAX_MB = int(os.getenv("MAX_UPLOAD_MB", "500"))
AI_BIN = os.getenv("REALESRGAN_BIN", "realesrgan-ncnn-vulkan")

app = FastAPI(title="KYY ULTRA HD AI")
tasks = {}
lock = threading.Lock()

def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stdout[-4000:] or "External command failed")
    return p.stdout

def worker(task_id, input_path, scale, task_dir):
    try:
        with lock:
            tasks[task_id]["status"] = "processing"
            tasks[task_id]["message"] = "Membaca video..."
        frames = task_dir / "frames"
        enhanced = task_dir / "enhanced"
        frames.mkdir()
        enhanced.mkdir()

        probe = run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                     "-show_entries", "stream=avg_frame_rate,width,height",
                     "-of", "default=noprint_wrappers=1", str(input_path)])
        fps = "30"
        for line in probe.splitlines():
            if line.startswith("avg_frame_rate="):
                value = line.split("=", 1)[1]
                if value and value != "0/0":
                    fps = value

        run(["ffmpeg", "-y", "-i", str(input_path), "-map", "0:v:0",
             "-vsync", "0", str(frames / "%08d.png")])

        frame_list = sorted(frames.glob("*.png"))
        if not frame_list:
            raise RuntimeError("Tidak ada frame video yang berhasil dibaca.")
        total = len(frame_list)
        with lock:
            tasks[task_id]["total"] = total
            tasks[task_id]["message"] = f"AI sedang meningkatkan {total} frame..."

        for i, frame in enumerate(frame_list, 1):
            out = enhanced / frame.name
            run([AI_BIN, "-i", str(frame), "-o", str(out),
                 "-n", "realesrgan-x4plus", "-s", str(scale)])
            with lock:
                tasks[task_id]["done"] = i
                tasks[task_id]["percent"] = int(i * 90 / total)

        output = task_dir / "KYY_ULTRA_HD_AI.mp4"
        # Rebuild video at source frame rate and copy source audio if present.
        run(["ffmpeg", "-y", "-framerate", fps, "-i", str(enhanced / "%08d.png"),
             "-i", str(input_path), "-map", "0:v:0", "-map", "1:a?",
             "-c:v", "libx264", "-preset", "medium", "-crf", "18",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
             "-shortest", str(output)])
        with lock:
            tasks[task_id].update(status="done", percent=100,
                                  message="Selesai! Video Ultra HD siap diunduh.",
                                  download=f"/api/download/{task_id}")
    except Exception as e:
        with lock:
            tasks[task_id].update(status="error", message=str(e)[:1000])
    finally:
        try:
            input_path.unlink(missing_ok=True)
            shutil.rmtree(task_dir / "frames", ignore_errors=True)
            shutil.rmtree(task_dir / "enhanced", ignore_errors=True)
        except Exception:
            pass

@app.get("/", response_class=HTMLResponse)
def home():
    return (FRONTEND / "index.html").read_text(encoding="utf-8")

@app.post("/api/enhance")
async def enhance(file: UploadFile = File(...), scale: int = Form(...)):
    if scale not in (2, 4):
        raise HTTPException(400, "Pilih upscale 2x atau 4x.")
    suffix = Path(file.filename or "video.mp4").suffix.lower()
    if suffix not in (".mp4", ".mov", ".mkv", ".webm", ".m4v"):
        raise HTTPException(400, "Format video belum didukung.")
    task_id = uuid.uuid4().hex
    task_dir = WORK / task_id
    task_dir.mkdir(parents=True)
    input_path = task_dir / ("source" + suffix)
    size = 0
    try:
        with input_path.open("wb") as f:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_MB * 1024 * 1024:
                    raise HTTPException(413, f"Ukuran maksimal {MAX_MB} MB.")
                f.write(chunk)
    except Exception:
        shutil.rmtree(task_dir, ignore_errors=True)
        raise
    with lock:
        tasks[task_id] = {"status": "queued", "percent": 0, "done": 0,
                          "total": 0, "message": "Video diterima, menunggu proses AI."}
    threading.Thread(target=worker, args=(task_id, input_path, scale, task_dir),
                     daemon=True).start()
    return {"task_id": task_id}

@app.get("/api/status/{task_id}")
def status(task_id: str):
    with lock:
        data = tasks.get(task_id)
        if not data:
            raise HTTPException(404, "Tugas tidak ditemukan.")
        return data

@app.get("/api/download/{task_id}")
def download(task_id: str):
    with lock:
        data = tasks.get(task_id)
        if not data or data.get("status") != "done":
            raise HTTPException(404, "Hasil belum tersedia.")
    path = WORK / task_id / "KYY_ULTRA_HD_AI.mp4"
    if not path.exists():
        raise HTTPException(404, "File hasil sudah tidak tersedia.")
    return FileResponse(path, media_type="video/mp4",
                        filename="KYY_ULTRA_HD_AI.mp4")
