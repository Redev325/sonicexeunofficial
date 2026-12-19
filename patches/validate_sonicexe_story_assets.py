#!/usr/bin/env python3
"""Validate that Story Mode and the song catalogue use EXEUNOFFICIAL data/assets."""
from pathlib import Path
import json
import re
import sys

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("engine/assets")
STORY_TITLES = {
    "too-slow": "Too Slow",
    "you-cant-run": "You Can't Run",
    "triple-trouble": "Triple Trouble",
    "final-escape": "Final Escape",
}
DEFAULT_CHARACTERS = {"bf", "dad", "gf", "bf-pixel", "gf-pixel", "dad-pixel", "pico-speaker"}


def fail(message: str) -> None:
    raise SystemExit("EXEUNOFFICIAL asset validation failed: " + message)


def require_file(path: Path, description: str) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        fail(f"missing {description}: {path}")


def read_json(path: Path, description: str):
    require_file(path, description)
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        fail(f"invalid {description} at {path}: {exc}")


def format_song_path(value: str) -> str:
    value = str(value).replace(" ", "-")
    value = re.sub(r"[~&\\;:<>#]", "-", value)
    value = re.sub(r"[.,'\"%?!]", "", value)
    return value.lower()


manifest_path = ROOT / "shared/data/sonicexe-song-source-manifest.json"
manifest = read_json(manifest_path, "song source manifest")
if manifest.get("source_repository") != "Wolfie1985yt/EXEUNOFFICIAL":
    fail("song source manifest does not identify Wolfie1985yt/EXEUNOFFICIAL")
songs = manifest.get("songs")
if not isinstance(songs, dict) or not songs:
    fail("song source manifest has no imported songs")

week_root = ROOT / "shared/weeks"
week_list_path = week_root / "weekList.txt"
require_file(week_list_path, "week catalogue")
week_ids = [
    line.strip()
    for line in week_list_path.read_text(encoding="utf-8-sig").splitlines()
    if line.strip()
]
if not week_ids or week_ids[0] != "sonicexe-story":
    fail("the unofficial Sonic.EXE Story week is not the first week in the catalogue")
if "others" not in week_ids:
    fail("the Freeplay Others category is missing")

story_week = read_json(week_root / "sonicexe-story.json", "unofficial Story Mode week")
story_rows = story_week.get("songs")
expected_titles = list(STORY_TITLES.values())
actual_titles = [str(row[0]) for row in story_rows if isinstance(row, list) and row]
if actual_titles != expected_titles:
    fail(f"Story Mode chapters are not the four official unofficial charts in order: {actual_titles!r}")

others_week = read_json(week_root / "others.json", "unofficial Freeplay Others week")
others_rows = others_week.get("songs")
if not isinstance(others_rows, list) or not others_rows:
    fail("Freeplay Others has no songs")

# Every catalogue entry must resolve to a chart and instrumental imported from
# the unofficial repository. This catches accidentally reintroduced Restored data.
validated = 0
for output_slug, source in songs.items():
    chart_path = ROOT / "shared/data" / output_slug / f"{output_slug}-hard.json"
    chart_data = read_json(chart_path, f"unofficial chart for {output_slug}")
    chart = chart_data.get("song", chart_data) if isinstance(chart_data, dict) else {}
    if not isinstance(chart, dict) or not isinstance(chart.get("notes"), list) or not chart["notes"]:
        fail(f"{output_slug} has no playable note sections")

    require_file(ROOT / "songs" / output_slug / "Inst.mp3", f"unofficial instrumental for {output_slug}")
    if chart.get("needsVoices"):
        require_file(ROOT / "songs" / output_slug / "Voices.mp3", f"unofficial vocals for {output_slug}")

    chart_source = str(source.get("source_chart", ""))
    audio_source = str(source.get("source_instrumental", ""))
    if not chart_source.startswith(("embedded_contents_file/", "contents_file/")):
        fail(f"{output_slug} chart source is not an EXEUNOFFICIAL content-pack path")
    if not audio_source.startswith(("embedded_contents_file/", "contents_file/")):
        fail(f"{output_slug} audio source is not an EXEUNOFFICIAL content-pack path")
    if not source.get("pack"):
        fail(f"{output_slug} has no originating unofficial content pack")
    validated += 1

