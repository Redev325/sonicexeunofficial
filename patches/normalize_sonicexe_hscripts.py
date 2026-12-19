#!/usr/bin/env python3
"""Normalize EXEUNOFFICIAL HScript callbacks and repair the Story Mode split-screen iterator."""
from pathlib import Path
import re
import sys

CALLBACK = re.compile(r"\bfunction\s+(onUpdate|onUpdatePost)\s*\(\s*\)")

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: normalize_sonicexe_hscripts.py engine/assets")
    root = Path(sys.argv[1])
    if not root.is_dir():
        raise SystemExit(f"Asset root not found: {root}")

    search_roots = [
        root / "shared" / "data",
        root / "shared" / "stages",
        root / "week_assets",
    ]
    scanned = 0
    repaired_callbacks = 0
    for search_root in search_roots:
        if not search_root.is_dir():
            continue
        for script in search_root.rglob("*.hx"):
            source = script.read_text(encoding="utf-8-sig")
            updated, count = CALLBACK.subn(
                lambda match: f"function {match.group(1)}(elapsed:Float)",
                source,
            )
            if count:
                script.write_text(updated, encoding="utf-8")
                repaired_callbacks += count
            scanned += 1

    # The source event iterates game.members through an untyped HScript alias.
    # In the HTML5 HScript runtime that expression can resolve to a single
    # FlxSprite instead of the PlayState member array. Use the typed state field.
    split_screen = root / "week_assets" / "story-mode" / "custom_events" / "Split Screen.hx"
    if not split_screen.is_file():
        raise SystemExit(f"Expected original Story Mode event script is missing: {split_screen}")
    source = split_screen.read_text(encoding="utf-8-sig")
    old = "for (shit in game.members)"
    new = "for (shit in PlayState.instance.members.copy())"
    if new in source:
        pass
    else:
        count = source.count(old)
        if count != 1:
            raise SystemExit(
                f"Split Screen iterator fix expected one '{old}' expression, found {count}."
            )
        split_screen.write_text(source.replace(old, new), encoding="utf-8")

    # Fail the build if either regression is reintroduced by the source importer.
    too_slow_game_over = root / "shared" / "data" / "too-slow" / "gameOver.hx"
    if not too_slow_game_over.is_file():
        raise SystemExit(f"Too Slow game-over script is missing: {too_slow_game_over}")
    if "function onUpdatePost(elapsed:Float)" not in too_slow_game_over.read_text(encoding="utf-8"):
        raise SystemExit("Too Slow gameOver.hx still has an incompatible onUpdatePost signature.")
    if new not in split_screen.read_text(encoding="utf-8"):
        raise SystemExit("Story Mode Split Screen event still uses the unsafe game.members iterator.")

    print(
        f"Checked {scanned} imported HScript files; normalized {repaired_callbacks} "
        "zero-argument onUpdate/onUpdatePost callbacks and fixed the Story Mode Split Screen iterator."
    )

if __name__ == "__main__":
    main()
