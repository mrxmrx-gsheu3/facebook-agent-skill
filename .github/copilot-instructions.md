# GitHub Copilot Instructions — Facebook Agent Skill

When the user asks to analyze or download a public Facebook link:
1. Run `python3 scripts/facebook_tool.py --url "<URL>" --json`.
2. Run `python3 scripts/video_vision.py --url "<URL>" --frames 12 --out ./facebook_analysis --json`.
3. Inspect `storyboard.jpg` and `analysis.json` without inventing missing stats or transcript lines.
