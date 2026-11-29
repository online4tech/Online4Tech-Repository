#!/usr/bin/env python3
"""Online4Tech gaps import: multiboot, bootlogos, images and softcams.

Reads tools/catalog/gaps-sources.json (the list of source repositories,
folders and categories) and imports the packages into Online4Tech-Repository:

- Packages (.ipk / .tar.gz) are uploaded as GitHub Release assets, one
  release per category (tag o4t-gaps-<category>-library-<date>).
- Install scripts (.sh) are copied as inert text files and are NEVER executed.
- Image download links are written to catalog/images-links.json (no binaries).
- Catalog metadata (plugins/<id>/addon.json, latest.json, SOURCE.md) is
  written under the Online4Tech name, with the original developer and the
  original source repository credited on every entry.

Only metadata is committed to git; package bytes live in Releases.
"""
from __future__ import annotations
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

# --- Online4Tech identity (kept in every script and every metadata file) ---
BRAND = "Online4Tech"
BRAND_SLUG = "o4t"
ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "tools" / "catalog" / "gaps-sources.json"
TARGET = os.getenv("TARGET_REPO", "online4tech/Online4Tech-Repository")
TOKEN = os.environ["GITHUB_TOKEN"]
API = "https://api.github.com"
SESSION = requests.Session()
SESSION.headers.update({
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
})
WORK = Path(os.getenv("RUNNER_TEMP", "/tmp")) / "o4t-gaps-import"
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
PACKAGE_EXT = {".ipk", ".tar.gz"}
CATEGORY_TITLES = {
    "multiboot": "MultiBoot",
    "bootlogos": "Bootlogos",
    "images": "Images",
    "softcams": "Softcams",
}


def api(method, url, **kwargs):
    if not url.startswith("http"):
        url = API + url
    for attempt in range(5):
        response = SESSION.request(method, url, timeout=(30, 300), **kwargs)
        if response.status_code in (200, 201, 202, 204):
            return response
        if response.status_code in (429, 500, 502, 503, 504) and attempt < 4:
            time.sleep(8 * (attempt + 1))
            continue
        raise RuntimeError(
            f"GitHub API {method} {response.status_code}: {response.text[:600]}"
        )
    raise RuntimeError("GitHub API retry limit")


def load_config():
    with CONFIG_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def source_slug(repo_url):
    """Short stable slug for a source repo, e.g. gitlab-eliesat-softcams."""
    match = re.search(r"[:/]([^/]+)/([^/]+?)(?:\.git)?$", repo_url)
    if not match:
        return "source"
    host, name = match.group(1), match.group(2)
    host = host.replace("gitlab.com", "gitlab").replace("github.com", "github")
    return re.sub(r"[^a-z0-9]+", "-", f"{host}-{name}".lower()).strip("-")


def clone_repo(repo_url, dest):
    if dest.exists():
        shutil.rmtree(dest)
    subprocess.run(["git", "clone", "--depth", "1", repo_url, str(dest)], check=True)
    return subprocess.check_output(
        ["git", "-C", str(dest), "rev-parse", "HEAD"], text=True
    ).strip()


def addon_slug(value):
    value = value.lower().strip()
    value = re.sub(r"\.(ipk|deb)$", "", value)
    value = re.sub(r"^enigma2-plugin-(extensions-|skins-)?", "", value)
    value = re.sub(r"^skins?-", "", value)
    value = re.sub(r"[_+].*$", "", value)
    return re.sub(r"[^a-z0-9]+", "-", value).strip("-") or "unnamed-addon"


def display_name(value):
    return re.sub(r"\s+", " ", value.replace("-", " ").replace("_", " ")).strip().title()


def get_release(tag, name, body):
    try:
        return api("GET", f"/repos/{TARGET}/releases/tags/{tag}").json()
    except RuntimeError as error:
        if " 404:" not in str(error):
            raise
    return api(
        "POST",
        f"/repos/{TARGET}/releases",
        json={
            "tag_name": tag,
            "target_commitish": "main",
            "name": name,
            "body": body,
            "draft": False,
            "prerelease": False,
        },
    ).json()


