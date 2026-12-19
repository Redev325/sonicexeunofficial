#!/usr/bin/env python3
"""Normalize EXEUNOFFICIAL HScript callbacks and repair HTML5 Story Mode scripts."""
from pathlib import Path
import re
import sys

CALLBACK = re.compile(r"\bfunction\s+(onUpdate|onUpdatePost)\s*\(\s*\)")
ON_EVENT_CALLBACK = re.compile(r"\bfunction\s+onEvent\s*\(([^()]*)\)")

PARSE_FLOAT_COMPAT = """
function parseFloatCompat(value:Dynamic):Float
{
    var text:String = StringTools.trim(Std.string(value));
    if (text.length == 0) return Math.NaN;

    var sign:Float = 1;
    var start:Int = 0;
    if (text.charAt(0) == "-") { sign = -1; start = 1; }
    else if (text.charAt(0) == "+") { start = 1; }

    var result:Float = 0;
    var decimalPlace:Float = 0.1;
    var inFraction:Bool = false;
    var hasDigit:Bool = false;
    for (index in start...text.length)
    {
        var character:String = text.charAt(index);
        if (character == ".")
        {
            if (inFraction) return Math.NaN;
            inFraction = true;
        }
        else
        {
            var digit:Int = -1;
            switch (character)
            {
                case "0": digit = 0;
                case "1": digit = 1;
                case "2": digit = 2;
                case "3": digit = 3;
                case "4": digit = 4;
                case "5": digit = 5;
                case "6": digit = 6;
                case "7": digit = 7;
                case "8": digit = 8;
                case "9": digit = 9;
                default: return Math.NaN;
            }
            hasDigit = true;
            if (inFraction)
            {
                result += digit * decimalPlace;
                decimalPlace *= 0.1;
            }
            else result = result * 10 + digit;
        }
    }
    return hasDigit ? result * sign : Math.NaN;
}
"""



def normalize_event_callback(match: re.Match) -> str:
    params = match.group(1)
    # Psych Engine dispatches onEvent(name, value1, value2, strumTime).
    # Older EXE scripts declare only the first three arguments.
    if len([part for part in params.split(",") if part.strip()]) == 3:
        return f"function onEvent({params}, ?strumTime:Dynamic)"
    return match.group(0)



def normalize_triple_trouble_stage(source: str, script: Path) -> str:
    """Make the original Story Mode Triple Trouble stage compatible with browser SScript."""
    typedef_pattern = re.compile(
        r"(?ms)^typedef\s+BackgroundSpriteAlt\s*=\s*\n\s*\{.*?^\}\s*(?=var normal\b)"
    )
    source, typedef_count = typedef_pattern.subn("\n", source, count=1)
    if typedef_count != 1:
        raise SystemExit(
            f"Could not remove the unsupported BackgroundSpriteAlt typedef from {script}."
        )
    source = source.replace("Array<BackgroundSpriteAlt>", "Array<Dynamic>")
    if "BackgroundSpriteAlt" in source:
        raise SystemExit(f"Unsupported BackgroundSpriteAlt type remains in {script}.")

    # SScript's browser bridge rejects iteration over Haxe Arrays. Triple
    # Trouble relies on these lists for its multi-character/background
    # transitions, so normalize both block and single-statement loops.
    iterator_pattern = re.compile(
        r"\bfor\s*\(\s*(?P<variable>[A-Za-z_]\w*)\s+in\s+"
        r"(?P<array>normal|xeno|tails|knux|egg|particleSprites|background|spriteDef\.animation)"
        r"\s*\)"
    )
    matches = list(iterator_pattern.finditer(source))
    for loop_number, match in reversed(list(enumerate(matches))):
        variable = match.group("variable")
        array = match.group("array")
        index_name = f"__{variable}Index{loop_number}"
        after = match.end()
        while after < len(source) and source[after].isspace():
            after += 1

        if after < len(source) and source[after] == "{":
            replacement = (
                f"for ({index_name} in 0...{array}.length) "
                f"{{ var {variable} = {array}[{index_name}];"
            )
            source = source[:match.start()] + replacement + source[after + 1:]
        else:
            semicolon = source.find(";", match.end())
            if semicolon < 0:
                raise SystemExit(
                    f"Could not locate the single-statement body for an array iterator in {script}: "
                    f"{match.group(0)}"
                )
            body = source[match.end():semicolon].strip()
            if not body:
                raise SystemExit(f"Empty array iterator body found in {script}.")
            replacement = (
                f"for ({index_name} in 0...{array}.length) "
                f"{{ var {variable} = {array}[{index_name}]; {body}; }}"
            )
            source = source[:match.start()] + replacement + source[semicolon + 1:]

    remaining = iterator_pattern.search(source)
    if remaining:
        raise SystemExit(
            f"Unsupported Triple Trouble array iterator remains in {script}: {remaining.group(0)}"
        )
    return source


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

            # SScript's browser runtime cannot access Std.parseFloat. Replace
            # it in imported HScript event/stage files with a local compatible
            # numeric parser so timed chart events still execute on HTML5.
            if "Std.parseFloat(" in updated:
                updated = updated.replace("Std.parseFloat(", "parseFloatCompat(")
                if "function parseFloatCompat(" not in updated:
                    updated += chr(10) + PARSE_FLOAT_COMPAT + chr(10)

            # HScript's browser runtime does not expose Math.isNaN. NaN is
            # the only number unequal to itself, so use direct comparisons.
            updated = re.sub(
                r"!\\s*Math\\.isNaN\\(\\s*([A-Za-z_]\\w*)\\s*\\)",
                r"(\\1 == \\1)",
                updated,
            )
            updated = re.sub(
                r"Math\\.isNaN\\(\\s*([A-Za-z_]\\w*)\\s*\\)",
                r"(\\1 != \\1)",
                updated,
            )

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
                        "for (yesIndex in 0...flashBackBG.length) { var yes = flashBackBG[yesIndex]; var flashbackSprite = getSpr(yes.name); if (flashbackSprite != null) FlxTween.tween(flashbackSprite, {alpha: 0}, 4); }",
                    "for (yes in sprites)     FlxTween.tween(getSpr(yes.name), {alpha: 1}, 4);":
                        "for (yesIndex in 0...sprites.length) { var yes = sprites[yesIndex]; FlxTween.tween(getSpr(yes.name), {alpha: 1}, 4); }",
                }
                for old_loop, new_loop in array_loop_replacements.items():
                    updated = updated.replace(old_loop, new_loop)

            # Triple Trouble's stage performs all of its Tails/Knuckles/Eggman/Xeno
            # character swaps. Its typedef and Haxe Array iterators are not supported
            # by the browser SScript bridge, so normalize them before the script loads.
            if script.name.casefold() == "triple-trouble-story-mode.hx":
                updated = normalize_triple_trouble_stage(updated, script)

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
        "for (cam in [camLeft, camRight])\n    {",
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
        "replaced unsupported browser Std.parseFloat calls; and repaired the Story Mode Split Screen member iteration."
    )


if __name__ == "__main__":
    main()
