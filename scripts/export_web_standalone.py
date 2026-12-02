"""The web interface (web/) as ONE file to send by email: it opens with a double click, without
server.py or Python. Code, styles, data, synopses and logos are inside; covers load from AniList
and Open Library when the computer is online.

Run:  python scripts/export_web_standalone.py
Output: exports/story_radar_interface.html
        Not on GitHub (see .gitignore): it holds the Mediawan logo and the synopses (publishers' and
        fans' text), which stay inside the team.

Differences with the served interface: no "Refresh the data" button (it needs server.py), and the
team's follow-up board is kept in each person's browser.

How: every ES module of web/js becomes a function in one script, its imports become calls to a
small loader (the modules have no import cycles), and fetch() answers the data files from the page.

The file is pure ASCII: every accent is written as an escape (&#xE9; in the page, \\u00e9 in the
code and data, \\0000e9 in the styles). A mail client or viewer that ignores <meta charset> and
reads the file in another encoding would otherwise show "�" in place of every accent.
"""
from __future__ import annotations

import base64
import json
import posixpath
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
OUT = ROOT / "exports" / "story_radar_interface.html"

IMPORT = re.compile(r'^import\s+(.+?)\s+from\s+"([^"]+)";?[ \t]*$', re.M)
EXPORT_DECL = re.compile(r"^export\s+(async\s+function|function|const|let|class)\s+([A-Za-z_$][\w$]*)", re.M)
EXPORT_DEFAULT = re.compile(r"^export\s+default\s+", re.M)
NON_ASCII = re.compile(r"[^\x00-\x7f]")
RAW_TEXT = re.compile(r"<(script|style)\b.*?</\1>", re.S | re.I)


def js_ascii(code: str) -> str:
    """Accents of the code as \\u escapes: the strings are the same at run time."""
    if re.search(r"\\[^\x00-\x7f]", code):                     # "\é" would become "\\u00e9"
        raise ValueError("a backslash before an accent: write it differently in web/js")

    def escape(m: re.Match) -> str:
        units = m.group(0).encode("utf-16-be")                  # 2 units for emoji
        return "".join(f"\\u{units[i]:02x}{units[i + 1]:02x}" for i in range(0, len(units), 2))
    return NON_ASCII.sub(escape, code)


def css_ascii(css: str) -> str:
    """Accents of the styles as CSS escapes (6 hex digits: no space needed after them)."""
    return NON_ASCII.sub(lambda m: f"\\{ord(m.group(0)):06x}", css)


def html_ascii(markup: str) -> str:
    """Accents of the page as character references (not inside <script> or <style>, where they
    would be read literally)."""
    for block in RAW_TEXT.finditer(markup):
        if not block.group(0).isascii():
            raise ValueError("an accent inside a <script> or <style> of index.html")
    return NON_ASCII.sub(lambda m: f"&#x{ord(m.group(0)):x};", markup)


def resolve(module: str, spec: str) -> str:
    return posixpath.normpath(posixpath.join(posixpath.dirname(module), spec))


def modules(entry: str = "js/main.js") -> list[str]:
    """Every module reachable from the entry, dependencies first."""
    order: list[str] = []
    seen: set[str] = set()

    def visit(mid: str) -> None:
        if mid in seen:
            return
        seen.add(mid)
        for m in IMPORT.finditer((WEB / mid).read_text(encoding="utf-8")):
            visit(resolve(mid, m.group(2)))
        order.append(mid)

    visit(entry)
    return order


def transform(mid: str, text: str) -> str:
    def imp(m: re.Match) -> str:
        what, dep = m.group(1).strip(), resolve(mid, m.group(2))
        if what.startswith("{"):
            names = what.strip("{} ").replace(" as ", ": ")
            return f'const {{ {names} }} = __req("{dep}");'
        if what.startswith("* as "):
            return f'const {what[5:].strip()} = __req("{dep}");'
        return f'const {what} = __req("{dep}").default;'

    leftover = [line for line in text.splitlines() if line.startswith("import ") and " from " not in line]
    if leftover:
        raise ValueError(f"{mid}: import form not handled: {leftover[0]}")
    text = IMPORT.sub(imp, text)
    names = [m.group(2) for m in EXPORT_DECL.finditer(text)]
    text = EXPORT_DECL.sub(lambda m: f"{m.group(1)} {m.group(2)}", text)
    text = EXPORT_DEFAULT.sub("__exports.default = ", text)
    if re.search(r"^export\s", text, re.M):
        raise ValueError(f"{mid}: export form not handled")
    tail = f"\nObject.assign(__exports, {{ {', '.join(names)} }});" if names else ""
    return f'__def("{mid}", function (__exports) {{\n{text}{tail}\n}});\n'