def list_assets(release):
    found = {}
    page = 1
    while True:
        batch = api(
            "GET",
            f"/repos/{TARGET}/releases/{release['id']}/assets?per_page=100&page={page}",
        ).json()
        for asset in batch:
            found[asset["name"]] = asset
        if len(batch) < 100:
            break
        page += 1
    return found


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def upload_asset(release, source_path, asset_name, existing):
    size = source_path.stat().st_size
    sha = file_sha256(source_path)
    if asset_name in existing:
        old = existing[asset_name]
        if int(old.get("size", -1)) != size:
            raise RuntimeError(f"Existing asset size conflict: {asset_name}")
        old_sha = (old.get("digest") or "").lower().removeprefix("sha256:")
        if old_sha and old_sha != sha:
            raise RuntimeError(f"Existing asset SHA conflict: {asset_name}")
        return old, sha, size
    upload_url = release["upload_url"].split("{", 1)[0]
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/octet-stream",
    }
    with source_path.open("rb") as handle:
        response = requests.post(
            upload_url,
            params={"name": asset_name},
            headers=headers,
            data=handle,
            timeout=(30, 900),
        )
    if response.status_code != 201:
        raise RuntimeError(
            f"Upload failed {asset_name}: {response.status_code} {response.text[:400]}"
        )
    asset = response.json()
    if int(asset.get("size", -1)) != size:
        raise RuntimeError(f"Uploaded size mismatch: {asset_name}")
    got = (asset.get("digest") or "").lower().removeprefix("sha256:")
    if got and got != sha:
        raise RuntimeError(f"Uploaded SHA mismatch: {asset_name}")
    existing[asset_name] = asset
    return asset, sha, size


def copy_inert_scripts(source_dir, slug, out_root):
    """Copy .sh files as plain text only. They are NEVER executed."""
    copied = []
    for path in sorted(source_dir.rglob("*.sh")):
        if not path.is_file() or ".git" in path.relative_to(source_dir).parts:
            continue
        rel = path.relative_to(source_dir)
        dest = out_root / slug / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            if file_sha256(dest) != file_sha256(path):
                raise RuntimeError(
                    f"Refusing to overwrite existing script: {dest.relative_to(ROOT)}"
                )
            continue
        shutil.copy2(path, dest)
        copied.append({
            "addon_id": f"{BRAND_SLUG}-{addon_slug(rel.parts[0] if len(rel.parts) >= 2 else 'root')}",
            "source_path": rel.as_posix(),
            "target_path": dest.relative_to(ROOT).as_posix(),
            "size_bytes": path.stat().st_size,
        })
    return copied


