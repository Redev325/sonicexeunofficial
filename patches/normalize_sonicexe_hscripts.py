#!/usr/bin/env python3
"""Normalize EXEUNOFFICIAL HScript callbacks and repair HTML5 Story Mode scripts."""
from pathlib import Path
import re
import sys

CALLBACK = re.compile(r"\bfunction\s+(onUpdate|onUpdatePost)\s*\(\s*\)")
ON_EVENT_CALLBACK = re.compile(r"\bfunction\s+onEvent\s*\(([^()]*)\)")


def normalize_event_callback(match: re.Match) -> str:
    params = match.group(1)
    # Psych Engine dispatches onEvent(name, value1, value2, strumTime).
    # Older EXE scripts declare only the first three arguments.
    if len([part for part in params.split(",") if part.strip()]) == 3:
        return f"function onEvent({params}, ?strumTime:Dynamic)"
    return match.group(0)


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
    repaired_event_callbacks = 0
    repaired_sprdef_scripts = 0

    for search_root in search_roots:
        if not search_root.is_dir():
            continue
        for script in search_root.rglob("*.hx"):
            source = script.read_text(encoding="utf-8-sig")
            updated, count = CALLBACK.subn(
                lambda match: f"function {match.group(1)}(elapsed:Float)",
                source,
            )
            repaired_callbacks += count

            updated, event_count = ON_EVENT_CALLBACK.subn(
                normalize_event_callback,
                updated,
            )
            repaired_event_callbacks += event_count

            # HScript's parser does not support this source file's local
            # typedef declaration. Keep its sprite definitions as ordinary
            # anonymous objects and use Dynamic for the helper's parameter.
            if "typedef SprDef" in updated:
                updated, typedef_count = re.subn(
                    r"(?ms)^typedef\s+SprDef\s*=\s*\{.*?^\}\s*(?=var sprites\b)",
                    "\n",
                    updated,
                    count=1,
                )
                if typedef_count != 1:
                    raise SystemExit(
                        f"Could not remove unsupported SprDef typedef from {script}."
                    )
                updated = updated.replace("Array<SprDef>", "Array<Dynamic>")
                updated = updated.replace("function addSpr(def:SprDef)", "function addSpr(def:Dynamic)")
                if "SprDef" in updated:
                    raise SystemExit(f"Unsupported SprDef type reference remains in {script}.")
                repaired_sprdef_scripts += 1

            # SScript's HTML5 iterator bridge rejects arrays of anonymous
            # objects (the Too Slow stage's SprDef lists). Use index loops.
            if "var flashBackBG:Array<Dynamic>" in updated and "function addSpr(def:Dynamic)" in updated:
                array_loop_replacements = {
                    "for (fl in flashBackBG) addSpr(fl);":
                        "for (flIndex in 0...flashBackBG.length) { var fl = flashBackBG[flIndex]; addSpr(fl); }",
                    "for (spr in sprites)    addSpr(spr);":
                        "for (sprIndex in 0...sprites.length) { var spr = sprites[sprIndex]; addSpr(spr); }",
                    "for (yes in flashBackBG) FlxTween.tween(getSpr(yes.name), {alpha: 1}, 2);":
                        "for (yesIndex in 0...flashBackBG.length) { var yes = flashBackBG[yesIndex]; FlxTween.tween(getSpr(yes.name), {alpha: 1}, 2); }",
                    "for (yes in sprites) if (yes.prefix != 'Símbolo 10 instancia') FlxTween.tween(getSpr(yes.name), {alpha: 0}, 2);":
                        "for (yesIndex in 0...sprites.length) { var yes = sprites[yesIndex]; if (yes.prefix != 'Símbolo 10 instancia') FlxTween.tween(getSpr(yes.name), {alpha: 0}, 2); }",
                    "for (yes in flashBackBG) FlxTween.tween(getSpr(yes.name), {alpha: 0}, 4, {onComplete: (_) -> getSpr(yes.name).destroy});":
                        "for (yesIndex in 0...flashBackBG.length) { var yes = flashBackBG[yesIndex]; FlxTween.tween(getSpr(yes.name), {alpha: 0}, 4, {onComplete: (_) -> getSpr(yes.name).destroy()}); }",
                    "for (yes in sprites)     FlxTween.tween(getSpr(yes.name), {alpha: 1}, 4);":
                        "for (yesIndex in 0...sprites.length) { var yes = sprites[yesIndex]; FlxTween.tween(getSpr(yes.name), {alpha: 1}, 4); }",
                }
                for old_loop, new_loop in array_loop_replacements.items():
                    updated = updated.replace(old_loop, new_loop)

            # Expose original Story Mode stage sprites to Psych's
            # Set Property event lookup, just like makeLuaSprite/addLuaSprite.
            if "sprNames.push(def.name);" in updated and "sprObjs.push(spr);" in updated:
                updated = updated.replace(
                    "sprNames.push(def.name);\n\tsprObjs.push(spr);",
                    "sprNames.push(def.name);\n\tsprObjs.push(spr);\n\tsetVar(def.name, spr);",
                )

            if updated != source:
                script.write_text(updated, encoding="utf-8")
            scanned += 1

    # The source event iterates game.members through an untyped HScript alias.
    # Do not call Array.copy() here: the browser HScript runtime exposes this
    # collection without that method. Iterate by index over the real PlayState
    # member array instead.
    split_screen = root / "week_assets" / "story-mode" / "custom_events" / "Split Screen.hx"
    if not split_screen.is_file():
        raise SystemExit(f"Expected original Story Mode event script is missing: {split_screen}")
    source = split_screen.read_text(encoding="utf-8-sig")
    old_iterator = re.compile(
        r"for \(shit in (?:game\.members|PlayState\.instance\.members\.copy\(\))\)\s*\{"
    )
    replacement = """var splitScreenMembers = PlayState.instance.members;
    for (memberIndex in 0...splitScreenMembers.length)
    {
        var shit = splitScreenMembers[memberIndex];"""
    # The source event also uses a literal-array iterator in onUpdate.
    updated_cam_loop = """var splitScreenCameras = [camLeft, camRight];
    for (camIndex in 0...splitScreenCameras.length)
    {
        var cam = splitScreenCameras[camIndex];"""
    source = source.replace(
        "for (cam in [camLeft, camRight])\\n    {",
        updated_cam_loop,
    )
    if replacement not in source:
        source, count = old_iterator.subn(replacement, source, count=1)
        if count != 1:
            raise SystemExit(
                "Split Screen iterator fix expected one source or previous iterator block, "
                f"found {count}."
            )
        split_screen.write_text(source, encoding="utf-8")

    # Fail the build if any of the reported incompatibilities returns.
    too_slow_game_over = root / "shared" / "data" / "too-slow" / "gameOver.hx"
    if not too_slow_game_over.is_file():
        raise SystemExit(f"Too Slow game-over script is missing: {too_slow_game_over}")
    if "function onUpdatePost(elapsed:Float)" not in too_slow_game_over.read_text(encoding="utf-8"):
        raise SystemExit("Too Slow gameOver.hx still has an incompatible onUpdatePost signature.")

    split_source = split_screen.read_text(encoding="utf-8")
    if replacement not in split_source or ".members.copy()" in split_source:
        raise SystemExit("Story Mode Split Screen event still uses an unsupported member iterator.")
    if len([p for p in ON_EVENT_CALLBACK.findall(split_source) if len(p.split(",")) == 3]) > 0:
        raise SystemExit("Story Mode Split Screen onEvent callback still accepts only three arguments.")

    stage_scripts = [
        path for path in (root / "shared" / "stages").rglob("*.hx")
        if path.is_file() and "tooslow" in path.name.casefold()
    ]
    if not stage_scripts:
        raise SystemExit("Imported Too Slow stage HScript was not found under shared/stages.")
    for script in stage_scripts:
        stage_source = script.read_text(encoding="utf-8-sig")
        if "typedef SprDef" in stage_source or "Array<SprDef>" in stage_source:
            raise SystemExit(f"Unsupported SprDef typedef remains in {script}.")

    print(
        f"Checked {scanned} imported HScript files; normalized {repaired_callbacks} "
        f"zero-argument update callbacks and {repaired_event_callbacks} legacy onEvent "
        f"callbacks; made {repaired_sprdef_scripts} SprDef script(s) HScript-compatible; "
        "and repaired the Story Mode Split Screen member iteration."
    )


if __name__ == "__main__":
    main()
