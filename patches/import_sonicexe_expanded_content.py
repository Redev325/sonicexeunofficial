#!/usr/bin/env python3
"""Import the original EXE Freeplay/Story artwork and playable songs from content packs.

Source: Wolfie1985yt/EXEUNOFFICIAL, pinned by the build workflow.
This imports only original UI assets and tracks that have both a chart and Inst audio.
"""
from __future__ import annotations

from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys

from PIL import Image


DISPLAY_NAMES = {
    "universal-collapse": "Universal Collapse",
    "b4cksl4sh": "B4CKSL4SH",
    "manual-blast": "Manual Blast",
    "round-a-bout": "Round-a-Bout",
    "pre-design": "Pre-Design",
    "her-world": "Her World",
    "malediction": "Malediction",
    "longstrider": "Longstrider",
    "fight-or-flight": "Fight or Flight",
    "mania": "Mania",
    "miasma": "Miasma",
    "shocker": "Shocker",
    "hollow": "Hollow",
    "forestall-desire": "Forestall Desire",
    "hellbent": "Hellbent",
    "fate": "Fate",
    "prey": "Prey",
    "fatality": "Fatality",
    "substantial": "Substantial",
    "sharpy-showdown": "Sharpy Showdown",
    "found-you": "Found You",
    "endless-og": "Endless OG",
    "endless-us": "Endless US",
    "endless-jp": "Endless JP",
}

COVER_ALIASES = {
    "endless": "endless-us",
    "endless-og": "endless-us",
    "milk": "chocolate-milk",
    "too-slow": "placeholder",
    "you-cant-run": "placeholder",
    "triple-trouble": "placeholder",
    "final-escape": "placeholder",
}

# These four tracks are the actual chapters presented by the unofficial
# Story Mode pack. They must come from that pack, not the older Restored charts.
STORY_MODE_TITLES = {
    "too-slow": "Too Slow",
    "you-cant-run": "You Can't Run",
    "triple-trouble": "Triple Trouble",
    "final-escape": "Final Escape",
}


def fmt_song(value: str) -> str:
    value = str(value).replace(" ", "-")
    value = re.sub(r"[~&\\;:<>#]", "-", value)
    value = re.sub(r"[.,'\"%?!]", "", value)
    return value.lower()


def is_flxanimate_texture(source: Path) -> bool:
    """FlxAnimate atlas textures use a separate JSON-driven loader and remain PNG."""
    if (source.parent / "Animation.json").is_file():
        return True
    return any(source.parent.glob("spritemap*.json"))


def copy_webp_image(source: Path, destination_base: Path) -> Path:
    """Keep browser-native WebP bytes, except for FlxAnimate textures that require PNG."""
    destination_base.parent.mkdir(parents=True, exist_ok=True)
    if is_flxanimate_texture(source):
        target = destination_base.with_suffix(".png")
        with Image.open(source) as image:
            image.convert("RGBA").save(target, format="PNG", optimize=False, compress_level=1)
    else:
        target = destination_base.with_suffix(".webp")
        shutil.copy2(source, target)
    return target


def rewrite_atlas_image_path(source_xml: Path, target_xml: Path) -> None:
    """Point Sparrow XML at the source image's actual exported extension."""
    xml = target_xml.read_text(encoding="utf-8-sig")
    match = re.search(r"""imagePath\s*=\s*["']([^"']+)["']""", xml)
    if not match:
        return

    image_ref = Path(match.group(1))
    source_image = source_xml.parent / image_ref
    if not source_image.is_file():
        candidates = (
            source_xml.parent / image_ref.with_suffix(".webp"),
            source_xml.parent / image_ref.with_suffix(".png"),
        )
        source_image = next((candidate for candidate in candidates if candidate.is_file()), source_image)
    if not source_image.is_file():
        return

    output_suffix = (
        ".png"
        if source_image.suffix.casefold() == ".webp" and is_flxanimate_texture(source_image)
        else source_image.suffix
    )
    new_reference = image_ref.with_suffix(output_suffix).as_posix()
    if new_reference != match.group(1):
        xml = xml[:match.start(1)] + new_reference + xml[match.end(1):]
        target_xml.write_text(xml, encoding="utf-8")


def copy_webp_tree(source: Path, destination: Path) -> int:
    """Copy original browser-ready WebP artwork without expanding it into PNG."""
    if not source.is_dir():
        raise SystemExit(f"Required original art directory is missing: {source}")
    copied = 0
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(source)
        suffix = path.suffix.casefold()
        if suffix == ".webp":
            copy_webp_image(path, destination / rel)
            copied += 1
        elif suffix in {".xml", ".json", ".txt"}:
            target = destination / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                try:
                    if os.path.samefile(path, target):
                        continue
                except OSError:
                    pass
            shutil.copy2(path, target)
            if suffix == ".xml":
                rewrite_atlas_image_path(path, target)
            copied += 1
    return copied


def find_chart(source_root: Path, slug: str) -> Path | None:
    candidates = []
    for branch in ("embedded_contents_file", "contents_file"):
        candidates.extend(source_root.glob(f"{branch}/*/data/{slug}/{slug}.json"))
    candidates = [p for p in candidates if p.is_file()]
    return sorted(candidates, key=lambda p: ("/embedded_contents_file/" not in p.as_posix(), p.as_posix()))[0] if candidates else None


def find_instrumental(source_root: Path, slug: str) -> Path | None:
    candidates = []
    for branch in ("contents_file", "embedded_contents_file"):
        for ext in (".ogg", ".mp3", ".wav"):
            candidates.extend(source_root.glob(f"{branch}/*/songs/{slug}/Inst{ext}"))
    candidates = [p for p in candidates if p.is_file()]
    # Prefer the ordinary mix over alternate VHS/variant mixes.
    return sorted(candidates, key=lambda p: (p.name.casefold() != "inst.ogg", p.name.casefold() != "inst.mp3", p.as_posix()))[0] if candidates else None


