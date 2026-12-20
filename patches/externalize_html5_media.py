#!/usr/bin/env python3
"""Route original song audio, WebP art, and cutscenes to pinned source URLs.

OpenFL manifests remain local. A small bootstrap rewrites only known media URLs
to immutable raw.githubusercontent.com paths. Local media is removed only after
CORS and HTTP byte-range checks pass for each media class.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path, PurePosixPath
from urllib.parse import quote


SOURCE_REPOSITORY = "Wolfie1985yt/EXEUNOFFICIAL"
ORIGIN = "https://sonicexeunnofficial.nxtdev.xyz"
MIB = 1024 * 1024


def pack_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")


def read_json(path: Path, label: str):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise SystemExit(f"Cannot read {label} at {path}: {exc}") from exc


def safe_source_path(value: str) -> str:
    if not isinstance(value, str):
        raise SystemExit(f"Invalid source media path: {value!r}")
    normalized = value.replace("\\", "/").lstrip("/")
    path = PurePosixPath(normalized)
    if not normalized or path.is_absolute() or ".." in path.parts:
        raise SystemExit(f"Unsafe source media path: {value!r}")
    return path.as_posix()


def source_url(revision: str, source_relative: str) -> str:
    path = quote(safe_source_path(source_relative), safe="/-_.~")
    return f"https://raw.githubusercontent.com/{SOURCE_REPOSITORY}/{revision}/{path}"


def add_mapping(
    mapping: dict[str, str],
    categories: dict[str, dict[str, int]],
    removals: dict[str, Path],
    output_root: Path,
    local_relative: str,
    source_relative: str,
    category: str,
) -> None:
    local_key = safe_source_path(local_relative)
    local_file = output_root / local_key
    if not local_file.is_file():
        return

    url = source_url(REVISION, source_relative)
    previous = mapping.get(local_key)
    if previous is not None and previous != url:
        raise SystemExit(f"Conflicting source URLs for local asset {local_key}.")
    mapping[local_key] = url
    removals[local_key] = local_file

    if previous is None:
        stats = categories.setdefault(category, {"files": 0, "bytes": 0})
        stats["files"] += 1
        stats["bytes"] += local_file.stat().st_size


def probe_url(url: str, label: str) -> None:
    marker = "__SONICEXE_HTTP_STATUS__:"
    command = [
        "curl", "--silent", "--show-error", "--location", "--max-time", "60",
        "--dump-header", "-", "--output", "/dev/null",
        "--write-out", "\n" + marker + "%{http_code}\n",
        "--header", f"Origin: {ORIGIN}",
        "--header", "Range: bytes=0-1023",
        url,
    ]
    try:
        result = subprocess.run(command, check=False, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise SystemExit("curl is required to validate remote media hosting.") from exc
    if result.returncode != 0:
        raise SystemExit(f"Remote media probe failed for {label}: {result.stderr[-2000:]}")

    before_status, separator, status_text = result.stdout.rpartition(marker)
    if not separator:
        raise SystemExit(f"Remote media probe for {label} returned no HTTP status.")
    try:
        status = int(status_text.strip().splitlines()[0])
    except (ValueError, IndexError):
        raise SystemExit(f"Remote media probe for {label} returned an invalid HTTP status.")

    header_blocks = re.split(r"\r?\n\r?\n", before_status.strip())
    final_headers = header_blocks[-1] if header_blocks else ""
    if status != 206:
        raise SystemExit(
            f"Remote media host did not honor byte-range requests for {label} "
            f"(HTTP {status}); local media files were not removed."
        )
    cors = re.search(
        r"(?im)^access-control-allow-origin:\s*(\*|" + re.escape(ORIGIN) + r")\s*$",
        final_headers,
    )
    if not cors:
        raise SystemExit(
            f"Remote media host did not return an approved CORS header for {label}; "
            "local media files were not removed."
        )
    print(f"Verified CORS and byte-range support for {label}.")


def js_bootstrap(media_map: dict[str, str]) -> str:
    encoded_map = json.dumps(media_map, ensure_ascii=False, separators=(",", ":"))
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

  function wrapSourceProperty(prototype, beforeSet) {
    if (!prototype) return;
    var descriptor = Object.getOwnPropertyDescriptor(prototype, "src");
    if (!descriptor || !descriptor.get || !descriptor.set || !descriptor.configurable) return;
    Object.defineProperty(prototype, "src", {
      configurable: descriptor.configurable,
      enumerable: descriptor.enumerable,
      get: descriptor.get,
      set: function (value) {
        var rewritten = rewriteMediaURL(String(value));
        if (rewritten !== value && beforeSet) beforeSet(this);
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

  console.info("[Sonic.EXE] Remote media routing ready (" + Object.keys(mediaMap).length + " original assets).");
})();
</script>
""".replace("__SONICEXE_MEDIA_MAP__", encoded_map)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", required=True, type=Path)
    parser.add_argument("--pack-assets", required=True, type=Path)
    parser.add_argument("--pack-videos", required=True, type=Path)
    parser.add_argument("--song-source-manifest", required=True, type=Path)
    parser.add_argument("--source-revision", required=True)
    args = parser.parse_args()

    global REVISION
    REVISION = args.source_revision.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", REVISION):
        raise SystemExit(f"Expected a full 40-character source commit SHA, received {REVISION!r}.")

    output_root = args.output_root.resolve()
    if not output_root.is_dir():
        raise SystemExit(f"Compiled HTML5 output directory does not exist: {output_root}")

    pack_assets = read_json(args.pack_assets, "pack image manifest")
    pack_videos = read_json(args.pack_videos, "pack video manifest")
    song_manifest = read_json(args.song_source_manifest, "song source manifest")
    songs = song_manifest.get("songs", {})

    mapping: dict[str, str] = {}
    categories: dict[str, dict[str, int]] = {}
    removals: dict[str, Path] = {}

    # Original WebP artwork is byte-preserved by the importer. FlxAnimate
    # textures are converted to PNG, so their .webp local path does not exist
    # and is naturally excluded here.
    for pack, entries in pack_assets.items():
        if pack == "__shared__":
            for entry in entries:
                relative = Path(entry)
                if relative.suffix.casefold() != ".webp":
                    continue
                add_mapping(
                    mapping, categories, removals, output_root,
                    (Path("assets/shared/images") / relative).as_posix(),
                    (Path("contents_file/images") / relative).as_posix(),
                    "images",
                )
            continue

        if pack == "__root_shared__":
            for entry in entries:
                relative = Path(entry)
                if relative.suffix.casefold() != ".webp":
                    continue
                source = (Path("assets/shared/images") / relative).as_posix()
                add_mapping(
                    mapping, categories, removals, output_root,
                    source, source, "images",
                )
            continue

        for entry in entries:
            embedded = isinstance(entry, str) and entry.startswith("@embedded/")
            relative = Path(entry.removeprefix("@embedded/") if embedded else entry)
            if relative.suffix.casefold() != ".webp":
                continue
            branch = "embedded_contents_file" if embedded else "contents_file"
            source = (Path(branch) / pack / "images" / relative).as_posix()
            local = (Path("assets") / pack_key(pack) / "images" / relative).as_posix()
            add_mapping(mapping, categories, removals, output_root, local, source, "images")

    # Every song row in the provenance manifest records the actual source
    # instrumental and vocal paths used by the importer. Single-stem vocals can
    # be served directly; multi-stem vocals stay local as their mixed output.
    for slug, source_info in songs.items():
        instrumental = source_info.get("source_instrumental")
        if instrumental:
            add_mapping(
                mapping, categories, removals, output_root,
                f"assets/songs/{slug}/Inst.mp3", instrumental, "song-audio",
            )
        vocals = source_info.get("source_vocals") or []
        if len(vocals) == 1:
            add_mapping(
                mapping, categories, removals, output_root,
                f"assets/songs/{slug}/Voices.mp3", vocals[0], "song-audio",
            )

    # Global videos have their source path in assets/videos. Pack entries now
    # carry @embedded/ when the exact source was in embedded_contents_file.
    for pack, entries in pack_videos.items():
        if pack == "__global__":
            for entry in entries:
                relative = Path(entry)
                source = (Path("assets/videos") / relative).as_posix()
                add_mapping(mapping, categories, removals, output_root, source, source, "videos")
            continue

        for entry in entries:
            embedded = isinstance(entry, str) and entry.startswith("@embedded/")
            relative = Path(entry.removeprefix("@embedded/") if embedded else entry)
            branch = "embedded_contents_file" if embedded else "contents_file"
            source = (Path(branch) / pack / "videos" / relative).as_posix()
            local = (Path("assets/videos") / pack_key(pack) / relative).as_posix()
            add_mapping(mapping, categories, removals, output_root, local, source, "videos")

    minimums = {
        "song-audio": 300 * MIB,
        "images": 300 * MIB,
        "videos": 300 * MIB,
    }
    for category, minimum in minimums.items():
        stats = categories.get(category, {"files": 0, "bytes": 0})
        if stats["bytes"] < minimum:
            raise SystemExit(
                f"Only {stats['bytes'] / MIB:.1f} MiB of {category} can be externalized; "
                f"at least {minimum / MIB:.0f} MiB is required. No files were removed."
            )

    samples = {}
    for category in minimums:
        candidates = [
            (local, url)
            for local, url in mapping.items()
            if local in removals and categories.get(category, {}).get("files", 0) > 0
            and (
                (category == "song-audio" and local.startswith("assets/songs/"))
                or (category == "images" and local.endswith(".webp"))
                or (category == "videos" and local.startswith("assets/videos/"))
            )
        ]
        if not candidates:
            raise SystemExit(f"No remote-media probe candidate was found for {category}.")
        candidates.sort(key=lambda pair: removals[pair[0]].stat().st_size, reverse=True)
        samples[category] = candidates[0][1]

    # Check each host media class before touching the local files.
    for category, url in samples.items():
        probe_url(url, category)

    page = output_root / "index.html"
    if not page.is_file():
        raise SystemExit(f"Compiled HTML5 entry page is missing: {page}")
    html = page.read_text(encoding="utf-8")
    marker = 'id="sonicexe-remote-media-bootstrap"'
    if marker in html:
        raise SystemExit("Remote media bootstrap is already present in index.html.")
    insertion = html.lower().rfind("</head>")
    if insertion < 0:
        raise SystemExit("Cannot install remote media routing: index.html has no closing head tag.")
    html = html[:insertion] + "\n" + js_bootstrap(mapping) + "\n" + html[insertion:]
    page.write_text(html, encoding="utf-8")

    removed_bytes = 0
    for local_relative, local_file in sorted(removals.items()):
        if local_file.is_file():
            removed_bytes += local_file.stat().st_size
            local_file.unlink()

    print(f"Using pinned EXEUNOFFICIAL source revision {REVISION}.")
    for category in sorted(categories):
        stats = categories[category]
        print(
            f"Externalized {stats['files']} {category} files "
            f"({stats['bytes'] / MIB:.1f} MiB)."
        )
    print(
        f"Removed {len(removals)} local media files "
        f"({removed_bytes / MIB:.1f} MiB)."
    )
    print(f"Remote media map contains {len(mapping)} immutable source URLs.")
    print("Menu, intro, Sound Test preview, PNG atlas, and multi-stem merged audio files remain local.")


if __name__ == "__main__":
    main()
