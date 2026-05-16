from __future__ import annotations

import io
import json
import shutil
import sys
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
TARGET_DIR = ROOT / "tools" / "TwitchDownloaderCLI"
LATEST_RELEASE_API = "https://api.github.com/repos/lay295/TwitchDownloader/releases/latest"


def main() -> int:
    release = fetch_json(LATEST_RELEASE_API)
    asset_name, asset_url = find_windows_cli_asset(release)
    if not asset_url:
        print("Could not find Windows x64 CLI asset in latest release", file=sys.stderr)
        return 1

    print(f"Downloading {asset_name} ...")
    archive_bytes = download_bytes(asset_url)

    if TARGET_DIR.exists():
        shutil.rmtree(TARGET_DIR)
    TARGET_DIR.mkdir(parents=True, exist_ok=True)

    extract_zip_safely(archive_bytes, TARGET_DIR)
    exe_path = locate_exe(TARGET_DIR)
    if exe_path is None:
        print("TwitchDownloaderCLI.exe not found after extraction", file=sys.stderr)
        return 1

    print(f"Installed: {exe_path}")
    return 0


def fetch_json(url: str) -> dict:
    request = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "stream-searcher-installer",
        },
    )
    with urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def download_bytes(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "stream-searcher-installer"})
    with urlopen(request, timeout=600) as response:
        return response.read()


def find_windows_cli_asset(release: dict) -> tuple[str, str]:
    assets = release.get("assets", [])
    if not isinstance(assets, list):
        return "", ""

    preferred = None
    fallback = None
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "")
        url = str(asset.get("browser_download_url") or "")
        if "TwitchDownloaderCLI" not in name:
            continue
        if not name.lower().endswith(".zip"):
            continue
        if "Windows-x64" in name:
            preferred = (name, url)
            break
        fallback = fallback or (name, url)
    return preferred or fallback or ("", "")


def extract_zip_safely(blob: bytes, target_dir: Path) -> None:
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        for member in zf.infolist():
            member_path = target_dir / member.filename
            if not str(member_path.resolve()).startswith(str(target_dir.resolve())):
                raise RuntimeError(f"Unsafe zip entry: {member.filename}")
            zf.extract(member, target_dir)


def locate_exe(target_dir: Path) -> Path | None:
    candidates = sorted(target_dir.rglob("TwitchDownloaderCLI.exe"))
    return candidates[0] if candidates else None


if __name__ == "__main__":
    raise SystemExit(main())

