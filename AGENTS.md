# AGENTS.md — Facebook Agent Skill Instructions

Whenever the user shares a public Facebook URL (`facebook.com`, `fb.watch`, `/reel/`):

1. **Local Mode**: Run `python3 scripts/facebook_tool.py --url "<URL>" --json` and `python3 scripts/video_vision.py --url "<URL>" --frames 12 --out ./facebook_analysis --json`, inspect `storyboard.jpg` and `analysis.json`, and summarize the video, audio, stats, and page.
2. **Cloud Fallback**: If shell/network access is unavailable, use built-in web search/browsing to gather public details and note what requires local execution.
