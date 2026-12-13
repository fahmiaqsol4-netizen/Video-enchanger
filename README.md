# KYY ULTRA HD AI

Mobile-friendly video enhancement web app. The browser UI uploads a video to a FastAPI server. The server extracts frames with FFmpeg, enhances each frame with **Real-ESRGAN ncnn Vulkan**, then rebuilds an MP4 and preserves the original audio.

## Important: real AI processing requirements

This is a real processing project, not a visual-only demo. It needs a server/computer with:
- Python 3.11+
- FFmpeg (`ffmpeg` and `ffprobe`)
- `realesrgan-ncnn-vulkan` executable and its model files
- Vulkan-capable GPU/driver (recommended). Processing on CPU-only devices may be very slow or unsupported.

The Android phone is the client. It uploads the video; the AI work happens on the server. **Do not expect the Redmi A5 to perform server-grade AI upscaling in the browser.**

## Run locally (Linux server)

1. Install FFmpeg and Real-ESRGAN ncnn Vulkan, and make sure the command `realesrgan-ncnn-vulkan` works.
2. From this folder:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export REALESRGAN_BIN=realesrgan-ncnn-vulkan
export MAX_UPLOAD_MB=500
uvicorn app:app --host 0.0.0.0 --port 8000
```

3. Open `http://SERVER-IP:8000` from your Android browser.

For a public website, deploy the app on a GPU-capable Linux server and configure HTTPS + a reverse proxy. Do not expose the development server directly to the public internet.

## Current features
- Android-friendly upload interface
- 2x / 4x AI upscale
- Frame-by-frame Real-ESRGAN processing
- MP4 output with source audio copied when available
- Download result
- Upload size limit

## Notes
- 4x output can become very large. Start with a short clip (5–10 seconds) to test.
- Processing time depends on resolution, frame rate, video length and GPU.
- The app does not promise to recover details that were never captured.
- Use videos you own or have permission to process.
