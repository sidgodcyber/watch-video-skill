"""watch.py: turn a video into things Claude can read.

  1. Frame sheets: one frame every N seconds, laid out in labelled grids (sheet-01.jpg, sheet-02.jpg, ...). Each tile shows its time.
  2. A transcript: the audio, transcribed with Whisper (faster-whisper), one line per phrase with [mm:ss] times.
  3. index.md: what was made, the time range of each sheet, and how to read them.

Everything runs on your own computer. Needs ffmpeg on PATH; faster-whisper for the transcript; Pillow for labelled sheets;
yt-dlp only for links.

Usage:
  python watch.py VIDEO_OR_URL [--out DIR] [--every SEC] [--start SEC] [--end SEC]
                  [--model small] [--lang auto] [--no-audio] [--max-frames 96]
Examples:
  python watch.py reel.mp4
  python watch.py reel.mp4 --start 40 --end 50 --every 0.25      # zoom into one moment
  python watch.py lecture.mp4 --model base                       # less memory
"""
import argparse, json, math, os, shutil, subprocess, sys

TILE_W = 360          # width of one frame in a sheet, px
COLS, ROWS = 4, 4     # 16 frames per sheet


def die(msg):
    sys.exit(f"watch.py: {msg}")


def need(tool):
    path = shutil.which(tool)
    if not path:
        die(f"{tool} not found on PATH. Install it first (see the README).")
    return path


def run(args, **kw):
    return subprocess.run(args, capture_output=True, check=True, **kw)


def fmt(t):
    t = max(0, t)
    return f"{int(t // 60):02d}:{t % 60:05.2f}" if t % 1 else f"{int(t // 60):02d}:{int(t % 60):02d}"


def download(url, out):
    ytdlp = need("yt-dlp")
    target = os.path.join(out, "source.%(ext)s")
    print("Downloading with yt-dlp (only download videos you're allowed to)...", flush=True)
    run([ytdlp, "-q", "--no-playlist", "-f", "bv*[height<=720]+ba/b[height<=720]/b", "--merge-output-format", "mp4",
         "-o", target, url])
    for name in os.listdir(out):
        if name.startswith("source."):
            return os.path.join(out, name)
    die("yt-dlp finished but no file was saved.")


def probe(ffprobe, src):
    info = json.loads(run([ffprobe, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                           "-of", "json", src]).stdout)
    dur = float(info.get("format", {}).get("duration") or 0)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = any(s.get("codec_type") == "audio" for s in streams)
    if not video:
        die("no video stream in this file.")
    return dur, video.get("width"), video.get("height"), audio


def extract_frames(ffmpeg, src, start, end, every, folder):
    os.makedirs(folder, exist_ok=True)
    run([ffmpeg, "-v", "error", "-y", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", src,
         "-vf", f"fps=1/{every},scale={TILE_W}:-2", "-q:v", "3", os.path.join(folder, "f_%05d.jpg")])
    files = sorted(f for f in os.listdir(folder) if f.endswith(".jpg"))
    return [(os.path.join(folder, f), start + i * every) for i, f in enumerate(files)]


