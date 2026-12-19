#!/usr/bin/env python3
"""Copy data/content.json into mobile/www/content.js for the phone app.
Run after changing data/content.json: python3 tools/make_content_js.py
Copyright (C) 2026 Carol and Josh (jhdrummer3). GNU AGPL v3 or later."""
import json, os

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
with open(os.path.join(root, "data", "content.json"), encoding="utf-8") as f:
    data = json.load(f)
with open(os.path.join(root, "mobile", "www", "content.js"), "w", encoding="utf-8") as f:
    f.write("// Made by tools/make_content_js.py from data/content.json. Do not edit by hand.\n")
    f.write("window.PD_CONTENT = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
print("Wrote mobile/www/content.js")
