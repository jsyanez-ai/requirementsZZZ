#!/usr/bin/env python3
"""Export požiadaviek do Word dokumentov a Excel matice trasovateľnosti.

Výstupy (priečinok output/):
  * Funkcna_specifikacia_LOGIKA.docx
  * Funkcna_specifikacia_OVLADANIE.docx
  * Matica_trasovatelnosti.xlsx
"""

from __future__ import annotations

import sys
from collections import OrderedDict
from datetime import date

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Pt, RGBColor
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from common import OUTPUT_DIR, Requirement, by_prefix, load_all, reverse_index

STATUS_LABEL = {"navrhnute": "Navrhnuté", "schvalene": "Schválené"}


# --------------------------------------------------------------------------- Word
def _kv_table(doc: Document, rows: list[tuple[str, str]]) -> None:
    table = doc.add_table(rows=0, cols=2)
    table.style = "Light Grid Accent 1"
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    for k, v in rows:
        cells = table.add_row().cells
        cells[0].text = k
        cells[0].paragraphs[0].runs[0].bold = True
        cells[1].text = v
    doc.add_paragraph()


def build_spec_docx(specs: list[Requirement], all_reqs: dict[str, Requirement],
                    title: str, subtitle: str, filename: str) -> None:
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)

    doc.add_heading(title, level=0)
    p = doc.add_paragraph(subtitle)
    p.runs[0].italic = True
    doc.add_paragraph(f"Vygenerované: {date.today():%d.%m.%Y} · Počet požiadaviek: {len(specs)}")

    # 1. Úvod
    doc.add_heading("1 Úvod", level=1)
    doc.add_paragraph(
        "Tento dokument je automaticky generovaný z repozitára požiadaviek (Requirements as Code). "
        "Každá požiadavka uvádza svoj jednoznačný identifikátor, znenie, zdroj a väzby na nadradené "
        "požiadavky predpisov manažéra infraštruktúry (REQ-INF). Dokument neupravujte ručne – zmeny "
        "vykonajte v YAML súboroch a dokument vygenerujte znova."
    )

    # Kapitoly podľa poľa 'kapitola'
    chapters: "OrderedDict[str, list[Requirement]]" = OrderedDict()
    for s in specs:
        chapters.setdefault(s.kapitola, []).append(s)

    for ci, (chapter, items) in enumerate(chapters.items(), start=2):
        doc.add_heading(f"{ci} {chapter}", level=1)
        for si, s in enumerate(items, start=1):
            doc.add_heading(f"{ci}.{si} {s.id} – {s.nazov}", level=2)
            doc.add_paragraph(s.text)

            req_links = [l for l in s.links if l.startswith("REQ-INF")]
            cross = [l for l in s.links if not l.startswith("REQ-INF")]
            fmt = lambda ids: "\n".join(  # noqa: E731
                f"{i} – {all_reqs[i].nazov}" if i in all_reqs else f"{i} (neexistuje!)" for i in ids
            ) or "—"
            _kv_table(doc, [
                ("ID", s.id),
                ("Status", STATUS_LABEL.get(s.status, s.status)),
                ("Zdroj", s.zdroj),
                ("Väzba na predpisy", fmt(req_links)),
                ("Krížové odkazy", fmt(cross)),
            ])
            if not req_links:
                warn = doc.add_paragraph("⚠ Požiadavka nemá väzbu na žiadny predpis (možné zlatenie).")
                warn.runs[0].font.color.rgb = RGBColor(0xC0, 0x00, 0x00)

    # Záverečná tabuľka väzieb
    doc.add_heading(f"{len(chapters) + 2} Prehľad väzieb na predpisy", level=1)
    t = doc.add_table(rows=1, cols=3)
    t.style = "Light Grid Accent 1"
    for c, h in zip(t.rows[0].cells, ("ID", "Názov", "Predpisy")):
        c.text = h
    for s in specs:
        r = t.add_row().cells
        r[0].text = s.id
        r[1].text = s.nazov
        r[2].text = ", ".join(l for l in s.links if l.startswith("REQ-INF")) or "—"

    path = OUTPUT_DIR / filename
    doc.save(path)
    print(f"  ✔ {path.relative_to(OUTPUT_DIR.parent)}")


