#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
Facebook All-in-One Analyzer & Downloader (Agent CLI + Termux Edition)
------------------------------------------------------------------------------
Analyzes public Facebook videos, Reels, fb.watch links, and public pages:
  - Primary engine: yt-dlp (metadata, views/likes/comments, duration, download)
  - Fallback engine: public OpenGraph HTML meta tags (title, description, image)

Requirements:
    pip install requests yt-dlp

Usage:
    python3 scripts/facebook_tool.py --url "https://fb.watch/..." --json
    python3 scripts/facebook_tool.py --url "https://www.facebook.com/reel/..." --download-video --out ./out --json
    python3 scripts/facebook_tool.py   # interactive Termux menu
==============================================================================
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

try:
    import requests
except ImportError:
    print("[!] The 'requests' library is not installed. Run: pip install requests", file=sys.stderr)
    sys.exit(1)


DEFAULT_TIMEOUT = 25
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
}


@dataclass
class FacebookMediaInfo:
    media_id: str = ""
    original_url: str = ""
    resolved_url: str = ""
    kind: str = "video"  # "reel", "video", or "page/post"
    title: str = ""
    description: str = ""
    uploader: str = ""
    uploader_url: str = ""
    duration_seconds: int = 0
    upload_date: str = ""
    view_count: int = 0
    like_count: int = 0
    comment_count: int = 0
    repost_count: int = 0
    thumbnail_url: str = ""
    source: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (ValueError, TypeError):
        return default


def format_number(n: Any) -> str:
    num = safe_int(n, 0)
    if num >= 1_000_000:
        return f"{num / 1_000_000:.2f}M ({num:,})"
    if num >= 1_000:
        return f"{num / 1_000:.1f}K ({num:,})"
    return f"{num:,}"


