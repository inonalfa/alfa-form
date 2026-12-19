"""Build the deterministic ALFA FORM RC3 Web Preview ZIP from committed git bytes.

Usage: python scripts/package_web_preview.py <dest.zip>
"""
import argparse
import hashlib
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "ALFA-FORM-1.0-rc3-web-preview/"
MEMBERS = [
    "OFL.txt",
    "NOTICE.md",
    "README.md",
    "AUTHORS.txt",
    "CONTRIBUTORS.txt",
    "CHANGELOG.md",
    "fonts/web/manifest.json",
    "fonts/web/alfa-form-web.css",
    "fonts/web/fallback-metrics.css",
    "fonts/web/ALFAFORMDisplay-VF-core.woff2",
    "fonts/web/ALFAFORMDisplay-VF-ext.woff2",
    "fonts/web/ALFAFORMText-VF-core.woff2",
    "fonts/web/ALFAFORMText-VF-ext.woff2",
    "fonts/web/full/alfa-form-web-full.css",
    "fonts/web/full/ALFAFORMDisplay-VF.woff2",
    "fonts/web/full/ALFAFORMText-VF.woff2",
]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest")
    opts = parser.parse_args()
    if git("status", "--porcelain").strip():
        raise SystemExit("Working tree is dirty; commit before packaging.")
    dest = Path(opts.dest).resolve()
    if dest.is_relative_to(ROOT):
        raise SystemExit("Choose a ZIP destination outside the repository.")

    data = {m: git("show", "HEAD:" + m) for m in MEMBERS}
    sums = "".join(f"{hashlib.sha256(data[m]).hexdigest()}  {m}\n" for m in MEMBERS)
    commit = git("rev-parse", "HEAD").decode("utf8").strip()
    stamp = (2026, 12, 19, 0, 0, 0)

    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for m in MEMBERS:
            info = zipfile.ZipInfo(PREFIX + m, date_time=stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data[m])
        for name, text in (("SHA256SUMS", sums), ("COMMIT", commit + "\n")):
            info = zipfile.ZipInfo(PREFIX + name, date_time=stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, text.encode("utf8"))

    with zipfile.ZipFile(dest) as zf:
        if zf.testzip() is not None:
            raise SystemExit("Archive CRC verification failed.")
        for m in MEMBERS:
            if zf.read(PREFIX + m) != data[m]:
                raise SystemExit("Archive byte mismatch: " + m)

    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    print(f"PACKAGED {dest} ({dest.stat().st_size}B) commit={commit} members={len(MEMBERS)} sha256={digest}")


if __name__ == "__main__":
    main()
