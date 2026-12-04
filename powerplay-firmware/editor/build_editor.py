#!/usr/bin/env python3
"""Inline looks-core.js and the example looks into one self-contained HTML file."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def build(out=None):
    out = out or os.path.join(ROOT, "build", "OpenPlay-Looks-Editor.html")
    with open(os.path.join(HERE, "editor.src.html"), encoding="utf-8") as f:
        html = f.read()
    with open(os.path.join(HERE, "looks-core.js"), encoding="utf-8") as f:
        core = f.read()
    with open(os.path.join(ROOT, "sdcard", "LOOKS.TXT"), encoding="utf-8") as f:
        examples = f.read()
    html = html.replace("/*__LOOKS_CORE__*/", core).replace('/*__EXAMPLES__*/""', json.dumps(examples))
    assert "__LOOKS_CORE__" not in html and "__EXAMPLES__" not in html
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(html)
    return out


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else None))
