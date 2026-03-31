"""
YouTube Channel Analytics Tool
================================
Pulls video data, transcribes audio, analyses content trends,
and analyses thumbnails visually using AI.

Requirements: pip install google-api-python-client openai yt-dlp Pillow requests
"""

import os
import json
import re
from pathlib import Path
from datetime import datetime

# ── Google / YouTube ──────────────────────────────────────────────
from googleapiclient.discovery import build

# ── OpenAI (transcription + AI analysis) ─────────────────────────
from openai import OpenAI

# ── Audio download ────────────────────────────────────────────────
import yt_dlp

# ── Image handling ────────────────────────────────────────────────
import requests
from PIL import Image
from io import BytesIO
import base64


# ══════════════════════════════════════════════════════════════════
# CONFIGURATION — fill these in or set as environment variables
# ══════════════════════════════════════════════════════════════════

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "YOUR_YOUTUBE_API_KEY")
OPENAI_API_KEY  = os.getenv("OPENAI_API_KEY",  "YOUR_OPENAI_API_KEY")
CHANNEL_ID      = os.getenv("CHANNEL_ID",       "YOUR_CHANNEL_ID")
MAX_VIDEOS      = int(os.getenv("MAX_VIDEOS",   "10"))   # how many videos to analyse
OUTPUT_DIR      = Path("output")
THUMBS_DIR      = Path("thumbnails")

OUTPUT_DIR.mkdir(exist_ok=True)
THUMBS_DIR.mkdir(exist_ok=True)

client = OpenAI(api_key=OPENAI_API_KEY)


# ══════════════════════════════════════════════════════════════════
# 1. FETCH VIDEO DATA FROM YOUTUBE API
# ══════════════════════════════════════════════════════════════════

def fetch_channel_videos(channel_id: str, max_results: int = 10) -> list[dict]:
    """Pull video metadata from a YouTube channel."""
    print(f"\n📡 Fetching up to {max_results} videos from channel {channel_id}...")
    youtube = build("youtube", "v3", developerKey=YOUTUBE_API_KEY)

    # Get uploads playlist ID
    channel_resp = youtube.channels().list(
        part="contentDetails,snippet",
        id=channel_id
    ).execute()

    if not channel_resp.get("items"):
        raise ValueError(f"Channel not found: {channel_id}")

    channel_name    = channel_resp["items"][0]["snippet"]["title"]
    uploads_id      = channel_resp["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    print(f"   Channel: {channel_name}")

    # Get video IDs from uploads playlist
    video_ids = []
    next_page = None
    while len(video_ids) < max_results:
        pl_resp = youtube.playlistItems().list(
            part="contentDetails",
            playlistId=uploads_id,
            maxResults=min(50, max_results - len(video_ids)),
            pageToken=next_page
        ).execute()
        video_ids += [item["contentDetails"]["videoId"] for item in pl_resp["items"]]
        next_page = pl_resp.get("nextPageToken")
        if not next_page:
            break

    # Fetch full video details in batches of 50
    videos = []
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i:i+50]
        details = youtube.videos().list(
            part="snippet,statistics,contentDetails",
            id=",".join(batch)
        ).execute()
        for item in details["items"]:
            snippet = item["snippet"]
            stats   = item.get("statistics", {})
            videos.append({
                "id":           item["id"],
                "title":        snippet["title"],
                "description":  snippet.get("description", "")[:500],
                "published_at": snippet["publishedAt"],
                "tags":         snippet.get("tags", []),
                "thumbnail_url": snippet["thumbnails"].get("high", {}).get("url", ""),
                "views":        int(stats.get("viewCount",    0)),
                "likes":        int(stats.get("likeCount",    0)),
                "comments":     int(stats.get("commentCount", 0)),
                "duration":     item["contentDetails"]["duration"],
                "channel_name": channel_name,
            })

    print(f"   ✅ Fetched {len(videos)} videos")
    return videos


# ══════════════════════════════════════════════════════════════════
# 2. TRANSCRIBE AUDIO
# ══════════════════════════════════════════════════════════════════