def make_sheets(frames, out):
    """Grids of COLS x ROWS frames with a time label on each. Falls back to unlabelled ffmpeg tiles without Pillow."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    per = COLS * ROWS
    sheets = []
    for n in range(math.ceil(len(frames) / per)):
        chunk = frames[n * per:(n + 1) * per]
        first = Image.open(chunk[0][0])
        tw, th = first.size
        sheet = Image.new("RGB", (COLS * tw, math.ceil(len(chunk) / COLS) * th), (20, 20, 20))
        draw = ImageDraw.Draw(sheet)
        for i, (path, t) in enumerate(chunk):
            x, y = (i % COLS) * tw, (i // COLS) * th
            sheet.paste(Image.open(path).convert("RGB").resize((tw, th)), (x, y))
            label = fmt(t)
            box = draw.textbbox((0, 0), label, font=font)
            draw.rectangle([x, y, x + box[2] + 12, y + box[3] + 8], fill=(0, 0, 0))
            draw.text((x + 6, y + 3), label, fill=(255, 230, 80), font=font)
        name = f"sheet-{n + 1:02d}.jpg"
        sheet.save(os.path.join(out, name), quality=85)
        sheets.append((name, chunk[0][1], chunk[-1][1]))
    return sheets


def ffmpeg_sheets(ffmpeg, src, start, end, every, out):
    run([ffmpeg, "-v", "error", "-y", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", src,
         "-vf", f"fps=1/{every},scale={TILE_W}:-2,tile={COLS}x{ROWS}", "-q:v", "3", os.path.join(out, "sheet-%02d.jpg")])
    names = sorted(f for f in os.listdir(out) if f.startswith("sheet-"))
    per = COLS * ROWS * every
    return [(nm, start + i * per, min(end, start + (i + 1) * per - every)) for i, nm in enumerate(names)]


def transcribe(ffmpeg, src, start, end, model_name, lang):
    try:
        import numpy as np
        from faster_whisper import WhisperModel
    except ImportError:
        return None, "faster-whisper is not installed in this Python (pip install faster-whisper), so there is no transcript."
    raw = run([ffmpeg, "-v", "error", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", src,
               "-f", "s16le", "-ac", "1", "-ar", "16000", "-"]).stdout
    audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    tried = []
    for name in dict.fromkeys([model_name, "base", "tiny"]):      # fall back to smaller models when memory is short
        try:
            model = WhisperModel(name, device="cpu", compute_type="int8")
            segs, info = model.transcribe(audio, language=None if lang == "auto" else lang, vad_filter=False)
            lines = [f"[{fmt(start + s.start)} - {fmt(start + s.end)}] {s.text.strip()}" for s in segs]
            note = f"Whisper model '{name}', language '{info.language}'"
            if tried:
                note += f" (fell back from {', '.join(tried)}: not enough memory)"
            return lines, note
        except (RuntimeError, MemoryError) as err:
            if "memory" not in str(err).lower() and "alloc" not in str(err).lower():
                raise
            tried.append(name)
    return None, f"Not enough memory for any Whisper model (tried {', '.join(tried)}). Close some apps and run again."


def main():
    ap = argparse.ArgumentParser(description="Turn a video into frame sheets + a transcript that Claude can read.")
    ap.add_argument("source", help="a video file, or a link (needs yt-dlp)")
    ap.add_argument("--out", help="output folder (default: <video name>_watch next to the video)")
    ap.add_argument("--every", type=float, help="seconds between frames (default: chosen from the length)")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float)
    ap.add_argument("--max-frames", type=int, default=96, help="cap on frames when --every is not given")
    ap.add_argument("--model", default="small", help="Whisper model: tiny, base, small, medium (default small)")
    ap.add_argument("--lang", default="auto", help="audio language code, e.g. en, hi (default: detect)")
    ap.add_argument("--no-audio", action="store_true", help="skip the transcript")
    a = ap.parse_args()

    ffmpeg, ffprobe = need("ffmpeg"), need("ffprobe")
    is_url = a.source.startswith(("http://", "https://"))
    if is_url:
        out = os.path.abspath(a.out or "video_watch")
        os.makedirs(out, exist_ok=True)
        src = download(a.source, out)
    else:
        src = os.path.abspath(a.source)
        if not os.path.isfile(src):
            die(f"file not found: {src}")
        out = os.path.abspath(a.out or os.path.splitext(src)[0] + "_watch")
        os.makedirs(out, exist_ok=True)

    dur, w, h, has_audio = probe(ffprobe, src)
    start = max(0.0, a.start)
    end = min(dur, a.end) if a.end else dur
    if end <= start:
        die(f"nothing to watch between {start} s and {end} s (the video is {dur:.1f} s long).")
    span = end - start
    every = a.every or max(1.0, round(span / a.max_frames + 0.49))

    for f in os.listdir(out):                                     # a fresh run replaces old sheets
        if f.startswith("sheet-") and f.endswith(".jpg"):
            os.remove(os.path.join(out, f))
    print(f"Video: {dur:.1f} s, {w}x{h}. Frames every {every:g} s from {fmt(start)} to {fmt(end)}.", flush=True)
    tmp = os.path.join(out, "_frames")
    frames = extract_frames(ffmpeg, src, start, end, every, tmp)
    sheets = make_sheets(frames, out)
    if sheets is None:
        print("Pillow not found: making unlabelled sheets with ffmpeg.", flush=True)
        sheets = ffmpeg_sheets(ffmpeg, src, start, end, every, out)
    shutil.rmtree(tmp, ignore_errors=True)

    transcript_note = "skipped (--no-audio)"
    if not a.no_audio:
        if not has_audio:
            transcript_note = "the video has no audio track"
        else:
            print("Transcribing the audio with Whisper...", flush=True)
            lines, transcript_note = transcribe(ffmpeg, src, start, end, a.model, a.lang)
            if lines is not None:
                with open(os.path.join(out, "transcript.txt"), "w", encoding="utf-8") as f:
                    f.write("\n".join(lines) + "\n")

    with open(os.path.join(out, "index.md"), "w", encoding="utf-8") as f:
        f.write(f"# Watch notes: {os.path.basename(src)}\n\n")
        f.write(f"- Length: {dur:.1f} s, {w}x{h}{', with audio' if has_audio else ', no audio'}\n")
        f.write(f"- Watched: {fmt(start)} to {fmt(end)}, one frame every {every:g} s ({len(frames)} frames)\n")
        f.write(f"- Transcript: {'transcript.txt, ' if os.path.exists(os.path.join(out, 'transcript.txt')) and not a.no_audio else ''}{transcript_note}\n\n")
        f.write("## Frame sheets\nEach sheet is a grid read left to right, top to bottom; the yellow label on a frame is its time.\n\n")
        for name, t0, t1 in sheets:
            f.write(f"- {name}: {fmt(t0)} to {fmt(t1)}\n")
        f.write("\nFrames are samples: anything shorter than the gap between frames can be missed. "
                "To look closer, run again with --start, --end and a smaller --every.\n")
    print(f"Done. Read {os.path.join(out, 'index.md')}, then the sheets{' and transcript.txt' if not a.no_audio else ''}.")


if __name__ == "__main__":
    main()
