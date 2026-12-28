#!/usr/bin/env python3
"""Local YouTube Data API v3 sync & upload automator for Start Smaller Studio.

Dry-run / plan mode is the SAFE DEFAULT (stdlib-only, zero mutations, zero credentials).
Pass `--apply --client-secret /path/to/client_secret.json` locally on your own machine
to execute changes via OAuth Desktop flow.

Example (preview everything without touching YouTube):
    python3 start_smaller_studio/youtube_studio_sync.py --schedule-start 2026-12-21

Example (apply locally after creating Desktop OAuth credentials in Google Cloud Console):
    pip install google-api-python-client google-auth-oauthlib
    python3 start_smaller_studio/youtube_studio_sync.py \
        --apply --client-secret client_secret.json \
        --schedule-start 2026-12-21 --post-comments
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any

KIT_DIR = Path(__file__).resolve().parent
RENDERS_DIR = KIT_DIR / "renders"
THUMBS_DIR = KIT_DIR / "thumbnails"
LONGFORM_AUDIO_DIR = KIT_DIR / "longform_audio"
SHORTS_PACK_PATH = KIT_DIR / "shorts_10_pack.json"

DEFAULT_TOKEN_PATH = Path.home() / ".config" / "start_smaller_studio" / "yt_token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]

CORE_VIDEO_ID = "RLKxsX7w5yc"
CATEGORY_EDUCATION = "27"

UNLIST_VIDEOS: list[dict[str, str]] = [
    {"id": "TCc3Ms0h_8U", "title": "GTA VI: The 13-Year Wait That Changed Gaming Forever"},
    {"id": "W6VqBSLMchM", "title": "GTA VI Is Finally Here! Welcome Back to Vice City #Shorts"},
    {"id": "uH2-EfYMkIM", "title": "How Ancient Greeks Predicted Eclipses With Gears"},
    {"id": "X1_W89bVP_U", "title": "Which Cup Gets the Bounce? #Shorts"},
    {"id": "jinNJEuVOgQ", "title": "Which Orange Dot Is Bigger? #Shorts"},
    {"id": "ZHTGIhVcnrU", "title": "Doğada sakin bir an"},
    {"id": "MnSLmozpakc", "title": "Doğal işler"},
]

CORE_VIDEO_UPGRADE: dict[str, Any] = {
    "id": CORE_VIDEO_ID,
    "title": "The 60-Second Reset That Breaks Procrastination",
    "description": (
        "Can't force yourself to start the task you've been avoiding all day? "
        "Watch one real project update go from a blank screen to a finished rough draft "
        "using a simple 60-second anti-procrastination reset.\n\n"
        "No motivation hacks or rigid 5 AM routines — just open the exact file, allow "
        "one messy first sentence, and set a 60-second timer to break the freeze.\n\n"
        "Chapters\n"
        "00:00 The project update you keep putting off\n"
        "00:39 Open the exact file\n"
        "01:20 Write a rough first sentence\n"
        "02:05 Set a 60-second timer\n"
        "02:48 See the finished rough draft\n"
        "03:09 Try it on your own task\n"
        "03:56 Recap\n\n"
        "What task are you using the 60-second reset on today? Tell me in the comments.\n\n"
        "#procrastination #productivity #focus"
    ),
    "tags": [
        "how to stop procrastinating",
        "60 second reset",
        "anti procrastination",
        "start smaller studio",
        "productivity tips",
        "focus tips",
        "beat procrastination",
        "how to start working",
    ],
    "categoryId": CATEGORY_EDUCATION,
    "thumbnail": str(THUMBS_DIR / "thumb_60sec_reset.jpg"),
    "pinned_comment": (
        "What is the one task you've been putting off this week? "
        "Write it below — then give it just 60 ugly seconds."
    ),
}

EXISTING_CORE_SHORTS: list[dict[str, str]] = [
    {"id": "qdz-fdS3Llw", "title": "Your First Sentence Is Allowed to Be Bad"},
    {"id": "8ik3f6-levI", "title": "Open the File. That's the First Step"},
    {"id": "jIDZVI8mWLk", "title": "The 2-Minute Trick That Makes Starting Easy"},
    {"id": "4lmMVT5WKlU", "title": "Type Three Headings First"},
    {"id": "bdeePZChwlQ", "title": "Cross One Thing Off First"},
    {"id": "rt2KHw0XKKg", "title": "Keep Only One Tab Open"},
    {"id": "KSaneu3g7Ao", "title": "Open the File First"},
    {"id": "GgMXgDh7vtM", "title": "Start With Two Minutes"},
    {"id": "JtYI9TW6tNQ", "title": "Stop Overthinking: Choose One Clear Next Action"},
    {"id": "vKT2ohA2T5E", "title": "Try a 60-Second Start"},
    {"id": "1-i2EGJ2kjY", "title": "Do This Tonight for an Easier Tomorrow"},
    {"id": "zAlhdSPdsvQ", "title": "Your Phone Needs a Parking Spot | Focus Tip"},
]

PLAYLIST_SPECS: list[dict[str, Any]] = [
    {
        "title": "Break Procrastination (60-Second Resets)",
        "description": (
            "Tiny, practical 60-second moves to break task paralysis, stop overthinking, "
            "and start the work you have been putting off all day."
        ),
        "video_ids": [
            "RLKxsX7w5yc",
            "8ik3f6-levI",
            "jIDZVI8mWLk",
            "bdeePZChwlQ",
            "KSaneu3g7Ao",
            "GgMXgDh7vtM",
            "JtYI9TW6tNQ",
            "vKT2ohA2T5E",
            "1-i2EGJ2kjY",
            "zAlhdSPdsvQ",
        ],
    },
    {
        "title": "Beat the Blank Page (Writing & Focus)",
        "description": (
            "Practical anti-perfectionism rules, ugly draft habits, and single-tab focus "
            "systems for writers, students, and builders staring at a blank screen."
        ),
        "video_ids": [
            "qdz-fdS3Llw",
            "4lmMVT5WKlU",
            "rt2KHw0XKKg",
            "RLKxsX7w5yc",
        ],
    },
]

SHORT_MP4_FILENAMES: dict[str, str] = {
    "ep01": "ep01_your_todo_list_is_why_you_cant_start.mp4",
    "ep02": "ep02_the_ugly_draft_rule.mp4",
    "ep03": "ep03_why_ill_do_it_later_always_wins.mp4",
    "ep04": "ep04_delete_your_morning_routine.mp4",
    "ep05": "ep05_stop_cleaning_your_desk.mp4",
    "ep06": "ep06_the_3_word_file_name.mp4",
    "ep07": "ep07_why_you_doomscroll_before_hard_tasks.mp4",
    "ep08": "ep08_never_end_workday_on_finished_task.mp4",
    "ep09": "ep09_close_every_tab_except_one.mp4",
    "ep10": "ep10_i_timed_how_long_starting_takes.mp4",
}

LONGFORM_SPECS: list[dict[str, Any]] = [
    {
        "id": "lf01",
        "title": "I Tested 5 Anti-Procrastination Rules for 7 Days (Only 1 Worked)",
        "mp4": str(RENDERS_DIR / "lf01_tested_5_anti_procrastination_rules.mp4"),
        "thumbnail": str(THUMBS_DIR / "thumb_only_1_worked.jpg"),
        "captions_srt": str(LONGFORM_AUDIO_DIR / "lf01_captions.srt"),
        "chapters_file": str(LONGFORM_AUDIO_DIR / "lf01_verified_chapters.txt"),
        "playlist": "Break Procrastination (60-Second Resets)",
        "tags": [
            "how to stop procrastinating",
            "anti procrastination rules",
            "beat procrastination",
            "5 second rule",
            "eat the frog",
            "pomodoro technique",
            "productivity experiment",
            "micro habits",
            "focus tips",
            "start smaller studio",
        ],
        "intro": (
            "Everyone swears the same five anti-procrastination rules will fix your focus overnight. "
            "So I stopped collecting advice and tested all five on real, dreaded tasks for seven days.\n\n"
            "One felt great for ten minutes and collapsed by Wednesday. One actually slowed me down. "
            "And only one worked every single morning — even when I had zero motivation left."
        ),
        "outro": (
            "Want to watch the winning 60-second rule work in real time on a blank document?\n"
            "Watch next: https://www.youtube.com/watch?v=RLKxsX7w5yc\n\n"
            "Which of these five rules has failed you the hardest? Drop the number in the comments.\n\n"
            "#procrastination #productivity #focus"
        ),
        "pinned_comment": (
            "Scoreboard question: which rule do YOU want to throw out first — "
            "5-Second Rule, Eat the Frog, Pomodoro, or Desk Reset?"
        ),
    },
    {
        "id": "lf02",
        "title": "The Blank Page Cure: How to Write Anything in 5 Minutes",
        "mp4": str(RENDERS_DIR / "lf02_the_blank_page_cure.mp4"),
        "thumbnail": str(THUMBS_DIR / "thumb_blank_page_5min.jpg"),
        "captions_srt": str(LONGFORM_AUDIO_DIR / "lf02_captions.srt"),
        "chapters_file": str(LONGFORM_AUDIO_DIR / "lf02_verified_chapters.txt"),
        "playlist": "Beat the Blank Page (Writing & Focus)",
        "tags": [
            "how to beat writers block",
            "blank page cure",
            "ugly draft method",
            "how to write faster",
            "stop overthinking writing",
            "productivity tips for writers",
            "writing habits",
            "overcome perfectionism",
            "start smaller studio",
        ],
        "intro": (
            "Staring at a blinking cursor for 40 minutes doesn't mean you are bad at writing — "
            "it means you are trying to create and edit at the exact same time.\n\n"
            "Watch this live 5-minute walkthrough taking a completely empty screen to a usable "
            "rough draft using the Ugly Draft method: file rename, three blunt headings, "
            "a zero-backspace sprint, and one quick polish pass."
        ),
        "outro": (
            "Next, watch what happened when I tested 5 anti-procrastination rules for 7 straight days.\n\n"
            "What are you trying to draft today — email, essay, report, or script? Drop it in the comments.\n\n"
            "#writingtips #productivity #procrastination"
        ),
        "pinned_comment": (
            "Drop the type of blank page you're facing today (email / essay / report / script) — "
            "then rename the file UGLY DRAFT 00 and start the 5-minute clock."
        ),
    },
]

STUDIO_UI_ONLY_ITEMS: list[str] = [
    "1. Kanal Hakkında (Bio), Anahtar Kelimeler ve Ana Sayfa (Home) sekme rafları (API sınırlı/deprecated)",
    "2. Thumbnail A/B 'Test & Compare' (RLKxsX7w5yc & LF02 ikinci varyantlar)",
    "3. Her Shorts videosunda 'İlgili Video (Related Video)' bağlantısını RLKxsX7w5yc olarak seçme",
    "4. Üst yorumları 'Sabitleme (Pin)' ve 8 Topluluk Anketini (Community Polls) yayınlama",
]


def _read_chapters(path_str: str) -> str:
    path = Path(path_str)
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return ""


def generate_mwf_schedule(start_day: date, count: int, publish_hour_utc: int = 14) -> list[str]:
    """Return `count` strictly increasing Mon/Wed/Fri UTC ISO-8601 publishAt timestamps."""
    if count <= 0:
        return []
    if not (0 <= publish_hour_utc <= 23):
        raise ValueError("publish_hour_utc must be between 0 and 23")

    results: list[str] = []
    cur = start_day
    while len(results) < count:
        if cur.weekday() in (0, 2, 4):  # Monday, Wednesday, Friday
            dt = datetime.combine(cur, time(hour=publish_hour_utc, minute=0), tzinfo=timezone.utc)
            results.append(dt.strftime("%Y-%m-%dT%H:%M:%SZ"))
        cur += timedelta(days=1)
    return results


def build_shorts_upload_items(
    privacy: str = "private",
    schedule_start: date | None = None,
    publish_hour_utc: int = 14,
) -> list[dict[str, Any]]:
    data = json.loads(SHORTS_PACK_PATH.read_text(encoding="utf-8"))
    episodes = data["episodes"]
    publish_dates = (
        generate_mwf_schedule(schedule_start, len(episodes), publish_hour_utc)
        if schedule_start is not None
        else [None] * len(episodes)
    )

    items: list[dict[str, Any]] = []
    for ep, pub_at in zip(episodes, publish_dates):
        ep_id = ep["id"]
        mp4_name = SHORT_MP4_FILENAMES.get(ep_id)
        if not mp4_name:
            raise KeyError(f"No MP4 mapping for episode id: {ep_id}")
        mp4_path = RENDERS_DIR / mp4_name
        status: dict[str, Any] = {
            "privacyStatus": "private" if pub_at else privacy,
            "selfDeclaredMadeForKids": False,
        }
        if pub_at:
            status["publishAt"] = pub_at
        items.append(
            {
                "id": ep_id,
                "title": ep["title"],
                "description": ep["description"],
                "tags": ["shorts", "productivity", "procrastination", "focus", "start smaller studio"],
                "categoryId": CATEGORY_EDUCATION,
                "playlist": ep["playlist"],
                "mp4": str(mp4_path),
                "exists": mp4_path.exists(),
                "pinned_comment": ep["pinned_comment"],
                "status": status,
            }
        )
    return items


def build_longform_upload_items(privacy: str = "private") -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for spec in LONGFORM_SPECS:
        chapters = _read_chapters(spec["chapters_file"])
        desc_parts = [spec["intro"]]
        if chapters:
            desc_parts.append(f"Chapters\n{chapters}")
        desc_parts.append(spec["outro"])
        description = "\n\n".join(desc_parts)
        mp4_p = Path(spec["mp4"])
        thumb_p = Path(spec["thumbnail"])
        srt_p = Path(spec["captions_srt"])
        items.append(
            {
                "id": spec["id"],
                "title": spec["title"],
                "description": description,
                "tags": list(spec["tags"]),
                "categoryId": CATEGORY_EDUCATION,
                "playlist": spec["playlist"],
                "mp4": str(mp4_p),
                "mp4_exists": mp4_p.exists(),
                "thumbnail": str(thumb_p),
                "thumbnail_exists": thumb_p.exists(),
                "captions_srt": str(srt_p),
                "captions_exists": srt_p.exists(),
                "pinned_comment": spec["pinned_comment"],
                "status": {
                    "privacyStatus": privacy,
                    "selfDeclaredMadeForKids": False,
                },
            }
        )
    return items


def build_execution_plan(
    step: str = "all",
    privacy: str = "private",
    schedule_start: date | None = None,
    publish_hour_utc: int = 14,
    post_comments: bool = False,
    only_ids: set[str] | None = None,
) -> dict[str, Any]:
    steps = (
        {"cleanup", "upgrade-core", "clean-shorts", "playlists", "upload-shorts", "upload-longform"}
        if step == "all"
        else {step}
    )
    shorts_items = (
        build_shorts_upload_items(privacy=privacy, schedule_start=schedule_start, publish_hour_utc=publish_hour_utc)
        if "upload-shorts" in steps
        else []
    )
    longform_items = build_longform_upload_items(privacy=privacy) if "upload-longform" in steps else []
    if only_ids:
        norm = {x.strip().lower() for x in only_ids if x.strip()}
        shorts_items = [item for item in shorts_items if item["id"].lower() in norm]
        longform_items = [item for item in longform_items if item["id"].lower() in norm]

    return {
        "mode": "plan",
        "selected_steps": sorted(steps),
        "post_comments": post_comments,
        "only_ids": sorted(only_ids) if only_ids else None,
        "cleanup_unlist": list(UNLIST_VIDEOS) if "cleanup" in steps else [],
        "upgrade_core": {
            **CORE_VIDEO_UPGRADE,
            "thumbnail_exists": Path(CORE_VIDEO_UPGRADE["thumbnail"]).exists(),
        }
        if "upgrade-core" in steps
        else None,
        "clean_shorts": list(EXISTING_CORE_SHORTS) if "clean-shorts" in steps else [],
        "playlists": list(PLAYLIST_SPECS) if "playlists" in steps else [],
        "upload_shorts": shorts_items,
        "upload_longform": longform_items,
        "studio_ui_only_manual": list(STUDIO_UI_ONLY_ITEMS),
    }


def collect_missing_assets(plan: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    core = plan.get("upgrade_core")
    if core and not core["thumbnail_exists"]:
        missing.append(core["thumbnail"])
    for item in plan.get("upload_shorts", []):
        if not item["exists"]:
            missing.append(item["mp4"])
    for item in plan.get("upload_longform", []):
        if not item["mp4_exists"]:
            missing.append(item["mp4"])
        if not item["thumbnail_exists"]:
            missing.append(item["thumbnail"])
        if not item["captions_exists"]:
            missing.append(item["captions_srt"])
    return missing


def print_plan_summary(plan: dict[str, Any], missing: list[str]) -> None:
    print("=== Start Smaller Studio — YouTube Data API v3 Execution Plan (DRY-RUN) ===")
    print(f"Steps: {', '.join(plan['selected_steps'])}")
    if plan["cleanup_unlist"]:
        print(f"\n[cleanup] Unlist {len(plan['cleanup_unlist'])} off-niche videos (NEVER delete):")
        for v in plan["cleanup_unlist"]:
            print(f"  - {v['id']} -> unlisted | {v['title']}")
    if plan["upgrade_core"]:
        c = plan["upgrade_core"]
        st = "OK" if c["thumbnail_exists"] else "MISSING"
        print(f"\n[upgrade-core] Update {c['id']}:")
        print(f"  - title: {c['title']}")
        print(f"  - thumbnail [{st}]: {c['thumbnail']}")
        if plan["post_comments"]:
            print("  - top-level comment: enabled")
    if plan["clean_shorts"]:
        print(f"\n[clean-shorts] Strip #Shorts on {len(plan['clean_shorts'])} core Shorts:")
        for s in plan["clean_shorts"]:
            print(f"  - {s['id']} -> {s['title']}")
    if plan["playlists"]:
        print(f"\n[playlists] Ensure {len(plan['playlists'])} playlists exist & populate:")
        for pl in plan["playlists"]:
            print(f"  - {pl['title']} ({len(pl['video_ids'])} existing videos)")
    if plan["upload_shorts"]:
        print(f"\n[upload-shorts] Upload {len(plan['upload_shorts'])} Shorts MP4s:")
        for item in plan["upload_shorts"]:
            st = "OK" if item["exists"] else "MISSING"
            sched = item["status"].get("publishAt", item["status"]["privacyStatus"])
            print(f"  - {item['id']} [{st}] ({sched}) -> {item['title']} | {Path(item['mp4']).name}")
    if plan["upload_longform"]:
        print(f"\n[upload-longform] Upload {len(plan['upload_longform'])} Long-Form 1080p MP4s:")
        for item in plan["upload_longform"]:
            ms = "OK" if item["mp4_exists"] else "MISSING"
            ts = "OK" if item["thumbnail_exists"] else "MISSING"
            cs = "OK" if item["captions_exists"] else "MISSING"
            print(f"  - {item['id']} [mp4:{ms} thumb:{ts} srt:{cs}] ({item['status']['privacyStatus']}) -> {item['title']}")

    print(f"\nMissing local asset files: {len(missing)}")
    for m in missing:
        print(f"  ! {m}")

    print("\nStudio-UI-Only manual items (NOT exposed by YouTube Data API v3):")
    for line in plan["studio_ui_only_manual"]:
        print(f"  {line}")


def _authenticate_youtube(client_secret: Path, token_path: Path):
    """Lazily import Google SDKs and run Desktop OAuth flow."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError:
        print(
            "Missing YouTube API client libraries.\n"
            "Install locally with: pip install google-api-python-client google-auth-oauthlib",
            file=sys.stderr,
        )
        raise SystemExit(2)

    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not client_secret.exists():
                raise FileNotFoundError(f"OAuth client secret file not found: {client_secret}")
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secret), SCOPES)
            creds = flow.run_local_server(port=0)
        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def _fetch_existing_playlists(yt) -> dict[str, str]:
    playlists: dict[str, str] = {}
    token = None
    while True:
        resp = yt.playlists().list(part="id,snippet", mine=True, maxResults=50, pageToken=token).execute()
        for item in resp.get("items", []):
            playlists[item["snippet"]["title"]] = item["id"]
        token = resp.get("nextPageToken")
        if not token:
            break
    return playlists


