#!/usr/bin/env python3
"""Fetch only image atlases referenced by playable EXE content-pack songs."""
from __future__ import annotations
from pathlib import Path
import json, re, subprocess, sys

def fmt_song(value: str) -> str:
    value = str(value).replace(" ", "-")
    value = re.sub(r"[~&\\;:<>#]", "-", value)
    value = re.sub(r"[.,'\"%?!]", "", value)
    return value.lower()

def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def pack_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")

def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(root), *args], check=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return result.stdout

def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: prepare_sonicexe_asset_checkout.py source-root engine/assets")
    root, assets = Path(sys.argv[1]), Path(sys.argv[2])

    existing = set()
    weeks = assets / "shared/weeks"
    week_list = weeks / "weekList.txt"
    if week_list.is_file():
        for week_id in (x.strip() for x in week_list.read_text(encoding="utf-8-sig").splitlines()):
            if not week_id:
                continue
            file = weeks / f"{week_id}.json"
            if not file.is_file():
                continue
            try:
                data = json.loads(file.read_text(encoding="utf-8-sig"))
            except Exception:
                continue
            existing.update(fmt_song(row[0]) for row in data.get("songs", [])
                            if isinstance(row, list) and row)

    tree = git(root, "ls-tree", "-r", "--name-only", "HEAD").splitlines()
    tree_set = set(tree)

    # Collect every source-game video, including per-pack Story Mode and
    # ending cutscenes. Git's tree listing includes paths outside the sparse
    # checkout, so add the exact video files before copying them.
    video_extensions = {".mp4", ".webm", ".m4v", ".mov"}
    global_video_paths = [
        path for path in tree
        if path.startswith("assets/videos/")
        and Path(path).suffix.casefold() in video_extensions
    ]
    pack_video_paths = [
        path for path in tree
        if re.match(r"(?:embedded_contents_file|contents_file)/[^/]+/videos/.+", path)
        and Path(path).suffix.casefold() in video_extensions
    ]
    video_paths = sorted(set(global_video_paths + pack_video_paths))
    if video_paths:
        git(root, "sparse-checkout", "add", *("/" + path for path in video_paths))
    candidates: dict[tuple[str, str], str] = {}
    for path in tree:
        match = re.match(r"(?:embedded_contents_file|contents_file)/([^/]+)/data/([^/]+)/\2\.json$", path)
        if not match:
            continue
        pack, slug = match.group(1), match.group(2)
        if fmt_song(slug) in existing:
            continue
        audio_prefixes = (
            f"contents_file/{pack}/songs/{slug}/",
            f"embedded_contents_file/{pack}/songs/{slug}/",
        )
        if any(
            prefix + f"Inst{ext}" in tree_set
            for prefix in audio_prefixes
            for ext in (".ogg", ".mp3", ".wav")
        ):
            candidates[(pack, slug)] = path

    selected_packs = {pack for pack, _ in candidates}

    # Story Mode changes characters dynamically inside its stage scripts. Keep
    # the complete original Story Mode character atlas folders in the sparse
    # checkout so both embedded FlxAnimate metadata and regular WebP atlases
    # are available to the importer.
    story_mode_character_paths = []
    if any(pack.casefold() == "story mode" for pack in selected_packs):
        allowed_character_image_extensions = {".webp", ".png", ".xml", ".json", ".txt"}
        for branch in ("contents_file", "embedded_contents_file"):
            prefix = f"{branch}/STORY MODE/images/characters/"
            story_mode_character_paths.extend(
                path for path in tree
                if path.startswith(prefix)
                and Path(path).suffix.casefold() in allowed_character_image_extensions
            )
        if story_mode_character_paths:
            git(
                root,
                "sparse-checkout",
                "add",
                *(f"/{path}" for path in sorted(set(story_mode_character_paths))),
            )

    # The initial checkout includes charts and song audio, but many playable
    # packs keep their runtime dependencies in separate directories. Expand only
    # the packs that actually contain a chart + instrumental pair.
    dependency_directories = (
        "characters", "stages", "custom_notetypes", "custom_events",
        "shaders", "sounds", "music",
    )
    dependency_patterns = set()
    for pack in sorted(selected_packs):
        for branch in ("embedded_contents_file", "contents_file"):
            for category in dependency_directories:
                prefix = f"{branch}/{pack}/{category}/"
                if any(path.startswith(prefix) for path in tree):
                    dependency_patterns.add("/" + prefix)
    if dependency_patterns:
        git(root, "sparse-checkout", "add", *sorted(dependency_patterns))

    needed: set[str] = set()
    needed.update(story_mode_character_paths)
    needed_sounds: set[str] = set()
    character_script_files = []

    # The official mod ships its own hit-judgement and combo-digit graphics.
    # Bring only these small UI files into the sparse checkout, not the entire
    # 7 MB shared image tree or the HTML5 engine's stock combo.webp.
    rating_asset_paths = [
        "assets/shared/images/sick.webp",
        "assets/shared/images/good.webp",
        "assets/shared/images/bad.webp",
        "assets/shared/images/shit.webp",
        *[f"assets/shared/images/num{i}.webp" for i in range(10)],
        "assets/shared/images/pixelUI/sick-pixel.webp",
        "assets/shared/images/pixelUI/good-pixel.webp",
        "assets/shared/images/pixelUI/bad-pixel.webp",
        "assets/shared/images/pixelUI/shit-pixel.webp",
        *[f"assets/shared/images/pixelUI/num{i}-pixel.webp" for i in range(10)],
    ]
    missing_rating_assets = [path for path in rating_asset_paths if path not in tree_set]
    if missing_rating_assets:
        raise SystemExit(
            "EXEUNOFFICIAL rating asset checkout stopped; required original files "
            "are missing: " + ", ".join(missing_rating_assets)
        )
    needed.update(rating_asset_paths)

    # Always import the source game's real default Boyfriend and Girlfriend.
    # Story Mode charts use the IDs "bf" and "gf" in several chapters; without
    # these global definitions the engine silently falls back to stock FNF art.
    for character_id in ("bf", "gf"):
        relative_config = f"assets/shared/characters/{character_id}.json"
        if relative_config not in tree_set:
            raise SystemExit(f"Original shared character definition is missing: {relative_config}")
        try:
            character_data = json.loads(git(root, "show", f"HEAD:{relative_config}"))
        except Exception as exc:
            raise SystemExit(f"Could not read original {character_id} definition: {exc}")
        image_key = str(character_data.get("image", "")).replace("\\", "/").strip(" /")
        if not image_key or ".." in Path(image_key).parts:
            raise SystemExit(f"Original {character_id} definition has an unsafe/missing image path.")
        needed.add(relative_config)

        image_prefix = f"assets/shared/images/{image_key}/"
        atlas_files = [
            path for path in tree
            if path.startswith(image_prefix)
            and Path(path).suffix.casefold() in {".webp", ".png", ".xml", ".json", ".txt"}
        ]
        if not any(Path(path).name == "Animation.json" for path in atlas_files):
            raise SystemExit(
                f"Original {character_id} FlxAnimate atlas is missing Animation.json: {image_prefix}"
            )
        if not any(Path(path).name.startswith("spritemap") and Path(path).suffix.casefold() in {".webp", ".png"} for path in atlas_files):
            raise SystemExit(
                f"Original {character_id} FlxAnimate atlas has no spritemap texture: {image_prefix}"
            )
        needed.update(atlas_files)

        icon = str(character_data.get("healthicon", "")).strip()
        if icon:
            icon_prefix = f"assets/shared/images/icons/icon-{icon}"
            needed.update(
                path for path in tree
                if path.startswith(icon_prefix)
                and Path(path).suffix.casefold() in {".webp", ".png", ".xml", ".json", ".txt"}
            )

    def add_sound(pack: str, key: str) -> None:
        key = str(key or "").replace("\\", "/").strip(" /")
        if not key or ".." in key:
            return
        key_path = Path(key)
        extensions = [key_path.suffix] if key_path.suffix else [".ogg", ".mp3", ".wav"]
        categories = ("sounds", "music")
        if key.startswith("sounds/"):
            categories = ("sounds",)
            key = key[len("sounds/"):]
        elif key.startswith("music/"):
            categories = ("music",)
            key = key[len("music/"):]
        key_path = Path(key)
        extensions = [key_path.suffix] if key_path.suffix else [".ogg", ".mp3", ".wav"]
        for branch in ("contents_file", "embedded_contents_file"):
            for category in categories:
                sound_root = root / branch / pack / category
                for ext in extensions:
                    candidate = sound_root / (key if key_path.suffix else key + ext)
                    if candidate.is_file():
                        needed_sounds.add(candidate.relative_to(root).as_posix())

    # Story Mode's Too Slow stage/event scripts request these by name at
    # runtime. They are not necessarily discovered from chart JSON literals.
    add_sound("STORY MODE", "hitStatic1")
    add_sound("STORY MODE", "staticBUZZ")

    def add_image(pack: str, key: str, include_parent: bool = False) -> None:
        key = str(key or "").replace("\\", "/").strip(" /")
        if not key or ".." in key:
            return
        # Pack artwork can be stored in either source tree. Keep the source
        # marker in the manifest so the matching embedded atlas is not omitted.
        for branch in ("contents_file", "embedded_contents_file"):
            prefix = f"{branch}/{pack}/images/{key}"
            for path in tree:
                if path.startswith(prefix) and Path(path).suffix.casefold() in {".webp", ".png", ".xml", ".json", ".txt"}:
                    needed.add(path)
            if include_parent:
                parent = prefix.rsplit("/", 1)[0] if "/" in prefix else prefix
                for path in tree:
                    if path.startswith(parent + "/") and Path(path).suffix.casefold() in {".webp", ".png", ".xml", ".json", ".txt"}:
                        needed.add(path)

    def read_script_refs(pack: str, file: Path) -> None:
        try:
            source = file.read_text(encoding="utf-8-sig")
        except Exception:
            return
        # Any literal that names an image atlas or a sound file in this pack is
        # a dependency, even when it is embedded in a Lua/HScript callback.
        for value in re.findall(r"""['"]([^'"]{1,180})['"]""", source):
            value = value.replace("\\", "/").strip()
            if not value or ".." in value or ":" in value:
                continue
            if "/" in value:
                add_image(pack, value, include_parent=True)
            else:
                # Several source stage helpers prepend the pack's image folder
                # to short entries such as path: 'bee' or path: 'moto'.
                add_image(pack, value)
                add_image(pack, f"{pack_key(pack)}/{value}", include_parent=True)
                add_image(pack, f"{pack.casefold()}/{value}", include_parent=True)
            add_sound(pack, value)


    def add_character_dependency(pack: str, char_id: str, required: bool = False) -> None:
        char_id = str(char_id or "").strip()
        if not char_id:
            return
        # The importer installs these baseline characters from the source
        # game's shared assets, not from a content pack's characters folder.
        if char_id.casefold() in {"bf", "gf", "dad"}:
            return
        found_config = False
        for char_branch in ("embedded_contents_file", "contents_file"):
            char_file = root / char_branch / pack / "characters" / f"{char_id}.json"
            if not char_file.is_file():
                continue
            needed.add(char_file.relative_to(root).as_posix())
            try:
                character = json.loads(char_file.read_text(encoding="utf-8-sig"))
            except Exception:
                character = {}
            add_image(pack, character.get("image", ""))
            icon = str(character.get("healthicon", "")).strip()
            if icon:
                add_image(pack, f"icons/icon-{icon}")
            found_config = True
            break

        if required and not found_config:
            raise SystemExit(
                f"Stage script in pack '{pack}' references '{char_id}', "
                "but its original character JSON is missing."
            )

        for script_branch in ("embedded_contents_file", "contents_file"):
            for ext in (".lua", ".hx"):
                character_script = root / script_branch / pack / "characters" / f"{char_id}{ext}"
                if character_script.is_file():
                    relative = character_script.relative_to(root).as_posix()
                    needed.add(relative)
                    character_script_files.append((pack, character_script, relative))

    for pack, slug in sorted(candidates):
        # Fetch every support file beside each playable chart, not just the
        # JSON/Lua/HScript extensions included by the initial sparse patterns.
        # Some packs keep required images, text metadata, and other resources
        # in embedded_contents_file rather than contents_file.
        for branch in ("embedded_contents_file", "contents_file"):
            prefix = f"{branch}/{pack}/data/{slug}/"
            for path in tree:
                if path.startswith(prefix):
                    needed.add(path)

        chart_file = root / candidates[(pack, slug)]
        try:
            chart = json.loads(chart_file.read_text(encoding="utf-8-sig"))
        except Exception:
            chart = {}
        if isinstance(chart.get("song"), dict):
            chart = chart["song"]

        # Chart-level note and splash skins are dependencies too; they may not
        # be referenced by a Lua/HScript file or a character/stage definition.
        for skin_key in ("arrowSkin", "splashSkin", "noteSkin", "noteSplashSkin"):
            skin = chart.get(skin_key)
            if isinstance(skin, str) and skin.strip() and skin.strip().casefold() not in {"null", "none"}:
                add_image(pack, skin.strip(), include_parent=True)

        for char_id in (chart.get("player1"), chart.get("player2"), chart.get("player3"), chart.get("gfVersion")):
            add_character_dependency(pack, str(char_id or ""))

        # Character swaps can exist only in the sibling events.json file. Scan
        # both embedded and ordinary source trees before constructing the asset
        # manifest, otherwise the character JSON/FlxAnimate atlas is omitted.
        event_sources = [chart.get("events", [])]
        for event_branch in ("embedded_contents_file", "contents_file"):
            sidecar = root / event_branch / pack / "data" / slug / "events.json"
            if not sidecar.is_file():
                continue
            try:
                sidecar_data = json.loads(sidecar.read_text(encoding="utf-8-sig"))
            except Exception as exc:
                raise SystemExit(f"Could not parse event sidecar {sidecar}: {exc}")
            sidecar_song = sidecar_data.get("song", sidecar_data) if isinstance(sidecar_data, dict) else {}
            if isinstance(sidecar_song, dict):
                event_sources.append(sidecar_song.get("events", []))

        event_characters = set()
        for event_source in event_sources:
            if not isinstance(event_source, list):
                continue
            for event_row in event_source:
                if not isinstance(event_row, list) or len(event_row) < 2:
                    continue
                event_list = event_row[1]
                if not isinstance(event_list, list):
                    continue
                for event in event_list:
                    if not isinstance(event, list) or len(event) < 3:
                        continue
                    if str(event[0]).strip().casefold() != "change character":
                        continue
                    character_id = str(event[2] or "").strip()
                    if character_id and character_id.casefold() not in {"null", "none"}:
                        event_characters.add(character_id)
        for character_id in sorted(event_characters, key=str.casefold):
            add_character_dependency(
                pack,
                character_id,
                required=(pack.casefold() == "story mode"),
            )

        stage = str(chart.get("stage") or "").strip()
        if stage:
            for stage_branch in ("embedded_contents_file", "contents_file"):
                stage_json = root / stage_branch / pack / "stages" / f"{stage}.json"
                if stage_json.is_file():
                    needed.add(stage_json.relative_to(root).as_posix())
                    break
            for script_branch in ("embedded_contents_file", "contents_file"):
                for ext in (".lua", ".hx"):
                    stage_script = root / script_branch / pack / "stages" / f"{stage}{ext}"
                    if stage_script.is_file():
                        relative = stage_script.relative_to(root).as_posix()
                        needed.add(relative)
                        character_script_files.append((pack, stage_script, relative))
                        read_script_refs(pack, stage_script)

                        # Stage scripts can load alternate opponents at runtime
                        # through preloadCharacter()/changeCharacter(). Their JSON
                        # definitions and original atlases are separate dependencies
                        # from the chart's initial player1/player2 definitions.
                        if pack.casefold() == "story mode":
                            # Every Story Mode chapter has stage-script-driven
                            # alternate characters (notably bf-intro/gf parada
                            # in the opening chapters and Tails/Knuckles/Xeno/
                            # Eggman in Triple Trouble). Import their original
                            # definitions and atlases as runtime dependencies.
                            stage_source = stage_script.read_text(encoding="utf-8-sig")
                            stage_character_ids = re.findall(
                                r"\b(?:preloadCharacter|changeCharacter)\s*\(\s*[^,]+,\s*['\"]([^'\"]+)['\"]",
                                stage_source,
                            )
                            for stage_character_id in sorted(set(stage_character_ids), key=str.casefold):
                                add_character_dependency(pack, stage_character_id, required=True)

        for branch in ("embedded_contents_file", "contents_file"):
            folder = root / branch / pack / "data" / slug
            if folder.is_dir():
                for script in folder.rglob("*"):
                    if script.is_file() and script.suffix.casefold() in {".lua", ".hx"}:
                        needed.add(script.relative_to(root).as_posix())
                        read_script_refs(pack, script)

    # Song charts can rely on pack-defined note/event handlers, plus their
    # own note atlases, sounds and shaders. Add the script paths to sparse
    # checkout before scanning the source text for those asset references.
    custom_script_files = list(character_script_files)
    for pack in sorted(selected_packs):
        for branch in ("embedded_contents_file", "contents_file"):
            for category in ("custom_notetypes", "custom_events"):
                folder = root / branch / pack / category
                if folder.is_dir():
                    for file in folder.rglob("*"):
                        if file.is_file():
                            relative = file.relative_to(root).as_posix()
                            needed.add(relative)
                            if file.suffix.casefold() in {".lua", ".hx", ".txt"}:
                                custom_script_files.append((pack, file, relative))
            shader_folder = root / branch / pack / "shaders"
            if shader_folder.is_dir():
                for file in shader_folder.rglob("*"):
                    if file.is_file() and file.suffix.casefold() in {".frag", ".vert"}:
                        needed.add(file.relative_to(root).as_posix())

    script_patterns = ["/" + relative for _pack, _file, relative in custom_script_files]
    if script_patterns:
        git(root, "sparse-checkout", "add", *script_patterns)
    for pack, file, _relative in custom_script_files:
        read_script_refs(pack, file)

    for path in tree:
        if path.startswith("contents_file/images/exeSplashes/") and Path(path).suffix.casefold() in {".webp", ".png", ".xml", ".txt"}:
            needed.add(path)

    needed = {path for path in needed if path in tree_set}
    needed_sounds = {path for path in needed_sounds if path in tree_set}
    patterns = ["/" + path for path in sorted(needed | needed_sounds)]
    if patterns:
        git(root, "sparse-checkout", "add", *patterns)

    manifest: dict[str, list[str]] = {}
    for path in sorted(needed):
        match = re.match(r"(contents_file|embedded_contents_file)/([^/]+)/images/(.+)$", path)
        if match:
            branch, pack, relative = match.groups()
            if branch == "embedded_contents_file":
                relative = "@embedded/" + relative
            manifest.setdefault(pack, []).append(relative)
        elif path.startswith("contents_file/images/"):
            manifest.setdefault("__shared__", []).append(path.removeprefix("contents_file/images/"))
        elif path.startswith("assets/shared/images/"):
            manifest.setdefault("__root_shared__", []).append(path.removeprefix("assets/shared/images/"))

    sound_manifest: dict[str, list[str]] = {}
    for path in sorted(needed_sounds):
        match = re.match(r"(?:contents_file|embedded_contents_file)/([^/]+)/(sounds|music)/(.+)$", path)
        if match:
            sound_manifest.setdefault(match.group(1), []).append(f"{match.group(2)}/{match.group(3)}")

    output = assets.parent / "sonicexe-pack-assets.json"
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sound_output = assets.parent / "sonicexe-pack-sounds.json"
    sound_output.write_text(json.dumps(sound_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    video_manifest: dict[str, list[str]] = {}
    for path in sorted(global_video_paths):
        video_manifest.setdefault("__global__", []).append(path.removeprefix("assets/videos/"))
    for path in sorted(pack_video_paths):
        match = re.match(r"(embedded_contents_file|contents_file)/([^/]+)/videos/(.+)$", path)
        if match:
            branch, pack, relative = match.groups()
            # Preserve which source tree actually owns the video. The runtime
            # importer and remote-media URL map must both resolve the same copy.
            if branch == "embedded_contents_file":
                relative = "@embedded/" + relative
            video_manifest.setdefault(pack, []).append(relative)
    video_output = assets.parent / "sonicexe-pack-videos.json"
    video_output.write_text(json.dumps(video_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Selected {len(candidates)} additional playable chart/audio pairs across {len(selected_packs)} packs.")
    print(f"Fetched {len(patterns) + len(video_paths)} referenced metadata, image, atlas, script, sound and video files.")
    print(f"Wrote image manifest with {sum(map(len, manifest.values()))} entries, sound manifest with {sum(map(len, sound_manifest.values()))} entries, and video manifest with {sum(map(len, video_manifest.values()))} entries.")

if __name__ == "__main__":
    main()