def data_url(path: Path, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def json_block(element_id: str, path: Path) -> str:
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    # ensure_ascii: accents as \u escapes; "<" too, so that no "</script" or "<!--" ends the block
    safe = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    return f'<script id="{element_id}" type="application/json">{safe}</script>'


def main() -> None:
    logo = WEB / "assets" / "logo.svg"
    partner = next((p for p in (WEB / "assets" / "partners" / "mediawan.png",
                                WEB / "assets" / "partners" / "mediawan.svg") if p.exists()), None)
    code = []
    for mid in modules():
        text = (WEB / mid).read_text(encoding="utf-8").replace('src="assets/logo.svg"',
                                                               f'src="{data_url(logo, "image/svg+xml")}"')
        if mid == "js/config.js" and partner is not None:
            mime = "image/svg+xml" if partner.suffix == ".svg" else "image/png"
            text = re.sub(r"^export const PARTNER_LOGOS = \[.*\];$",
                          f'export const PARTNER_LOGOS = ["{data_url(partner, mime)}"];', text, flags=re.M)
        code.append(transform(mid, text))
    bundle = ('"use strict";\n(() => {\nconst __mods = {}, __done = {};\n'
              "function __def(id, factory) { __mods[id] = factory; }\n"
              "function __req(id) {\n  if (__done[id]) return __done[id];\n"
              "  const exports = (__done[id] = {});\n  __mods[id](exports);\n  return exports;\n}\n"
              + "".join(code) + '__req("js/main.js");\n})();\n')
    shim = """<script>
// this file has no server: fetch() answers the data files from the page, and api/ calls fail fast
(() => {
  const read = (id) => JSON.parse(document.getElementById(id).textContent);
  const files = { "data/radar.json": read("embedded-radar"), "data/synopses.json": read("embedded-synopses") };
  const realFetch = window.fetch.bind(window);
  window.fetch = (url, opts) => {
    const key = String(url).replace(/^\\.?\\//, "").split("?")[0];
    if (key in files) return Promise.resolve(new Response(JSON.stringify(files[key]),
      { status: 200, headers: { "Content-Type": "application/json" } }));
    if (key.startsWith("api/")) return Promise.reject(new TypeError("pas de serveur : fichier autonome"));
    return realFetch(url, opts);
  };
})();
</script>"""
    page = html_ascii((WEB / "index.html").read_text(encoding="utf-8"))
    css = css_ascii((WEB / "css" / "app.css").read_text(encoding="utf-8"))
    page = page.replace('<link rel="stylesheet" href="css/app.css">', f"<style>\n{css}\n</style>")
    page = page.replace("assets/logo.svg", data_url(logo, "image/svg+xml"))
    bundle = js_ascii(bundle).replace("</script", "<\\/script")
    if "<!--" in bundle:
        raise RuntimeError('"<!--" in web/js would confuse the HTML parser: write it differently')
    blocks = "\n  ".join([json_block("embedded-radar", WEB / "data" / "radar.json"),
                          json_block("embedded-synopses", WEB / "data" / "synopses.json"),
                          js_ascii(shim), f"<script>\n{bundle}</script>"])
    page = page.replace('<script type="module" src="js/main.js"></script>', blocks)
    if 'src="js/main.js"' in page or "css/app.css" in page:
        raise RuntimeError("index.html changed: update export_web_standalone.py")
    if not page.isascii():
        raise RuntimeError("the page still holds a non-ASCII character")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(page, encoding="ascii")
    print(f"saved {OUT} ({OUT.stat().st_size / 1e6:.1f} MB, {len(code)} modules, "
          f"logo {'included' if partner else 'missing'})")


if __name__ == "__main__":
    main()