for song_slug in STORY_TITLES:
    source = songs.get(song_slug)
    if not isinstance(source, dict) or source.get("pack", "").casefold() != "story mode":
        fail(f"{song_slug} is not sourced from the official EXEUNOFFICIAL STORY MODE pack")
    if not str(source.get("source_chart", "")).startswith(
        f"embedded_contents_file/STORY MODE/data/{song_slug}/"
    ):
        fail(f"{song_slug} is not using the unofficial Story Mode chart")
    if not str(source.get("source_instrumental", "")).startswith(
        f"contents_file/STORY MODE/songs/{song_slug}/"
    ):
        fail(f"{song_slug} is not using the unofficial Story Mode instrumental")

    chart_path = ROOT / "shared/data" / song_slug / f"{song_slug}-hard.json"
    chart_data = read_json(chart_path, f"unofficial Story Mode chart {song_slug}")
    chart = chart_data.get("song", chart_data)
    stage_name = str(chart.get("stage") or "").strip()
    if not stage_name:
        fail(f"{song_slug} chart has no mapped stage")
    stage_path = ROOT / "shared/stages" / f"{stage_name}.json"
    stage = read_json(stage_path, f"unofficial Story Mode stage for {song_slug}")
    directory = str(stage.get("directory") or "").strip()
    if directory != "story-mode":
        fail(f"{song_slug} is not using its own story-mode stage asset library: {directory!r}")

    pack_root = ROOT / "week_assets" / directory
    if not (pack_root / "characters").is_dir() or not (pack_root / "images").is_dir():
        fail(f"{song_slug} is missing its unofficial Story Mode character/image library")

    for key in ("player1", "player2", "player3", "gfVersion"):
        character_id = str(chart.get(key) or "").strip()
        if not character_id or character_id.casefold() in {"null", "none"}:
            continue
        if character_id.casefold() in DEFAULT_CHARACTERS:
            continue
        character_path = pack_root / "characters" / f"{character_id}.json"
        character = read_json(character_path, f"unofficial character definition {character_id}")
        image_key = str(character.get("image") or "").strip().replace("\\", "/")
        if image_key:
            image_base = pack_root / "images" / image_key
            candidates = [
                image_base.with_suffix(".png"),
                image_base.with_suffix(".xml"),
                image_base / "spritemap1.png",
                image_base / "spritemap1.json",
                image_base / "Animation.json",
            ]
            if not any(candidate.is_file() and candidate.stat().st_size for candidate in candidates):
                fail(f"{song_slug} character {character_id} is missing its unofficial atlas: {image_key}")

    # If the source pack supplies a sidecar events.json, its events must also
    # exist in the chart loaded by Psych Engine.
    sidecar_path = ROOT / "shared/data" / song_slug / "events.json"
    if sidecar_path.is_file():
        sidecar = read_json(sidecar_path, f"{song_slug} event sidecar")
        sidecar_song = sidecar.get("song", sidecar) if isinstance(sidecar, dict) else {}
        sidecar_events = sidecar_song.get("events", []) if isinstance(sidecar_song, dict) else []
        merged_events = chart.get("events", [])
        if sidecar_events and (not isinstance(merged_events, list) or len(merged_events) < len(sidecar_events)):
            fail(f"{song_slug} chart is missing events from its unofficial events.json")

print(
    f"Validated {validated} songs from EXEUNOFFICIAL, including all four official Story Mode charts."
)
print("Verified official Story Mode chart/audio paths, mapped stages, character definitions and sprite atlases.")