def format_duration(seconds: int) -> str:
    seconds = max(0, safe_int(seconds, 0))
    mins, secs = divmod(seconds, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def sanitize_filename(name: str, max_len: int = 80) -> str:
    cleaned = re.sub(r'[\\/*?:"<>|\r\n\t]+', "_", name).strip(" ._")
    cleaned = re.sub(r"_+", "_", cleaned)
    return (cleaned or "facebook_media")[:max_len]


def is_facebook_url(url: str) -> bool:
    host = urlparse(url.strip()).netloc.lower()
    return any(d in host for d in ("facebook.com", "fb.watch", "fb.com", "m.facebook.com"))


def extract_fb_url(raw: str) -> Optional[str]:
    match = re.search(r"https?://[^\s\"'<>]+", raw.strip())
    if not match:
        return None
    url = match.group(0).rstrip(".,;)!؟،]")
    return url if is_facebook_url(url) else None


def get_default_output_dir() -> Path:
    termux_dl = Path("/sdcard/Download/FacebookTool")
    if Path("/sdcard/Download").exists() and os.access("/sdcard/Download", os.W_OK):
        termux_dl.mkdir(parents=True, exist_ok=True)
        return termux_dl
    local_dir = Path.cwd() / "facebook_downloads"
    local_dir.mkdir(parents=True, exist_ok=True)
    return local_dir


class FacebookClient:
    def __init__(self, timeout: int = DEFAULT_TIMEOUT) -> None:
        self.timeout = timeout
        self.session = requests.Session()
        self.has_ytdlp = shutil.which("yt-dlp") is not None

    def resolve_url(self, url: str) -> str:
        try:
            resp = self.session.get(
                url, headers=DEFAULT_HEADERS, allow_redirects=True, timeout=self.timeout, stream=True
            )
            final = resp.url or url
            resp.close()
            return final
        except requests.RequestException:
            return url

    def _get_via_ytdlp(self, url: str, resolved_url: str) -> Optional[FacebookMediaInfo]:
        if not self.has_ytdlp:
            return None
        cmd = ["yt-dlp", "--dump-single-json", "--no-warnings", "--skip-download", url]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
            if res.returncode != 0 or not res.stdout.strip():
                return None
            raw = json.loads(res.stdout)
        except (subprocess.SubprocessError, ValueError, OSError):
            return None

        ud = str(raw.get("upload_date") or "")
        if len(ud) == 8 and ud.isdigit():
            ud = f"{ud[:4]}-{ud[4:6]}-{ud[6:8]}"
        kind = "reel" if "/reel/" in resolved_url.lower() or "/reel/" in url.lower() else "video"
        return FacebookMediaInfo(
            media_id=str(raw.get("id") or ""),
            original_url=url,
            resolved_url=str(raw.get("webpage_url") or resolved_url),
            kind=kind,
            title=str(raw.get("title") or ""),
            description=str(raw.get("description") or ""),
            uploader=str(raw.get("uploader") or raw.get("channel") or ""),
            uploader_url=str(raw.get("uploader_url") or raw.get("channel_url") or ""),
            duration_seconds=safe_int(raw.get("duration")),
            upload_date=ud,
            view_count=safe_int(raw.get("view_count")),
            like_count=safe_int(raw.get("like_count")),
            comment_count=safe_int(raw.get("comment_count")),
            repost_count=safe_int(raw.get("repost_count")),
            thumbnail_url=str(raw.get("thumbnail") or ""),
            source="yt-dlp",
        )

    def _get_via_opengraph(self, url: str, resolved_url: str) -> Optional[FacebookMediaInfo]:
        try:
            resp = self.session.get(resolved_url, headers=DEFAULT_HEADERS, timeout=self.timeout)
            if resp.status_code != 200:
                return None
            page = resp.text
        except requests.RequestException:
            return None

        def og(prop: str) -> str:
            m = re.search(
                rf'<meta[^>]+(?:property|name)=["\']{re.escape(prop)}["\'][^>]+content=["\'](.*?)["\']',
                page,
                re.IGNORECASE | re.DOTALL,
            )
            return html_lib.unescape(m.group(1)).strip() if m else ""

        title = og("og:title") or og("twitter:title")
        desc = og("og:description") or og("description")
        img = og("og:image")
        if not (title or desc):
            return None
        kind = "reel" if "/reel/" in resolved_url.lower() else ("video" if "/video" in resolved_url.lower() or "watch" in resolved_url.lower() else "page/post")
        return FacebookMediaInfo(
            original_url=url,
            resolved_url=resolved_url,
            kind=kind,
            title=title,
            description=desc,
            thumbnail_url=img,
            source="opengraph_html",
        )

    def get_info(self, url: str) -> Tuple[Optional[FacebookMediaInfo], str]:
        resolved = self.resolve_url(url)
        info = self._get_via_ytdlp(url, resolved)
        if info:
            return info, "OK"
        info = self._get_via_opengraph(url, resolved)
        if info:
            return info, "OK (limited public OpenGraph metadata — install yt-dlp for full video stats)"
        return None, "Could not fetch Facebook content. The post may require login, be private, or yt-dlp may be missing."

    def download_media(self, url: str, out_dir: Path, audio_only: bool = False, quiet: bool = False) -> Tuple[bool, str]:
        if not self.has_ytdlp:
            return False, "yt-dlp is not installed. Run: pip install yt-dlp"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_tpl = str(out_dir / "fb_%(id)s.%(ext)s")
        cmd = ["yt-dlp", "-x", "--audio-format", "mp3", "-o", out_tpl, url] if audio_only else ["yt-dlp", "-f", "best[ext=mp4]/best", "-o", out_tpl, url]
        try:
            res = subprocess.run(
                cmd,
                check=False,
                stdout=subprocess.DEVNULL if quiet else None,
                stderr=subprocess.DEVNULL if quiet else None,
            )
            if res.returncode == 0:
                files = sorted(out_dir.glob("fb_*.*"), key=lambda p: p.stat().st_mtime, reverse=True)
                return True, str(files[0]) if files else str(out_dir)
            return False, f"yt-dlp exited with code {res.returncode}"
        except OSError as exc:
            return False, str(exc)


def print_info(info: FacebookMediaInfo) -> None:
    print("\n┌─── معلومات فيسبوك " + "─" * 34)
    print(f"│ النوع         : {info.kind}")
    print(f"│ العنوان       : {info.title or 'غير متوفر'}")
    if info.uploader:
        print(f"│ الصفحة/الناشر : {info.uploader}")
    if info.duration_seconds:
        print(f"│ المدة         : {format_duration(info.duration_seconds)}")
    if info.upload_date:
        print(f"│ تاريخ النشر   : {info.upload_date}")
    if info.view_count:
        print(f"│ المشاهدات     : {format_number(info.view_count)}")
    if info.like_count:
        print(f"│ الإعجابات     : {format_number(info.like_count)}")
    if info.comment_count:
        print(f"│ التعليقات     : {format_number(info.comment_count)}")
    if info.description:
        print(f"│ الوصف         : {info.description.replace(chr(10), ' ')[:200]}")
    print(f"│ الرابط الكامل : {info.resolved_url}")
    print(f"│ المصدر        : {info.source}")
    print("└" + "─" * 54)


def run_interactive() -> None:
    client = FacebookClient()
    out_dir = get_default_output_dir()
    print("=" * 60)
    print("   Facebook Analyzer & Downloader - Agent & Termux Edition")
    print("=" * 60)
    print(f" مجلد الحفظ: {out_dir}")
    while True:
        print("\nالقائمة الرئيسية:")
        print("  [1] تحليل فيديو أو Reel أو صفحة عامة")
        print("  [2] تحميل فيديو (MP4)")
        print("  [3] تحميل الصوت فقط (MP3)")
        print("  [0] خروج")
        choice = input("\nاختر رقماً (أو الصق رابط فيسبوك مباشرة): ").strip()
        if choice == "0":
            break
        elif choice in ("2", "3"):
            raw = input("أدخل رابط الفيديو: ").strip()
            ok, msg = client.download_media(raw, out_dir, audio_only=(choice == "3"))
            print(f"[{'+' if ok else '!'}] {msg}")
        else:
            raw = input("الصق رابط فيسبوك: ").strip() if choice == "1" else choice
            url = extract_fb_url(raw)
            if not url:
                print("[!] رابط فيسبوك غير صالح.")
                continue
            info, status = client.get_info(url)
            if info:
                print_info(info)
            else:
                print(f"[!] {status}")


def run_cli(args: argparse.Namespace) -> int:
    client = FacebookClient()
    out_dir = Path(args.out).expanduser().resolve() if args.out else get_default_output_dir()
    result: Dict[str, Any] = {"ok": False, "output_dir": str(out_dir)}
    url = extract_fb_url(args.url or "")
    if not url:
        result["error"] = f"Unrecognized Facebook URL: {args.url}"
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else f"[!] {result['error']}")
        return 1

    info, status = client.get_info(url)
    if not info:
        result["error"] = status
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else f"[!] {status}")
        return 1

    downloads: Dict[str, Any] = {}
    if args.download_video:
        ok, msg = client.download_media(url, out_dir, audio_only=False, quiet=args.json)
        downloads["video_path"] = msg if ok else None
        downloads["video_error"] = None if ok else msg
    if args.download_audio:
        ok, msg = client.download_media(url, out_dir, audio_only=True, quiet=args.json)
        downloads["audio_path"] = msg if ok else None
        downloads["audio_error"] = None if ok else msg

    result.update({"ok": True, "media": info.to_dict(), "status_note": status})
    if downloads:
        result["downloads"] = downloads
    if args.save_json:
        out_dir.mkdir(parents=True, exist_ok=True)
        jpath = out_dir / f"fb_{sanitize_filename(info.media_id or 'post')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        jpath.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        result["json_path"] = str(jpath)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_info(info)
    return 0


def main() -> None:
    p = argparse.ArgumentParser(description="Facebook Analyzer & Downloader (CLI + Termux UI).")
    p.add_argument("--url", help="Facebook video, Reel, fb.watch, or public page URL.")
    p.add_argument("--download-video", action="store_true", help="Download video (MP4).")
    p.add_argument("--download-audio", action="store_true", help="Download audio only (MP3).")
    p.add_argument("--out", help="Output directory.")
    p.add_argument("--json", action="store_true", help="Emit clean JSON output.")
    p.add_argument("--save-json", action="store_true", help="Save JSON report to disk.")
    args = p.parse_args()
    if args.url:
        sys.exit(run_cli(args))
    try:
        run_interactive()
    except KeyboardInterrupt:
        print("\n[!] تم الإيقاف.")


if __name__ == "__main__":
    main()
