#!/usr/bin/env python3
"""Rendert ein Radius56-Instagram-Bild (Feed 1080x1350 oder Story 1080x1920).

Aufruf:
    python3 tools/render_post.py post.json

post.json:
{
  "slug": "2026-11-24-brueckensperrung",
  "ort": "Neuwied",
  "kategorie": "Verkehr",
  "titel": "Raiffeisenbrücke ab Montag nachts gesperrt",
  "kachelText": "Gesperrt",
  "kachelSub": "Raiffeisenbrücke, nachts",
  "farbe": "navy",            # navy | blau | orange (orange nur für Blaulicht)
  "footer": "Alle Infos in der Caption →",
  "format": "feed",           # feed | story
  "bild": "public/social/fotos/pfaffendorfer-bruecke.jpg",   # optional: lizenzfreies Hintergrundfoto (Pfad im Repo)
  "bildCredit": "Foto: Max Muster, CC BY-SA 4.0, Wikimedia Commons",  # Pflicht, wenn "bild" gesetzt
  "ki": false,                # true bei Higgsfield-Bild -> Credit wird automatisch "Symbolbild (KI)"
  "quelle": "Polizeipräsidium Koblenz",   # steht unten auf der letzten Wisch-Folie
  "slides": [                 # nur Feed: 2-3 Wisch-Folien mit den Details (Karussell)
    {"titel": "Was ist passiert?", "punkte": ["…", "…", "…"]},
    {"titel": "Was heißt das für euch?", "text": "…"},
    {"titel": "…", "punkte": ["…"], "bild": "public/social/fotos/…jpg",   # optional: Foto oben auf der Folie
     "bildCredit": "Foto: …"}     # Pflicht bei Folienfoto
  ]
}

Ergebnis: public/social/<slug>.png bzw. public/social/<slug>-story.png,
bei "slides" zusätzlich public/social/<slug>-2.png, <slug>-3.png, … (nur Feed).
Das Skript gibt alle erzeugten Dateien in Karussell-Reihenfolge aus.
Voraussetzung: npm install (für die Schriften) und Playwright mit Chrome.
"""
import html
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "tools" / "post_template.html"
SLIDE_TEMPLATE = ROOT / "tools" / "slide_template.html"
OUT_DIR = ROOT / "public" / "social"

FARBEN = {"navy": "#0F172A", "blau": "#1D4ED8", "orange": "#C2410C"}
TEXTFARBE = {"navy": "#F97316", "blau": "#FFFFFF", "orange": "#FFFFFF"}


def chrome_path():
    for p in ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]:
        if pathlib.Path(p).exists():
            return p
    return None


def main():
    data = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    fmt = data.get("format", "feed")
    farbe = data.get("farbe", "navy")
    width, height = (1080, 1920) if fmt == "story" else (1080, 1350)
    top_h = 1170 if fmt == "story" else 820

    top_style, top_class, credit_html = "", "", ""
    if data.get("bild") and data.get("ki"):
        # KI-Symbolbild (Higgsfield): Kennzeichnung ist Pflicht, siehe docs/AUTOMATION.md
        data["bildCredit"] = "Symbolbild (KI)"
    if data.get("bild"):
        bild = (ROOT / data["bild"]).resolve()
        if not bild.exists():
            sys.exit(f"Bild nicht gefunden: {bild}")
        if not data.get("bildCredit"):
            sys.exit("bildCredit fehlt (Urheber + Lizenz sind Pflicht, wenn ein Foto genutzt wird)")
        top_style = (
            "background-image:linear-gradient(rgba(15,23,42,.30),rgba(15,23,42,.55) 45%,rgba(15,23,42,.80)),"
            f"url('{bild.as_uri()}');background-size:cover;background-position:"
            + data.get("bildPosition", "center")
        )
        top_class = "foto"
        credit_html = f'<div class="credit">{html.escape(data["bildCredit"])}</div>'

    werte = {
        "TOP_STYLE": top_style,
        "TOP_CLASS": top_class,
        "CREDIT_HTML": credit_html,
        "FONT_DIR": (ROOT / "node_modules" / "@fontsource" / "archivo" / "files").as_uri(),
        "W": str(width),
        "H": str(height),
        "TOP_H": str(top_h),
        "BG": FARBEN.get(farbe, FARBEN["navy"]),
        "KACHEL_FARBE": TEXTFARBE.get(farbe, "#FFFFFF"),
        "KACHEL_TEXT": html.escape(data["kachelText"]),
        "KACHEL_SUB": html.escape(data.get("kachelSub", "")),
        "ORT": html.escape(data["ort"]),
        "KATEGORIE": html.escape(data["kategorie"]),
        "TITEL": html.escape(data["titel"]),
        "FOOTER": html.escape(data.get("footer") or (
            "Wischen für Details →" if fmt == "feed" and data.get("slides") else "Alle Infos in der Caption →")),
    }
    seite = TEMPLATE.read_text(encoding="utf-8")
    for k, v in werte.items():
        seite = seite.replace("{{" + k + "}}", v)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tmp = ROOT / "tools" / ".render.html"
    tmp.write_text(seite, encoding="utf-8")
    name = f"{data['slug']}-story.png" if fmt == "story" else f"{data['slug']}.png"
    ziel = OUT_DIR / name

    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--allow-file-access-from-files"]}
        if chrome_path():
            kwargs["executable_path"] = chrome_path()
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(tmp.as_uri())
        page.wait_for_timeout(700)
        # Überschrift automatisch verkleinern, falls sie zu lang ist
        page.evaluate("""() => {
          const h = document.querySelector('h2');
          let s = parseFloat(getComputedStyle(h).fontSize);
          while (h.scrollHeight > s * 1.1 * 3 + 4 && s > 40) { s -= 2; h.style.fontSize = s + 'px'; }
          const k = document.querySelector('.ktext');
          let ks = parseFloat(getComputedStyle(k).fontSize);
          while (k.scrollWidth > k.parentElement.clientWidth - 80 && ks > 60) { ks -= 4; k.style.fontSize = ks + 'px'; }
        }""")
        page.locator("#post").screenshot(path=str(ziel))
        print(ziel.relative_to(ROOT))
        if fmt == "feed" and data.get("slides"):
            render_slides(data, page, tmp)
        browser.close()
    tmp.unlink(missing_ok=True)