def copy_artwork(source_dir, addon_id):
    copied = []
    for path in sorted(source_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXT:
            continue
        if path.stat().st_size <= 200 or ".git" in path.relative_to(source_dir).parts:
            continue
        dest = ROOT / "assets" / "plugins" / addon_id / path.relative_to(source_dir)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            if file_sha256(dest) != file_sha256(path):
                raise RuntimeError(
                    f"Refusing to overwrite existing artwork: {dest.relative_to(ROOT)}"
                )
            continue
        shutil.copy2(path, dest)
        copied.append({
            "kind": "plugin",
            "addon_id": addon_id,
            "source_path": path.relative_to(source_dir).as_posix(),
            "target_path": dest.relative_to(ROOT).as_posix(),
            "size_bytes": path.stat().st_size,
        })
    return copied


def version_key(filename):
    match = re.search(r"(\d+(?:\.\d+)+)", filename)
    if not match:
        return (0,)
    return tuple(int(part) for part in match.group(1).split("."))


def choose_package(variants):
    return sorted(
        variants,
        key=lambda x: (
            ("openatv" in x["original_filename"].lower()),
            x["original_filename"].lower(),
        ),
    )[-1]


def main():
    config = load_config()
    release_date = config.get("release_date", datetime.now(timezone.utc).strftime("%Y%m%d"))
    tag_prefix = config.get("release_tag_prefix", f"{BRAND_SLUG}-gaps")
    version = config.get("version", release_date)

    WORK.mkdir(parents=True, exist_ok=True)
    package_rows = []
    script_rows = []
    image_rows = []
    source_commits = {}

    for source in config["sources"]:
        repo_url = source["repo"]
        slug = source_slug(repo_url)
        developer = source.get("developer", "")
        source_dir = WORK / slug
        commit = clone_repo(repo_url, source_dir)
        source_commits[repo_url] = commit
        print(f"CLONED {repo_url} @ {commit}", flush=True)

        for entry in source.get("imports", []):
            category = entry["category"]
            folder = entry.get("folder")
            search_root = source_dir if folder is None else source_dir / folder
            if not search_root.exists():
                print(f"SKIP missing folder {repo_url} :: {folder}", flush=True)
                continue
            packages = sorted(
                p for p in search_root.rglob("*")
                if p.is_file()
                and ".git" not in p.relative_to(source_dir).parts
                and (p.suffix.lower() in PACKAGE_EXT or p.name.lower().endswith(".tar.gz"))
            )
            # Scripts and artwork are collected per source, once.
            script_rows.extend(
                copy_inert_scripts(search_root, slug, ROOT / "e2store-gaps" / "scripts")
            )
            for package in packages:
                rel = package.relative_to(source_dir)
                folder_name = rel.parts[0] if len(rel.parts) >= 2 else slug
                addon_id = f"{BRAND_SLUG}-{addon_slug(folder_name)}"
                image_rows.extend(copy_artwork(search_root, addon_id))
                package_rows.append({
                    "kind": "plugin",
                    "category": category,
                    "addon_id": addon_id,
                    "developer": developer,
                    "source_repository": repo_url,
                    "source_commit": commit,
                    "source_path": rel.as_posix(),
                    "original_filename": package.name,
                    "local_path": str(package),
                })

    if not package_rows:
        raise RuntimeError("No gap packages found in the configured sources.")

    categories = sorted({row["category"] for row in package_rows})
    releases = {}
    existing = {}
    for category in categories:
        tag = f"{tag_prefix}-{category}-library-{release_date}"
        title = CATEGORY_TITLES.get(category, display_name(category))
        releases[category] = get_release(
            tag,
            f"{BRAND} {title} Library",
            f"{BRAND} {title} packages imported from the original developer "
            f"repositories listed in tools/catalog/gaps-sources.json. "
            f"Original package bytes and filenames are preserved; every entry "
            f"credits its original developer. Hosted by {BRAND}.",
        )
        existing[category] = list_assets(releases[category])

    groups = {}
    for row in package_rows:
        category = row["category"]
        addon_id = row["addon_id"]
        package = Path(row.pop("local_path"))
        relpath = row["source_path"]
        asset_name = (
            f"{addon_id}--{re.sub(r'[^A-Za-z0-9._-]+', '-', relpath.replace('/', '__'))}"
        )
        asset, sha, size = upload_asset(
            releases[category], package, asset_name, existing[category]
        )
        row.update({
            "asset_name": asset_name,
            "size_bytes": size,
            "sha256": sha,
            "download_url": asset["browser_download_url"],
        })
        groups.setdefault(addon_id, []).append(row)
        print(f"UPLOADED {category}/{addon_id}: {package.name} ({size:,} bytes)", flush=True)

    for addon_id, variants in sorted(groups.items()):
        folder = ROOT / "plugins" / addon_id
        folder.mkdir(parents=True, exist_ok=True)
        image_root = ROOT / "assets" / "plugins" / addon_id
        images = sorted(
            p for p in image_root.rglob("*")
            if p.is_file() and p.suffix.lower() in IMAGE_EXT
        ) if image_root.exists() else []
        icon = ""
        for preferred in ("icon.png", "logo.png", "icon.webp", "logo.webp", "cover.png", "cover.webp"):
            hit = next((p for p in images if p.name.lower() == preferred), None)
            if hit:
                icon = hit.relative_to(ROOT).as_posix()
                break
        if not icon and images:
            icon = images[0].relative_to(ROOT).as_posix()
        shots = [
            p.relative_to(ROOT).as_posix()
            for p in images
            if p.relative_to(ROOT).as_posix() != icon
        ]
        chosen = choose_package(variants)
        package_format = (
            "tar.gz"
            if chosen["original_filename"].lower().endswith(".tar.gz")
            else "ipk"
        )
        developer = variants[0].get("developer", "")
        source_repo = variants[0].get("source_repository", "")
        metadata = {
            "id": addon_id,
            "name": display_name(addon_id),
            "description": (
                f"ملفات {display_name(addon_id)} — مستضافة بواسطة {BRAND}. "
                f"المطور الأصلي: {developer}. المصدر: {source_repo}."
            ),
            "version": version,
            "status": "published",
            "hosted_by": BRAND,
            "developer": developer,
            "source_repository": source_repo,
            "source_commit": variants[0].get("source_commit", ""),
            "package_url": chosen["download_url"],
            "package_format": package_format,
            "icon": icon,
            "screenshots": shots,
            "supported_models": [],
            "compatibility_status": "unverified",
            "available_packages": [
                {
                    "filename": item["original_filename"],
                    "download_url": item["download_url"],
                    "sha256": item["sha256"],
                }
                for item in variants
            ],
        }
        (folder / "addon.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        latest = {
            "status": "published",
            "version": version,
            "hosted_by": BRAND,
            "developer": developer,
            "source_repository": source_repo,
            "source_commit": variants[0].get("source_commit", ""),
            "package_format": package_format,
            "package_url": chosen["download_url"],
            "sha256": chosen["sha256"],
            "compatibility_status": "unverified",
        }
        (folder / "latest.json").write_text(
            json.dumps(latest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (folder / "SOURCE.md").write_text(
            "# Source and provenance\n\n"
            f"- Hosted by: {BRAND}\n"
            f"- Original developer: {developer}\n"
            f"- Source repository: {source_repo}\n"
            f"- Source commit: {variants[0].get('source_commit', '')}\n"
            "- Original paths and SHA-256 values: catalog/e2store-gaps-import.json\n"
            "- Package payloads are unchanged. Compatibility remains unverified "
            "until tested on a receiver.\n",
            encoding="utf-8",
        )

    # Official image download links (no binaries — links only).
    links = config.get("images_links", [])
    links_path = ROOT / "catalog" / "images-links.json"
    links_path.parent.mkdir(parents=True, exist_ok=True)
    links_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "hosted_by": BRAND,
                "note": "Official Enigma2 image download links (no binaries hosted).",
                "images": links,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    ipk_count = sum(
        1 for row in package_rows
        if row["original_filename"].lower().endswith(".ipk")
    )
    tarball_count = sum(
        1 for row in package_rows
        if row["original_filename"].lower().endswith(".tar.gz")
    )
    manifest = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "hosted_by": BRAND,
        "source_repositories": source_commits,
        "source_modifications": "none",
        "ipk_count": ipk_count,
        "tarball_count": tarball_count,
        "script_count": len(script_rows),
        "image_count": len(image_rows),
        "image_links_count": len(links),
        "packages": package_rows,
        "images": image_rows,
        "scripts": script_rows,
        "release_urls": {k: v["html_url"] for k, v in releases.items()},
    }
    (ROOT / "catalog" / "e2store-gaps-import.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"IMPORT COMPLETE: {ipk_count} IPKs, {tarball_count} tarballs, "
        f"{len(script_rows)} scripts, {len(image_rows)} images, "
        f"{len(links)} image links, {len(groups)} catalog entries.",
        flush=True,
    )


if __name__ == "__main__":
    main()
