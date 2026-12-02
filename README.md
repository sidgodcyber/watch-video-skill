# watch-video: a Claude skill that lets Claude watch videos

Claude can't take a video file, but it can read pictures and text. This skill turns any video into both:

1. **Frame sheets**: one frame every second or so, laid out in grids, each frame labelled with its time (made with FFmpeg)
2. **A transcript**: what's said, with times (made with Whisper)

Claude reads them and can then summarise the video, review it, or find a moment in it. Everything runs on your own computer.

Made by [PixelDraft](https://pixeldraft.vercel.app) (Instagram [@pixeldraft.sh](https://instagram.com/pixeldraft.sh)). It's how
Claude reviewed our reels and found its own mistakes.

## 1. Install the tools (once)

**FFmpeg** (turns video into frames)
- Windows: `winget install Gyan.FFmpeg`
- Mac: `brew install ffmpeg`
- Linux: `sudo apt install ffmpeg`

**Python packages** (the transcript and the labelled sheets). Needs Python 3.9 or newer:
```
pip install faster-whisper pillow numpy
```

**yt-dlp** (optional, only to watch links): `winget install yt-dlp.yt-dlp` · `brew install yt-dlp` · `pip install yt-dlp`

The first transcript downloads a Whisper model (about 460 MB for "small"; use `--model base` for a smaller one).

## 2. Add the skill to Claude Code

Download it: `git clone https://github.com/sidgodcyber/watch-video-skill` (or **Code → Download ZIP** on GitHub).
Then copy the `watch-video` folder into your skills folder:
- Mac / Linux: `~/.claude/skills/watch-video`
- Windows: `C:\Users\<you>\.claude\skills\watch-video`

Start a new Claude Code session so it picks the skill up.

## 3. Use it

Just ask:
> Watch `my-reel.mp4` and tell me where people will drop off.

> Watch this screen recording and write the steps as a guide.

Claude runs the script, reads the sheets and the transcript, and answers with times. You can also run it yourself:
```
python watch-video/scripts/watch.py my-reel.mp4
python watch-video/scripts/watch.py my-reel.mp4 --start 40 --end 50 --every 0.25
```
Output: a `my-reel_watch` folder with `index.md`, `sheet-01.jpg`…, and `transcript.txt`.

## Limits
- Frames are samples: something shorter than the gap between frames can be missed. Zoom in with `--start/--end/--every`.
- The transcript has words only (no music or sound effects), and can mishear names.
- Long videos make many sheets; for anything over about 10 minutes, watch it in parts.

## Credits
- FFmpeg: https://github.com/FFmpeg/FFmpeg
- Whisper (OpenAI): https://github.com/openai/whisper, run here through faster-whisper: https://github.com/SYSTRAN/faster-whisper
- yt-dlp: https://github.com/yt-dlp/yt-dlp

Not affiliated with or endorsed by Anthropic, OpenAI or the projects above. MIT licensed (see LICENSE).
