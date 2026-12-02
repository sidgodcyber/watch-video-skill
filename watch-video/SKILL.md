---
name: watch-video
description: Lets Claude "watch" a video. Turns a video file or link into labelled frame sheets (ffmpeg) and a timestamped transcript (Whisper, via faster-whisper) that Claude then reads. Use whenever the user asks Claude to watch, review, check, summarise, describe or find a moment in a video, reel, short, screen recording, meeting recording or rendered animation, or says "watch this", even though Claude can't take video directly.
---

# Watch a video

Claude can't take a video file as input, but it can read images and text. This skill turns a video into both:
frame sheets (grids of frames, each labelled with its time) and a transcript with times. Read them and you've "watched" it.

## 1. Turn the video into sheets and a transcript

Run the script from this skill's folder (it is next to this file, in `scripts/`):

```bash
python scripts/watch.py "path/to/video.mp4"
```

- Use the Python that has `faster-whisper` installed. If it isn't installed, the script still makes the sheets and says so; tell the
  user how to add the transcript (`pip install faster-whisper`), or run with `--no-audio`.
- A link works too (`python scripts/watch.py "https://…"`) if `yt-dlp` is installed. Only download videos the user is allowed to.
- Output goes to `<video name>_watch/` next to the video (or `--out DIR`): `index.md`, `sheet-01.jpg`, `sheet-02.jpg`…, `transcript.txt`.

Useful options:
| Option | When |
|---|---|
| `--every 0.5` | more frames (fast edits, motion graphics, short reels). Default: about 1 frame a second, fewer for long videos |
| `--start 40 --end 50 --every 0.25` | zoom into one moment after a first pass |
| `--model base` or `tiny` | the computer is short on memory (the script also falls back by itself) |
| `--lang hi` | the audio language is known; default detects it |
| `--no-audio` | pictures only |

## 2. Read it

1. Read `index.md` first: length, frame spacing, and which time range each sheet covers.
2. Look at every sheet image, in order. Tiles go left to right, top to bottom; the yellow label is the frame's time.
3. Read `transcript.txt`: each line is `[mm:ss - mm:ss] words`.

## 3. Answer

- Tie everything to times ("at 00:47 we only see the back of his head"), so the user can find it.
- For a review, list problems with their time, what's wrong, and what to change. Put the biggest ones first.
- Say what you couldn't see: frames are samples, so anything between two frames can be missed, and the transcript can mishear
  names and mixed languages. When a moment matters, run step 1 again on just that moment with a smaller `--every`.
- Don't claim to have heard tone, music or sound effects: the transcript has words only.
