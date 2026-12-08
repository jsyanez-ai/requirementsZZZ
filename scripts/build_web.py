#!/usr/bin/env python3
"""Generuje samostatný interaktívny HTML dashboard požiadaviek do docs/index.html.

Všetko CSS, JavaScript aj dáta sú vložené priamo v jednom súbore (bez externých závislostí).
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

from common import ROOT, by_prefix, load_all, reverse_index

DOCS_DIR = ROOT / "docs"

CAT_LABEL = {"REQ-INF": "Predpis", "SPEC-LOG": "Logika", "SPEC-OVL": "Ovládanie"}


def build_data() -> dict:
    reqs, errors = load_all()
    if errors:
        raise SystemExit("Generovanie prerušené – chyby v dátach:\n  - " + "\n  - ".join(errors))

    ids = {r.id for r in reqs}
    rev = reverse_index(reqs)
    items = []
    for prefix in CAT_LABEL:
        for r in by_prefix(reqs, prefix):
            incoming = rev.get(r.id, [])
            item = {
                "id": r.id,
                "cat": prefix,
                "nazov": r.nazov,
                "text": r.text,
                "zdroj": r.zdroj,
                "status": r.status,
                "kapitola": r.kapitola if prefix != "REQ-INF" else "",
                "links": [{"id": l, "ok": l in ids} for l in r.links],
                "backlinks": incoming,
                "subor": str(r.subor.relative_to(ROOT)),
            }
            if prefix == "REQ-INF":
                item["gap"] = not any(x.startswith(("SPEC-LOG", "SPEC-OVL")) for x in incoming)
            else:
                item["orphan"] = not any(l.startswith("REQ-INF") for l in r.links)
            items.append(item)

    return {
        "generated": datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M UTC"),
        "items": items,
    }


def main() -> int:
    data = build_data()
    # bezpečné vloženie JSON do <script>
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.replace("/*__DATA__*/null", payload)
    DOCS_DIR.mkdir(exist_ok=True)
    out = DOCS_DIR / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"  ✔ {out.relative_to(ROOT)} ({len(data['items'])} požiadaviek)")
    return 0


TEMPLATE = r"""<!DOCTYPE html>
<html lang="sk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Požiadavky – Elektronické stavadlo</title>
<style>
  :root {
    --bg: #f6f7f9; --card: #fff; --fg: #1d2430; --muted: #5d6878; --line: #dde2e8;
    --inf: #1f4e78; --log: #2e7d4f; --ovl: #8a4fb5; --gap: #c0392b; --warn: #b9770e;
    --accent: #1f6feb;
  }
  @media (prefers-color-scheme: dark) {
    :root { --bg: #0f1318; --card: #181e25; --fg: #e6e9ee; --muted: #9aa5b4; --line: #2a333d;
            --inf: #6aa8e0; --log: #5cc28a; --ovl: #c39be6; --gap: #ff6b5e; --warn: #f0b43c; --accent: #58a6ff; }
  }
  * { box-sizing: border-box; }
  body { margin: 0; font: 15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
         background: var(--bg); color: var(--fg); }
  header { padding: 24px 24px 8px; max-width: 1100px; margin: 0 auto; }
  h1 { margin: 0 0 4px; font-size: 22px; }
  .sub { color: var(--muted); font-size: 13px; }
  main { max-width: 1100px; margin: 0 auto; padding: 0 24px 48px; }

  .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 16px 0; }
  .stat { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px;
          border-top: 4px solid var(--c); cursor: pointer; text-align: left; color: inherit; font: inherit; }
  .stat:hover { border-color: var(--c); }
  .stat .n { font-size: 28px; font-weight: 700; color: var(--c); line-height: 1.1; }
  .stat .l { color: var(--muted); font-size: 13px; }

  .toolbar { position: sticky; top: 0; z-index: 5; background: var(--bg); padding: 10px 0;
             display: flex; flex-wrap: wrap; gap: 10px; align-items: center; border-bottom: 1px solid var(--line); }
  #q { flex: 1 1 260px; padding: 9px 12px; border: 1px solid var(--line); border-radius: 8px;
       background: var(--card); color: var(--fg); font: inherit; }
  #q:focus { outline: 2px solid var(--accent); outline-offset: -1px; }
  .filters { display: flex; flex-wrap: wrap; gap: 6px; }
  .filters button { border: 1px solid var(--line); background: var(--card); color: var(--fg);
                    padding: 7px 12px; border-radius: 999px; cursor: pointer; font: inherit; font-size: 14px; }
  .filters button[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: #fff; }
  .count { color: var(--muted); font-size: 13px; margin: 12px 0 6px; }

  .card { background: var(--card); border: 1px solid var(--line); border-left: 5px solid var(--c);
          border-radius: 10px; padding: 14px 18px; margin: 10px 0; scroll-margin-top: 80px; }
  .card.flash { animation: flash 1.6s ease-out; }
  @keyframes flash { 0%, 30% { box-shadow: 0 0 0 4px var(--accent); } 100% { box-shadow: 0 0 0 0 transparent; } }
  .card h2 { margin: 0; font-size: 16px; display: flex; flex-wrap: wrap; gap: 8px; align-items: baseline; }
  .card h2 a.id { color: var(--c); font-family: ui-monospace, SFMono-Regular, Menlo, monospace; text-decoration: none; }
  .badge { font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: 999px; border: 1px solid currentColor;
           text-transform: uppercase; letter-spacing: .03em; }
  .b-cat { color: var(--c); }
  .b-schvalene { color: var(--log); } .b-navrhnute { color: var(--warn); }
  .b-gap { color: #fff; background: var(--gap); border-color: var(--gap); }
  .b-orphan { color: #fff; background: var(--warn); border-color: var(--warn); }
  .text { margin: 8px 0; white-space: pre-wrap; }
  .meta { display: grid; grid-template-columns: max-content 1fr; gap: 4px 14px; font-size: 13px; }
  .meta dt { color: var(--muted); } .meta dd { margin: 0; }
  .chip { display: inline-block; margin: 0 6px 4px 0; padding: 1px 8px; border-radius: 6px; text-decoration: none;
          font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12.5px;
          background: color-mix(in srgb, var(--c) 12%, transparent); color: var(--c); border: 1px solid color-mix(in srgb, var(--c) 35%, transparent); }
  .chip:hover { background: color-mix(in srgb, var(--c) 22%, transparent); }
  .chip.broken { --c: var(--gap); text-decoration: line-through; }
  .none { color: var(--muted); }
  .empty { text-align: center; color: var(--muted); padding: 40px; }
  mark { background: #ffe58a; color: #000; border-radius: 2px; }
  .c-REQ-INF { --c: var(--inf); } .c-SPEC-LOG { --c: var(--log); } .c-SPEC-OVL { --c: var(--ovl); } .c-GAP { --c: var(--gap); }
  footer { color: var(--muted); font-size: 12px; text-align: center; padding: 16px; }
</style>
</head>
<body>
<header>
  <h1>Požiadavky – Elektronické stavadlo</h1>
  <div class="sub">Predpisy infraštruktúry (Úroveň 1) → Logika stavadla / Ovládací systém (Úroveň 2) · <span id="gen"></span></div>
</header>
<main>
  <section class="stats" id="stats"></section>
  <div class="toolbar">
    <input id="q" type="search" placeholder="Hľadať podľa ID, názvu alebo textu…  ( / )" autocomplete="off" aria-label="Vyhľadávanie">
    <div class="filters" id="filters" role="group" aria-label="Filter kategórie"></div>
  </div>
  <div class="count" id="count"></div>
  <section id="list"></section>
</main>
<footer>Vygenerované automaticky z YAML súborov (Requirements as Code) skriptom <code>scripts/build_web.py</code>. Neupravujte ručne.</footer>

<script>
const DATA = /*__DATA__*/null;
const ITEMS = DATA.items;
const BY_ID = Object.fromEntries(ITEMS.map(i => [i.id, i]));
const CAT = { "REQ-INF": "Predpis", "SPEC-LOG": "Logika", "SPEC-OVL": "Ovládanie" };
const FILTERS = [
  ["all", "Všetky"], ["REQ-INF", "Predpisy"], ["SPEC-LOG", "Logika"], ["SPEC-OVL", "Ovládanie"], ["gap", "Nepokryté"],
];
const state = { q: "", f: "all" };

const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const norm = s => String(s).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

function highlight(text) {
  const t = esc(text);
  if (!state.q) return t;
  // zvýraznenie bez ohľadu na diakritiku a veľkosť písmen
  const nt = norm(text), nq = norm(state.q);
  let out = "", i = 0, raw = String(text);
  for (let p = nt.indexOf(nq); p !== -1; p = nt.indexOf(nq, i)) {
    out += esc(raw.slice(i, p)) + "<mark>" + esc(raw.slice(p, p + nq.length)) + "</mark>";
    i = p + nq.length;
  }
  return out + esc(raw.slice(i));
}

function chips(ids) {
  if (!ids.length) return '<span class="none">—</span>';
  return ids.map(l => {
    const id = typeof l === "string" ? l : l.id;
    const ok = typeof l === "string" ? true : l.ok;
    const target = BY_ID[id];
    const cls = ok && target ? "c-" + target.cat : "broken";
    const title = ok && target ? `${id} – ${target.nazov}` : `${id} – neexistuje!`;
    return `<a class="chip ${cls}" href="#${esc(id)}" title="${esc(title)}">${esc(id)}</a>`;
  }).join("");
}

function card(i) {
  const isReq = i.cat === "REQ-INF";
  const up = i.links.filter(l => l.id.startsWith("REQ-INF"));
  const cross = i.links.filter(l => !l.id.startsWith("REQ-INF"));
  const back = i.backlinks;
  let rows = `<dt>Zdroj</dt><dd>${highlight(i.zdroj)}</dd>`;
  if (!isReq) rows += `<dt>Kapitola</dt><dd>${esc(i.kapitola)}</dd>`;
  if (isReq) {
    rows += `<dt>Logika</dt><dd>${chips(back.filter(x => x.startsWith("SPEC-LOG")))}</dd>`;
    rows += `<dt>Ovládanie</dt><dd>${chips(back.filter(x => x.startsWith("SPEC-OVL")))}</dd>`;
    if (i.links.length) rows += `<dt>Odkazy</dt><dd>${chips(i.links)}</dd>`;
  } else {
    rows += `<dt>Predpisy</dt><dd>${chips(up)}</dd>`;
    if (cross.length) rows += `<dt>Krížové odkazy</dt><dd>${chips(cross)}</dd>`;
    const crossBack = back.filter(x => !x.startsWith("REQ-INF"));
    if (crossBack.length) rows += `<dt>Odkazujú sem</dt><dd>${chips(crossBack)}</dd>`;
  }
  rows += `<dt>Súbor</dt><dd><code>${esc(i.subor)}</code></dd>`;
  const flags = (i.gap ? '<span class="badge b-gap">Nepokryté</span>' : "")
              + (i.orphan ? '<span class="badge b-orphan">Bez predpisu</span>' : "");
  return `<article class="card c-${i.cat}" id="${esc(i.id)}">
    <h2><a class="id" href="#${esc(i.id)}">${highlight(i.id)}</a> <span>${highlight(i.nazov)}</span>
      <span class="badge b-cat">${CAT[i.cat]}</span>
      <span class="badge b-${esc(i.status)}">${i.status === "schvalene" ? "Schválené" : "Navrhnuté"}</span>${flags}</h2>
    <p class="text">${highlight(i.text)}</p>
    <dl class="meta">${rows}</dl>
  </article>`;
}

function matches(i) {
  if (state.f === "gap" ? !i.gap : state.f !== "all" && i.cat !== state.f) return false;
  if (!state.q) return true;
  const q = norm(state.q);
  return [i.id, i.nazov, i.text].some(v => norm(v).includes(q));
}

function render() {
  const shown = ITEMS.filter(matches);
  $("#list").innerHTML = shown.length ? shown.map(card).join("")
    : '<div class="empty">Žiadna požiadavka nezodpovedá filtru.</div>';
  $("#count").textContent = `Zobrazené: ${shown.length} z ${ITEMS.length}`;
  document.querySelectorAll("#filters button").forEach(b => b.setAttribute("aria-pressed", b.dataset.f === state.f));
}

function setFilter(f) { state.f = f; render(); }

function stats() {
  const n = c => ITEMS.filter(i => i.cat === c).length;
  const gaps = ITEMS.filter(i => i.gap).length;
  const orphans = ITEMS.filter(i => i.orphan).length;
  const tiles = [
    ["REQ-INF", n("REQ-INF"), "Predpisy (REQ-INF)", "c-REQ-INF"],
    ["SPEC-LOG", n("SPEC-LOG"), "Špecifikácie logiky", "c-SPEC-LOG"],
    ["SPEC-OVL", n("SPEC-OVL"), "Špecifikácie ovládania", "c-SPEC-OVL"],
    ["gap", gaps, "Nepokryté predpisy", gaps ? "c-GAP" : "c-SPEC-LOG"],
  ];
  $("#stats").innerHTML = tiles.map(([f, v, l, c]) =>
    `<button class="stat ${c}" data-f="${f}"><div class="n">${v}</div><div class="l">${l}</div></button>`).join("")
    + (orphans ? `<div class="stat c-GAP"><div class="n">${orphans}</div><div class="l">Špecifikácie bez predpisu</div></div>` : "");
  $("#stats").addEventListener("click", e => { const b = e.target.closest("button"); if (b) setFilter(b.dataset.f); });
}

function goTo(id) {
  if (!BY_ID[id]) return;
  let el = document.getElementById(id);
  if (!el) { state.q = ""; $("#q").value = ""; state.f = "all"; render(); el = document.getElementById(id); }
  el.scrollIntoView({ behavior: "smooth", block: "start" });
  el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash");
}

$("#gen").textContent = "Aktualizované: " + DATA.generated;
$("#filters").innerHTML = FILTERS.map(([f, l]) => `<button data-f="${f}">${l}</button>`).join("");
$("#filters").addEventListener("click", e => { const b = e.target.closest("button"); if (b) setFilter(b.dataset.f); });
$("#q").addEventListener("input", e => { state.q = e.target.value.trim(); render(); });
document.addEventListener("keydown", e => {
  if (e.key === "/" && document.activeElement !== $("#q")) { e.preventDefault(); $("#q").focus(); }
  if (e.key === "Escape" && document.activeElement === $("#q")) { $("#q").value = ""; state.q = ""; render(); }
});
$("#list").addEventListener("click", e => {
  const a = e.target.closest('a[href^="#"]');
  if (!a) return;
  e.preventDefault();
  const id = decodeURIComponent(a.getAttribute("href").slice(1));
  if (location.hash !== "#" + id) history.pushState(null, "", "#" + id);
  goTo(id);
});
window.addEventListener("hashchange",() => goTo(decodeURIComponent(location.hash.slice(1))));
stats();
render();
if (location.hash) goTo(decodeURIComponent(location.hash.slice(1)));
</script>
</body>
</html>
"""

if __name__ == "__main__":
    sys.exit(main())
