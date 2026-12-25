"""Build docs/Signal_Warriors_End_to_End_Use_Case_Manual.pdf from the Markdown file next to it.

Needs only Python and Playwright with Chromium (pip install playwright; playwright install chromium).
Run:  python scripts/build_manual.py [path to another version of the Markdown file]
The page numbers in the contents and in the index tables come from a first
rendering; the second rendering prints them.
"""

import base64
import html
import re
import struct
import sys
import tempfile
import zlib
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
SOURCE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DOCS / "Signal_Warriors_End_to_End_Use_Case_Manual.md"
TARGET = SOURCE.with_suffix(".pdf")
TEXT_MM, MAX_H_MM, MM_PER_PX = 178, 205, 178 / 976  # one screenshot pixel is printed at the same size everywhere

CSS = """
@page { size: A4; margin: 17mm 16mm 17mm; }
* { box-sizing: border-box; } html { -webkit-print-color-adjust: exact; }
body { margin: 0; font: 10pt/1.48 "Segoe UI", Arial, sans-serif; color: #1c2740; }
h1 { break-before: page; margin: 0 0 5mm; padding-bottom: 2.5mm; font-size: 22pt; line-height: 1.2; color: #12306f; border-bottom: 2.5px solid #2f5bd3; }
h2 { margin: 7mm 0 2.5mm; font-size: 15pt; line-height: 1.25; color: #12306f; } h3 { margin: 5.5mm 0 2mm; font-size: 12pt; color: #1d4fbf; }
h1, h2, h3, .cap { break-after: avoid; } p { margin: 0 0 2.4mm; orphans: 3; widows: 3; } ul, ol { margin: 0 0 3mm; padding-left: 6mm; } li { margin: .7mm 0; }
a { color: #1d4fbf; text-decoration: none; } em { color: #33415c; }
code { font: 8.6pt Consolas, monospace; padding: 0 1mm; background: #eef2f9; border-radius: 1mm; overflow-wrap: anywhere; }
pre { margin: 0 0 3mm; padding: 3mm 4mm; background: #f3f6fb; border-left: 3px solid #2f5bd3; border-radius: 1.5mm; white-space: pre-wrap; break-inside: avoid; } pre code { padding: 0; background: none; }
blockquote { margin: 0 0 3.5mm; padding: 2.5mm 4mm; background: #fff7e6; border-left: 3px solid #d08a10; border-radius: 1.5mm; break-inside: avoid; } blockquote p { margin: 0; }
figure { margin: 3mm 0 1.5mm; break-inside: avoid; } figure img { display: block; max-width: 100%; border: 1px solid #cfd8e6; border-radius: 1.5mm; } figure svg { display: block; width: 100%; height: auto; border: 1px solid #dfe5ef; border-radius: 1.5mm; }
figcaption, .cap { margin: 1.5mm 0; font-size: 9pt; font-weight: 700; color: #33415c; }
ol.legend { list-style: none; margin: 0 0 4.5mm; padding: 0; columns: 2; column-gap: 7mm; font-size: 9pt; line-height: 1.38; } ol.legend.one { columns: 1; }
ol.legend li { position: relative; min-height: 5mm; margin: 0 0 1.2mm; padding-left: 6.5mm; break-inside: avoid; } ol.legend li > i { position: absolute; left: 0; top: .1mm; width: 4.7mm; height: 4.7mm; font: 700 7.6pt/4.7mm Arial; color: #fff; text-align: center; background: #d4005a; border-radius: 50%; }
.keep, .fig { break-inside: avoid; } .fig.side { display: flex; gap: 7mm; align-items: flex-start; } .fig.side ol.legend { flex: 1; columns: 1; margin-top: 3mm; } code.nb { white-space: nowrap; }
table { width: 100%; margin: 0 0 5mm; border-collapse: collapse; font-size: 8.7pt; line-height: 1.36; } thead { display: table-header-group; } tr { break-inside: avoid; }
th { padding: 1.5mm 2mm; color: #fff; background: #2a4a94; text-align: left; font-weight: 600; } td { padding: 1.3mm 2mm; border-bottom: 1px solid #dfe5ef; vertical-align: top; overflow-wrap: break-word; } tbody tr:nth-child(even) { background: #f7f9fd; } td code { font-size: 7.9pt; padding: 0 .6mm; overflow-wrap: normal; }
table.dense { font-size: 8pt; } table.dense td { padding: .8mm 1.6mm; } table.dense td code { font-size: 7.3pt; }
.cover { height: 262mm; display: flex; flex-direction: column; justify-content: center; } .cover h1 { break-before: auto; border: 0; margin: 0 0 3mm; padding: 0; font-size: 34pt; } .cover .sub { font-size: 14pt; color: #33415c; margin-bottom: 12mm; } .cover .band { height: 5mm; margin-bottom: 14mm; background: linear-gradient(90deg, #2f5bd3 0 34%, #0b8a6c 34% 67%, #6d3fd6 67%); border-radius: 2mm; } .cover ul { list-style: none; padding: 0; font-size: 11pt; } .cover li { margin: 1.6mm 0; }
.toc { break-before: page; } .toc h1 { break-before: auto; } .toc a { display: flex; align-items: baseline; color: #1c2740; } .toc a::before { content: ""; order: 2; flex: 1; margin: 0 2mm; border-bottom: 1px dotted #9aa8bf; } .toc a b { order: 1; font-weight: inherit; } .toc a span { order: 3; font-variant-numeric: tabular-nums; }
.toc .l1 { margin-top: 2.6mm; font-weight: 700; font-size: 10.5pt; } .toc .l2 { padding-left: 6mm; font-size: 9.2pt; line-height: 1.5; }
"""