def render_slides(data, page, tmp):
    """Wisch-Folien (Karussell) mit den Details zur Meldung, 1080x1350."""
    slides = data["slides"]
    if len(slides) > 4:
        sys.exit("Höchstens 4 Wisch-Folien (empfohlen 2-3)")
    farbe = data.get("farbe", "navy")
    gesamt = len(slides) + 1
    for i, sl in enumerate(slides, start=2):
        if sl.get("punkte"):
            inhalt = "<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in sl["punkte"]) + "</ul>"
        else:
            inhalt = f"<p>{html.escape(sl.get('text', ''))}</p>"
        letzte = i == gesamt
        footer = (f"Quelle: {data['quelle']}" if data.get("quelle") else "") if letzte else "Weiter wischen →"
        foto_html, post_class = "", ""
        if sl.get("bild"):
            # Objektfoto (z. B. Exposé-Foto) NUR mit schriftlicher Erlaubnis, siehe docs/AUTOMATION.md
            sbild = (ROOT / sl["bild"]).resolve()
            if not sbild.exists():
                sys.exit(f"Folienbild nicht gefunden: {sbild}")
            if not sl.get("bildCredit"):
                sys.exit(f"Folie {i}: bildCredit fehlt (Pflicht, wenn ein Foto genutzt wird)")
            foto_html = (f'<div class="foto" style="background-image:url(\'{sbild.as_uri()}\');'
                         f'background-position:{sl.get("bildPosition", "center")}">'
                         f'<div class="cr">{html.escape(sl["bildCredit"])}</div></div>')
            post_class = "mitfoto"
        werte = {
            "FONT_DIR": (ROOT / "node_modules" / "@fontsource" / "archivo" / "files").as_uri(),
            "FOTO_HTML": foto_html,
            "POST_CLASS": post_class,
            "BG": FARBEN.get(farbe, FARBEN["navy"]),
            "FARBE": farbe,
            "PUNKT": "#C2410C" if farbe == "orange" else "#F97316",
            "ORT": html.escape(data["ort"]),
            "KATEGORIE": html.escape(data["kategorie"]),
            "TITEL": html.escape(sl["titel"]),
            "INHALT": inhalt,
            "FOOTER": html.escape(footer),
            "NR": f"{i}/{gesamt}",
        }
        seite = SLIDE_TEMPLATE.read_text(encoding="utf-8")
        for k, v in werte.items():
            seite = seite.replace("{{" + k + "}}", v)
        tmp.write_text(seite, encoding="utf-8")
        page.set_viewport_size({"width": 1080, "height": 1350})
        page.goto(tmp.as_uri())
        page.wait_for_timeout(500)
        # Text automatisch verkleinern, bis alles auf die Folie passt
        zu_lang = page.evaluate("""() => {
          const b = document.querySelector('.body');
          const els = [...b.querySelectorAll('li,p')];
          let s = 42;
          while (b.scrollHeight > b.clientHeight + 2 && s > 30) {
            s -= 2; els.forEach(e => e.style.fontSize = s + 'px');
          }
          return b.scrollHeight > b.clientHeight + 2;
        }""")
        if zu_lang:
            sys.exit(f"Folie {i} hat zu viel Text – kürzen oder auf zwei Folien verteilen")
        ziel = OUT_DIR / f"{data['slug']}-{i}.png"
        page.locator("#post").screenshot(path=str(ziel))
        print(ziel.relative_to(ROOT))


if __name__ == "__main__":
    main()
