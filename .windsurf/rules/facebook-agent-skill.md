# Facebook Agent Skill (Windsurf Rule)

When the user shares a public Facebook URL:
1. Run `python3 scripts/facebook_tool.py --url "<URL>" --json`.
2. Run `python3 scripts/video_vision.py --url "<URL>" --frames 12 --out ./facebook_analysis --json`.
3. Inspect `storyboard.jpg` and `analysis.json`, then summarize the video, audio, stats, and page.
