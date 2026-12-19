#!/usr/bin/env python3
"""Expose the Psych Engine Botplay feature in regular play and gameplay settings."""

from pathlib import Path
import sys


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(
            f"Botplay patch stopped: {label} expected exactly once, found {count}"
        )
    return source.replace(old, new)


def require(source: str, snippet: str, label: str) -> None:
    if snippet not in source:
        raise SystemExit(f"Botplay patch stopped: missing engine support: {label}")


def main() -> None:
    if len(sys.argv) != 5:
        raise SystemExit(
            "Usage: apply_botplay_option.py PauseSubState.hx "
            "GameplaySettingsSubState.hx PlayState.hx ClientPrefs.hx"
        )

    pause_path, settings_path, play_path, prefs_path = map(Path, sys.argv[1:])

    pause = pause_path.read_text(encoding="utf-8")
    settings = settings_path.read_text(encoding="utf-8")
    play = play_path.read_text(encoding="utf-8")
    prefs = prefs_path.read_text(encoding="utf-8")

    # Verify that the engine's existing Botplay automation is intact. This patch
    # only exposes the built-in feature; it does not replace note-hit logic.
    require(
        play,
        "cpuControlled = ClientPrefs.getGameplaySetting('botplay');",
        "saved Botplay preference is loaded when a song starts",
    )
    require(
        play,
        "if(cpuControlled && !daNote.blockHit && daNote.canBeHit",
        "automatic player-note hits are handled by PlayState",
    )
    require(
        play,
        'botplayTxt.visible = cpuControlled;',
        "the on-screen BOTPLAY indicator follows the setting",
    )
    require(prefs, "'botplay' => false", "Botplay defaults to off")
    require(
        pause,
        "case 'Toggle Botplay':",
        "pause-menu Botplay handler already exists",
    )

    # Charting Mode already exposes Toggle Botplay. Put the same existing
    # handler into the ordinary pause menu, immediately before Options.
    pause = replace_once(
        pause,
        "\t\tif(PlayState.chartingMode)\n\t\t{",
        (
            "\t\tif (!PlayState.chartingMode)\n"
            "\t\t{\n"
            "\t\t\tvar botplayMenuIndex:Int = menuItemsOG.indexOf('Options');\n"
            "\t\t\tif (botplayMenuIndex >= 0)\n"
            "\t\t\t\tmenuItemsOG.insert(botplayMenuIndex, 'Toggle Botplay');\n"
            "\t\t}\n\n"
            "\t\tif(PlayState.chartingMode)\n\t\t{"
        ),
        "add Toggle Botplay to the normal pause menu",
    )

    # Also make Botplay a persistent Gameplay Settings option. It uses the
    # engine's existing 'botplay' gameplaySettings key and is applied on the
    # next song start; the pause-menu toggle changes the current song instantly.
    settings = replace_once(
        settings,
        "\t\tvar option:Option = new Option('Ghost Tapping',",
        (
            "\t\tvar option:Option = new Option('Botplay',\n"
            "\t\t\t\"Automatically hits your notes for you. You can also toggle it from the pause menu.\",\n"
            "\t\t\t'botplay',\n"
            "\t\t\t'bool');\n"
            "\t\taddOption(option);\n\n"
            "\t\tvar option:Option = new Option('Ghost Tapping',"
        ),
        "add persistent Botplay gameplay option",
    )

    pause_path.write_text(pause, encoding="utf-8")
    settings_path.write_text(settings, encoding="utf-8")
    print("Botplay is available in the normal pause menu and Gameplay Settings.")


if __name__ == "__main__":
    main()
