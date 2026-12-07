import json
import os
import re
import urllib.request
from pathlib import Path

OWNER = "mrdrvt99"
REPO = "RyukGram"
RAW_BASE = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/main"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")

ASSET_RE = re.compile(
    r"^RyukGram_(?P<variant>sideload|noplugins)_v(?P<ver>\d+(?:\.\d+)*)"
    r"_IG(?P<ig>\d+(?:\.\d+)*)(?P<dup>-dup)?\.ipa$",
    re.IGNORECASE,
)

BUNDLE_ID = "com.burbn.instagram"

SOURCE = {
    "name": "RyukGram",
    "identifier": "com.mrdrvt99.ryukgram",
    "subtitle": "Instagram with RyukGram pre-injected",
    "description": "AltStore/Feather/SideStore/LiveContainer source for Instagram with the RyukGram tweak. Includes a plugins build and a no-plugins build.",
    "icon": f"{RAW_BASE}/assets/Instagram.png",
    "tint": "E1306C",
    "developer": "RyukGram",
    "min_os": "15.0",
}

VARIANTS = [
    {
        "key": "sideload",
        "name": "Instagram (RyukGram)",
        "subtitle": "RyukGram with plugins",
        "description": "Instagram pre-patched with RyukGram. Includes app extensions and plugin support.",
    },
    {
        "key": "noplugins",
        "name": "Instagram (RyukGram No Plugins)",
        "subtitle": "RyukGram for any sideloader / free account",
        "description": "Instagram pre-patched with RyukGram. App extensions are removed so it works with free accounts and any sideloader.",
    },
]

COMMON_ENTITLEMENTS = [
    "aps-environment",
    "com.apple.developer.associated-domains",
    "com.apple.security.application-groups",
    "keychain-access-groups",
    "com.apple.developer.siri",
    "com.apple.developer.usernotifications.time-sensitive",
    "com.apple.developer.usernotifications.communication",
    "get-task-allow",
]

PRIVACY = {
    "NSCameraUsageDescription": "Used to take photos and videos.",
    "NSMicrophoneUsageDescription": "Used to record audio.",
    "NSPhotoLibraryUsageDescription": "Used to pick and save photos and videos.",
}


def fetch_releases():
    releases = []
    page = 1
    while True:
        url = f"https://api.github.com/repos/{OWNER}/{REPO}/releases?per_page=100&page={page}"
        req = urllib.request.Request(url)
        req.add_header("Accept", "application/vnd.github+json")
        if GITHUB_TOKEN:
            req.add_header("Authorization", f"Bearer {GITHUB_TOKEN}")
        with urllib.request.urlopen(req) as resp:
            batch = json.loads(resp.read().decode("utf-8"))
        releases.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return releases


def collect_versions(variant_key: str, releases: list) -> list:
    versions = []
    for rel in releases:
        if rel.get("draft"):
            continue
        for asset in rel.get("assets", []):
            m = ASSET_RE.match(asset.get("name", ""))
            if not m:
                continue
            if m.group("variant").lower() != variant_key:
                continue
            if m.group("dup"):
                continue

            tweak_ver, ig_ver = m.group("ver"), m.group("ig")
            versions.append({
                "version": f"{tweak_ver}-IG{ig_ver}",
                "date": asset.get("updated_at") or rel.get("published_at"),
                "localizedDescription": f"RyukGram {tweak_ver} on Instagram {ig_ver}",
                "downloadURL": asset["browser_download_url"],
                "size": asset["size"],
                "minOSVersion": SOURCE["min_os"],
            })

    seen = set()
    unique = []
    for v in sorted(versions, key=lambda x: x["date"], reverse=True):
        if v["version"] not in seen:
            seen.add(v["version"])
            unique.append(v)
    return unique


def build_app(variant: dict, versions: list) -> dict:
    latest = versions[0]
    return {
        "name": variant["name"],
        "bundleIdentifier": BUNDLE_ID,
        "developerName": SOURCE["developer"],
        "subtitle": variant["subtitle"],
        "localizedDescription": variant["description"],
        "category": "social",
        "version": latest["version"],
        "versionDate": latest["date"],
        "versionDescription": latest["localizedDescription"],
        "downloadURL": latest["downloadURL"],
        "size": latest["size"],
        "iconURL": SOURCE["icon"],
        "tintColor": SOURCE["tint"],
        "screenshotURLs": [],
        "appPermissions": {
            "entitlements": COMMON_ENTITLEMENTS,
            "privacy": PRIVACY,
        },
        "versions": versions,
    }


def main():
    releases = fetch_releases()

    apps = []
    for variant in VARIANTS:
        versions = collect_versions(variant["key"], releases)
        if not versions:
            print(f"[{variant['key']}] no matching IPAs found, skipping")
            continue
        apps.append(build_app(variant, versions))
        print(f"[{variant['key']}] {len(versions)} version(s), latest {versions[0]['version']}")

    if not apps:
        raise SystemExit("No matching releases found, apps.json left unchanged")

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
    Path("apps.json").write_text(json.dumps(source_json, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()altstore_repos.py