def _fetch_playlist_video_ids(yt, playlist_id: str) -> set[str]:
    vids: set[str] = set()
    token = None
    while True:
        resp = yt.playlistItems().list(part="snippet", playlistId=playlist_id, maxResults=50, pageToken=token).execute()
        for item in resp.get("items", []):
            vid = item["snippet"]["resourceId"].get("videoId")
            if vid:
                vids.add(vid)
        token = resp.get("nextPageToken")
        if not token:
            break
    return vids


def _ensure_playlist(yt, title: str, description: str, cache: dict[str, str]) -> str:
    if title in cache:
        return cache[title]
    resp = yt.playlists().insert(
        part="snippet,status",
        body={
            "snippet": {"title": title, "description": description},
            "status": {"privacyStatus": "public"},
        },
    ).execute()
    pl_id = resp["id"]
    cache[title] = pl_id
    return pl_id


def _add_to_playlist(yt, playlist_id: str, video_id: str, existing_cache: dict[str, set[str]]) -> None:
    if playlist_id not in existing_cache:
        existing_cache[playlist_id] = _fetch_playlist_video_ids(yt, playlist_id)
    if video_id in existing_cache[playlist_id]:
        return
    yt.playlistItems().insert(
        part="snippet",
        body={
            "snippet": {
                "playlistId": playlist_id,
                "resourceId": {"kind": "youtube#video", "videoId": video_id},
            }
        },
    ).execute()
    existing_cache[playlist_id].add(video_id)


