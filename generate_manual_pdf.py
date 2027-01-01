"""
generate_manual_pdf.py — construit static/manual.pdf (avec captures d'écran)
à partir de templates/manual.html (source unique).
    pip install reportlab beautifulsoup4 pillow
    python generate_manual_pdf.py
"""
import os, re
from bs4 import BeautifulSoup, NavigableString, Tag
from PIL import Image as PILImage
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, PageBreak,
                                Image, Table, TableStyle, KeepTogether, HRFlowable)
from reportlab.platypus.tableofcontents import TableOfContents

BASE = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(BASE, "templates", "manual.html")
OUT = os.path.join(BASE, "static", "manual.pdf")

def find_font(names):
    for d in ["C:/Windows/Fonts", "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/Library/Fonts"]:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return p
FR = find_font(["segoeui.ttf", "DejaVuSans.ttf"]); FB = find_font(["segoeuib.ttf", "DejaVuSans-Bold.ttf"])
FI = find_font(["segoeuii.ttf", "DejaVuSans-Oblique.ttf"]); FZ = find_font(["segoeuiz.ttf", "DejaVuSans-BoldOblique.ttf"])
FM = find_font(["consola.ttf", "DejaVuSansMono.ttf"])
pdfmetrics.registerFont(TTFont("M", FR)); pdfmetrics.registerFont(TTFont("M-B", FB))
pdfmetrics.registerFont(TTFont("M-I", FI)); pdfmetrics.registerFont(TTFont("M-BI", FZ))
pdfmetrics.registerFont(TTFont("M-C", FM))
pdfmetrics.registerFontFamily("M", normal="M", bold="M-B", italic="M-I", boldItalic="M-BI")

NAVY = colors.HexColor("#05225f"); ACCENT = colors.HexColor("#2563eb"); MUTED = colors.HexColor("#6b7280")
ss = getSampleStyleSheet()
def S(name, **kw):
    kw.setdefault("fontName", "M")
    return ParagraphStyle(name, parent=ss["Normal"], **kw)
st_title = S("t", fontSize=30, leading=36, textColor=NAVY, alignment=1, fontName="M-B")
st_sub = S("s", fontSize=14, leading=20, textColor=MUTED, alignment=1)
st_h1 = S("h1", fontSize=17, leading=22, textColor=NAVY, fontName="M-B", spaceBefore=6, spaceAfter=8, keepWithNext=1)
st_grp = S("g", fontSize=9, leading=12, textColor=MUTED, fontName="M-B", spaceAfter=2, keepWithNext=1)
st_h3 = S("h3", fontSize=11.5, leading=15, textColor=ACCENT, fontName="M-B", spaceBefore=8, spaceAfter=3, keepWithNext=1)
st_b = S("b", fontSize=10, leading=14.5, spaceAfter=5)
st_li = S("li", fontSize=10, leading=14.5, spaceAfter=2)
st_tip = S("tip", fontSize=9.5, leading=13.5, backColor=colors.HexColor("#f0fdf4"), borderPadding=6, leftIndent=8, rightIndent=8, spaceBefore=6, spaceAfter=10)
st_warn = S("warn", fontSize=9.5, leading=13.5, backColor=colors.HexColor("#fff7ed"), borderPadding=6, leftIndent=8, rightIndent=8, spaceBefore=6, spaceAfter=10)
st_cap = S("cap", fontSize=8.5, leading=11.5, textColor=MUTED, alignment=1, spaceAfter=10)
st_toc1 = S("toc1", fontSize=10.5, leading=16)

EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200d\u2705\u26A0\u2190-\u21FF]|[\u2611-\u2612]")
def clean(t):
    t = t.replace("📷", "(caméra)")
    t = t.replace("→", "->").replace("☐", "[ ]")
    return re.sub(r"\s+", " ", EMOJI.sub("", t)).strip()

