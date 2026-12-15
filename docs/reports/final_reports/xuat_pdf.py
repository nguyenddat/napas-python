# /// script
# dependencies = ["markdown", "playwright", "pymupdf>=1.24"]
# ///
import re
from pathlib import Path

import markdown
import pymupdf
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
CONTENTS = ROOT / "contents"
COVER = CONTENTS / "bia.md"
FRONT = CONTENTS / "phan_dau.md"
REFERENCES = CONTENTS / "tai_lieu_tham_khao.md"
COVER_STYLE = """
@page { size: A4; margin: 0; }
html, body { margin: 0; }
.bia { position: relative; width: 595.3pt; height: 841.9pt; overflow: hidden; font: 13pt/1.3 "Times New Roman", serif; }
:where(.bia) p { margin: 0; text-indent: 0; }
.khung { position: absolute; left: 44pt; top: 22pt; width: 526pt; height: 784pt; }
.noi-dung { position: absolute; left: 110pt; top: 113pt; width: 418pt; height: 600pt; text-align: center; }
.don-vi, .tieu-de, .de-tai, .nhom, .giang-vien, .noi-ngay, .sinh-vien th { font-weight: bold; }
.don-vi { line-height: 22pt; }
.logo { display: flex; justify-content: center; align-items: flex-end; gap: 25pt; margin-top: 33pt; }
.logo img:first-child { height: 78pt; }
.logo img:last-child { height: 62pt; }
.tieu-de { margin-top: 28pt; font-size: 22pt; line-height: 38pt; }
.hoc-phan { margin-top: 4pt; font-size: 14pt; font-style: italic; }
.de-tai { margin-top: 10pt; font-size: 14pt; line-height: 24pt; }
.nhom { margin-top: 26pt; }
.sinh-vien { margin: 6pt 0 0 24pt; border-collapse: collapse; }
.sinh-vien th, .sinh-vien td { padding: 0; height: 20.5pt; text-align: left; font-weight: normal; }
.sinh-vien th { font-weight: bold; }
.sinh-vien td:first-child, .sinh-vien th:first-child { width: 246pt; }
.sinh-vien th { white-space: nowrap; }
.sinh-vien td:last-child, .sinh-vien th:last-child { width: 110pt; text-align: center; }
.giang-vien { margin-top: 18pt; }
.noi-ngay { position: absolute; left: 0; right: 0; top: 585pt; }
"""
STYLE = """
@page {
    size: A4;
    margin: 19mm 18mm 19mm 22mm;
    @bottom-right { content: counter(page); font: 13pt "Times New Roman"; }
}
body { margin: 0; font: 13pt/1.25 "Times New Roman"; }
section + section { break-before: page; }
h1, h2, h3, h4 { font-size: 13pt; break-after: avoid; margin: 1em 0 .5em; }
h1 { margin-top: 0; text-align: center; }
h3 { font-style: italic; }
p { margin: 0 0 .4em; text-align: justify; text-indent: 1.27cm; orphans: 2; widows: 2; }
pre {
    margin: .35em 0 .55em;
    padding: 5pt 7pt;
    border: 1px solid #ccc;
    background: #f0f0f0;
    font: 12pt/1.1 Consolas, monospace;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}
pre code { font: inherit; }
p:has(img), p:has(img) + p:has(> em), p:has(> em):has(+ table) { text-indent: 0; text-align: center; break-inside: avoid; }
p:has(img), p:has(+ table) { break-after: avoid; }
img { display: block; margin: auto; max-width: 100%; max-height: 113mm; }
img[src$=".svg"] { max-height: 145mm; }
table { width: 100%; border-collapse: collapse; line-height: 1.12; margin-bottom: .6em; break-inside: avoid; }
th, td { border: 1px solid #000; padding: 2pt 3pt; vertical-align: top; }
th { background: none; }
tr, li { break-inside: avoid; }
ul { padding-left: 1.27cm; margin: .4em 0; }
li { margin-bottom: .35em; text-align: justify; }
section:last-child p { margin-left: 1cm; text-indent: -1cm; text-align: left; break-inside: avoid; }
a { overflow-wrap: anywhere; color: inherit; }
section:first-child h1 { margin-bottom: 1em; }
section:first-child h1:nth-of-type(2), section:first-child h1:nth-of-type(4) { break-before: page; }
nav { margin-bottom: 2em; }
nav a { display: flex; align-items: flex-end; margin-bottom: .45em; text-decoration: none; break-inside: avoid; }
nav a.H1 span { font-weight: bold; }
nav a.H2 { padding-left: .65cm; }
nav a.H3 { padding-left: 1.3cm; }
nav a.H4 { padding-left: 1.95cm; }
nav span { max-width: 88%; }
nav i { flex: 1; margin: 0 .35em .25em; border-bottom: 1px dotted; }
nav output { min-width: 2em; text-align: right; }
"""

