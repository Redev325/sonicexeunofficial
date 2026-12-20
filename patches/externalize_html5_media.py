#!/usr/bin/env python3
"""Move large EXEUNOFFICIAL media out of the GitHub Pages payload.

The compiled OpenFL manifests remain local. A small script injected into index.html
rewrites media requests to immutable raw.githubusercontent.com URLs, and the
corresponding local media files are removed only after range/CORS checks pass.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote


SOURCE_REPOSITORY = "Wolfie1985yt/EXEUNOFFICIAL"
ORIGIN = "https://sonicexeunnofficial.nxtdev.xyz"


def pack_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")


def is_flxanimate_texture(source: Path) -> bool:
    if (source.parent / "Animation.json").is_file():
        return True
    return any(source.parent.glob("spritemap*.json"))


def raw_url(revision: str, source_relative: str) -> str:
    encoded = quote(source_relative.replace("\\", "/").lstrip("/"), safe="/-_.~")
    return f"https://raw.githubusercontent.com/{SOURCE_REPOSITORY}/{revision}/{encoded}"


def load_json(path: Path, label: str):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise SystemExit(f"Cannot read {label} at {path}: {exc}") from exc


def resolve_pack_file(source_root: Path, pack: str, category: str, relative: Path) -> Path | None:
    for branch in ("contents_file", "embedded_contents_file"):
        candidate = source_root / branch / pack / category / relative
        if candidate.is_file():
            return candidate
    return None


def probe_url(url: str, label: str) -> None:
    command = [
        "curl", "--silent", "--show-error", "--location", "--max-time", "45",
        "--dump-header", "-", "--output", "/dev/null",
        "--header", f"Origin: {ORIGIN}",
        "--header", "Range: bytes=0-1023",
        url,
    ]
    try:
        result = subprocess.run(command, check=False, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise SystemExit("curl is required to validate remote media hosting.") from exc
    if result.returncode != 0:
        raise SystemExit(f"Remote media probe failed for {label}: {result.stderr[-1500:]}")
    header_blocks = re.split(r"\r?\n\r?\n", result.stdout)
    headers = header_blocks[-2] if len(header_blocks) > 1 else result.stdout
    statuses = re.findall(r"(?im)^HTTP/\S+\s+(\d{3})", result.stdout)
    if not statuses:
        raise SystemExit(f"Remote media probe for {label} returned no HTTP status.")
    status = int(statuses[-1])
    if status != 206:
        raise SystemExit(
            f"Remote media host did not honor byte-range requests for {label} "
            f"(HTTP {status}); keeping the local media files."
        )
    if not re.search(r"(?im)^access-control-allow-origin:\s*(\*|" + re.escape(ORIGIN) + r")\s*$", headers):
        raise SystemExit(
            f"Remote media host did not return an approved CORS header for {label}; "
            "keeping the local media files."
        )
    print(f"Verified CORS and byte-range support: {label}.")


def js_bootstrap(mapping: dict[str, str]) -> str:
    encoded_map = json.dumps(mapping, ensure_ascii=False, separators=(",", ":"))
    return r"""
