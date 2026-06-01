#!/usr/bin/env python3
"""
Download the pinned Tailwind CSS standalone CLI and verify its SHA-256 checksum.
Run during Railway build: python elisecms/install_tailwind.py

After the binary is available, compile CSS with:
  ./tailwindcss -i tailwind.input.css -o static/styles.css --minify
"""

import hashlib
import json
import platform
import subprocess
import urllib.request
from pathlib import Path

TAILWIND_VERSION = "v4.2.4"

# SHA-256 checksums from https://github.com/tailwindlabs/tailwindcss/releases/tag/v4.2.4
CHECKSUMS: dict[str, str] = {
    "linux-x64": "cabeef049cdeab61a5fa6b65ea28a3e8e53b8a85e58883947868c730fc48bdec",
    "linux-arm64": "30fa5ad8d26e8f5aaeb7e500da6015543c5bbbfb7d7d775b83fbc3fb9cd5ef7c",
    "linux-x64-musl": "d2c074a053f3cb63e3c250e16accabbac9c8aa704bb7d1bd53781ee5dde0e65e",
    "linux-arm64-musl": "c4b49541f9121fcb6cf3fd8e4bcfaa0467b320473c10b418381c1535b0281869",
    "macos-arm64": "932f7045205283f4b26f9a4c3f027958526bf5bcc8577a7e2f18002e1eb5145e",
    "macos-x64": "4fcbbf4e680e462365a41feaaf4414f92c25f5bcc0a7729a62432c05e8173733",
}

ROOT_DIR = Path(__file__).parent.parent
BINARY_PATH = ROOT_DIR / "tailwindcss"
STATIC_DIR = ROOT_DIR / "static"
MANIFEST_PATH = STATIC_DIR / "manifest.json"

BASE_URL = (
    f"https://github.com/tailwindlabs/tailwindcss/releases/download/{TAILWIND_VERSION}"
)


def detect_platform() -> str:
    system = platform.system().lower()
    machine = platform.machine().lower()

    # Detect musl (Alpine Linux / Railway musl images).
    is_musl = False
    try:
        result = subprocess.run(
            ["ldd", "--version"], capture_output=True, text=True, timeout=5
        )
        if "musl" in (result.stdout + result.stderr).lower():
            is_musl = True
    except Exception:
        pass

    if system == "linux":
        arch = "arm64" if machine in ("aarch64", "arm64") else "x64"
        return f"linux-{arch}-musl" if is_musl else f"linux-{arch}"
    if system == "darwin":
        arch = "arm64" if machine in ("aarch64", "arm64") else "x64"
        return f"macos-{arch}"

    raise RuntimeError(f"Unsupported platform: {system}/{machine}")


def verify_checksum(path: Path, expected_sha256: str) -> None:
    """Verify SHA-256 checksum. Raises ValueError on mismatch (deletes the file first)."""
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected_sha256:
        path.unlink(missing_ok=True)
        raise ValueError(
            f"Checksum mismatch for {path.name}:\n"
            f"  expected: {expected_sha256}\n"
            f"  got:      {digest}"
        )


def download_binary(plat: str, output_path: Path) -> None:
    url = f"{BASE_URL}/tailwindcss-{plat}"
    print(f"Downloading Tailwind CSS {TAILWIND_VERSION} ({plat})…", flush=True)
    # urlretrieve does not raise on HTTP 4xx/5xx — a 404 would write an error body
    # to disk. The subsequent verify_checksum call is the integrity gate.
    urllib.request.urlretrieve(url, output_path)


def build_css(
    input_css: Path,
    output_css: Path,
    binary: Path = BINARY_PATH,
    minify: bool = True,
) -> None:
    """Compile Tailwind CSS and write a manifest with the output filename."""
    output_css.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(binary), "-i", str(input_css), "-o", str(output_css)]
    if minify:
        cmd.append("--minify")
    print(f"Building CSS: {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, check=True)

    manifest = {"styles.css": output_css.name}
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest), encoding="utf-8")
    print(f"Manifest written: {MANIFEST_PATH}", flush=True)


def install(output_path: Path = BINARY_PATH) -> None:
    plat = detect_platform()
    expected = CHECKSUMS.get(plat)
    if expected is None:
        raise RuntimeError(
            f"No checksum entry for platform '{plat}'. "
            f"Known platforms: {list(CHECKSUMS)}"
        )

    if output_path.exists():
        try:
            verify_checksum(output_path, expected)
            print(f"Tailwind binary already present at {output_path}, checksum OK.")
            return
        except ValueError:
            print(
                f"Existing binary at {output_path} failed checksum; re-downloading.",
                flush=True,
            )

    download_binary(plat, output_path)
    verify_checksum(output_path, expected)
    output_path.chmod(0o755)
    print(f"Tailwind installed at {output_path}", flush=True)


if __name__ == "__main__":
    install()

    input_css = ROOT_DIR / "tailwind.input.css"
    output_css = STATIC_DIR / "styles.css"
    build_css(input_css, output_css)
