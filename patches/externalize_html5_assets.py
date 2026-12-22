#!/usr/bin/env python3
"""Move optional HTML5 media to an immutable raw-GitHub asset branch.

The main Pages bundle keeps shared assets and Story Mode assets locally.
Song audio, per-pack stage libraries, legacy week assets, and non-Story-Mode
pack videos are fetched on demand through a same-origin service worker.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
from urllib.parse import unquote


def tree_stats(root: Path) -> tuple[int, int]:
    count = 0
    total = 0
    for path in root.rglob("*"):
        if path.is_file():
            count += 1
            total += path.stat().st_size
    return count, total


def move_tree(source: Path, staging_root: Path, relative: Path, label: str) -> tuple[int, int] | None:
    if not source.is_dir():
        return None
    count, total = tree_stats(source)
    if count == 0:
        return None
    target = staging_root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise SystemExit(f"Refusing to overwrite staged asset path: {target}")
    shutil.move(str(source), str(target))
    print(f"EXTERNAL {label}: {count} files, {total / 1048576:.1f} MiB")
    return count, total



def normalize_asset_folder(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def manifest_asset_folders(manifest: Path) -> set[str]:
    """Read the actual exported asset folder names from an OpenFL library manifest."""
    try:
        payload = json.loads(manifest.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise SystemExit(f"Could not parse OpenFL library manifest {manifest}: {exc}")

    serialized = unquote(json.dumps(payload, ensure_ascii=False))
    folders = set(re.findall(r"(?:^|[\\\"'/])assets/([^/\\\"']+)(?:/|[\\\"'])", serialized))
    return {folder for folder in folders if folder and folder not in {".", ".."}}


def matching_asset_folders(assets: Path, slug: str) -> list[str]:
    """Find asset roots whose names normalize to the generated library slug."""
    if not assets.is_dir():
        return []
    expected = normalize_asset_folder(slug)
    return sorted(
        child.name for child in assets.iterdir()
        if child.is_dir() and normalize_asset_folder(child.name) == expected
    )


def manifest_route_folders(manifest: Path, assets: Path, routes: list[str]) -> set[str]:
    """Resolve exported folder names, including hyphen/underscore differences."""
    folders = manifest_asset_folders(manifest)
    if not folders:
        slug = manifest.stem.removeprefix("stage_assets_")
        folders = set(matching_asset_folders(assets, slug))
        if not folders:
            # An empty manifest has no files to move or fetch. This is a valid
            # library entry and should not fail the entire bundle publication.
            return set()

    for folder in folders:
        if f"assets/{folder}/" not in routes:
            raise SystemExit(
                f"Stage library {manifest.stem.removeprefix('stage_assets_')} "
                f"references assets/{folder}/ but that folder has no external route."
            )
    return folders


def build_stage(output: Path, staging: Path, version: str) -> None:
    if not output.is_dir():
        raise SystemExit(f"HTML5 output directory is missing: {output}")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    assets = output / "assets"
    moved_count = 0
    moved_bytes = 0
    routes: list[str] = []

    # Audio is already split into one folder per song. Keeping the same paths
    # means OpenFL's songs manifest and selected-song loader still work.
    result = move_tree(assets / "songs", staging, Path("assets/songs"), "all song audio")
    if result:
        moved_count += result[0]
        moved_bytes += result[1]
        routes.append("assets/songs/")

    # Stage libraries are separate OpenFL libraries. Story Mode stays local so
    # the four chapters and Yourself have their core art available immediately.
    manifest_root = output / "manifest"
    for manifest in sorted(manifest_root.glob("stage_assets_*.json")):
        slug = manifest.stem.removeprefix("stage_assets_")
        if slug == "story_mode":
            continue

        # OpenFL exports the directory name from StageData, not the normalized
        # library slug. A name such as "crazy-tails" therefore belongs to the
        # library "stage_assets_crazy_tails". Read the actual root from its
        # manifest instead of assuming underscores are preserved in the URL.
        folders = manifest_asset_folders(manifest)
        if not folders:
            folders = set(matching_asset_folders(assets, slug))
        for folder in sorted(folders):
            result = move_tree(
                assets / folder,
                staging,
                Path("assets") / folder,
                f"stage library {slug} ({folder})",
            )
            if result:
                moved_count += result[0]
                moved_bytes += result[1]
                routes.append(f"assets/{folder}/")

    # Keep the legacy fallback paths available, but store them remotely too.
    result = move_tree(assets / "week_assets", staging, Path("assets/week_assets"), "legacy week_assets fallback")
    if result:
        moved_count += result[0]
        moved_bytes += result[1]
        routes.append("assets/week_assets/")

    # Story Mode videos remain in the main bundle. Optional pack videos are
    # still available to Extras and song scripts through the same relative URLs.
    videos_root = assets / "videos"
    if videos_root.is_dir():
        for pack_dir in sorted(videos_root.iterdir(), key=lambda p: p.name.casefold()):
            if not pack_dir.is_dir() or pack_dir.name.casefold() == "story-mode":
                continue
            relative = Path("assets/videos") / pack_dir.name
            result = move_tree(pack_dir, staging, relative, f"optional videos {pack_dir.name}")
            if result:
                moved_count += result[0]
                moved_bytes += result[1]
                routes.append(f"assets/videos/{pack_dir.name}/")
        for folder in list(videos_root.iterdir()):
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()

    if moved_count == 0:
        raise SystemExit("No optional media assets were found to publish.")

    (staging / "asset-version.txt").write_text(version, encoding="utf-8")
    route_file = output.parent / "externalized-asset-routes.json"
    route_file.write_text(json.dumps(sorted(set(routes)), indent=2) + "\n", encoding="utf-8")
    print(f"External asset branch contents: {moved_count} files, {moved_bytes / 1048576:.1f} MiB")
    print(f"External asset route prefixes: {len(set(routes))}")


def worker_source(repository: str, commit: str, routes: list[dict[str, str]]) -> str:
    base = f"https://raw.githubusercontent.com/{repository}/{commit}/"
    routes_json = json.dumps(routes, ensure_ascii=False, separators=(",", ":"))
    return f'''/* Sonic.EXE HTML5 on-demand media router. Generated by the build workflow. */
const ASSET_ROOT = {json.dumps(base)};
const ROUTES = {routes_json};
const CACHE_NAME = {json.dumps("sonicexe-external-assets-" + commit)};
const SCOPE_PATH = new URL(self.registration.scope).pathname;

self.addEventListener("install", event => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));

function encodePath(path) {{
  return path.split("/").map(part => encodeURIComponent(part)).join("/");
}}

async function fetchExternal(request, targetUrl) {{
  const upstream = new Request(targetUrl, {{
    method: request.method,
    mode: "cors",
    credentials: "omit",
    redirect: "follow"
  }});

  // Ask for complete files even when a video element initially requested a
  // byte range. This keeps the CORS response simple and cacheable.
  const cache = await caches.open(CACHE_NAME);
  const key = new Request(targetUrl, {{method: "GET"}});
  if (request.method === "GET") {{
    const cached = await cache.match(key);
    if (cached) return cached;
  }}

  const response = await fetch(upstream);
  if (request.method === "GET" && response.ok) {{
    try {{ await cache.put(key, response.clone()); }} catch (error) {{
      console.warn("Sonic.EXE asset cache skipped:", error);
    }}
  }}
  return response;
}}

self.addEventListener("fetch", event => {{
  const request = event.request;
  if (request.method !== "GET" && request.method !== "HEAD") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  let relative;
  try {{
    relative = decodeURIComponent(url.pathname.slice(SCOPE_PATH.length)).replace(/^\\/+/, "");
  }} catch (error) {{ return; }}

  const route = ROUTES.find(item => relative.startsWith(item.prefix));
  if (!route) return;

  const targetUrl = ASSET_ROOT + encodePath(relative) + url.search;
  event.respondWith(fetchExternal(request, targetUrl).catch(error => {{
    console.error("Sonic.EXE external asset failed:", relative, error);
    return new Response("External game asset could not be loaded: " + relative, {{
      status: 502,
      headers: {{"Content-Type": "text/plain; charset=utf-8"}}
    }});
  }}));
}});
'''


def finalize(output: Path, repository: str, commit: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise SystemExit(f"Invalid GitHub repository name: {repository}")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise SystemExit(f"Invalid external asset commit SHA: {commit}")

    assets = output / "assets"
    staged_routes = output.parent / "externalized-asset-routes.json"
    if not staged_routes.is_file():
        raise SystemExit(f"External asset route list is missing: {staged_routes}")
    routes = json.loads(staged_routes.read_text(encoding="utf-8"))
    if "assets/songs/" not in routes:
        raise SystemExit("Song-audio route was not published.")
    if (assets / "songs").exists():
        raise SystemExit("Song audio was not moved out of the Pages bundle.")
    if "assets/week_assets/" in routes and (assets / "week_assets").exists():
        raise SystemExit("Legacy week_assets were not moved out of the Pages bundle.")

    for manifest in sorted((output / "manifest").glob("stage_assets_*.json")):
        slug = manifest.stem.removeprefix("stage_assets_")
        if slug == "story_mode":
            continue

        folders = manifest_asset_folders(manifest)
        if not folders:
            # Fallback to matching routes by normalized stage/library name.
            folders = {
                prefix[len("assets/"):-1]
                for prefix in routes
                if prefix.startswith("assets/")
                and normalize_asset_folder(prefix[len("assets/"):-1]) == normalize_asset_folder(slug)
            }
            if not folders:
                folders = set(matching_asset_folders(assets, slug))
        for folder in folders:
            if (assets / folder).exists():
                raise SystemExit(f"Stage library {slug} remains in the Pages bundle: assets/{folder}/.")
            if f"assets/{folder}/" not in routes:
                raise SystemExit(f"Stage library {slug} has no external route for assets/{folder}/.")

    if (assets / "videos").is_dir():
        for pack_dir in sorted((assets / "videos").iterdir(), key=lambda p: p.name.casefold()):
            if pack_dir.is_dir() and pack_dir.name.casefold() != "story-mode":
                raise SystemExit(f"Optional video pack remains in the Pages bundle: {pack_dir}")

    route_file = output / "sonicexe-asset-routes.json"
    routes = sorted(set(routes), key=lambda value: (-len(value), value))
    route_objects = [{"prefix": value} for value in routes]
    route_file.write_text(json.dumps({"commit": commit, "routes": route_objects}, indent=2) + "\n", encoding="utf-8")
    (output / "sonicexe-asset-worker.js").write_text(
        worker_source(repository, commit, route_objects), encoding="utf-8"
    )

    page = output / "index.html"
    html = page.read_text(encoding="utf-8")
    marker = 'id="sonicexe-external-assets-register"'
    if marker not in html:
        head_end = html.lower().rfind("</head>")
        if head_end < 0:
            raise SystemExit("Cannot register external assets: generated index.html has no </head>.")
        boot = '''
<script id="sonicexe-external-assets-register">
(function () {
  if (!("serviceWorker" in navigator)) {
    console.error("This browser cannot load the on-demand Sonic.EXE asset packs.");
    return;
  }
  var scope = new URL("./", window.location.href);
  var worker = new URL("sonicexe-asset-worker.js", scope).toString();
  navigator.serviceWorker.register(worker, { scope: scope.pathname })
    .then(function () { return navigator.serviceWorker.ready; })
    .then(function () {
      if (navigator.serviceWorker.controller) {
        try { sessionStorage.removeItem("sonicexe-assets-worker-reloaded"); } catch (_) {}
        return;
      }
      navigator.serviceWorker.addEventListener("controllerchange", function () {
        try {
          if (sessionStorage.getItem("sonicexe-assets-worker-reloaded") === "1") return;
          sessionStorage.setItem("sonicexe-assets-worker-reloaded", "1");
        } catch (_) {}
        window.location.reload();
      }, { once: true });
    })
    .catch(function (error) {
      console.error("Sonic.EXE on-demand asset worker could not start:", error);
    });
})();
</script>
'''
        html = html[:head_end] + boot + html[head_end:]
        page.write_text(html, encoding="utf-8")

    print(f"Installed on-demand asset worker for {len(route_objects)} route prefixes.")
    print(f"External media branch: {repository}@{commit}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    stage = sub.add_parser("stage", help="Move external media from the built HTML5 output.")
    stage.add_argument("output", type=Path)
    stage.add_argument("staging", type=Path)
    stage.add_argument("--asset-version", required=True)
    finish = sub.add_parser("finalize", help="Install the generated same-origin asset worker.")
    finish.add_argument("output", type=Path)
    finish.add_argument("--repository", required=True)
    finish.add_argument("--asset-commit", required=True)
    args = parser.parse_args()

    if args.command == "stage":
        build_stage(args.output, args.staging, args.asset_version)
    else:
        finalize(args.output, args.repository, args.asset_commit)


if __name__ == "__main__":
    main()
