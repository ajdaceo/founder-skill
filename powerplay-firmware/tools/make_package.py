#!/usr/bin/env python3
"""Assemble the Windows ZIP for end users (never committed: it contains vendor files).

    python3 tools/make_package.py --stock-zip /path/to/powerplayv2_0032_01.zip

Builds OpenPlay from the stock file inside the vendor ZIP, runs the full test suite,
then writes build/OpenPlay-<version>-Windows.zip with SHA256SUMS.txt.
"""
import argparse
import hashlib
import io
import os
import shutil
import subprocess
import sys
import re
import zipfile

import markdown  # pip install markdown (build machine only)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "editor"))
import build  # noqa: E402
import build_editor  # noqa: E402
import ppfw  # noqa: E402

VENDOR_ZIP_SHA = "9080255edac1564f266e1eb07820394e82fc1eeee7d2b8fd0b48ea234842ca6b"
STOCK_SHA = "efea521a9413a7db880700b5e6173b7d390c046be023580fdceeccae04475c54"


def sha(b):
    return hashlib.sha256(b).hexdigest()


HTML_CSS = """body{font:16px/1.5 Segoe UI,system-ui,sans-serif;max-width:60em;margin:2em auto;padding:0 1em;color:#1b1b1b}
code,pre{font-family:Consolas,monospace;background:#f3f3f3;border-radius:3px}code{padding:0 .25em}pre{padding:.7em;overflow:auto;white-space:pre-wrap}
table{border-collapse:collapse;margin:1em 0}th,td{border:1px solid #ccc;padding:.35em .6em;vertical-align:top;text-align:left}
th{background:#f3f3f3}blockquote{border-left:4px solid #c62828;margin:1em 0;padding:.2em 1em;background:#fff5f5}h1,h2,h3{line-height:1.2}"""


LIST_RE = re.compile(r"^(\s*)([*-]|\d+\.) ")


