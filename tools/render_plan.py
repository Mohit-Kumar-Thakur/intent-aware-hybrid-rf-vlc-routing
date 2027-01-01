"""Print the research plan from Markdown. Requires markdown-it-py and Playwright."""
import argparse
import base64
import re
from pathlib import Path
from urllib.parse import urljoin

from markdown_it import MarkdownIt
from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"
BASE = "https://github.com/Mohit-Kumar-Thakur/intent-aware-hybrid-rf-vlc-routing/blob/main/docs/"
STYLE = """
@page {size:A4; margin:0}
* {box-sizing:border-box}
body {margin:0;color:#19354a;font:11pt/1.405 "Segoe UI",Arial,sans-serif}
article {position:relative;width:210mm;height:297mm;padding:14mm 16mm;break-after:page;
         border-top:2mm solid #0a746a; --size:11pt;}
article:last-child {break-after:auto}
header,footer {font-size:9pt;color:#455d6f;display:flex;justify-content:space-between;
               font-weight:600;letter-spacing:.06em}
header {text-transform:uppercase;color:#086b64;padding-bottom:5mm}
footer {position:absolute;bottom:10mm;left:16mm;right:16mm;padding-top:2.5mm;
        border-top:1px solid #b6cacb;letter-spacing:.01em}
main {font-size:var(--size);display:flow-root}
h1,h2,h3 {color:#102d45;line-height:1.13;letter-spacing:-.018em;margin:0 0 .48em}
h1 {font-size:2.35em;max-width:96%} h2 {font-size:1.89em}
h3 {font-size:1.18em;color:#056960;margin:1.03em 0 .43em}
p {margin:.65em 0} main>:last-child {margin-bottom:0}
strong {font-weight:650;color:#102d45}
a {color:#006963;text-decoration:underline;text-underline-offset:1.8px;text-decoration-color:#63aca3}
header a {text-decoration:none}
blockquote {border-left:3pt solid #087a70;background:#e8f5f3;padding:.75em .94em;margin:1em 0}
blockquote p {margin:0}
ul,ol {padding-left:1.4em;margin:.65em 0}
li {padding-left:.28em;margin-bottom:.57em}
li::marker {font-weight:700;color:#0b7c72}
table {border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:.91em;
       margin:.83em 0 1.02em;line-height:1.3}
th,td {text-align:left;vertical-align:top;padding:.44em .58em;border-bottom:1px solid #d3e0e4}
th {background:#173b50;color:white;font-weight:600}
td:first-child {font-weight:600}
tr:nth-child(even) {background:#f0f6f7}
img {display:block;width:100%;margin:.95em auto .65em}
code {font: .91em Consolas,monospace}
pre {background:#16384f;color:#f4fbff;padding:.78em .95em;white-space:pre-wrap}
"""


def document(stem):
    raw = (DOCS / (stem+'.md')).read_text(encoding="utf-8")
    pages = re.split(r"\n(?=## )", raw)
    md = MarkdownIt().enable("table")
    out = ['<!doctype html><meta charset="utf-8"><title>Faster intent-aware routing</title>',
           f"<style>{STYLE}</style>"]
    def embed(match):
        path = (DOCS / match[1]).resolve()
        if not path.is_relative_to(DOCS.parent) or path.suffix != '.png':
            raise ValueError("Only local PNG figures are supported")
        payload = base64.b64encode(path.read_bytes()).decode()
        return f'src="data:image/png;base64,{payload}"'
    title = 'Simulation results' if stem=='optimization-results' else 'Research plan'
    for i, content in enumerate(pages, 1):
        body = re.sub(r'src="([^"]+)"',embed,md.render(content))
        body = re.sub(r'href="([^"]+)"', lambda m: f'href="{urljoin(BASE, m[1])}"', body)
        out.append(f"""
        <article>
          <header><a href="{BASE}{stem}.md">Proposed Framework &nbsp; / &nbsp; RF + VLC</a>
                  <span>{title} &nbsp; • &nbsp; 01 Jan 2027</span></header>
          <main>{body}</main>
          <footer><span>Intent-aware routing &nbsp; / &nbsp; Vehicles and UAVs</span>
                  <span>{i:02d} &nbsp; / &nbsp; {len(pages):02d}</span></footer>
        </article>""")
    return "".join(out)


def render(channel,stem):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=channel)
        page = browser.new_page()
        page.emulate_media(media="print")
        page.set_content(document(stem))
        page.evaluate("document.fonts.ready")
        sizes = page.locator("article").evaluate_all("""pages => pages.map(page => {
          const main = page.querySelector('main'), footer = page.querySelector('footer');
          for (let size = 116; size >= 96; size--) {
            page.style.setProperty('--size', (size/10)+'pt');
            if (main.getBoundingClientRect().bottom < footer.getBoundingClientRect().top - 16 &&
                main.scrollWidth <= main.clientWidth+1) return size/10;
          }
          throw Error("Page overflow: " + main.firstElementChild.textContent);
        })""")
        print("Body type sizes in points", sizes)
        page.pdf(path=str(DOCS / (stem+'.pdf')), print_background=True,
                 prefer_css_page_size=True, tagged=True, outline=True)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", help="Installed Chrome channel, e.g. chrome or msedge")
    parser.add_argument("--results",action="store_true",help="Print the implementation results")
    args = parser.parse_args()
    render(args.channel,'optimization-results' if args.results else 'optimization-plan')
