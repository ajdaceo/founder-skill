#!/usr/bin/env python3
"""Build the private download page for the colour test kit.

The page carries the kit's text files (base64, byte-exact) and assembles
PowerPlay-Colour-Test-<n>.zip in the browser, so the published page never
embeds an archive. Output: build/download/index.html

    python3 tools/make_download_page.py
"""
import base64, hashlib, json, pathlib, sys, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from make_package import TEST_KIT_VERSION  # noqa: E402

KIT = ROOT / "build" / f"PowerPlay-Colour-Test-{TEST_KIT_VERSION}.zip"
OUT = ROOT / "build" / "download" / "index.html"
TEMPLATE = ROOT / "tools" / "download_page.html"


def main():
    if not KIT.exists():
        sys.exit(f"{KIT} missing: run tools/make_package.py --test-kit first")
    files = []
    with zipfile.ZipFile(KIT) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            data = z.read(info)
            if data[:4] in (b"AITS", b"MCR5") or info.filename.lower().endswith(".bin"):
                sys.exit(f"refusing firmware data: {info.filename}")
            files.append({"n": info.filename, "b": base64.b64encode(data).decode()})
    name = KIT.name
    blob = json.dumps(files).replace("<", "\\u003c")
    html = TEMPLATE.read_text()
    html = html.replace("__KITNAME__", name).replace("__FILES__", blob)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html)
    print(f"wrote {OUT} ({len(html)} bytes, {len(files)} files)")


if __name__ == "__main__":
    main()
