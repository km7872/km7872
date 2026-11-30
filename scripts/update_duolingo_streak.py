"""Update assets/duolingo-streak.svg streak number.

Priority:
1) DUOLINGO_USERNAME env → fetch live streak from Duolingo public API
2) else calendar bump from BASE_DATE / BASE_STREAK
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SVG_PATH = ROOT / "assets" / "duolingo-streak.svg"
STATE_PATH = ROOT / "assets" / "duolingo-streak.json"

# Anchored when the card showed 195 (Pacific local day).
BASE_STREAK = 195
BASE_DATE = date(2026, 11, 29)
# You log Duolingo at night — don't bump until this Pacific hour.
NIGHT_LOG_HOUR = 22  # 10pm PT


def now_pacific() -> datetime:
    try:
        from zoneinfo import ZoneInfo

        return datetime.now(ZoneInfo("America/Los_Angeles"))
    except Exception:
        # Windows without tzdata: winter PST = UTC-8
        return datetime.now(timezone(timedelta(hours=-8)))


def today_pacific() -> date:
    return now_pacific().date()


def fetch_duolingo_streak(username: str) -> int | None:
    url = (
        "https://www.duolingo.com/2017-06-30/users?username="
        + urllib.parse.quote(username)
    )
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; km7872-profile-readme/1.0)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.load(resp)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"duolingo fetch failed: {exc}", file=sys.stderr)
        return None

    users = payload.get("users") or []
    if not users:
        print("duolingo returned no users", file=sys.stderr)
        return None
    streak = users[0].get("streak")
    if streak is None:
        print("duolingo user missing streak", file=sys.stderr)
        return None
    return int(streak)


def calendar_streak(now: datetime) -> int:
    """Bump only after the night log window.

    Before 10pm PT, assume today's Duolingo lesson is not logged yet.
    At/after 10pm PT, assume tonight's lesson is done and count today.
    """
    days = (now.date() - BASE_DATE).days
    if now.hour < NIGHT_LOG_HOUR:
        days = max(0, days - 1)
    return BASE_STREAK + days


def rewrite_svg(streak: int) -> bool:
    original = SVG_PATH.read_text(encoding="utf-8")
    updated = original
    updated = re.sub(
        r'(font-size="52"[^>]*>)\d+(</text>)',
        rf"\g<1>{streak}\g<2>",
        updated,
        count=1,
    )
    updated = re.sub(
        r"(<title[^>]*>Duolingo )\d+( day streak</title>)",
        rf"\g<1>{streak}\g<2>",
        updated,
        count=1,
    )
    updated = re.sub(
        r"(<desc[^>]*>)\d+( day streak on Duolingo</desc>)",
        rf"\g<1>{streak}\g<2>",
        updated,
        count=1,
    )
    if updated == original:
        return False
    SVG_PATH.write_text(updated, encoding="utf-8")
    return True


def main() -> int:
    now = now_pacific()
    username = (os.environ.get("DUOLINGO_USERNAME") or "").strip()
    source = "calendar"
    streak = calendar_streak(now)

    if username:
        live = fetch_duolingo_streak(username)
        if live is not None:
            streak = live
            source = "duolingo"

    STATE_PATH.write_text(
        json.dumps(
            {
                "streak": streak,
                "source": source,
                "updated": now.date().isoformat(),
                "updated_at": now.isoformat(timespec="minutes"),
                "username": username or None,
                "night_log_hour_pt": NIGHT_LOG_HOUR,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    changed = rewrite_svg(streak)
    print(f"streak={streak} source={source} svg_changed={changed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
