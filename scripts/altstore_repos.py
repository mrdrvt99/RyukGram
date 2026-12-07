import json
import os
import re
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OWNER = "mrdrvt99"
REPO = "RyukGram"
RAW_BASE = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/main"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
API_BASE = f"https://api.github.com/repos/{OWNER}/{REPO}"
ASSET_RE = re.compile(
    r"^RyukGram_(?P<variant>sideload|noplugins)_v(?P<ver>\d+(?:\.\d+)*)"
    r"_IG(?P<ig>\d+(?:\.\d+)*)(?P<dup>-dup)?\.ipa$",
    re.IGNORECASE,
)

SOURCE = {
    "name": "RyukGram",
    "identifier": "com.mrdrvt99.ryukgram",
    "subtitle": "Instagram with RyukGram",
    "description": "AltStore/SideStore/Feather source for RyukGram (sideload + no-plugins).",
    "icon": f"{RAW_BASE}/assets/Instagram.png",
    "tint": "E1306C",
    "developer": "RyukGram",
    "min_os": "15.0",
}

VARIANTS = [
    {
        "key": "sideload",
        "name": "RyukGram (Sideload)",
        "bundle_id": "com.burbn.instagram.sideload",
        "subtitle": "RyukGram + Sideload",
        "description": "Instagram pre-patched with RyukGram (Sideload).",
        "version_label": "Sideload",
    },
    {
        "key": "noplugins",
        "name": "RyukGram (No Plugins)",
        "bundle_id": "com.burbn.instagram.noplugins",
        "subtitle": "RyukGram + No Plugins",
        "description": "Instagram pre-patched with RyukGram (No Plugins).",
        "version_label": "No Plugins",
    },
]

ENTITLEMENTS = [
    "aps-environment",
    "com.apple.developer.associated-domains",
    "com.apple.security.application-groups",
    "keychain-access-groups",
    "com.apple.developer.siri",
    "com.apple.developer.usernotifications.time-sensitive",
    "com.apple.developer.usernotifications.communication",
    "get-task-allow",
]


def parse_date(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except ValueError:
        return None


def format_date(value):
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def fetch_releases():
    releases = []
    page = 1
    while True:
        url = f"{API_BASE}/releases?per_page=100&page={page}"
        request = urllib.request.Request(url)
        request.add_header("Accept", "application/vnd.github+json")
        request.add_header("X-GitHub-Api-Version", "2022-11-28")
        if GITHUB_TOKEN:
            request.add_header("Authorization", f"Bearer {GITHUB_TOKEN}")
        with urllib.request.urlopen(request, timeout=60) as response:
            batch = json.loads(response.read().decode("utf-8"))
        if not isinstance(batch, list):
            raise RuntimeError("GitHub returned an unexpected releases response")
        releases.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return releases


def collect_versions(variant_key, releases):
    candidates = {}
    for release in releases:
        if release.get("draft"):
            continue
        for asset in release.get("assets", []):
            match = ASSET_RE.fullmatch(asset.get("name", ""))
            if not match or match.group("variant").lower() != variant_key:
                continue
            if match.group("dup"):
                continue

            download_url = asset.get("browser_download_url", "")
            expected_prefix = f"https://github.com/{OWNER}/{REPO}/releases/download/"
            if not isinstance(download_url, str) or not download_url.startswith(expected_prefix):
                continue

            size = asset.get("size")
            if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
                continue

            date_value = parse_date(asset.get("updated_at")) or parse_date(release.get("published_at"))
            if date_value is None:
                continue

            tweak_version = match.group("ver")
            instagram_version = match.group("ig")
            version = f"{tweak_version}-IG{instagram_version}"
            entry = {
                "version": version,
                "date": format_date(date_value),
                "localizedDescription": f"RyukGram {tweak_version} ({variant_key}) on Instagram {instagram_version}",
                "downloadURL": download_url,
                "size": size,
                "minOSVersion": SOURCE["min_os"],
                "_sort_date": date_value,
            }
            identity = (tweak_version, instagram_version)
            previous = candidates.get(identity)
            if previous is None or date_value > previous["_sort_date"]:
                candidates[identity] = entry

    versions = sorted(candidates.values(), key=lambda item: item["_sort_date"], reverse=True)
    for version in versions:
        del version["_sort_date"]
    return versions


def build_app(variant, versions):
    latest = versions[0]
    return {
        "name": variant["name"],
        "bundleIdentifier": variant["bundle_id"],
        "developerName": SOURCE["developer"],
        "subtitle": variant["subtitle"],
        "localizedDescription": variant["description"],
        "category": "social",
        "version": latest["version"],
        "versionDate": latest["date"],
        "versionDescription": f"RyukGram {latest['version']} ({variant['version_label']})",
        "downloadURL": latest["downloadURL"],
        "size": latest["size"],
        "iconURL": SOURCE["icon"],
        "tintColor": SOURCE["tint"],
        "screenshotURLs": [],
        "appPermissions": {
            "entitlements": ENTITLEMENTS,
            "privacy": {},
        },
        "versions": versions,
    }


def write_json_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=str(path.parent),
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = temporary_file.name
            json.dump(data, temporary_file, indent=2)
            temporary_file.write("\\n")
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.unlink(temporary_path)


def main():
    releases = fetch_releases()
    apps = []

    for variant in VARIANTS:
        versions = collect_versions(variant["key"], releases)
        if not versions:
            raise SystemExit(
                f"No valid {variant['key']} IPA versions found; apps.json left unchanged"
            )
        apps.append(build_app(variant, versions))
        print(
            f"[{variant['key']}] {len(versions)} version(s), "
            f"latest {versions[0]['version']}"
        )

    source_json = {
        "name": SOURCE["name"],
        "identifier": SOURCE["identifier"],
        "apiVersion": "v2",
        "subtitle": SOURCE["subtitle"],
        "description": SOURCE["description"],
        "iconURL": SOURCE["icon"],
        "website": f"https://github.com/{OWNER}/{REPO}",
        "sourceURL": f"{RAW_BASE}/apps.json",
        "apps": apps,
        "news": [],
    }

    write_json_atomic("apps.json", source_json)
    print("apps.json updated successfully")


if __name__ == "__main__":
    main()