def transcribe_video(video_id: str, title: str) -> str:
    """Download audio from YouTube and transcribe using OpenAI Whisper."""
    audio_path = OUTPUT_DIR / f"{video_id}.mp3"

    if audio_path.exists():
        print(f"   ⚡ Using cached audio for: {title[:50]}")
    else:
        print(f"   🎵 Downloading audio: {title[:50]}...")
        ydl_opts = {
            "format":           "bestaudio/best",
            "outtmpl":          str(OUTPUT_DIR / f"{video_id}.%(ext)s"),
            "postprocessors":   [{
                "key":              "FFmpegExtractAudio",
                "preferredcodec":   "mp3",
                "preferredquality": "128",
            }],
            "quiet": True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([f"https://www.youtube.com/watch?v={video_id}"])

    print(f"   🎙️  Transcribing: {title[:50]}...")
    with open(audio_path, "rb") as f:
        transcript = client.audio.transcriptions.create(
            model="whisper-1",
            file=f,
            response_format="text"
        )
    return transcript


# ══════════════════════════════════════════════════════════════════
# 3. ANALYSE THUMBNAIL
# ══════════════════════════════════════════════════════════════════

def analyse_thumbnail(video: dict) -> dict:
    """Download thumbnail and analyse visually using GPT-4 Vision."""
    url = video["thumbnail_url"]
    if not url:
        return {"error": "No thumbnail URL"}

    # Download + cache thumbnail
    thumb_path = THUMBS_DIR / f"{video['id']}.jpg"
    if not thumb_path.exists():
        resp = requests.get(url, timeout=10)
        img  = Image.open(BytesIO(resp.content)).convert("RGB")
        img.save(thumb_path)

    # Encode to base64 for Vision API
    with open(thumb_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")

    print(f"   🖼️  Analysing thumbnail: {video['title'][:50]}...")
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": (
                        "Analyse this YouTube thumbnail. Return a JSON object with these fields:\n"
                        "- text_overlay: any text visible on the thumbnail\n"
                        "- dominant_colors: list of 2-3 dominant colors\n"
                        "- has_face: boolean, whether a human face is present\n"
                        "- emotion: detected emotion if face present\n"
                        "- style: thumbnail style (e.g. 'bold text', 'minimal', 'reaction face', 'infographic')\n"
                        "- hook_strength: 1-10 score for how clickable/engaging the thumbnail looks\n"
                        "- notes: one sentence of insight about why this thumbnail works or doesn't\n"
                        "Return ONLY valid JSON, no markdown."
                    )
                },
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{b64}"}
                }
            ]
        }],
        max_tokens=300
    )

    raw = response.choices[0].message.content.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Strip markdown fences if present
        cleaned = re.sub(r"```json|```", "", raw).strip()
        try:
            return json.loads(cleaned)
        except Exception:
            return {"raw": raw}


# ══════════════════════════════════════════════════════════════════
# 4. ANALYSE CONTENT TRENDS ACROSS ALL VIDEOS
# ══════════════════════════════════════════════════════════════════

def analyse_trends(videos_with_transcripts: list[dict]) -> dict:
    """Use GPT-4o to surface content trends, topics, and themes across all videos."""
    print("\n🔍 Analysing content trends across all videos...")

    # Build a compact summary for the prompt
    summaries = []
    for v in videos_with_transcripts:
        summaries.append(
            f"Title: {v['title']}\n"
            f"Views: {v['views']:,} | Likes: {v['likes']:,}\n"
            f"Tags: {', '.join(v['tags'][:8])}\n"
            f"Transcript excerpt: {v.get('transcript', '')[:400]}\n"
        )

    prompt = (
        "You are a YouTube content strategist. Below is data from multiple videos on a channel.\n"
        "Analyse the content and return a JSON object with:\n"
        "- top_topics: list of 5-8 recurring topics/themes across videos\n"
        "- best_performing_patterns: what the high-view videos have in common (title style, topic type, format)\n"
        "- content_gaps: topics the audience likely wants but aren't covered yet\n"
        "- thumbnail_patterns: common thumbnail styles or strategies observed\n"
        "- video_idea_suggestions: list of 5 specific video ideas based on trends and gaps, with a title and one-line rationale each\n"
        "- channel_strengths: what this channel does well based on engagement\n"
        "Return ONLY valid JSON, no markdown.\n\n"
        "VIDEO DATA:\n" + "\n---\n".join(summaries)
    )

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=1500
    )

    raw = response.choices[0].message.content.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        cleaned = re.sub(r"```json|```", "", raw).strip()
        try:
            return json.loads(cleaned)
        except Exception:
            return {"raw": raw}


# ══════════════════════════════════════════════════════════════════
# 5. GENERATE VIDEO IDEAS
# ══════════════════════════════════════════════════════════════════