def inline(node):
    out = []
    for c in node.children:
        if isinstance(c, NavigableString):
            out.append(str(c).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
        elif isinstance(c, Tag):
            if c.name in ("ul", "ol", "figure", "div") and c.name != "div": continue
            inner = inline(c)
            if c.name == "b": out.append("<b>%s</b>" % inner)
            elif c.name == "i": out.append("<i>%s</i>" % inner)
            elif c.name == "code": out.append('<font name="M-C" color="#1e3a8a">%s</font>' % inner)
            elif c.name == "a": out.append(inner)
            elif c.name == "br": out.append("<br/>")
            else: out.append(inner)
    s = "".join(out).replace("العربية", "Arabe").replace("📷", "(caméra)").replace("⚙️", "(roue dentée)")
    s = EMOJI.sub("", s).replace("→", "->").replace("☐", "[ ]")
    return re.sub(r"[ \t\r\n]+", " ", s).strip()

PAGE_W = A4[0] - 4 * cm
def img_flow(src, maxw=None, maxh=None):
    p = os.path.join(BASE, src.lstrip("/").replace("/", os.sep))
    w, h = PILImage.open(p).size
    maxw = maxw or PAGE_W; maxh = maxh or 14 * cm
    k = min(maxw / w, maxh / h, 1.0 * (maxw / w))
    return Image(p, width=w * k, height=h * k)

def figure(fg, phone_w=None):
    img = fg.find("img"); cap = clean(fg.find("figcaption").get_text(" ")) if fg.find("figcaption") else ""
    if phone_w:
        im = img_flow(img["src"], maxw=phone_w, maxh=10.5 * cm)
    else:
        im = img_flow(img["src"], maxw=min(PAGE_W, 15.5 * cm), maxh=11.5 * cm)
    return im, Paragraph(cap, st_cap)

def lists(node, story, depth=0):
    ordered = node.name == "ol"
    for i, li in enumerate(node.find_all("li", recursive=False), 1):
        bullet = ("%d." % i) if ordered else "•"
        txt = inline(li)
        story.append(Paragraph(txt, ParagraphStyle("l", parent=st_li, leftIndent=18 + depth * 14, bulletIndent=4 + depth * 14),
                               bulletText=bullet))
        for sub in li.find_all(["ul", "ol"], recursive=False): lists(sub, story, depth + 1)
    story.append(Spacer(1, 4))

class Doc(BaseDocTemplate):
    def __init__(self, fn, **kw):
        super().__init__(fn, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=1.8 * cm, **kw)
        self.addPageTemplates([PageTemplate(id="p", frames=[Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="f")], onPage=self.deco)])
    def deco(self, c, d):
        if d.page > 1:
            c.setFont("M", 8); c.setFillColor(MUTED)
            c.drawString(2 * cm, 1.1 * cm, "Masroofi — Manuel d'utilisation")
            c.drawRightString(A4[0] - 2 * cm, 1.1 * cm, "Page %d" % d.page)
    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name == "h1":
            self.notify("TOCEntry", (0, f.getPlainText(), self.page))

def build():
    soup = BeautifulSoup(open(HTML, encoding="utf-8").read(), "html.parser")
    nav_groups = {}
    cur = ""
    for el in soup.select("nav > *"):
        if "grp" in (el.get("class") or []): cur = clean(el.get_text())
        elif el.name == "a": nav_groups[el["href"].lstrip("#")] = cur
    story = []
    story += [Spacer(1, 5 * cm), Paragraph("Masroofi", st_title), Spacer(1, 6),
              Paragraph("Manuel d'utilisation", S("t2", fontSize=20, leading=26, textColor=ACCENT, alignment=1, fontName="M-B")),
              Spacer(1, 10), Paragraph("Guide détaillé, fenêtre par fenêtre, avec captures d'écran", st_sub),
              Spacer(1, 2.5 * cm),
              Paragraph("Gestion des finances familiales, courses, inventaire et application mobile", st_sub),
              Spacer(1, 6 * cm), Paragraph("masroofi.deals — Developed by Lassaad Turki", S("c", fontSize=9, alignment=1, textColor=MUTED)),
              PageBreak()]
    toc = TableOfContents(); toc.levelStyles = [st_toc1]
    story += [Paragraph("Sommaire", st_h1), toc, PageBreak()]
    last_grp = None
    for sec in soup.select("main > section"):
        h2 = sec.find("h2")
        g = nav_groups.get(sec.get("id"), "")
        block = []
        if g and g != last_grp: block.append(Paragraph(g.upper(), st_grp)); last_grp = g
        block.append(Paragraph(clean(h2.get_text(" ")), st_h1))
        story.append(HRFlowable(width="100%", color=colors.HexColor("#d5dbe8"), spaceBefore=4, spaceAfter=6))
        story += block
        for ch in sec.children:
            if not isinstance(ch, Tag) or ch is h2: continue
            n = ch.name; cls = ch.get("class") or []
            if n == "p": story.append(Paragraph(inline(ch), st_b))
            elif n == "h3": story.append(Paragraph(clean(ch.get_text(" ")), st_h3))
            elif n in ("ul", "ol"): lists(ch, story)
            elif n == "div" and "tip" in cls: story.append(Paragraph(inline(ch), st_tip))
            elif n == "div" and "warn" in cls: story.append(Paragraph(inline(ch), st_warn))
            elif n == "figure": story.append(KeepTogether(list(figure(ch))))
            elif n == "div" and "figrow" in cls:
                figs = ch.find_all("figure")
                cw = (PAGE_W - 0.6 * cm) / max(2, min(len(figs), 3))
                cells = []
                for f in figs:
                    im, cp = figure(f, phone_w=cw - 0.4 * cm); cells.append([im, cp])
                t = Table([[c for c in cells]], colWidths=[cw] * len(cells))
                t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
                # chaque cellule = [image, légende] -> sous-tables
                sub = []
                for im, cp in cells:
                    sub.append(Table([[im], [cp]], colWidths=[cw - 0.2 * cm]))
                    sub[-1].setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER")]))
                t = Table([sub], colWidths=[cw] * len(sub))
                t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
                story.append(KeepTogether([t]))
        story.append(Spacer(1, 10))
    Doc(OUT, title="Masroofi — Manuel d'utilisation", author="Lassaad Turki").multiBuild(story)
    print("OK ->", OUT)

if __name__ == "__main__":
    build()