# --------------------------------------------------------------------------- Excel
HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(bold=True, color="FFFFFF")
GAP_FILL = PatternFill("solid", fgColor="F8CBAD")
OK_FILL = PatternFill("solid", fgColor="C6EFCE")
THIN = Side(style="thin", color="999999")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")


def _write_sheet(ws, headers: list[str], rows: list[list], widths: list[int], status_col: int | None) -> None:
    ws.append(headers)
    for c in ws[1]:
        c.fill, c.font, c.border = HEADER_FILL, HEADER_FONT, BORDER
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for row in rows:
        ws.append(row)
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment, c.border = WRAP, BORDER
        if status_col is not None:
            sc = row[status_col]
            sc.fill = GAP_FILL if str(sc.value).startswith(("NEPOKRYTÉ", "BEZ")) else OK_FILL
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = ws.dimensions


def build_matrix(reqs: list[Requirement]) -> None:
    all_by_id = {r.id: r for r in reqs}
    rev = reverse_index(reqs)
    wb = Workbook()

    # Forward: predpis -> špecifikácie
    ws = wb.active
    ws.title = "Forward_Predpisy"
    rows = []
    for p in by_prefix(reqs, "REQ-INF"):
        log = [i for i in rev.get(p.id, []) if i.startswith("SPEC-LOG")]
        ovl = [i for i in rev.get(p.id, []) if i.startswith("SPEC-OVL")]
        stav = "POKRYTÉ" if (log or ovl) else "NEPOKRYTÉ (GAP)"
        rows.append([p.id, p.nazov, p.zdroj, STATUS_LABEL.get(p.status, p.status),
                     "\n".join(log) or "—", "\n".join(ovl) or "—", stav])
    _write_sheet(ws, ["ID predpisu", "Názov", "Zdroj", "Status",
                      "SPEC-LOG (logika)", "SPEC-OVL (ovládanie)", "Stav pokrytia"],
                 rows, [14, 45, 40, 12, 20, 20, 20], status_col=6)

    # Backward pre logiku a ovládanie
    for prefix, name in (("SPEC-LOG", "Backward_Logika"), ("SPEC-OVL", "Backward_Ovladanie")):
        ws = wb.create_sheet(name)
        rows = []
        for s in by_prefix(reqs, prefix):
            preds = [l for l in s.links if l.startswith("REQ-INF")]
            cross = [l for l in s.links if not l.startswith("REQ-INF")]
            pred_names = "\n".join(f"{l} – {all_by_id[l].nazov}" if l in all_by_id else l for l in preds)
            stav = "OK" if preds else "BEZ VÄZBY (ZLATENIE)"
            rows.append([s.id, s.nazov, s.kapitola, STATUS_LABEL.get(s.status, s.status),
                         "\n".join(preds) or "—", pred_names or "—", "\n".join(cross) or "—", stav])
        _write_sheet(ws, ["ID špecifikácie", "Názov", "Kapitola", "Status", "Predpisy (REQ-INF)",
                          "Názvy predpisov", "Krížové odkazy", "Stav väzby"],
                     rows, [16, 45, 22, 12, 18, 50, 18, 22], status_col=7)

    path = OUTPUT_DIR / "Matica_trasovatelnosti.xlsx"
    wb.save(path)
    print(f"  ✔ {path.relative_to(OUTPUT_DIR.parent)}")


# --------------------------------------------------------------------------- main
def main() -> int:
    reqs, errors = load_all()
    if errors:
        print("Export prerušený – chyby v dátach (spustite validate.py):")
        for e in errors:
            print("  -", e)
        return 1

    OUTPUT_DIR.mkdir(exist_ok=True)
    all_by_id = {r.id: r for r in reqs}
    print("Generujem výstupy:")
    build_spec_docx(by_prefix(reqs, "SPEC-LOG"), all_by_id,
                    "Funkčná špecifikácia – Logika elektronického stavadla",
                    "Úroveň 2 · Zabezpečovacia logika (SPEC-LOG)",
                    "Funkcna_specifikacia_LOGIKA.docx")
    build_spec_docx(by_prefix(reqs, "SPEC-OVL"), all_by_id,
                    "Funkčná špecifikácia – Ovládací systém (pracovisko výpravcu)",
                    "Úroveň 2 · Ovládací systém / pracovisko (SPEC-OVL)",
                    "Funkcna_specifikacia_OVLADANIE.docx")
    build_matrix(reqs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
