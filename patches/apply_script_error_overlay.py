#!/usr/bin/env python3
"""Keep the HTML5 script-error overlay readable and forward full errors to diagnostics."""
from pathlib import Path
import sys


def find_method(source: str, signature: str) -> tuple[int, int]:
    start = source.find(signature)
    if start < 0:
        raise SystemExit(f"Script error overlay patch stopped: method not found: {signature}")
    brace = source.find("{", start)
    if brace < 0:
        raise SystemExit("Script error overlay patch stopped: method has no opening brace.")
    depth = 0
    for index in range(brace, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return start, index + 1
    raise SystemExit("Script error overlay patch stopped: method braces are unbalanced.")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: apply_script_error_overlay.py engine/source/states/PlayState.hx")
    path = Path(sys.argv[1])
    source = path.read_text(encoding="utf-8")
    signature = "public function addTextToDebug(text:String, color:FlxColor)"
    start, end = find_method(source, signature)
    old = source[start:end]

    if "sonicEXEDiagnostics).report" in old and "MAX_HTML5_DEBUG_LINES" in old:
        print(f"Readable HTML5 script-error overlay is already installed in {path}.")
        return

    new = r'''public function addTextToDebug(text:String, color:FlxColor) {
		if (text == null) return;
		var fullMessage:String = text;
		var displayText:String = text;
#if html5
		// Preserve the full message in the diagnostics panel, but keep the in-game
		// overlay short enough that it cannot cover the playfield.
		js.Syntax.code("if (window.sonicEXEDiagnostics) window.sonicEXEDiagnostics.report('ERROR', {0});", fullMessage);
		if (displayText.length > 180)
			displayText = displayText.substr(0, 177) + "...";

		// HScript callbacks can fail every frame. Coalesce identical messages and
		// keep only the five most recent distinct lines visible above the playfield.
		var oldest:psychlua.DebugLuaText = null;
		var duplicate:psychlua.DebugLuaText = null;
		var activeCount:Int = 0;
		for (entry in luaDebugGroup.members)
		{
			if (entry == null || !entry.alive) continue;
			activeCount++;
			if (entry.text == displayText)
			{
				duplicate = entry;
				break;
			}
			if (oldest == null || entry.y > oldest.y) oldest = entry;
		}
		if (duplicate != null)
		{
			duplicate.disableTime = 6;
			duplicate.alpha = 1;
			return;
		}
		if (activeCount >= 5 && oldest != null) oldest.kill();
#end
		var newText:psychlua.DebugLuaText = luaDebugGroup.recycle(psychlua.DebugLuaText);
		newText.text = displayText;
		newText.color = color;
		newText.disableTime = 6;
		newText.alpha = 1;
		newText.setPosition(10, 8 - newText.height);

		luaDebugGroup.forEachAlive(function(spr:psychlua.DebugLuaText) {
			spr.y += newText.height + 2;
		});
		luaDebugGroup.add(newText);

#if sys
		Sys.println(fullMessage);
#else
		trace(displayText);
#end
	}'''
    source = source[:start] + new + source[end:]
    path.write_text(source, encoding="utf-8")
    print(f"Installed a deduplicated, five-line HTML5 script-error overlay in {path}.")


if __name__ == "__main__":
    main()