def inline(text: str) -> str:
    codes = []
    def keep(match):
        codes.append(html.escape(match[1], quote=False))
        return f"\0{len(codes) - 1}\0"
    text = html.escape(re.sub(r"`([^`]+)`", keep, text), quote=False)
    text = re.sub(r"\[([^\[\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*(?!\s)([^*]+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", text)
    def show(match):
        code = codes[int(match[1])]
        if len(code) <= 30:
            return f'<code class="nb">{code}</code>'
        return "<code>" + re.sub(r"([/_])(?=\w)", r"\1<wbr>", code) + "</code>"
    return re.sub("\0(\\d+)\0", show, text)


def jpeg_size(data: bytes) -> tuple[int, int]:
    i = 2
    while i < len(data):
        marker, size = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h
        i += 2 + size
    raise ValueError("Not a JPEG file.")


def figure(anchor: str, alt: str, path: str, items: list[str]) -> str:
    """One picture with its caption and numbered legend, kept together on a page."""
    file = DOCS / path
    caption = f"<figcaption>{inline(alt)}</figcaption>"
    one = " one" if len(items) < 3 else ""
    legend = f'<ol class="legend{one}">' + "".join(f"<li><i>{n}</i>{t}</li>" for n, t in enumerate(items, 1)) + "</ol>"
    if file.suffix == ".svg":
        return f'<div class="fig"><figure id="{anchor}">{file.read_text(encoding="utf-8")}{caption}</figure>{legend}</div>'
    data = file.read_bytes()
    w, h = jpeg_size(data)
    scale = 2 if file.stem.startswith("mob-") else 1.5
    mm = MM_PER_PX * (0.8 if file.stem.startswith(("mob-", "chat-")) else 1)
    width = min(TEXT_MM, w / scale * mm)
    side = width < 118
    if not side:  # leave room for the legend below the picture
        lines = sum(1 + len(re.sub("<.*?>", "", t)) // 50 for t in items) / (1 if one else 2)
        width = min(width, min(MAX_H_MM, 236 - 4.4 * lines - 0.7 * len(items)) * w / h)
    else:
        width = min(width, MAX_H_MM * w / h)
    src = "data:image/jpeg;base64," + base64.b64encode(data).decode()
    return (f'<div class="fig{" side" if side else ""}"><figure id="{anchor}" style="width:{width:.1f}mm;flex:none;max-width:100%"><img style="width:{width:.1f}mm" '
            f'alt="{html.escape(alt)}" src="{src}">{caption}</figure>{legend}</div>')


def convert(markdown: str, pages: dict[str, int]) -> str:
    lines, out, toc, anchor, i = markdown.split("\n"), [], [], "", 0
    first = True
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if m := re.match(r'^<a id="([\w-]+)"></a>$', line):
            anchor = m[1]
        elif m := re.match(r"^(#+) (.*)$", line):
            level = len(m[1])
            if first:
                j = next(k for k in range(i, len(lines)) if lines[k].startswith("<a id="))
                cover = convert("\n".join(["x"] + lines[i + 1:j]), pages).replace("<p>x</p>", "").replace("<p><strong>A visual", '<p class="sub"><strong>A visual')
                out.append(f'<section class="cover"><div class="band"></div><h1>{inline(m[2])}</h1>{cover}</section>@@TOC@@')
                first, i = False, j
                continue
            out.append(f'<h{level} id="{anchor}">{inline(m[2])}</h{level}>')
            if level < 3:
                toc.append(f'<a class="l{level}" href="#{anchor}"><b>{inline(m[2])}</b><span>{pages.get(anchor, "")}</span></a>')
            anchor = ""
        elif line.startswith("```"):
            j = lines.index("```", i + 1)
            out.append(f"<pre><code>{html.escape(chr(10).join(lines[i + 1:j]))}</code></pre>")
            i = j
        elif m := re.match(r"^!\[(.*)\]\((.*)\)$", line):
            items, i = [], i + 2
            while i < len(lines) and re.match(r"^\d+\. ", lines[i]):
                items.append(inline(lines[i].split(". ", 1)[1]))
                i += 1
            out.append(figure(anchor, m[1], m[2], items))
            anchor = ""
            continue
        elif re.match(r"^\*\*Table \d+\.", line):
            out.append(f'<p class="cap" id="{anchor}">{inline(line.strip("*"))}</p>')
            anchor = ""
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", lines[i].strip())[1:-1]])
                i += 1
            body = [r for r in rows[1:] if not all(re.fullmatch(r"-+", c) for c in r)]
            if rows[0][:2] == ["No.", "Figure"]:  # the figure index gets page numbers
                rows[0] = rows[0] + ["Page"]
                body = [r + [str(pages.get(re.search(r"#([\w-]+)", r[0])[1], ""))] for r in body]
            cells = lambda row, tag: "".join(f"<{tag}>{inline(c)}</{tag}>" for c in row)  # noqa: E731
            table = f'<table{" class=dense" if len(body) > 40 else ""}><thead><tr>{cells(rows[0], "th")}</tr></thead><tbody>{"".join(f"<tr>{cells(r, chr(116) + chr(100))}</tr>" for r in body)}</tbody></table>'
            if len(body) <= 14 and out and out[-1].startswith('<p class="cap"'):
                table = f'<div class="keep">{out.pop()}{table}</div>'
            out.append(table)
            continue
        elif re.match(r"^\d+\. ", line) or line.startswith("- "):
            ordered, items = line[0] != "-", []
            while i < len(lines) and re.match(r"^\d+\. " if ordered else r"^- ", lines[i]):
                items.append(inline(re.sub(r"^(\d+\.|-) ", "", lines[i])))
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{t}</li>" for t in items) + f"</{tag}>")
            continue
        elif line.startswith("> "):
            out.append(f"<blockquote><p>{inline(line[2:])}</p></blockquote>")
        else:
            out.append(f"<p>{inline(line)}</p>")
        i += 1
    result = "\n".join(out)
    if toc:
        result = result.replace("@@TOC@@", '<nav class="toc"><h1 id="contents">Contents</h1>' + "".join(toc) + "</nav>")
    return result


def destinations(pdf: bytes) -> tuple[dict[str, int], int]:
    """Named destination -> page number, read from Chromium's own PDF output."""
    objects = {int(m[1]): m[2] for m in re.finditer(rb"(?:^|\n)(\d+) 0 obj\n(.*?)\nendobj", pdf, re.S)}
    order, root = [], next(v for v in objects.values() if b"/Type /Catalog" in v)

    def walk(number):
        body = objects[number]
        if b"/Kids" in body:
            for kid in re.findall(rb"(\d+) 0 R", re.search(rb"/Kids\s*\[(.*?)\]", body, re.S)[1]):
                walk(int(kid))
        else:
            order.append(number)
    walk(int(re.search(rb"/Pages (\d+) 0 R", root)[1]))
    dests = objects[int(re.search(rb"/Dests (\d+) 0 R", root)[1])]
    return {m[1].decode(): order.index(int(m[2])) + 1 for m in re.finditer(rb"/([\w-]+) \[(\d+) 0 R", dests)}, len(order)


def main() -> None:
    from playwright.sync_api import sync_playwright

    markdown = SOURCE.read_text(encoding="utf-8")
    title = html.escape(markdown.splitlines()[0].lstrip("# "))
    version = re.search(r"\*\*Version:\*\* ([\d.]+\d)", markdown)[1]
    footer = ('<div style="width:100%;padding:0 16mm;font:7.5pt Segoe UI,Arial;color:#6b7890;display:flex;justify-content:space-between">'
              f'<span>{title} · {version}</span><span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>')
    pages: dict[str, int] = {}
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
        document = Path(folder) / "manual.html"
        browser = p.chromium.launch()
        for attempt in range(4):
            page = browser.new_page()
            document.write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title><style>{CSS}</style></head>'
                             f"<body>{convert(markdown, pages)}</body></html>", encoding="utf-8")
            page.goto(document.as_uri(), wait_until="load", timeout=90000)  # a file loads more reliably than 30 MB of text
            pdf = page.pdf(prefer_css_page_size=True, print_background=True, outline=True, tagged=True, display_header_footer=True,
                           header_template="<span></span>", footer_template=footer)
            page.close()
            found, total = destinations(pdf)
            if found == pages:
                break
            pages = found
        browser.close()
    TARGET.write_bytes(pdf)
    print(f"{TARGET.name}: {total} pages, {len(pdf) / 1e6:.1f} MB, {len(pages)} link targets, {attempt + 1} renderings")


if __name__ == "__main__":
    main()
