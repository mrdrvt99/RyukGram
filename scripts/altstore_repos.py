import json
import os
import re
import urllib.request
from pathlib import Path

OWNER = "mrdrvt99"
REPO = "RyukGram"
RAW_BASE = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/main"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")

TWEAKS = [
    {"key": "sideload",  "label": "Sideload",  "dev": "RyukGram", "bundle_suffix": "sideload"},
    {"key": "noplugins", "label": "No Plugins", "dev": "RyukGram", "bundle_suffix": "noplugins"},
]

COMMON_ENTITLEMENTS = [
    "aps-environment",
    "com.apple.developer.associated-domains",
    "com.apple.security.application-groups",
    "keychain-access-groups",
    "com.apple.developer.siri",
    "com.apple.developer.usernotifications.time-sensitive",
    "com.apple.developer.usernotifications.communication",
]


def fetch_releases():
    url = f"https://api.github.com/repos/{OWNER}/{REPO}/releases?per_page=100"
    req = urllib.request.Request(url)
    req.add_header("Accept", "application/vnd.github+json")
    if GITHUB_TOKEN:
        req.add_header("Authorization", f"Bearer {GITHUB_TOKEN}")
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


def extract_version(filename: str, tag_name: str) -> str:
    # RyukGram_sideload_v1.6.0_IG457.0.0.ipa
    m = re.search(r"_v(\d+\.\d+(?:\.\d+)*)_", filename)
    if m:
        return m.group(1)
    m = re.search(r"v?(\d+\.\d+(?:\.\d+)*)", tag_name)
    return m.group(1) if m else "1.0.0"


def build_source(releases):
    apps = []

    for tweak in TWEAKS:
        versions = []
        for rel in releases:
            if rel.get("draft"):
                continue
            tag = rel.get("tag_name", "")
            for asset in rel.get("assets", []):
                name = asset.get("name", "")
                if not name.endswith(".ipa"):
                    continue
                if tweak["key"] not in name.lower():
                    continue

                ver = extract_version(name, tag)
                date_str = asset.get("updated_at") or rel.get("published_at")
                versions.append({
                    "version": ver,
                    "date": date_str,
                    "localizedDescription": f"RyukGram {ver} ({tweak['label']})",
                    "downloadURL": asset["browser_download_url"],
                    "size": asset["size"],
                    "minOSVersion": "15.0",
                })

        seen = set()
        unique = []
        for v in sorted(versions, key=lambda x: x["date"], reverse=True):
            if v["version"] not in seen:
                seen.add(v["version"])
                unique.append(v)

        if not unique:
            continue

        latest = unique[0]
        apps.append({
            "name": f"RyukGram ({tweak['label']})",
            "bundleIdentifier": f"com.burbn.instagram.{tweak['bundle_suffix']}",
            "developerName": tweak["dev"],
            "subtitle": f"RyukGram + {tweak['label']}",
            "localizedDescription": f"Instagram pre-patched with RyukGram ({tweak['label']}).",
            "category": "social",
            "version": latest["version"],
            "versionDate": latest["date"],
            "versionDescription": latest["localizedDescription"],
            "downloadURL": latest["downloadURL"],
            "size": latest["size"],
            "iconURL": f"{RAW_BASE}/assets/Instagram.png",
            "tintColor": "E1306C",
            "screenshotURLs": [],
            "appPermissions": {
                "entitlements": COMMON_ENTITLEMENTS,
                "privacy": {},
            },
            "versions": unique,
        })

    source = {
        "name": "RyukGram",
        "identifier": "com.mrdrvt99.ryukgram",
        "apiVersion": "v2",
        "subtitle": "Instagram with RyukGram",
        "description": "AltStore/SideStore/Feather source for RyukGram (sideload + no-plugins).",
        "iconURL": f"{RAW_BASE}/assets/Instagram.png",
        "website": f"https://github.com/{OWNER}/{REPO}",
        "sourceURL": f"{RAW_BASE}/apps.json",
        "apps": apps,
        "news": [],
    }
    Path("apps.json").write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build_source(fetch_releases())