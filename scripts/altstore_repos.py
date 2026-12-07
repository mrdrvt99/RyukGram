
import argparse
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
        "version_description": "RyukGram {version} (Sideload)",
    },
    {
        "key": "noplugins",
        "name": "RyukGram (No Plugins)",
        "bundle_id": "com.burbn.instagram.noplugins",
        "subtitle": "RyukGram + No Plugins",
        "description": "Instagram pre-patched with RyukGram (No Plugins).",
        "version_description": "RyukGram {version} (No Plugins)",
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


def fetch_releases():
    releases = []
    page = 1

    while True:
        url = (
            f"https://api.github.com/repos/{OWNER}/{REPO}/releases"
            f"?per_page=100&page={page}"
        )

        req = urllib.request.Request(url)
        req.add_header("Accept", "application/vnd.github+json")

        if GITHUB_TOKEN:
            req.add_header("Authorization", f"Bearer {GITHUB_TOKEN}")

        with urllib.request.urlopen(req, timeout=30) as resp:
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
            match = ASSET_RE.fullmatch(asset.get("name", ""))

            if not match:
                continue

            if match.group("variant").lower() != variant_key:
                continue

            if match.group("dup"):
                continue

            tweak_version = match.group("ver")
            instagram_version = match.group("ig")

            date_str = (
                asset.get("updated_at")
                or rel.get("published_at")
                or rel.get("created_at")
            )

            download_url = asset.get("browser_download_url")

            if not date_str or not download_url:
                continue

            versions.append({
                "version": f"{tweak_version}-IG{instagram_version}",
                "date": date_str,
                "localizedDescription": (
                    f"RyukGram {tweak_version} on Instagram {instagram_version}"
                ),
                "downloadURL": download_url,
                "size": asset.get("size", 0),
                "minOSVersion": SOURCE["min_os"],
            })

    seen = set()
    unique_versions = []

    for version in sorted(
        versions,
        key=lambda item: item["date"],
        reverse=True,
    ):
        if version["version"] not in seen:
            seen.add(version["version"])
            unique_versions.append(version)

    return unique_versions


def build_app(variant: dict, versions: list) -> dict:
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
        "versionDescription": variant["version_description"].format(
            version=latest["version"].split("-IG")[0]
        ),
        "downloadURL": latest["downloadURL"],
        "size": latest["size"],
        "iconURL": SOURCE["icon"],
        "tintColor": SOURCE["tint"],
        "screenshotURLs": [],
        "appPermissions": {
            "entitlements": COMMON_ENTITLEMENTS,
            "privacy": {},
        },
        "versions": versions,
    }


def build_source(releases: list) -> dict:
    apps = []

    for variant in VARIANTS:
        versions = collect_versions(variant["key"], releases)

        if not versions:
            raise RuntimeError(
                f"No matching IPAs found for {variant['key']}. "
                "Existing apps.json was not modified."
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

    return source_json


def write_source(source: dict):
    output = json.dumps(source, indent=2) + "\n"
    json.loads(output)

    output_path = Path(__file__).resolve().parent.parent / "apps.json"
    temporary_path = output_path.with_suffix(".json.tmp")

    temporary_path.write_text(output, encoding="utf-8")
    temporary_path.replace(output_path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--variant",
        choices=["sideload", "noplugins"],
        default=None,
    )
    args = parser.parse_args()

    releases = fetch_releases()

    if not releases:
        raise RuntimeError("No GitHub releases found.")

    if args.variant:
        variants = [
            variant for variant in VARIANTS
            if variant["key"] == args.variant
        ]
    else:
        variants = VARIANTS

    original_variants = VARIANTS[:]

    try:
        VARIANTS[:] = variants
        source = build_source(releases)
        write_source(source)
    finally:
        VARIANTS[:] = original_variants

    print("RyukGram AltStore source generated successfully.")


if __name__ == "__main__":
    main()