def normalise_md(md_text):
    """Python-Markdown needs a blank line before a list and 4-space nesting
    (GitHub does not); adapt the GitHub-style docs."""
    out, in_code = [], False
    for line in md_text.splitlines():
        if line.startswith("```"):
            in_code = not in_code
        m = None if in_code else LIST_RE.match(line)
        if not in_code and not m and line.startswith("  ") and not line.startswith("    "):
            line = "    " + line.lstrip()           # continuation paragraph of a list item
        if m:
            indent = len(m.group(1))
            if indent:
                line = " " * (4 * ((indent + 1) // 3 if indent < 4 else indent // 4)) + line.lstrip()
            prev = out[-1] if out else ""
            prev_indent = len(prev) - len(prev.lstrip())
            if prev.strip() and not LIST_RE.match(prev) and (prev_indent == 0 or len(line) - len(line.lstrip()) < prev_indent):
                out.append("")
        out.append(line)
    return "\n".join(out) + "\n"


def md_to_html(md_text, title):
    body = markdown.markdown(normalise_md(md_text), extensions=["tables", "fenced_code"])
    # links between docs: FOO.md -> FOO.html
    body = re.sub(r'href="([A-Z_]+)\.md', r'href="\1.html', body)
    return (f"<!DOCTYPE html>\r\n<html lang=\"en\"><head><meta charset=\"utf-8\"><title>{title}</title>"
            f"<style>{HTML_CSS}</style></head><body>\r\n{body}\r\n</body></html>\r\n").encode("utf-8")


def version():
    with open(os.path.join(ROOT, "payload", "fx.c")) as f:
        for line in f:
            if line.startswith("#define OP_VERSION_STR"):
                return line.split('"')[1]
    raise SystemExit("version not found")


TEST_KIT_FILES = {
    "START-HERE.html": "package/testkit/START-HERE.html",
    "OpenPlay-Test.cmd": "package/OpenPlay-Test.cmd",
    "Restart-Test.cmd": "package/testkit/Restart-Test.cmd",
    "Tools/Common.ps1": "package/Tools/Common.ps1",
    "Tools/OpenPlay-Test.ps1": "package/Tools/OpenPlay-Test.ps1",
}


TEST_KIT_VERSION = "1"


def make_test_kit(ver):
    """Hardware test kit: no firmware of any kind, so nothing in it can flash the device."""
    name = f"PowerPlay-Colour-Test-{TEST_KIT_VERSION}"
    out = os.path.join(ROOT, "build", name + ".zip")
    files = {}
    for rel, src in TEST_KIT_FILES.items():
        with open(os.path.join(ROOT, src), "rb") as f:
            files[rel] = f.read()
    for rel, data in files.items():
        if rel.endswith(".bin") or data[:4] in (b"AITS", b"MCR5"):
            raise SystemExit(f"test kit must not carry firmware ({rel})")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in sorted(files):
            z.writestr(f"{name}/{rel}", files[rel])
    print(f"wrote {out} ({os.path.getsize(out)} bytes)")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock-zip")
    ap.add_argument("--skip-tests", action="store_true")
    ap.add_argument("--test-kit", action="store_true",
                    help="build only the no-firmware hardware test kit (needs no vendor files)")
    a = ap.parse_args()
    ver = version()
    if a.test_kit:
        return make_test_kit(ver)
    if not a.stock_zip:
        ap.error("--stock-zip is required for the full package")

    with open(a.stock_zip, "rb") as f:
        vendor_zip = f.read()
    if sha(vendor_zip) != VENDOR_ZIP_SHA:
        print("warning: vendor ZIP differs from the one this release was tested with; checking its contents")
    with zipfile.ZipFile(io.BytesIO(vendor_zip)) as z:
        names = [n for n in z.namelist() if n.lower().endswith("powerplay.bin")]
        if len(names) != 1:
            raise SystemExit("powerplay.bin not found in the vendor ZIP")
        stock = z.read(names[0])
    if sha(stock) != STOCK_SHA:
        raise SystemExit("the vendor ZIP does not contain the expected stock powerplay.bin")

    payload, sym = build.make_payload()
    blob, manifest = build.build(stock, payload, sym)

    stage = os.path.join(ROOT, "build", "package")
    tmp_stock = os.path.join(ROOT, "build", "stock-powerplay.bin")
    with open(tmp_stock, "wb") as f:
        f.write(stock)
    tmp_release = os.path.join(ROOT, "build", "release-powerplay.bin")
    with open(tmp_release, "wb") as f:
        f.write(blob)
    if not a.skip_tests:
        # the emulated suite runs against this exact release file
        env = dict(os.environ, PP_STOCK_BIN=tmp_stock, PP_OPENPLAY_BIN=tmp_release)
        subprocess.check_call(["sh", os.path.join(ROOT, "tests", "run_all.sh")], env=env)
    os.remove(tmp_release)

    shutil.rmtree(stage, ignore_errors=True)
    top = os.path.join(stage, f"OpenPlay-{ver}")
    files = {
        "Firmware-Stock/powerplay.bin": stock,
        "Firmware-Stock/powerplayv2_0032_01.zip": vendor_zip,
        "Firmware-OpenPlay/powerplay.bin": blob,
    }
    import json
    files["Firmware-OpenPlay/openplay-manifest.json"] = json.dumps(manifest, indent=2).encode()
    with open(os.path.join(ROOT, "sdcard", "LOOKS.TXT"), "rb") as f:
        looks = f.read()
    # first hardware test uses the unmistakable black-and-white look
    looks, n = re.subn(rb"(?m)^active = \S+", b"active = noir", looks, count=1)
    if n != 1:
        raise SystemExit("active line not found in sdcard/LOOKS.TXT")
    files["Looks/LOOKS.TXT"] = looks
    with open(build_editor.build(), "rb") as f:
        files["Looks/OpenPlay-Looks-Editor.html"] = f.read()
    pkg = os.path.join(ROOT, "package")
    for dp, dns, fns in os.walk(pkg):
        dns[:] = [d for d in dns if d != "testkit"]
        for fn in fns:
            p = os.path.join(dp, fn)
            with open(p, "rb") as f:
                files[os.path.relpath(p, pkg).replace(os.sep, "/")] = f.read()
    for doc in ("RECOVERY", "AUDIT", "SAFETY", "TESTING", "LOOKS", "RESEARCH", "FIRMWARE_FORMAT", "INSTALL"):
        p = os.path.join(ROOT, "docs", doc + ".md")
        if not os.path.exists(p):
            raise SystemExit(f"missing docs/{doc}.md")
        with open(p, encoding="utf-8") as f:
            html = md_to_html(f.read(), f"OpenPlay - {doc}")
        files["RECOVERY.html" if doc == "RECOVERY" else f"Docs/{doc}.html"] = html
    files["RECOVERY.html"] = files["RECOVERY.html"].replace(b'href="', b'href="Docs/').replace(b'href="Docs/#', b'href="#')

    sums = "".join(f"{sha(files[k])} *{k}\n" for k in sorted(files))
    files["SHA256SUMS.txt"] = sums.encode()
    for rel, data in files.items():
        p = os.path.join(top, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)
    out = os.path.join(ROOT, "build", f"OpenPlay-{ver}-Windows.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in sorted(files):
            z.write(os.path.join(top, rel), f"OpenPlay-{ver}/{rel}")
    os.remove(tmp_stock)
    print(f"wrote {out} ({os.path.getsize(out)} bytes)\nOpenPlay firmware SHA-256 {manifest['output_sha256']}")


if __name__ == "__main__":
    main()
