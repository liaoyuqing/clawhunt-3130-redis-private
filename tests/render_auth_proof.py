#!/usr/bin/env python3
"""Render out/conn.log into screenshots/redis-auth.png.

The image is a literal rendering of the sanitized log produced by
tests/conn_test.py - no hand-drawn terminal. Requires playwright + chromium:

    pip install playwright
    playwright install chromium
"""
import html
import os
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
LOG = os.path.join(REPO, "out", "conn.log")
SHOT = os.path.join(REPO, "screenshots", "redis-auth.png")

CSS = """
body { margin: 0; background: #0d1117; font-family: Consolas, 'Courier New', monospace; }
.wrap { padding: 18px 22px 22px; }
.bar { width: 720px; height: 30px; background: #161b22; border-radius: 8px 8px 0 0;
       border: 1px solid #30363d; border-bottom: none; position: relative; }
.dot { width: 11px; height: 11px; border-radius: 50%; position: absolute; top: 9px; }
.d1 { left: 14px; background: #ff5f56; } .d2 { left: 31px; background: #ffbd2e; }
.d3 { left: 48px; background: #27c93f; }
.title { position: absolute; left: 76px; top: 5px; color: #8b949e; font-size: 12px; }
pre { width: 720px; margin: 0; box-sizing: border-box; background: #0d1117;
      border: 1px solid #30363d; border-top: none; border-radius: 0 0 8px 8px;
      padding: 14px 18px; color: #c9d1d9; font-size: 13px; line-height: 19px; white-space: pre-wrap; }
.cmd { color: #79c0ff; } .pass { color: #3fb950; } .fail { color: #f85149; }
.note { color: #8b949e; } .banner { color: #d29922; }
"""


def line_class(line):
    if line.startswith("$ "):
        return "cmd"
    if line.startswith("[PASS]"):
        return "pass"
    if line.startswith("[FAIL]"):
        return "fail"
    if line.startswith("#"):
        return "note"
    if line.startswith("summary:"):
        return "banner"
    return ""


def main():
    if not os.path.exists(LOG):
        raise SystemExit("missing %s (run tests/conn_test.py first)" % LOG)
    with open(LOG, "r", encoding="utf-8") as fh:
        text = fh.read().rstrip("\n")

    body = []
    for line in text.splitlines():
        cls = line_class(line)
        body.append('<span class="%s">%s</span>' % (cls, html.escape(line)) if cls
                    else html.escape(line))
    doc = (
        "<html><head><meta charset='utf-8'><style>%s</style></head><body>"
        "<div class='wrap'><div class='bar'><span class='dot d1'></span>"
        "<span class='dot d2'></span><span class='dot d3'></span>"
        "<span class='title'>redis-cli - authentication check (sanitized log)</span></div>"
        "<pre>%s</pre></div></body></html>" % (CSS, "\n".join(body))
    )

    os.makedirs(os.path.dirname(SHOT), exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 760, "height": 900})
        page.set_content(doc)
        page.locator(".wrap").screenshot(path=SHOT)
        browser.close()
    print("wrote %s (%d bytes)" % (SHOT, os.path.getsize(SHOT)))


if __name__ == "__main__":
    sys.exit(main())
