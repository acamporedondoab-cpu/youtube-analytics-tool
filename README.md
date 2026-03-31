# YouTube Channel Analytics Tool

An AI-powered analytics tool that pulls your YouTube channel data, transcribes video audio, analyses content trends across videos, and generates data-driven video ideas.

Built with Claude Code · Python · YouTube Data API v3 · OpenAI Whisper + GPT-4o

---

## What It Does

| Feature | How |
|---|---|
| Pull video data | YouTube Data API v3 — views, titles, tags, metadata |
| Transcribe audio | yt-dlp + OpenAI Whisper API |
| Analyse thumbnails | GPT-4o Vision — colors, text, hook strength score |
| Surface content trends | GPT-4o — topics, patterns, gaps across all videos |
| Generate video ideas | GPT-4o — titles, hooks, thumbnail suggestions |
| Save reports | JSON (full data) + TXT (human-readable summary) |

---

## Setup

### 1. Install dependencies

```bash
pip install google-api-python-client openai yt-dlp Pillow requests
```

> You also need `ffmpeg` installed on your machine for audio processing.
> Mac: `brew install ffmpeg` | Windows: download from ffmpeg.org

### 2. Get your API keys

**YouTube Data API v3**
1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project → Enable **YouTube Data API v3**
3. Create credentials → API Key → copy it

**OpenAI API**
1. Go to [platform.openai.com](https://platform.openai.com)
2. API Keys → Create new key → copy it

**Your Channel ID**
- Go to your YouTube channel
- Click your profile → Settings → Advanced settings
- Copy the Channel ID (starts with `UC...`)

### 3. Set your credentials

Option A — environment variables (recommended):
```bash
export YOUTUBE_API_KEY="your_key_here"
export OPENAI_API_KEY="your_key_here"
export CHANNEL_ID="UCxxxxxxxxxxxxxxxx"
export MAX_VIDEOS=10
```

Option B — edit directly in the script:
```python
YOUTUBE_API_KEY = "your_key_here"
OPENAI_API_KEY  = "your_key_here"
CHANNEL_ID      = "UCxxxxxxxxxxxxxxxx"
MAX_VIDEOS      = 10
```

---

## Run It

```bash
python src/youtube_analytics.py
```

The tool will:
1. Fetch your latest videos from YouTube
2. Download and transcribe audio for each video
3. Analyse every thumbnail visually
4. Run cross-video trend analysis
5. Generate 8 specific video ideas
6. Save everything to the `output/` folder

---

## Output

```
output/
├── report_20250331_120000.json     ← full data (videos, transcripts, analysis)
├── summary_20250331_120000.txt     ← human-readable report
thumbnails/
└── [video_id].jpg                  ← cached thumbnails
```

### Sample summary output

```
── TOP VIDEOS BY VIEWS ──
   1,234,567 views | How I Built a $10k/month SaaS in 30 Days
     456,789 views | The Honest Truth About YouTube Growth

── TOP TOPICS ──
  • Entrepreneurship and bootstrapping
  • Automation and productivity tools
  • Personal finance and income transparency

── CONTENT GAPS ──
  • Step-by-step tutorials (audience asks in comments)
  • Tool comparisons and reviews

── VIDEO IDEAS ──
  1. I Automated My Entire Business for $0 — Here's How
     Hook: Most people spend 40 hours a week on tasks a $0 tool can handle...
     Why: Automation + income transparency = your top 2 performing topic combos
     Thumbnail: Split screen — stressed you vs relaxed you with laptop closed
```

---

## Notes

- Audio is cached locally after first download — re-runs are fast and free
- The tool processes videos one at a time — expect ~2-3 min per video for transcription
- Works on any public YouTube channel — just swap the `CHANNEL_ID`
- Transcription cost: ~$0.006 per minute of audio (Whisper API pricing)

---

## Built With

- [YouTube Data API v3](https://developers.google.com/youtube/v3)
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) — audio extraction
- [OpenAI Whisper](https://openai.com/research/whisper) — transcription
- [GPT-4o](https://openai.com/gpt-4o) — analysis + vision
- [Pillow](https://pillow.readthedocs.io) — image handling