def convert_audio(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.resolve() == target.resolve():
        return
    if source.suffix.casefold() == ".mp3":
        shutil.copy2(source, target)
        return
    result = subprocess.run(
        ["ffmpeg", "-y", "-i", str(source), "-vn", "-c:a", "libmp3lame", "-q:a", "2", str(target)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if result.returncode != 0 or not target.is_file() or target.stat().st_size == 0:
        raise SystemExit(f"Failed to convert {source} to HTML5 MP3:\n{result.stdout[-5000:]}")


def merge_vocal_stems(sources: list[Path], target: Path) -> None:
    """Make the single Voices.mp3 track expected by the base Psych Engine player."""
    if not sources:
        return
    if len(sources) == 1:
        convert_audio(sources[0], target)
        return

    target.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg", "-y"]
    for source in sources:
        command.extend(["-i", str(source)])
    inputs = "".join(f"[{index}:a]" for index in range(len(sources)))
    filter_complex = (
        f"{inputs}amix=inputs={len(sources)}:duration=longest:"
        "dropout_transition=0:normalize=1[vocal_mix]"
    )
    command.extend([
        "-filter_complex", filter_complex,
        "-map", "[vocal_mix]", "-vn",
        "-c:a", "libmp3lame", "-q:a", "2", str(target)
    ])
    result = subprocess.run(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    if result.returncode != 0 or not target.is_file() or target.stat().st_size == 0:
        raise SystemExit(
            "Failed to combine player/opponent vocal stems into Voices.mp3:\n"
            + result.stdout[-5000:]
        )





def copy_file(source: Path, destination: Path) -> bool:
    if not source.is_file():
        return False
    destination.parent.mkdir(parents=True, exist_ok=True)

    # Repeated pack manifests can intentionally map the same source file to
    # the same engine path. If that already exists as the same inode, leave it
    # untouched. This also prevents shutil.SameFileError on the fallback path.
    if destination.exists():
        try:
            if os.path.samefile(source, destination):
                return True
        except OSError:
            pass

    # The source checkout and engine assets live on the same runner disk.
    # Hard links preserve exact bytes and avoid copying multi-gigabyte videos.
    # If a different destination file already exists, replace it normally.
    try:
        os.link(source, destination)
    except FileExistsError:
        try:
            if os.path.samefile(source, destination):
                return True
        except OSError:
            pass
        shutil.copy2(source, destination)
    except OSError:
        shutil.copy2(source, destination)
    return True


def copy_folder(source: Path, destination: Path) -> int:
    if not source.is_dir():
        return 0
    copied = 0
    for path in source.rglob("*"):
        if path.is_file() and copy_file(path, destination / path.relative_to(source)):
            copied += 1
    return copied


def pack_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")


def copy_root_base_characters(source_root: Path, output_assets: Path) -> int:
    """Install the source game's real shared BF/GF definitions and FlxAnimate atlases."""
    copied = 0
    for character_id in ("bf", "gf"):
        source = source_root / "assets/shared/characters" / f"{character_id}.json"
        if not source.is_file():
            raise SystemExit(f"Original shared character definition is missing: {source}")
        try:
            definition = json.loads(source.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            raise SystemExit(f"Could not parse original {character_id} definition: {exc}")
        image_key = str(definition.get("image", "")).replace("\\", "/").strip(" /")
        if not image_key or ".." in Path(image_key).parts:
            raise SystemExit(f"Original {character_id} definition has an invalid image path.")
        target = output_assets / "shared/characters" / f"{character_id}.json"
        if not copy_file(source, target):
            raise SystemExit(f"Could not install original shared character: {character_id}")
        atlas_dir = output_assets / "shared/images" / image_key
        if not (atlas_dir / "Animation.json").is_file():
            raise SystemExit(
                f"Original {character_id} FlxAnimate metadata is missing: {atlas_dir / 'Animation.json'}"
            )
        if not list(atlas_dir.glob("spritemap*.png")):
            raise SystemExit(f"Original {character_id} FlxAnimate texture is missing: {atlas_dir}")
        copied += 1
        print(
            f"Installed original shared {character_id.upper()} character using "
            f"{image_key} (source definition + FlxAnimate atlas)."
        )
    return copied


def copy_pack_assets(source_root: Path, output_assets: Path) -> dict[str, int]:
    manifest_file = output_assets.parent / "sonicexe-pack-assets.json"
    if not manifest_file.is_file():
        raise SystemExit(f"Song asset manifest is missing: {manifest_file}")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8-sig"))
    result = {}
    for pack, files in manifest.items():
        if pack == "__shared__":
            src_root = source_root / "contents_file/images"
            out_root = output_assets / "shared/images"
        elif pack == "__root_shared__":
            src_root = source_root / "assets/shared/images"
            out_root = output_assets / "shared/images"
        else:
            src_root = None
            out_root = output_assets / "week_assets" / pack_key(pack) / "images"
        copied = 0
        for manifest_entry in files:
            embedded = pack not in {"__shared__", "__root_shared__"} and manifest_entry.startswith("@embedded/")
            relative = Path(manifest_entry.removeprefix("@embedded/"))
            if pack not in {"__shared__", "__root_shared__"}:
                src_root = source_root / ("embedded_contents_file" if embedded else "contents_file") / pack / "images"
            src = src_root / relative
            if not src.is_file():
                continue
            suffix = src.suffix.casefold()
            if suffix == ".webp":
                copy_webp_image(src, out_root / relative)
                copied += 1
            elif suffix in {".png", ".xml", ".json", ".txt"}:
                target = out_root / relative
                if copy_file(src, target):
                    if suffix == ".xml":
                        rewrite_atlas_image_path(src, target)
                    copied += 1
        result[pack] = copied
    return result



def copy_story_mode_character_assets(source_root: Path, output_assets: Path) -> int:
    """Import original Story Mode character definitions and both split atlas trees."""
    pack_root = output_assets / "week_assets" / "story-mode"
    character_output = pack_root / "characters"
    image_output = pack_root / "images" / "characters"
    copied = 0

    # The EXEUNOFFICIAL Story Mode pack splits FlxAnimate metadata and texture
    # files between embedded_contents_file and contents_file. Import both
    # source trees directly instead of relying only on the generated image
    # manifest to discover every dynamically loaded character atlas.
    for branch in ("contents_file", "embedded_contents_file"):
        pack_source = source_root / branch / "STORY MODE"

        source_characters = pack_source / "characters"
        if source_characters.is_dir():
            for source in sorted(source_characters.glob("*.json"), key=lambda p: p.name.casefold()):
                if copy_file(source, character_output / source.name):
                    copied += 1

        source_images = pack_source / "images" / "characters"
        if not source_images.is_dir():
            continue
        for source in sorted(source_images.rglob("*"), key=lambda p: p.as_posix().casefold()):
            if not source.is_file():
                continue
            relative = source.relative_to(source_images)
            suffix = source.suffix.casefold()
            if suffix == ".webp":
                target = (image_output / relative).with_suffix(".png")
                target.parent.mkdir(parents=True, exist_ok=True)
                # The same atlas can be present in both source trees. Avoid
                # decoding it twice when the first tree already installed it.
                if not target.is_file():
                    with Image.open(source) as image:
                        image.convert("RGBA").save(
                            target, format="PNG", optimize=False, compress_level=1
                        )
                    copied += 1
            elif suffix in {".png", ".xml", ".json", ".txt"}:
                target = image_output / relative
                if copy_file(source, target):
                    copied += 1

    # FlxAnimate reads the generated PNG texture; keep Sparrow XML metadata
    # in sync with WebP files converted above.
    for atlas_xml in image_output.rglob("*.xml"):
        png = atlas_xml.with_suffix(".png")
        if not png.is_file():
            continue
        xml = atlas_xml.read_text(encoding="utf-8-sig")
        xml, changed = re.subn(
            r"""imagePath\s*=\s*["'][^"']+["']""",
            f'imagePath="{png.name}"',
            xml,
            count=1,
        )
        if changed:
            atlas_xml.write_text(xml, encoding="utf-8")

    required_assets = (
        "characters/bf-intro.json",
        "characters/gf parada.json",
        "characters/tails.json",
        "characters/BEAST.json",
        "characters/BEAST-RIGHT.json",
        "characters/bf-perspective.json",
        "characters/knux.json",
        "characters/eggman.json",
        "images/characters/bffirstfe.png",
        "images/characters/bffirstfe.xml",
        "images/characters/gf yrc.png",
        "images/characters/gf yrc.xml",
        "images/characters/TalesDead/Animation.json",
        "images/characters/TalesDead/spritemap1.json",
        "images/characters/TalesDead/spritemap1.png",
        "images/characters/xenott/Animation.json",
        "images/characters/xenott/spritemap1.json",
        "images/characters/xenott/spritemap1.png",
        "images/characters/bf perpectiva/Animation.json",
        "images/characters/bf perpectiva/spritemap1.json",
        "images/characters/bf perpectiva/spritemap1.png",
        "images/characters/knux/Animation.json",
        "images/characters/knux/spritemap1.json",
        "images/characters/knux/spritemap1.png",
        "images/characters/eggman/Animation.json",
        "images/characters/eggman/spritemap1.json",
        "images/characters/eggman/spritemap1.png",
    )
    missing = [relative for relative in required_assets if not (pack_root / relative).is_file()]
    if missing:
        raise SystemExit(
            "Original Story Mode character import is incomplete; missing: "
            + ", ".join(missing)
        )

    print(
        f"Installed {copied} original Story Mode character definitions/atlas files "
        "from both content trees; validated all alternate characters."
    )
    return copied


def install_blood_splash(source_root: Path, output_assets: Path, source_stem: str, target_stem: str) -> None:
    source_dir = source_root / "contents_file/images/exeSplashes"
    image_source = source_dir / f"{source_stem}.webp"
    xml_source = source_dir / f"{source_stem}.xml"
    if not image_source.is_file() or not xml_source.is_file():
        raise SystemExit(f"Required Sonic.EXE BloodSplash source is missing: {source_stem}")
    out_dir = output_assets / "shared/images/noteSplashes"
    out_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(image_source) as image:
        image.convert("RGBA").save(out_dir / f"{target_stem}.png", format="PNG", optimize=False, compress_level=1)
    xml = xml_source.read_text(encoding="utf-8-sig")
    xml, changed = re.subn(r"""imagePath\s*=\s*["'][^"']+["']""",
                           f'imagePath="{target_stem}.png"', xml, count=1)
    if changed != 1:
        raise SystemExit(f"Could not update BloodSplash atlas XML: {xml_source}")
    (out_dir / f"{target_stem}.xml").write_text(xml, encoding="utf-8")


def copy_pack_sounds(source_root: Path, output_assets: Path) -> int:
    manifest_file = output_assets.parent / "sonicexe-pack-sounds.json"
    if not manifest_file.is_file():
        return 0
    manifest = json.loads(manifest_file.read_text(encoding="utf-8-sig"))
    copied = 0
    for pack, files in manifest.items():
        pack_id = pack_key(pack)
        for relative_name in files:
            relative = Path(relative_name)
            if len(relative.parts) < 2 or relative.parts[0] not in {"sounds", "music"}:
                continue
            category = relative.parts[0]
            asset_relative = Path(*relative.parts[1:])
            source = source_root / "contents_file" / pack / category / asset_relative
            if not source.is_file():
                source = source_root / "embedded_contents_file" / pack / category / asset_relative
            if not source.is_file():
                continue

            # Browser music and sound effects are MP3, but each category stays
            # in its own pack library so Paths.music() and Paths.sound() resolve.
            browser_relative = asset_relative.with_suffix(".mp3")
            browser_target = output_assets / "week_assets" / pack_id / category / browser_relative
            if not browser_target.is_file():
                convert_audio(source, browser_target)
                copied += 1

            # Story Mode stage scripts use Paths.sound() from the root
            # story-mode library (not the week_assets pack library). Publish
            # the same converted audio there so hitStatic1/staticBUZZ resolve.
            if pack.casefold() == "story mode":
                story_alias = output_assets / "story-mode" / category / browser_relative
                if not story_alias.is_file():
                    copy_file(browser_target, story_alias)

            explicit_extension_target = (
                output_assets / "week_assets" / pack_id / category / Path(str(asset_relative) + ".mp3")
            )
            if explicit_extension_target != browser_target and not explicit_extension_target.is_file():
                convert_audio(source, explicit_extension_target)
    return copied


def find_playable_pairs(source_root: Path):
    """Return charts with their same-pack instrumental and every available vocal stem."""
    seen = set()
    for branch in ("embedded_contents_file", "contents_file"):
        root = source_root / branch
        if not root.is_dir():
            continue
        for pack_dir in sorted(
            (p for p in root.iterdir() if p.is_dir()),
            key=lambda p: (p.name.casefold() != "story mode", p.name.casefold()),
        ):
            data_root = pack_dir / "data"
            if not data_root.is_dir():
                continue
            for song_dir in sorted((p for p in data_root.iterdir() if p.is_dir()), key=lambda p: p.name.casefold()):
                slug = song_dir.name.casefold()
                chart = song_dir / f"{song_dir.name}.json"
                if not chart.is_file() or (pack_dir.name, slug) in seen:
                    continue
                # Prefer the same source tree as the chart, but fall back to the
                # other tree only when it contains a real instrumental file. A
                # placeholder/empty audio directory must not hide a valid mix.
                chart_branch = branch
                audio_branches = (chart_branch, "contents_file" if chart_branch == "embedded_contents_file" else "embedded_contents_file")
                audio_dir = None
                instrumental = None
                for audio_branch in audio_branches:
                    candidate_dir = source_root / audio_branch / pack_dir.name / "songs" / song_dir.name
                    if not candidate_dir.is_dir():
                        continue
                    candidate_inst = next(
                        (candidate_dir / f"Inst{ext}" for ext in (".ogg", ".mp3", ".wav")
                         if (candidate_dir / f"Inst{ext}").is_file()),
                        None,
                    )
                    if candidate_inst is not None:
                        audio_dir = candidate_dir
                        instrumental = candidate_inst
                        break
                if audio_dir is None or instrumental is None:
                    continue
                voices = sorted((p for p in audio_dir.glob("Voices*.*")
                                 if p.suffix.casefold() in {".ogg", ".mp3", ".wav"}),
                                key=lambda p: p.name.casefold())
                seen.add((pack_dir.name, slug))
                yield pack_dir.name, slug, chart, instrumental, voices


def copy_pack_runtime_data(source_root: Path, output_assets: Path, pack: str,
                           slug: str, output_slug: str, chart: dict) -> str:
    pack_id = pack_key(pack)
    original_stage = str(chart.get("stage") or "stage").strip()
    mapped_stage = f"{fmt_song(original_stage)}-{pack_id}"
    stage_source = next(
        (
            source_root / branch / pack / "stages" / f"{original_stage}.json"
            for branch in ("embedded_contents_file", "contents_file")
            if (source_root / branch / pack / "stages" / f"{original_stage}.json").is_file()
        ),
        None,
    )
    if stage_source is not None:
        stage_data = json.loads(stage_source.read_text(encoding="utf-8-sig"))
    else:
        stage_data = {
            "defaultZoom": 0.9, "stageUI": "normal",
            "boyfriend": [770, 100], "opponent": [100, 100], "girlfriend": [400, 130]
        }
    stage_data["directory"] = pack_id
    stage_out = output_assets / "shared/stages" / f"{mapped_stage}.json"
    stage_out.parent.mkdir(parents=True, exist_ok=True)
    stage_out.write_text(json.dumps(stage_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    stage_scripts = []
    for ext in (".lua", ".hx"):
        for branch in ("embedded_contents_file", "contents_file"):
            script = source_root / branch / pack / "stages" / f"{original_stage}{ext}"
            if script.is_file():
                copy_file(script, output_assets / "shared/stages" / f"{mapped_stage}{ext}")
                stage_scripts.append(script)
                break

    characters = {
        str(chart.get(key, "")).strip()
        for key in ("player1", "player2", "player3", "gfVersion")
        if str(chart.get(key, "")).strip()
    }
    # Story Mode changes opponents from chart events as well as inside stage
    # scripts. Those event-only characters (for example Too Slow's "im god")
    # must be copied with their original JSON definition and atlas dependency.
    for event_row in chart.get("events", []):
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
                characters.add(character_id)
    # Some stages switch to alternate opponents that are not the chart's
    # initial player1/player2. Import their original JSON definitions and
    # scripts too, rather than letting Psych silently keep the first character.
    for stage_script in stage_scripts:
        stage_source = stage_script.read_text(encoding="utf-8-sig")
        for character_id in re.findall(
            r"\b(?:preloadCharacter|changeCharacter)\s*\(\s*[^,]+,\s*['\"]([^'\"]+)['\"]",
            stage_source,
        ):
            if character_id.strip():
                characters.add(character_id.strip())
    char_out = output_assets / "week_assets" / pack_id / "characters"
    for character in characters:
        for branch in ("embedded_contents_file", "contents_file"):
            char_file = source_root / branch / pack / "characters" / f"{character}.json"
            if char_file.is_file():
                copy_file(char_file, char_out / char_file.name)
                break
        for ext in (".lua", ".hx"):
            for branch in ("embedded_contents_file", "contents_file"):
                char_script = source_root / branch / pack / "characters" / f"{character}{ext}"
                if char_script.is_file():
                    copy_file(char_script, char_out / char_script.name)
                    break

    # Song-specific scripts and sidecars live beside the generated chart.
    # The source events.json is merged into the generated *-hard.json above;
    # do not copy it as shared/data/<song>/events.json. Psych Engine treats
    # that exact path as a second chart via Song.loadFromJson("events", song),
    # but the sidecar has no note sections and crashes PlayState.generateSong().
    for branch in ("embedded_contents_file", "contents_file"):
        support = source_root / branch / pack / "data" / slug
        if support.is_dir():
            support_output = output_assets / "shared" / "data" / output_slug
            for support_file in sorted(support.rglob("*")):
                if not support_file.is_file() or support_file.name.casefold() == "events.json":
                    continue
                copy_file(support_file, support_output / support_file.relative_to(support))

    # Keep event/note handlers isolated per EXE pack. PlayState resolves the
    # active week's directory before falling back to shared scripts, preventing
    # same-named handlers from unrelated packs from overwriting one another.
    for branch in ("embedded_contents_file", "contents_file"):
        for category in ("custom_notetypes", "custom_events"):
            source_folder = source_root / branch / pack / category
            if not source_folder.is_dir():
                continue
            # PlayState resolves the active week's directory before shared
            # scripts, so same-named handlers stay isolated between packs.
            target_folder = output_assets / "week_assets" / pack_id / category
            for file in source_folder.rglob("*"):
                if not file.is_file():
                    continue
                target = target_folder / file.relative_to(source_folder)
                if target.is_file():
                    if target.read_bytes() != file.read_bytes():
                        raise SystemExit(
                            f"Conflicting {category} script '{file.name}' within pack '{pack}'."
                        )
                    continue
                copy_file(file, target)
    # The content-pack shader names resolve under the active stage library.
    for branch in ("embedded_contents_file", "contents_file"):
        shader_folder = source_root / branch / pack / "shaders"
        if shader_folder.is_dir():
            copy_folder(shader_folder, output_assets / "week_assets" / pack_id / "shaders")
    return mapped_stage



def import_extras_browser_catalogues(source_root: Path, output_assets: Path,
                                     source_manifest: dict[str, dict]) -> None:
    """Import the original EXEUNOFFICIAL Extras artwork and browser catalogues."""
    data_dir = output_assets / "shared/data"
    data_dir.mkdir(parents=True, exist_ok=True)

    def read_json(path: Path, label: str):
        if not path.is_file():
            raise SystemExit(f"Required original Extras data is missing ({label}): {path}")
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            raise SystemExit(f"Could not parse original Extras data ({label}) at {path}: {exc}")

    def write_entries(name: str, entries: list[dict]) -> None:
        target = data_dir / f"sonicexe-extras-{name}.json"
        target.write_text(
            json.dumps({"entries": entries}, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        print(f"Prepared original Extras catalogue: {target} ({len(entries)} entries)")

    extras_source = source_root / "assets/exe/extras"
    images_out = output_assets / "shared/images/sonicexe-extras"
    hub_out = images_out / "hub"
    hub_out.mkdir(parents=True, exist_ok=True)

    # These are the actual hub elements from the upstream EXEUNOFFICIAL pack.
    hub_assets = ("extras.webp", "boxextras.webp", "boxhitbox.webp",
                  "select.webp", "arrow.webp", "disco.webp")
    for filename in hub_assets:
        source = extras_source / filename
        if not source.is_file():
            raise SystemExit(f"Original Extras hub artwork is missing: {source}")
        shutil.copy2(source, hub_out / filename)

    # Preserve each original UI collection as WebP/XML/JSON. In particular,
    # copy_webp_tree does not re-encode the normal WebP files.
    bios_source = extras_source / "bios"
    garden_source = extras_source / "dagarden"
    cutscenes_source = extras_source / "cutscenes"
    credits_source = extras_source / "credits"
    copy_webp_tree(bios_source, images_out / "bios")
    copy_webp_tree(extras_source / "EXTRAS RENDERS", images_out / "renders")
    copy_webp_tree(garden_source, images_out / "dagarden")
    copy_webp_tree(cutscenes_source, images_out / "cutscenes")

    # Credits extras contains unrelated media and is deliberately excluded.
    # Only the official UI atlas/art, contributor portraits, and country flags
    # are included in the browser build.
    credits_out = images_out / "credits"
    credits_out.mkdir(parents=True, exist_ok=True)
    for item in sorted(credits_source.iterdir(), key=lambda p: p.name.casefold()):
        if item.is_file() and item.suffix.casefold() in {".webp", ".xml", ".json", ".txt"}:
            shutil.copy2(item, credits_out / item.name)
    for folder in ("icons", "countries"):
        copy_webp_tree(credits_source / folder, credits_out / folder)

    achievement_icons = source_root / "assets/embed/exe/extras/achievements/icons"
    copy_webp_tree(achievement_icons, images_out / "achievements")
    if not (images_out / "achievements/locked.webp").is_file():
        raise SystemExit("The original locked achievement icon is missing.")

    def make_bio_portrait(atlas_image: Image.Image, atlas_frames: dict,
                          variant: dict, parent: dict, file_stem: str,
                          variant_index: int) -> str:
        char_id = str(variant.get("char") or parent.get("char") or "").strip()
        mod_id = str(variant.get("mod") or parent.get("mod") or "").strip()
        if not char_id:
            return ""

        frame = None
        keys = []
        if mod_id:
            keys.append(f"{mod_id.upper()}|{char_id}")
            keys.append(f"{mod_id}|{char_id}")
        keys.extend(key for key in atlas_frames.keys()
                    if key.split("|", 1)[-1].casefold() == char_id.casefold())

        seen = set()
        for key in keys:
            if key in seen:
                continue
            seen.add(key)
            frame = atlas_frames.get(key)
            if frame is not None:
                break
            for atlas_key, atlas_value in atlas_frames.items():
                if atlas_key.casefold() == key.casefold():
                    frame = atlas_value
                    break
            if frame is not None:
                break

        if not isinstance(frame, dict):
            return ""

        try:
            x, y = int(frame["x"]), int(frame["y"])
            width, height = int(frame["w"]), int(frame["h"])
            if width <= 0 or height <= 0:
                return ""
            portrait = atlas_image.crop((x, y, x + width, y + height))
        except (KeyError, TypeError, ValueError):
            return ""

        portrait_dir = images_out / "bios/portraits"
        portrait_dir.mkdir(parents=True, exist_ok=True)
        portrait_name = f"{re.sub(r'[^a-z0-9]+', '-', file_stem.casefold()).strip('-')}-{variant_index + 1}.webp"
        portrait.save(portrait_dir / portrait_name, format="WEBP", lossless=True, method=6)
        return "sonicexe-extras/bios/portraits/" + portrait_name[:-5]

    # Keep the actual full biographies and variant data. Their portrait crops
    # are taken from the source pack's own idle_atlas.webp, not recreated art.
    bios_dir = bios_source / "characters"
    if not bios_dir.is_dir():
        raise SystemExit(f"Original Character Bios directory is missing: {bios_dir}")
    atlas_json_path = bios_source / "idle_atlas.json"
    atlas_image_path = bios_source / "idle_atlas.webp"
    atlas_frames = read_json(atlas_json_path, "Character Bio portrait atlas")
    if not atlas_image_path.is_file():
        raise SystemExit(f"Original Character Bio portrait atlas is missing: {atlas_image_path}")

    bios_entries = []
    with Image.open(atlas_image_path) as atlas_source:
        atlas_image = atlas_source.convert("RGBA")
        for bio_file in sorted(bios_dir.glob("*.json"), key=lambda p: p.name.casefold()):
            bio = read_json(bio_file, f"Character Bio {bio_file.name}")
            if bio.get("bio_appear") is False:
                continue

            variants = bio.get("variants", [])
            if not isinstance(variants, list) or not variants:
                variants = [bio]
            output_variants = []
            for variant_index, variant in enumerate(variants):
                if not isinstance(variant, dict):
                    continue
                name = str(variant.get("display_name") or bio.get("display_name") or bio_file.stem).strip()
                portrait = make_bio_portrait(
                    atlas_image, atlas_frames, variant, bio, bio_file.stem, variant_index
                )
                output_variants.append({
                    "name": name,
                    "bio": str(variant.get("bio") or bio.get("bio") or "").strip(),
                    "artist": str(variant.get("artist") or bio.get("artist") or "").strip(),
                    "icon": str(variant.get("icon") or bio.get("icon") or ""),
                    "mod": str(variant.get("mod") or bio.get("mod") or ""),
                    "char": str(variant.get("char") or bio.get("char") or ""),
                    "portrait": portrait,
                    "scale": variant.get("char_scale", bio.get("char_scale", 0.5)),
                    "flip_x": bool(variant.get("flip_x", bio.get("flip_x", False))),
                    "char_angle": variant.get("char_angle", bio.get("char_angle", 0)),
                    "char_offset": variant.get("char_offset", bio.get("char_offset", [300, 100])),
                    "icon_offset": variant.get("icon_offset", bio.get("icon_offset", [786, 425])),
                })

            if output_variants:
                bios_entries.append({
                    "name": str(bio.get("display_name") or bio_file.stem).strip(),
                    "list_position": int(bio.get("list_position", 9999)),
                    "variants": output_variants,
                })
        atlas_image.close()

    bios_entries.sort(key=lambda item: (item["list_position"], item["name"].casefold()))
    write_entries("bios", bios_entries)

    # D.A. Garden only lists chart+instrumental pairs imported into this build.
    garden_path = garden_source / "dagarden_order.json"
    garden_data = read_json(garden_path, "D.A. Garden order")
    imported_by_key = {fmt_song(name): name for name in source_manifest.keys()}
    garden_entries = []
    for source_name in garden_data.get("order", []):
        song_key = fmt_song(source_name)
        output_song = imported_by_key.get(song_key)
        if not output_song:
            continue
        cover_file = garden_source / "cover" / f"{song_key}.webp"
        cover = "sonicexe-extras/dagarden/cover/" + song_key if cover_file.is_file() else ""
        garden_entries.append({
            "name": str(source_name).replace("-", " ").upper(),
            "song": output_song,
            "cover": cover,
        })
    if not any(entry["song"] == "yourself" for entry in garden_entries):
        raise SystemExit("Yourself is missing from the D.A. Garden song catalogue.")
    write_entries("dagarden", garden_entries)

    # All cutscene entries are retained only when their original video made it
    # into the HTML5 asset tree, so buttons never point at absent files.
    cutscene_path = cutscenes_source / "video.json"
    cutscene_data = read_json(cutscene_path, "Cutscene index")
    cutscene_entries = []
    for item in cutscene_data.get("videos", []):
        if not isinstance(item, dict):
            continue
        raw_path = str(item.get("path") or "").replace("\\", "/")
        match = re.match(r"^(?:contents|contents_file|embedded_contents_file)/([^/]+)/videos/(.+)$", raw_path, re.I)
        if not match:
            continue
        pack, relative = match.group(1), Path(match.group(2))
        if ".." in relative.parts:
            continue
        relative_key = Path("videos") / pack_key(pack) / relative
        if not (output_assets / relative_key).is_file():
            continue
        cutscene_entries.append({
            "name": str(item.get("displayName") or item.get("name") or relative.stem),
            "song": str(item.get("name") or relative.stem),
            "path": "assets/" + relative_key.as_posix(),
        })
    write_entries("cutscenes", cutscene_entries)

    # Original 49 achievements and their actual matching icon filenames.
    achievements_path = source_root / "assets/embed/exe/extras/achievements/achievements.json"
    achievement_data = read_json(achievements_path, "Achievements")
    achievement_entries = []
    for item in achievement_data if isinstance(achievement_data, list) else []:
        if not isinstance(item, dict):
            continue
        achievement_id = str(item.get("id") or "")
        icon = "sonicexe-extras/achievements/" + achievement_id
        if not (images_out / "achievements" / f"{achievement_id}.webp").is_file():
            icon = "sonicexe-extras/achievements/locked"
        achievement_entries.append({
            "name": str(item.get("name") or achievement_id or "Achievement"),
            "description": str(item.get("description") or ""),
            "id": achievement_id,
            "secret": bool(item.get("secret", False)),
            "icon": icon,
        })
    write_entries("achievements", achievement_entries)

    # Include the full credits text and matching portrait/flag/social metadata.
    credits_path = credits_source / "credits.json"
    credits_data = read_json(credits_path, "Credits")
    credits_entries = []
    if isinstance(credits_data, dict):
        for section, people in credits_data.items():
            if not isinstance(people, list):
                continue
            for person in people:
                if not isinstance(person, dict) or not person.get("name"):
                    continue
                icon_id = str(person.get("icon") or "").strip()
                nation_id = str(person.get("nation") or "").strip()
                icon_path = f"sonicexe-extras/credits/icons/{icon_id}" if icon_id else ""
                nation_path = f"sonicexe-extras/credits/countries/{nation_id}" if nation_id else ""
                credits_entries.append({
                    "name": str(person.get("name")),
                    "role": str(person.get("description") or ""),
                    "section": str(section).replace("_", " ").title(),
                    "quote": str(person.get("quote") or ""),
                    "icon": icon_path,
                    "nation": nation_path,
                    "twitter": str(person.get("twitter") or ""),
                    "youtube": str(person.get("youtube") or ""),
                    "discord": str(person.get("discord") or ""),
                    "kofi": str(person.get("kofi") or ""),
                    "colors": person.get("colors") or [],
                })
    write_entries("credits", credits_entries)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: import_sonicexe_expanded_content.py exe-source-root engine/assets")
    source_root = Path(sys.argv[1])
    output_assets = Path(sys.argv[2])

    # Bring over every original MP4/WebM cutscene from the expanded fan-mod
    # repository. The manifest is generated from Git's complete tree so sparse
    # checkout cannot silently omit video files.
    video_manifest_file = output_assets.parent / "sonicexe-pack-videos.json"
    if not video_manifest_file.is_file():
        raise SystemExit(f"Video manifest is missing: {video_manifest_file}")
    video_manifest = json.loads(video_manifest_file.read_text(encoding="utf-8-sig"))
    video_extensions = {".mp4", ".webm", ".m4v", ".mov"}
    copied_videos = 0

    for relative_name in video_manifest.get("__global__", []):
        relative = Path(relative_name)
        if relative.suffix.casefold() not in video_extensions or ".." in relative.parts:
            raise SystemExit(f"Unsafe or unsupported global video path in manifest: {relative_name}")
        source = source_root / "assets" / "videos" / relative
        if not source.is_file():
            raise SystemExit(f"Required original global video is missing: {source}")
        target = output_assets / "videos" / relative
        if not copy_file(source, target):
            raise SystemExit(f"Could not copy original global video: {source}")
        copied_videos += 1

    for pack, relative_names in video_manifest.items():
        if pack == "__global__":
            continue
        for relative_name in relative_names:
            relative = Path(relative_name)
            if relative.suffix.casefold() not in video_extensions or ".." in relative.parts:
                raise SystemExit(f"Unsafe or unsupported pack video path in manifest: {pack}/{relative_name}")
            source = next(
                (
                    source_root / branch / pack / "videos" / relative
                    for branch in ("contents_file", "embedded_contents_file")
                    if (source_root / branch / pack / "videos" / relative).is_file()
                ),
                None,
            )
            if source is None:
                raise SystemExit(f"Required original cutscene is missing from pack '{pack}': {relative_name}")
            target = output_assets / "videos" / pack_key(pack) / relative
            if not copy_file(source, target):
                raise SystemExit(f"Could not copy original cutscene: {source}")
            copied_videos += 1


    print(f"Imported original fan-mod video files: {copied_videos}.")

    # Original Freeplay background, frame, spike strip, and every supplied song cover.
    freeplay_source = source_root / "assets/exe/freeplayassets"
    freeplay_output = output_assets / "shared/images/sonicexe-freeplay"
    freeplay_count = copy_webp_tree(freeplay_source, freeplay_output)
    required_freeplay_images = ("bgsonic", "spikesup", "FreeBox", "covers/placeholder")
    missing_freeplay_images = [
        stem for stem in required_freeplay_images
        if not any((freeplay_output / f"{stem}{extension}").is_file() for extension in (".webp", ".png"))
    ]
    if missing_freeplay_images:
        raise SystemExit("Original Freeplay assets were not imported: " + ", ".join(missing_freeplay_images))

    # Original Sonic.EXE data-select assets: six cloud layers, animated static,
    # the DATA SELECT heading, character animation, boxes, arrows, and lock.
    story_source = source_root / "assets/exe/story"
    story_output = output_assets / "shared/images/sonicexe-story"
    story_count = copy_webp_tree(story_source, story_output)
    cover_source = source_root / "assets/exe/cover"
    story_covers = story_output / "covers"
    story_cover_count = copy_webp_tree(cover_source, story_covers)

    # "Yourself" is a real standalone track in the STORY MODE content pack.
    # Its cover is used in Freeplay; it is not a fifth Story Mode chapter.
    yourself_cover = cover_source / "yourself.webp"
    if not yourself_cover.is_file():
        raise SystemExit("Original Yourself Freeplay cover is missing: " + str(yourself_cover))
    copy_webp_image(yourself_cover, freeplay_output / "covers" / "yourself")
    required_story_files = (
        "SMMStatic.xml", "screenstatic.xml", "dataselect.xml",
        "bf_menu.xml", "cuadro.xml", "padLock.xml",
    )
    required_story_images = (
        "SMMStatic", "screenstatic", "dataselect", "greybox", "yellowbox",
        "bf_menu", "cuadro", "arrow", "gf", "padLock",
        "covers/too-slow", "covers/you-cant-run",
        "covers/triple-trouble", "covers/final-escape",
    )
    missing_story_files = [name for name in required_story_files if not (story_output / name).is_file()]
    missing_story_images = [
        stem for stem in required_story_images
        if not any((story_output / f"{stem}{extension}").is_file() for extension in (".webp", ".png"))
    ]
    if missing_story_files or missing_story_images:
        missing = missing_story_files + missing_story_images
        raise SystemExit("Original Story Mode artwork is incomplete: " + ", ".join(missing))

    # Import the four source Story Mode charts' soundtrack if supplied.
    story_music = source_root / "assets/exe/music/story.ogg"
    if story_music.is_file():
        convert_audio(story_music, output_assets / "shared/music/sonicexe-story.mp3")

    # This build uses EXEUNOFFICIAL as the sole chart/audio catalogue source.
    # Remove the engine template week list and any previously imported catalogue
    # so no Restored or stock-engine songs can shadow the unofficial source.
    weeks_dir = output_assets / "shared/weeks"
    weeks_dir.mkdir(parents=True, exist_ok=True)
    for old_week in weeks_dir.glob("*.json"):
        old_week.unlink()
    week_list_path = weeks_dir / "weekList.txt"
    if week_list_path.exists():
        week_list_path.unlink()
    week_ids = []
    existing_rows = set()

    cover_files = sorted((freeplay_source / "covers").glob("*.webp"), key=lambda p: p.stem.casefold())
    cover_slugs = {p.stem.casefold() for p in cover_files}
    pack_asset_counts = copy_pack_assets(source_root, output_assets)

    # The browser Too Slow HScript creates the static overlay directly, so its
    # atlas is not guaranteed to be discovered through chart asset references.
    # Copy the complete original Story Mode slow-art folder explicitly.
    slow_source = source_root / "contents_file" / "STORY MODE" / "images" / "slow"
    slow_output = output_assets / "week_assets" / "story-mode" / "images" / "slow"
    slow_art_count = copy_webp_tree(slow_source, slow_output)
    required_slow_files = (
        "screenstatic.xml", "dialogue.xml", "lyricgod.xml", "montains.xml", "ojos_tails.xml",
    )
    required_slow_images = ("screenstatic", "dialogue", "lyricgod", "montains", "ojos_tails")
    missing_slow_files = [name for name in required_slow_files if not (slow_output / name).is_file()]
    missing_slow_images = [
        stem for stem in required_slow_images
        if not any((slow_output / f"{stem}{extension}").is_file() for extension in (".webp", ".png"))
    ]
    if missing_slow_files or missing_slow_images:
        missing = missing_slow_files + missing_slow_images
        raise SystemExit("Original Too Slow stage artwork is incomplete: " + ", ".join(missing))
    print(f"Explicitly imported {slow_art_count} original Too Slow art files.")

    story_character_assets = copy_story_mode_character_assets(source_root, output_assets)
    root_characters_imported = copy_root_base_characters(source_root, output_assets)
    copied_pack_sounds = copy_pack_sounds(source_root, output_assets)
    if not (output_assets / "shared/images/noteSplashes/sonicexe-blood.png").is_file():
        install_blood_splash(source_root, output_assets, "BloodSplash", "sonicexe-blood")
    install_blood_splash(source_root, output_assets, "BloodSplashPixel", "sonicexe-blood-pixel")

    others_rows = []
    story_rows_by_slug = {}
    copied_charts = 0
    copied_audio = 0
    copied_vocals = 0
    skipped = []
    added_slugs = set()
    audio_index = {}
    source_manifest = {}

    for pack, slug, chart_path, instrumental, voices in find_playable_pairs(source_root):
        if slug in existing_rows:
            continue
        try:
            chart = json.loads(chart_path.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            skipped.append(f"{pack}/{slug} (invalid chart: {exc})")
            continue
        if isinstance(chart.get("song"), dict):
            chart = chart["song"]
        if not isinstance(chart, dict) or not isinstance(chart.get("notes"), list) or not chart["notes"]:
            skipped.append(f"{pack}/{slug} (chart has no playable note sections)")
            continue

        if pack.casefold() == "story mode" and slug in STORY_MODE_TITLES:
            display_name = STORY_MODE_TITLES[slug]
        else:
            display_name = DISPLAY_NAMES.get(slug, str(chart.get("song") or slug.replace("-", " ").title()))

        output_slug = fmt_song(display_name)
        if output_slug in added_slugs:
            # Keep same-title variants from separate official packs instead of
            # silently dropping a chart/audio pair. Story Mode is processed first.
            display_name = f"{display_name} ({pack})"
            output_slug = fmt_song(display_name)
            duplicate_number = 2
            base_output_slug = output_slug
            while output_slug in added_slugs:
                output_slug = f"{base_output_slug}-{duplicate_number}"
                duplicate_number += 1

        chart["song"] = display_name

        # The source EXEUNOFFICIAL engine assigns note ownership directly from
        # the raw lane index (0-3 player, 4-7 opponent). Keep mustHitSection intact
        # for camera/section logic and mark charts for the HTML5 runtime adapter.
        chart["sonicExeDirectLaneOwnership"] = True

        # Preserve the actual EXE pack characters, stage, note events, BPM, speed,
        # and chart note lanes. Do not replace them with generic BF/Dad/stage data.
        chart.setdefault("player1", "bf")
        chart.setdefault("player2", "dad")

        # Psych Engine treats player3 as the legacy GF slot whenever gfVersion
        # is null. Normalize literal "null" IDs and fall back to the real base
        # GF definition when a pack references a missing GF character file.
        for key in ("player3", "gfVersion"):
            value = chart.get(key)
            if isinstance(value, str) and (
                not value.strip() or value.strip().casefold() in {"null", "none"}
            ):
                chart[key] = None

        def has_pack_character(character: str) -> bool:
            if character in {"gf", "bf", "dad"}:
                return True
            if (output_assets / "shared" / "characters" / f"{character}.json").is_file():
                return True
            return any(
                (source_root / branch / pack / "characters" / f"{character}.json").is_file()
                for branch in ("embedded_contents_file", "contents_file")
            )

        gf_version = chart.get("gfVersion")
        if isinstance(gf_version, str) and gf_version.strip():
            if not has_pack_character(gf_version.strip()):
                print(f"  {display_name}: missing GF '{gf_version}', using default gf")
                chart["gfVersion"] = "gf"
        else:
            legacy_gf = chart.get("player3")
            if isinstance(legacy_gf, str) and legacy_gf.strip():
                if not has_pack_character(legacy_gf.strip()):
                    print(f"  {display_name}: missing legacy GF '{legacy_gf}', using default gf")
                    chart["player3"] = "gf"
            else:
                chart["gfVersion"] = "gf"

        chart.setdefault("bpm", 100)
        chart.setdefault("speed", 1)
        chart.setdefault("events", [])

        # The unofficial pack stores many timed events in a sibling events.json.
        # Merge those exact source events into the chart Psych Engine actually loads.
        sidecar = chart_path.parent / "events.json"
        if sidecar.is_file():
            try:
                sidecar_data = json.loads(sidecar.read_text(encoding="utf-8-sig"))
            except Exception as exc:
                raise SystemExit(f"Could not parse unofficial events file {sidecar}: {exc}")
            sidecar_song = sidecar_data.get("song", sidecar_data) if isinstance(sidecar_data, dict) else {}
            sidecar_events = sidecar_song.get("events", []) if isinstance(sidecar_song, dict) else []
            if isinstance(sidecar_events, list):
                existing_events = chart.get("events", [])
                if not isinstance(existing_events, list):
                    existing_events = []
                seen_events = {
                    json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                    for event in existing_events
                }
                for event in sidecar_events:
                    event_key = json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                    if event_key not in seen_events:
                        existing_events.append(event)
                        seen_events.add(event_key)
                existing_events.sort(
                    key=lambda event: float(event[0])
                    if isinstance(event, list) and event else 0.0
                )
                chart["events"] = existing_events

        chart["needsVoices"] = bool(voices)
        mapped_stage = copy_pack_runtime_data(source_root, output_assets, pack, slug, output_slug, chart)
        chart["stage"] = mapped_stage

        chart_output = output_assets / "shared/data" / output_slug / f"{output_slug}-hard.json"
        chart_output.parent.mkdir(parents=True, exist_ok=True)
        chart_output.write_text(
            json.dumps({"song": chart}, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        copied_charts += 1

        song_output = output_assets / "songs" / output_slug
        convert_audio(instrumental, song_output / "Inst.mp3")
        copied_audio += 1
        voice_names = []
        if voices:
            merge_vocal_stems(voices, song_output / "Voices.mp3")
            voice_names.append("Voices.mp3")
            copied_vocals += len(voices)
        if voice_names:
            audio_index[output_slug] = voice_names

        row_character = str(chart.get("player2") or chart.get("player1") or "dad")
        song_color = chart.get("freeplayColor", [146, 113, 253])
        if not isinstance(song_color, list) or len(song_color) < 3:
            song_color = [146, 113, 253]
        others_rows.append([display_name, row_character, song_color])
        if pack.casefold() == "story mode" and slug in STORY_MODE_TITLES:
            story_rows_by_slug[slug] = [STORY_MODE_TITLES[slug], row_character, song_color]
        source_manifest[output_slug] = {
            "pack": pack,
            "source_chart": chart_path.relative_to(source_root).as_posix(),
            "source_instrumental": instrumental.relative_to(source_root).as_posix(),
            "source_vocals": [voice.relative_to(source_root).as_posix() for voice in voices],
            "stage": mapped_stage,
        }
        added_slugs.add(output_slug)

    # Keep a manifest for expanded-pack vocal mixes and the restored root game's
    # ordinary Voices.mp3 tracks so HTML5 preloads the exact playable asset.
    for song_dir in sorted((p for p in (output_assets / "songs").iterdir() if p.is_dir()), key=lambda p: p.name):
        if (song_dir / "Voices.mp3").is_file():
            audio_index[song_dir.name] = ["Voices.mp3"]
        else:
            names = sorted(p.name for p in song_dir.glob("Voices*.mp3") if p.is_file())
            if names:
                audio_index[song_dir.name] = names
    # "Yourself" is part of the mod's standalone song catalogue. Keep it in
    # Others/Freeplay, separate from the four selectable Story Mode chapters.
    yourself_source = source_manifest.get("yourself")
    if not yourself_source:
        raise SystemExit("Standalone Yourself chart/audio pair was not imported.")
    if not str(yourself_source.get("source_chart", "")).endswith("/STORY MODE/data/yourself/yourself.json"):
        raise SystemExit("Yourself did not resolve to the official STORY MODE chart.")
    if not str(yourself_source.get("source_instrumental", "")).endswith("/STORY MODE/songs/yourself/Inst.ogg"):
        raise SystemExit("Yourself did not resolve to its official instrumental.")
    if not any(str(row[0]).casefold() == "yourself" for row in others_rows):
        raise SystemExit("Yourself is missing from the regular Freeplay/Others catalogue.")
    if "yourself" in story_rows_by_slug:
        raise SystemExit("Yourself must remain outside the four-chapter Story Mode selector.")

    index_file = output_assets / "shared/data/sonicexe-audio-index.json"
    index_file.parent.mkdir(parents=True, exist_ok=True)
    index_file.write_text(json.dumps(audio_index, ensure_ascii=False, separators=(",", ":")) + "\n",
                          encoding="utf-8")

    # Build Story Mode from the unofficial pack's own four chapter charts.
    missing_story = [slug for slug in STORY_MODE_TITLES if slug not in story_rows_by_slug]
    if missing_story:
        raise SystemExit(
            "Unofficial Story Mode import stopped: missing playable source chart/audio "
            "pair(s): " + ", ".join(missing_story)
        )

    story_rows = [story_rows_by_slug[slug] for slug in STORY_MODE_TITLES]
    story_week = {
        "storyName": "Sonic.EXE",
        "weekName": "Xenophanes",
        "folder": "story-mode",
        "difficulties": "Hard",
        "weekBackground": "stage",
        "weekBefore": "",
        "freeplayColor": [146, 113, 253],
        "startUnlocked": True,
        "hideStoryMode": False,
        "hideFreeplay": True,
        "weekCharacters": ["dad", "bf", "gf"],
        "songs": story_rows,
    }
    # Retain the source pack's additional week metadata when it is available,
    # while keeping the browser's four-chapter Story selector in sync.
    source_week = source_root / "embedded_contents_file/STORY MODE/weeks/WEEK SONIC.EXE.json"
    if not source_week.is_file():
        source_week = source_root / "contents_file/STORY MODE/weeks/WEEK SONIC.EXE.json"
    if source_week.is_file():
        try:
            source_week_data = json.loads(source_week.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            raise SystemExit(f"Could not parse unofficial Story Mode week {source_week}: {exc}")
        for key in ("weekBackground", "weekBefore", "weekCharacters", "bgColor", "exeTitle", "exeCover", "exeLabel"):
            if key in source_week_data:
                story_week[key] = source_week_data[key]
        story_week["weekName"] = source_week_data.get("weekName") or story_week["weekName"]
    (weeks_dir / "sonicexe-story.json").write_text(
        json.dumps(story_week, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    week_ids.append("sonicexe-story")

    # All charts and instrumental/vocal audio in this catalogue came from
    # EXEUNOFFICIAL. Keep the provenance beside the assets for build validation.
    source_manifest_path = output_assets / "shared/data/sonicexe-song-source-manifest.json"
    source_manifest_path.parent.mkdir(parents=True, exist_ok=True)
    source_manifest_path.write_text(
        json.dumps({
            "source_repository": "Wolfie1985yt/EXEUNOFFICIAL",
            "source_branch": "main",
            "songs": source_manifest,
        }, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    import_extras_browser_catalogues(source_root, output_assets, source_manifest)

    # Add one unlocked Others category containing every imported track. The
    # four Story chapters also remain available in Freeplay, like the source mod.
    if others_rows:
        others_path = weeks_dir / "others.json"
        others_data = {
            "storyName": "Others",
            "weekName": "Others",
            "difficulties": "Hard",
            "weekBackground": "",
            "weekBefore": "",
            "freeplayColor": [146, 113, 253],
            "startUnlocked": True,
            "hideStoryMode": True,
            "hideFreeplay": False,
            "weekCharacters": ["", "bf", "gf"],
            "songs": others_rows,
        }
        others_path.write_text(json.dumps(others_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        week_ids.append("others")

    if not week_ids:
        raise SystemExit("Unofficial song import stopped: no playable week data was created.")
    week_list_path.write_text("\n".join(week_ids) + "\n", encoding="utf-8")

    # Supply a genuine alias cover when one exists; only use the placeholder as a last resort.
    placeholder = freeplay_output / "covers/placeholder.webp"
    if not placeholder.is_file():
        placeholder = freeplay_output / "covers/placeholder.png"
    if not placeholder.is_file():
        raise SystemExit("Original Freeplay placeholder cover is missing.")
    for week_id in week_ids:
        week_path = weeks_dir / f"{week_id}.json"
        if not week_path.is_file():
            continue
        try:
            week_data = json.loads(week_path.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        for row in week_data.get("songs", []):
            if not isinstance(row, list) or not row:
                continue
            song_slug = fmt_song(row[0])
            target = freeplay_output / "covers" / f"{song_slug}.webp"
            if target.is_file():
                continue
            png_target = target.with_suffix(".png")
            if png_target.is_file():
                continue
            alias = COVER_ALIASES.get(song_slug)
            alias_target = freeplay_output / "covers" / f"{alias}.webp" if alias else None
            if alias_target and alias_target.is_file():
                shutil.copy2(alias_target, target)
            else:
                shutil.copy2(placeholder, target)

    print(f"Imported original EXE Freeplay art: {freeplay_count} files ({len(cover_files)} cover files scanned).")
    print(f"Imported original EXE Story Mode art: {story_count + story_cover_count} files.")
    print(f"Imported unofficial pack tracks: {len(others_rows)} (charts: {copied_charts}, MP3 instrumentals: {copied_audio}).")
    print(f"Imported unofficial Story Mode chapters: {len(story_rows)}.")
    print(f"Recorded unofficial source provenance for {len(source_manifest)} songs.")
    print(f"Imported vocal stems: {copied_vocals}; referenced pack images/atlases: {sum(pack_asset_counts.values())}; Story Mode character assets: {story_character_assets}; pack sound effects: {copied_pack_sounds}.")
    if added_slugs:
        print("Others songs: " + ", ".join(DISPLAY_NAMES.get(s, s.replace("-", " ").title()) for s in sorted(added_slugs)))
    if skipped:
        print(f"Skipped cover entries without a matching chart + instrumental or compatible chart: {len(skipped)}")
    if not others_rows:
        print("No new Others rows were added; source weeks already contain all available chart/audio pairs.")


if __name__ == "__main__":
    main()