BUILD_INDEX = r"""
() => {
    const headings = document.querySelectorAll("section:first-child h1");
    const lists = Array.from(headings).slice(0, 3).map(heading => {
        const nav = document.createElement("nav");
        heading.after(nav);
        return nav;
    });
    const targets = document.querySelectorAll("h1, h2, h3, h4, p > em:only-child");
    const ids = [];
    for (const target of targets) {
        if (target === headings[0]) continue;
        const label = target.textContent.trim();
        let list = 0;
        if (target.tagName === "EM") {
            if (/^Hình \d/.test(label)) list = 1;
            else if (/^Bảng \d/.test(label)) list = 2;
            else continue;
        }
        target.id = "entry-" + ids.length;
        ids.push(target.id);
        const link = document.createElement("a");
        link.href = "#" + target.id;
        link.className = target.tagName;
        link.innerHTML = "<span></span><i></i><output></output>";
        link.firstChild.textContent = label.replace(/( \[\d+\]\.?|, (các số tiền tính bằng|đơn vị) đồng)$/, "");
        lists[list].append(link);
    }
    return ids;
}
"""


def export_pdf() -> None:
    # 1. Ghép nội dung theo số chương và đặt danh mục tham khảo cuối báo cáo.
    files = sorted(CONTENTS.glob("*.md"), key=lambda path: re.sub(r"\d+", lambda m: m[0].zfill(8), path.name))
    files.remove(COVER)
    files.remove(FRONT)
    files.remove(REFERENCES)
    sections = [markdown.markdown(path.read_text(encoding="utf-8-sig"), extensions=["tables", "fenced_code"]) for path in [FRONT, *files, REFERENCES]]
    html = "".join(f"<section>{section}</section>" for section in sections)

    # 2. Kiểm tra hình trước khi thay bản PDF hiện có.
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        page = browser.new_page()
        page.goto(REFERENCES.as_uri())
        page.set_content(f'<html lang="vi"><style>{STYLE}</style><body>{html}</body></html>')
        missing = page.evaluate("Array.from(document.images).filter(i => !i.naturalWidth).map(i => i.src)")
        if missing:
            raise FileNotFoundError(missing)
        # 3. Đọc trang đích của từng liên kết sau khi dàn trang, rồi điền số trang và kiểm tra lại.
        ids = page.evaluate(BUILD_INDEX)
        numbers = {}
        for _ in range(3):
            pdf = page.pdf(prefer_css_page_size=True, print_background=True)
            with pymupdf.open(stream=pdf, filetype="pdf") as document:
                destinations = document.resolve_names()
                pages = {key: destinations[key]["page"] + 1 for key in ids}
            if pages == numbers:
                break
            numbers = pages
            page.evaluate("pages => document.querySelectorAll('nav a').forEach(a => a.lastChild.textContent = pages[a.hash.slice(1)])", numbers)
        else:
            raise ValueError("Số trang trong các danh mục chưa ổn định.")
        # 4. Dựng trang bìa riêng, không đánh số, để trang mục lục vẫn là trang 1.
        cover = markdown.markdown(COVER.read_text(encoding="utf-8-sig"))
        page.set_content(f'<html lang="vi"><style>{COVER_STYLE}</style><body>{cover}</body></html>')
        missing = page.evaluate("Array.from(document.images).filter(i => !i.naturalWidth).map(i => i.src)")
        if missing:
            raise FileNotFoundError(missing)
        cover_pdf = page.pdf(prefer_css_page_size=True, print_background=True)
        browser.close()
    # 5. Chèn bìa lên đầu; liên kết mục lục trỏ theo đối tượng trang nên không lệch.
    with pymupdf.open(stream=pdf, filetype="pdf") as document, pymupdf.open(stream=cover_pdf, filetype="pdf") as cover_document:
        if cover_document.page_count != 1:
            raise ValueError("Trang bìa phải đúng một trang.")
        document.insert_pdf(cover_document, start_at=0)
        (ROOT / "INT1405-20261-02_BaoCaoBTL_CacHeThongPhanTan_NAPAS.pdf").write_bytes(document.tobytes(garbage=3, deflate=True))


if __name__ == "__main__":
    export_pdf()
