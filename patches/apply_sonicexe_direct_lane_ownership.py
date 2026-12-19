#!/usr/bin/env python3
"""Preserve the source EXEUNOFFICIAL raw-lane note ownership convention."""
from pathlib import Path
import sys

SONG_TYPE_OLD = """\tvar player1:String;
\tvar player2:String;
\tvar gfVersion:String;
\tvar stage:String;
"""
SONG_TYPE_NEW = """\tvar player1:String;
\tvar player2:String;
\tvar gfVersion:String;
\tvar stage:String;
\t@:optional var sonicExeDirectLaneOwnership:Bool;
"""

NOTE_OWNER_OLD = """\t\t\t\tvar gottaHitNote:Bool = section.mustHitSection;

\t\t\t\tif (songNotes[1] > 3)
\t\t\t\t{
\t\t\t\t\tgottaHitNote = !section.mustHitSection;
\t\t\t\t}
"""
NOTE_OWNER_NEW = """\t\t\t\tvar gottaHitNote:Bool = section.mustHitSection;

\t\t\t\t// EXEUNOFFICIAL charts encode ownership in the raw lane index.
\t\t\t\t// Keep mustHitSection for camera/section logic, not note ownership.
\t\t\t\tif (SONG.sonicExeDirectLaneOwnership == true)
\t\t\t\t\tgottaHitNote = songNotes[1] < 4;
\t\t\t\telse if (songNotes[1] > 3)
\t\t\t\t\tgottaHitNote = !section.mustHitSection;
"""
 
GF_NOTE_OLD = """\\t\\t\\t\\tswagNote.gfNote = (section.gfSection && (songNotes[1]<4));"""
GF_NOTE_NEW = """\\t\\t\\t\\tswagNote.gfNote = (section.gfSection && (songNotes[1]<4));
\\t\\t\\t\\tif (SONG.sonicExeDirectLaneOwnership == true)
\\t\\t\\t\\t\\tswagNote.gfNote = section.gfSection && gottaHitNote == section.mustHitSection;"""

SUSTAIN_GF_OLD = """\\t\\t\\t\\t\\tsustainNote.gfNote = (section.gfSection && (songNotes[1]<4));"""
SUSTAIN_GF_NEW = """\\t\\t\\t\\t\\tsustainNote.gfNote = swagNote.gfNote;"""


def replace_once(path: Path, old: str, new: str, description: str) -> None:
    if not path.is_file():
        raise SystemExit(f"Expected source file is missing: {path}")
    source = path.read_text(encoding="utf-8")
    if new in source:
        print(f"Already installed: {description}")
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(
            f"{path}: expected exactly one target for {description}, found {count}"
        )
    path.write_text(source.replace(old, new), encoding="utf-8")
    print(f"Installed: {description}")

def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(
            "Usage: apply_sonicexe_direct_lane_ownership.py "
            "engine/source/backend/Song.hx engine/source/states/PlayState.hx"
        )
    song_path, play_path = map(Path, sys.argv[1:])
    replace_once(song_path, SONG_TYPE_OLD, SONG_TYPE_NEW, "EXEUNOFFICIAL chart ownership marker")
    replace_once(play_path, NOTE_OWNER_OLD, NOTE_OWNER_NEW, "raw-lane note ownership for marked EXE charts")
    replace_once(play_path, GF_NOTE_OLD, GF_NOTE_NEW, "source EXEUNOFFICIAL GF section animation ownership")
    replace_once(play_path, SUSTAIN_GF_OLD, SUSTAIN_GF_NEW, "sustain-note GF animation inheritance")

if __name__ == "__main__":
    main()
