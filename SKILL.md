---
name: facebook-agent-skill
description: Analyze any public Facebook video, Reel, fb.watch link, or public page end-to-end. Runs facebook_tool.py to fetch metadata, caption, uploader/page info, and stats, then runs video_vision.py to download the video, extract keyframes + a timestamped storyboard.jpg contact sheet, and transcribe speech with Whisper. Includes an automatic web-search fallback for cloud chat apps without terminal access.
---

# Facebook Agent Skill

Use this skill whenever the user sends a **public Facebook URL** (`facebook.com/watch`, `/reel/`, `/videos/`, `fb.watch/...`, or a public page).

## Mode 1 — Local Agent / Terminal Environment (Full Power)
1. Run `python3 scripts/facebook_tool.py --url "<FACEBOOK_URL>" --json`.
2. Run `python3 scripts/video_vision.py --url "<FACEBOOK_URL>" --frames 12 --out ./facebook_analysis --json`.
3. Inspect `./facebook_analysis/storyboard.jpg` (and individual images under `frames/` when needed) plus `transcript.text` from `analysis.json`.
4. Return a clean summary covering video content, spoken words, caption, stats, uploader/page info, and saved file paths.

## Mode 2 — Cloud / No-Terminal Fallback (Web Search Mode)
If shell execution, `yt-dlp`, or direct downloads are disabled in your environment:
1. Use built-in web search / browsing tools to search for the public Facebook URL, page name, caption keywords, and public mentions.
2. Clearly distinguish verified web findings from details requiring local execution (`facebook_tool.py` + `video_vision.py`). Never fabricate stats, quotes, or unseen frames.