def _post_top_level_comment(yt, video_id: str, text: str) -> None:
    yt.commentThreads().insert(
        part="snippet",
        body={
            "snippet": {
                "videoId": video_id,
                "topLevelComment": {"snippet": {"textOriginal": text}},
            }
        },
    ).execute()


def apply_plan(plan: dict[str, Any], client_secret: Path, token_path: Path) -> None:
    yt = _authenticate_youtube(client_secret, token_path)
    from googleapiclient.http import MediaFileUpload

    if plan["cleanup_unlist"]:
        for v in plan["cleanup_unlist"]:
            yt.videos().update(part="status", body={"id": v["id"], "status": {"privacyStatus": "unlisted"}}).execute()
            print(f"[cleanup] Unlisted {v['id']}")

    if plan["upgrade_core"]:
        c = plan["upgrade_core"]
        yt.videos().update(
            part="snippet",
            body={
                "id": c["id"],
                "snippet": {
                    "title": c["title"],
                    "description": c["description"],
                    "tags": c["tags"],
                    "categoryId": c["categoryId"],
                },
            },
        ).execute()
        yt.thumbnails().set(videoId=c["id"], media_body=MediaFileUpload(c["thumbnail"])).execute()
        print(f"[upgrade-core] Updated metadata & thumbnail on {c['id']}")
        if plan["post_comments"]:
            _post_top_level_comment(yt, c["id"], c["pinned_comment"])
            print(f"[upgrade-core] Posted top-level comment on {c['id']}")

    if plan["clean_shorts"]:
        for s in plan["clean_shorts"]:
            existing = yt.videos().list(part="snippet", id=s["id"]).execute().get("items", [])
            if not existing:
                print(f"[clean-shorts] WARNING: video not found: {s['id']}")
                continue
            snippet = existing[0]["snippet"]
            snippet["title"] = s["title"]
            yt.videos().update(part="snippet", body={"id": s["id"], "snippet": snippet}).execute()
            print(f"[clean-shorts] Renamed {s['id']} -> {s['title']}")

    pl_cache: dict[str, str] = {}
    pl_items_cache: dict[str, set[str]] = {}
    if plan["playlists"] or plan["upload_shorts"] or plan["upload_longform"]:
        pl_cache = _fetch_existing_playlists(yt)

    if plan["playlists"]:
        for spec in plan["playlists"]:
            pl_id = _ensure_playlist(yt, spec["title"], spec["description"], pl_cache)
            for vid in spec["video_ids"]:
                _add_to_playlist(yt, pl_id, vid, pl_items_cache)
            print(f"[playlists] Synced {spec['title']} ({pl_id})")

    if plan["upload_shorts"]:
        for item in plan["upload_shorts"]:
            resp = yt.videos().insert(
                part="snippet,status",
                body={
                    "snippet": {
                        "title": item["title"],
                        "description": item["description"],
                        "tags": item["tags"],
                        "categoryId": item["categoryId"],
                    },
                    "status": item["status"],
                },
                media_body=MediaFileUpload(item["mp4"], chunksize=-1, resumable=True),
            ).execute()
            vid = resp["id"]
            print(f"[upload-shorts] Uploaded {item['id']} -> {vid}")
            pl_id = pl_cache.get(item["playlist"]) or _ensure_playlist(yt, item["playlist"], "", pl_cache)
            _add_to_playlist(yt, pl_id, vid, pl_items_cache)
            if plan["post_comments"]:
                _post_top_level_comment(yt, vid, item["pinned_comment"])

    if plan["upload_longform"]:
        for item in plan["upload_longform"]:
            resp = yt.videos().insert(
                part="snippet,status",
                body={
                    "snippet": {
                        "title": item["title"],
                        "description": item["description"],
                        "tags": item["tags"],
                        "categoryId": item["categoryId"],
                    },
                    "status": item["status"],
                },
                media_body=MediaFileUpload(item["mp4"], chunksize=8 * 1024 * 1024, resumable=True),
            ).execute()
            vid = resp["id"]
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(item["thumbnail"])).execute()
            yt.captions().insert(
                part="snippet",
                body={"snippet": {"videoId": vid, "language": "en", "name": "English (verified SRT)"}},
                media_body=MediaFileUpload(item["captions_srt"], mimetype="application/x-subrip"),
            ).execute()
            pl_id = pl_cache.get(item["playlist"]) or _ensure_playlist(yt, item["playlist"], "", pl_cache)
            _add_to_playlist(yt, pl_id, vid, pl_items_cache)
            if plan["post_comments"]:
                _post_top_level_comment(yt, vid, item["pinned_comment"])
            print(f"[upload-longform] Uploaded {item['id']} + thumbnail + SRT -> {vid}")


