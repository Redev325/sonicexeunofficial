#!/usr/bin/env python3
"""Accept both wrapped Psych charts and legacy root-level EXEUNOFFICIAL charts."""

from pathlib import Path
import sys


OLD = """\tpublic static function parseJSONshit(rawJson:String):SwagSong
\t{
\t\treturn cast Json.parse(rawJson).song;
\t}"""

NEW = """\tpublic static function parseJSONshit(rawJson:String):SwagSong
\t{
\t\tvar parsed:Dynamic = Json.parse(rawJson);
\t\tif (parsed == null)
\t\t\tthrow "Invalid song chart JSON: empty root object.";

\t\t// Standard Psych charts wrap the chart object in a top-level "song"
\t\t// property. Some EXEUNOFFICIAL charts instead store the chart fields
\t\t// directly at the root and use "song" as a string title. Accept both.
\t\tvar songData:Dynamic = Reflect.field(parsed, "song");
\t\tif (songData == null || !Reflect.hasField(songData, "notes"))
\t\t\tsongData = parsed;

\t\tif (songData == null || !Reflect.hasField(songData, "notes"))
\t\t\tthrow "Invalid song chart JSON: expected a song object containing note sections.";

\t\treturn cast songData;
\t}"""


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: apply_robust_song_json_loading.py engine/source/backend/Song.hx")
    path = Path(sys.argv[1])
    source = path.read_text(encoding="utf-8")
    if NEW in source:
        print(f"Legacy and wrapped chart JSON support is already installed in {path}.")
        return
    count = source.count(OLD)
    if count != 1:
        raise SystemExit(f"Song JSON compatibility patch expected one parser target, found {count}.")
    path.write_text(source.replace(OLD, NEW), encoding="utf-8")
    print(f"Installed wrapped/root-level chart JSON compatibility in {path}.")


if __name__ == "__main__":
    main()