def generate_video_ideas(trends: dict, top_videos: list[dict]) -> list[dict]:
    """Generate actionable video ideas based on trend analysis."""
    print("\n💡 Generating video ideas...")

    top_titles = [v["title"] for v in sorted(top_videos, key=lambda x: x["views"], reverse=True)[:5]]

    prompt = (
        "You are a top YouTube content strategist. Based on the channel's trend analysis and top videos, "
        "generate 8 specific, actionable video ideas.\n\n"
        f"Top performing videos:\n" + "\n".join(f"- {t}" for t in top_titles) + "\n\n"
        f"Trend analysis:\n{json.dumps(trends, indent=2)}\n\n"
        "Return a JSON array of 8 ideas, each with:\n"
        "- title: a compelling YouTube title\n"
        "- hook: the opening 2 sentences to grab attention\n"
        "- rationale: why this will perform well based on the data\n"
        "- thumbnail_suggestion: what the thumbnail should show\n"
        "Return ONLY valid JSON array, no markdown."
    )

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=2000
    )

    raw = response.choices[0].message.content.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        cleaned = re.sub(r"```json|```", "", raw).strip()
        try:
            return json.loads(cleaned)
        except Exception:
            return [{"raw": raw}]


# ══════════════════════════════════════════════════════════════════
# 6. SAVE REPORT
# ══════════════════════════════════════════════════════════════════

def save_report(videos: list[dict], trends: dict, ideas: list[dict]):
    """Save full analytics report as JSON and a readable text summary."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Full JSON report
    report = {
        "generated_at": timestamp,
        "total_videos_analysed": len(videos),
        "videos": videos,
        "trend_analysis": trends,
        "video_ideas": ideas,
    }
    json_path = OUTPUT_DIR / f"report_{timestamp}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    # Human-readable summary
    txt_path = OUTPUT_DIR / f"summary_{timestamp}.txt"
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("YOUTUBE CHANNEL ANALYTICS REPORT\n")
        f.write(f"Generated: {timestamp}\n")
        f.write("=" * 60 + "\n\n")

        f.write("── TOP VIDEOS BY VIEWS ──\n")
        for v in sorted(videos, key=lambda x: x["views"], reverse=True)[:5]:
            f.write(f"  {v['views']:>10,} views | {v['title']}\n")

        f.write("\n── TOP TOPICS ──\n")
        for topic in trends.get("top_topics", []):
            f.write(f"  • {topic}\n")

        f.write("\n── BEST PERFORMING PATTERNS ──\n")
        f.write(f"  {trends.get('best_performing_patterns', 'N/A')}\n")

        f.write("\n── CONTENT GAPS ──\n")
        for gap in trends.get("content_gaps", []):
            f.write(f"  • {gap}\n")

        f.write("\n── VIDEO IDEAS ──\n")
        for i, idea in enumerate(ideas, 1):
            f.write(f"\n  {i}. {idea.get('title', 'N/A')}\n")
            f.write(f"     Hook: {idea.get('hook', '')}\n")
            f.write(f"     Why:  {idea.get('rationale', '')}\n")
            f.write(f"     Thumbnail: {idea.get('thumbnail_suggestion', '')}\n")

    print(f"\n📄 Report saved: {json_path}")
    print(f"📝 Summary saved: {txt_path}")
    return json_path, txt_path


# ══════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════

def main():
    print("\n🚀 YouTube Analytics Tool — Starting\n" + "=" * 45)

    # 1. Fetch videos
    videos = fetch_channel_videos(CHANNEL_ID, MAX_VIDEOS)

    # 2. Transcribe + analyse thumbnails per video
    for video in videos:
        print(f"\n── Processing: {video['title'][:55]}...")

        # Transcription (skip if already cached in JSON)
        cache_path = OUTPUT_DIR / f"{video['id']}_cache.json"
        if cache_path.exists():
            cached = json.loads(cache_path.read_text())
            video["transcript"]        = cached.get("transcript", "")
            video["thumbnail_analysis"] = cached.get("thumbnail_analysis", {})
            print(f"   ⚡ Loaded from cache")
        else:
            try:
                video["transcript"] = transcribe_video(video["id"], video["title"])
            except Exception as e:
                print(f"   ⚠️  Transcription failed: {e}")
                video["transcript"] = ""

            try:
                video["thumbnail_analysis"] = analyse_thumbnail(video)
            except Exception as e:
                print(f"   ⚠️  Thumbnail analysis failed: {e}")
                video["thumbnail_analysis"] = {}

            # Cache to avoid re-processing
            cache_path.write_text(json.dumps({
                "transcript":         video["transcript"],
                "thumbnail_analysis": video["thumbnail_analysis"],
            }, ensure_ascii=False))

    # 3. Cross-video trend analysis
    trends = analyse_trends(videos)

    # 4. Video idea generation
    ideas = generate_video_ideas(trends, videos)

    # 5. Save report
    save_report(videos, trends, ideas)

    print("\n✅ Analysis complete!\n")


if __name__ == "__main__":
    main()