def _parse_iso_date(raw: str) -> date:
    return date.fromisoformat(raw)


def _parse_only_ids(raw: str | None) -> set[str] | None:
    if not raw:
        return None
    vals = {part.strip().lower() for part in raw.split(",") if part.strip()}
    return vals or None


def find_past_publish_timestamps(plan: dict[str, Any], now_utc: datetime | None = None) -> list[str]:
    ref = now_utc or datetime.now(timezone.utc)
    past: list[str] = []
    for item in plan.get("upload_shorts", []):
        pub_at = item["status"].get("publishAt")
        if pub_at:
            dt = datetime.strptime(pub_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            if dt <= ref:
                past.append(f"{item['id']} ({pub_at})")
    return past


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start Smaller Studio YouTube Data API v3 sync & upload CLI")
    parser.add_argument(
        "--step",
        choices=["all", "cleanup", "upgrade-core", "clean-shorts", "playlists", "upload-shorts", "upload-longform"],
        default="all",
    )
    parser.add_argument(
        "--only",
        type=str,
        default=None,
        help="Comma-separated IDs to upload in quota-safe batches (e.g. ep01,ep02,ep03,ep04,ep05 or lf01,lf02)",
    )
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    parser.add_argument("--schedule-start", type=_parse_iso_date, default=None, help="YYYY-MM-DD start for Mon/Wed/Fri Shorts publishAt")
    parser.add_argument("--publish-hour-utc", type=int, default=14)
    parser.add_argument("--post-comments", action="store_true", help="Post top-level engagement comments (pinning still requires Studio UI)")
    parser.add_argument("--export-plan", type=Path, default=None, help="Write JSON dry-run plan to file")
    parser.add_argument("--apply", action="store_true", help="Execute mutations against YouTube Data API v3 using local OAuth")
    parser.add_argument("--client-secret", type=Path, default=None, help="Path to Google Cloud Desktop OAuth client_secret.json")
    parser.add_argument("--token", type=Path, default=DEFAULT_TOKEN_PATH, help="Cached OAuth token path (outside repo)")
    args = parser.parse_args(argv)

    plan = build_execution_plan(
        step=args.step,
        privacy=args.privacy,
        schedule_start=args.schedule_start,
        publish_hour_utc=args.publish_hour_utc,
        post_comments=args.post_comments,
        only_ids=_parse_only_ids(args.only),
    )
    missing = collect_missing_assets(plan)

    if args.export_plan:
        args.export_plan.parent.mkdir(parents=True, exist_ok=True)
        args.export_plan.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print_plan_summary(plan, missing)

    if not args.apply:
        return 0

    if not args.client_secret:
        print("Error: --client-secret is required when --apply is set.", file=sys.stderr)
        return 2
    if missing:
        print("Error: Cannot --apply while required local media files are missing.", file=sys.stderr)
        return 2
    past_slots = find_past_publish_timestamps(plan)
    if past_slots:
        print(
            "Error: Scheduled publishAt timestamps must be in the future (UTC): "
            + ", ".join(past_slots)
            + ". Pass a future --schedule-start YYYY-MM-DD.",
            file=sys.stderr,
        )
        return 2

    apply_plan(plan, args.client_secret, args.token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