<script id="sonicexe-remote-media-bootstrap">
(function () {
  "use strict";
  var mediaMap = __SONICEXE_MEDIA_MAP__;
  window.sonicEXERemoteMediaMap = mediaMap;

  function rewriteMediaURL(value) {
    if (typeof value !== "string" || value.length === 0) return value;
    var parsed;
    try {
      parsed = new URL(value, document.baseURI);
    } catch (_) {
      return value;
    }
    if (parsed.origin !== window.location.origin) return value;

    var key;
    try {
      key = decodeURIComponent(parsed.pathname).replace(/^\/+/, "");
    } catch (_) {
      key = parsed.pathname.replace(/^\/+/, "");
    }
    return Object.prototype.hasOwnProperty.call(mediaMap, key) ? mediaMap[key] : value;
  }
  window.sonicEXERemoteMediaURL = rewriteMediaURL;

  var originalXHROpen = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function () {
    if (arguments.length > 1) arguments[1] = rewriteMediaURL(String(arguments[1]));
    return originalXHROpen.apply(this, arguments);
  };

  if (typeof window.fetch === "function") {
    var originalFetch = window.fetch;
    window.fetch = function (input, init) {
      if (typeof input === "string") {
        input = rewriteMediaURL(input);
      } else if (typeof Request !== "undefined" && input instanceof Request) {
        var rewritten = rewriteMediaURL(input.url);
        if (rewritten !== input.url) input = new Request(rewritten, input);
      }
      return originalFetch.call(this, input, init);
    };
  }

  function wrapSourceProperty(prototype, setCrossOrigin) {
    if (!prototype) return;
    var descriptor = Object.getOwnPropertyDescriptor(prototype, "src");
    if (!descriptor || !descriptor.get || !descriptor.set || !descriptor.configurable) return;
    Object.defineProperty(prototype, "src", {
      configurable: descriptor.configurable,
      enumerable: descriptor.enumerable,
      get: descriptor.get,
      set: function (value) {
        var rewritten = rewriteMediaURL(String(value));
        if (rewritten !== value && setCrossOrigin) setCrossOrigin(this);
        return descriptor.set.call(this, rewritten);
      }
    });
  }

  wrapSourceProperty(window.HTMLImageElement && HTMLImageElement.prototype, function (element) {
    element.crossOrigin = "anonymous";
  });
  wrapSourceProperty(window.HTMLMediaElement && HTMLMediaElement.prototype, function (element) {
    element.crossOrigin = "anonymous";
  });
  wrapSourceProperty(window.HTMLSourceElement && HTMLSourceElement.prototype, function (element) {
    var parent = element.parentElement;
    if (parent && parent instanceof HTMLMediaElement) parent.crossOrigin = "anonymous";
  });

  var originalSetAttribute = Element.prototype.setAttribute;
  Element.prototype.setAttribute = function (name, value) {
    if (String(name).toLowerCase() === "src") {
      var rewritten = rewriteMediaURL(String(value));
      if (rewritten !== value) {
        if (this instanceof HTMLImageElement || this instanceof HTMLMediaElement) {
          this.crossOrigin = "anonymous";
        } else if (this instanceof HTMLSourceElement && this.parentElement instanceof HTMLMediaElement) {
          this.parentElement.crossOrigin = "anonymous";
        }
        value = rewritten;
      }
    }
    return originalSetAttribute.call(this, name, value);
  };

  console.info("[Sonic.EXE] Remote media routing ready (" + Object.keys(mediaMap).length + " assets).");
})();
</script>
""".replace("__SONICEXE_MEDIA_MAP__", encoded_map)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--output-root", required=True, type=Path)
    parser.add_argument("--pack-assets", required=True, type=Path)
    parser.add_argument("--pack-sounds", required=True, type=Path)
    parser.add_argument("--pack-videos", required=True, type=Path)
    parser.add_argument("--song-source-manifest", required=True, type=Path)
    parser.add_argument("--source-revision", required=True)
    args = parser.parse_args()

    source_root = args.source_root.resolve()
    output_root = args.output_root.resolve()
    revision = args.source_revision.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise SystemExit(f"Expected a full 40-character source commit SHA, received {revision!r}.")
    if not source_root.is_dir() or not output_root.is_dir():
        raise SystemExit("Source checkout and compiled HTML5 output directories must exist.")

    pack_assets = load_json(args.pack_assets, "pack image manifest")
    pack_sounds = load_json(args.pack_sounds, "pack sound manifest")
    pack_videos = load_json(args.pack_videos, "pack video manifest")
    song_manifest = load_json(args.song_source_manifest, "song source manifest")
    songs = song_manifest.get("songs", {})
    mapping: dict[str, str] = {}
    categories: dict[str, dict[str, int]] = {}
    removals: dict[str, Path] = {}

    def add_mapping(local_relative: str, source: Path, category: str, require_size_match: bool = False) -> None:
        local_relative = Path(local_relative).as_posix().lstrip("/")
        local_file = output_root / local_relative
        if not local_file.is_file():
            return
        try:
            source_relative = source.resolve().relative_to(source_root).as_posix()
        except ValueError:
            raise SystemExit(f"Refusing to externalize a file outside the pinned source checkout: {source}")
        if not source.is_file():
            raise SystemExit(f"Mapped source media is missing: {source}")
        if require_size_match and source.stat().st_size != local_file.stat().st_size:
            print(f"Keeping transformed or mismatched media local: {local_relative}")
            return
        url = raw_url(revision, source_relative)
        previous = mapping.get(local_relative)
        if previous is not None and previous != url:
            raise SystemExit(f"Conflicting remote source mappings for {local_relative}.")
        mapping[local_relative] = url
        removals[local_relative] = local_file
        stats = categories.setdefault(category, {"files": 0, "bytes": 0})
        if previous is None:
            stats["files"] += 1
            stats["bytes"] += local_file.stat().st_size

    # Original pack WebP images are copied byte-for-byte. FlxAnimate atlas
    # textures are PNG-converted by the importer and intentionally remain local.
    for pack, entries in pack_assets.items():
        if pack == "__shared__":
            continue
        if pack == "__root_shared__":
            source_base = source_root / "assets" / "shared" / "images"
            output_base = Path("assets/shared/images")
            for entry in entries:
                relative = Path(entry)
                source = source_base / relative
                if relative.suffix.casefold() != ".webp" or is_flxanimate_texture(source):
                    continue
                add_mapping((output_base / relative).as_posix(), source, "images", require_size_match=True)
            continue

        for entry in entries:
            embedded = isinstance(entry, str) and entry.startswith("@embedded/")
            relative = Path(entry.removeprefix("@embedded/") if embedded else entry)
            if relative.suffix.casefold() != ".webp":
                continue
            branch = "embedded_contents_file" if embedded else "contents_file"
            source = source_root / branch / pack / "images" / relative
            if not source.is_file() or is_flxanimate_texture(source):
                continue
            destination = Path("assets") / pack_key(pack) / "images" / relative
            add_mapping(destination.as_posix(), source, "images", require_size_match=True)

    # Song MP3 aliases are routed to the original source OGG/MP3 when there is
    # one source stem. Multi-stem vocals stay local because the importer mixes
    # them into a single playable Voices.mp3.
    for slug, source_info in songs.items():
        instrumental_name = source_info.get("source_instrumental")
        if instrumental_name:
            source = source_root / instrumental_name
            add_mapping(f"assets/songs/{slug}/Inst.mp3", source, "song-audio")
        vocals = source_info.get("source_vocals") or []
        if len(vocals) == 1:
            source = source_root / vocals[0]
            add_mapping(f"assets/songs/{slug}/Voices.mp3", source, "song-audio")

    # Per-pack music and sound effects use the same original source media.
    for pack, entries in pack_sounds.items():
        for entry in entries:
            relative = Path(entry)
            if len(relative.parts) < 2 or relative.parts[0] not in {"sounds", "music"}:
                continue
            source = resolve_pack_file(source_root, pack, relative.parts[0], Path(*relative.parts[1:]))
            if source is None:
                continue
            category = relative.parts[0]
            relative_asset = Path(*relative.parts[1:])
            pack_id = pack_key(pack)
            add_mapping(
                (Path("assets") / pack_id / category / relative_asset.with_suffix(".mp3")).as_posix(),
                source,
                "pack-audio",
            )
            add_mapping(
                (Path("assets") / pack_id / category / Path(str(relative_asset) + ".mp3")).as_posix(),
                source,
                "pack-audio",
            )
            if pack.casefold() == "story mode":
                add_mapping(
                    (Path("assets/story-mode") / category / relative_asset.with_suffix(".mp3")).as_posix(),
                    source,
                    "pack-audio",
                )

    # Videos use the game's existing Paths.video() key. The browser-side src
    # hook redirects those paths to the pinned original files.
    for pack, entries in pack_videos.items():
        if pack == "__global__":
            for entry in entries:
                relative = Path(entry)
                source = source_root / "assets" / "videos" / relative
                add_mapping((Path("assets/videos") / relative).as_posix(), source, "videos", require_size_match=True)
        else:
            for entry in entries:
                relative = Path(entry)
                source = resolve_pack_file(source_root, pack, "videos", relative)
                if source is None:
                    raise SystemExit(f"Video listed in the pack manifest cannot be found: {pack}/{entry}")
                destination = Path("assets/videos") / pack_key(pack) / relative
                add_mapping(destination.as_posix(), source, "videos", require_size_match=True)

    # Do not remove files until all three media classes have passed CORS and
    # HTTP range checks. Those are important for WebAudio and seekable videos.
    sample_categories = ("song-audio", "images", "videos")
    for category in sample_categories:
        candidates = [
            (output_root / key, url)
            for key, url in mapping.items()
            if categories.get(category, {}).get("files", 0) > 0
        ]
        if category == "song-audio":
            candidates = [(output_root / key, url) for key, url in mapping.items()
                          if key.startswith("assets/songs/")]
        elif category == "images":
            candidates = [(output_root / key, url) for key, url in mapping.items()
                          if key.endswith(".webp")]
        else:
            candidates = [(output_root / key, url) for key, url in mapping.items()
                          if key.startswith("assets/videos/")]
        if not candidates:
            raise SystemExit(f"No remote media candidates were generated for {category}.")
        _, sample_url = max(candidates, key=lambda pair: pair[0].stat().st_size if pair[0].is_file() else 0)
        probe_url(sample_url, category)

    required_minimums = {"song-audio": 300 * 1024 * 1024, "images": 300 * 1024 * 1024, "videos": 300 * 1024 * 1024}
    for category, minimum in required_minimums.items():
        actual = categories.get(category, {}).get("bytes", 0)
        if actual < minimum:
            raise SystemExit(
                f"Only {actual / (1024 * 1024):.1f} MiB of {category} is safely mappable; "
                f"expected at least {minimum / (1024 * 1024):.0f} MiB. No local files were removed."
            )

    page = output_root / "index.html"
    if not page.is_file():
        raise SystemExit(f"Compiled HTML5 entry page is missing: {page}")
    html = page.read_text(encoding="utf-8")
    marker = 'id="sonicexe-remote-media-bootstrap"'
    if marker in html:
        raise SystemExit("Remote media bootstrap is already present in index.html.")
    insertion = html.lower().rfind("</head>")
    if insertion < 0:
        raise SystemExit("Cannot add remote media routing: index.html has no closing head tag.")
    html = html[:insertion] + "\n" + js_bootstrap(mapping) + "\n" + html[insertion:]
    page.write_text(html, encoding="utf-8")

    removed_bytes = 0
    for local_relative, local_file in sorted(removals.items()):
        if local_file.is_file():
            removed_bytes += local_file.stat().st_size
            local_file.unlink()

    print(f"Installed pinned raw-media routing for source commit {revision}.")
    for category in sorted(categories):
        stats = categories[category]
        print(f"Externalized {stats['files']} {category} files ({stats['bytes'] / (1024 * 1024):.1f} MiB).")
    print(f"Removed {len(removals)} local media files ({removed_bytes / (1024 * 1024):.1f} MiB).")
    print(f"Remote media map contains {len(mapping)} immutable URLs.")
    print("Sound Test preview, menu, intro, PNG atlas, and multi-stem merged audio files remain local.")


if __name__ == "__main__":
    main()
