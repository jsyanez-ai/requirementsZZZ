#!/usr/bin/env python3
"""Kontrola integrity požiadaviek.

Chyby (návratový kód 1 – build zlyhá):
  * chyby schémy YAML (chýbajúce polia, neplatný status, nesúlad ID/priečinok)
  * duplicitné ID naprieč všetkými priečinkami
  * odkazy v 'links' na neexistujúce ID, odkaz sám na seba
Upozornenia (build nezlyhá, ak nie je zadané --strict):
  * Gap analýza: predpisy REQ-INF bez pokrytia v SPEC-LOG ani SPEC-OVL
  * Zlatenie: špecifikácie bez odkazu na žiadny predpis REQ-INF
  * Konzistencia stavov: schválená požiadavka odkazuje na neschválenú
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict

from common import ROOT, by_prefix, load_all, reverse_index

RED, YELLOW, GREEN, BOLD, RESET = "\033[31m", "\033[33m", "\033[32m", "\033[1m", "\033[0m"
if not sys.stdout.isatty():
    RED = YELLOW = GREEN = BOLD = RESET = ""


def section(title: str) -> None:
    print(f"\n{BOLD}== {title} =={RESET}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--strict", action="store_true", help="zlyhanie spôsobia aj upozornenia (gapy, zlatenie, stavy)")
    args = ap.parse_args()

    reqs, schema_errors = load_all()
    errors: list[str] = list(schema_errors)
    warnings: list[str] = []

    print(f"Načítaných požiadaviek: {len(reqs)} "
          f"(REQ-INF: {len(by_prefix(reqs, 'REQ-INF'))}, "
          f"SPEC-LOG: {len(by_prefix(reqs, 'SPEC-LOG'))}, "
          f"SPEC-OVL: {len(by_prefix(reqs, 'SPEC-OVL'))})")

    # a) Duplicita ID
    section("a) Duplicita ID")
    seen: dict[str, list[str]] = defaultdict(list)
    for r in reqs:
        seen[r.id].append(str(r.subor.relative_to(ROOT)))
    dups = {k: v for k, v in seen.items() if len(v) > 1}
    if dups:
        for rid, files in dups.items():
            errors.append(f"Duplicitné ID {rid}: {', '.join(files)}")
            print(f"{RED}CHYBA{RESET} Duplicitné ID {rid} v súboroch: {', '.join(files)}")
    else:
        print(f"{GREEN}OK{RESET} Žiadne duplicitné ID.")

    # b) Integrita odkazov
    section("b) Integrita odkazov (links)")
    ids = set(seen)
    broken = 0
    for r in reqs:
        for l in r.links:
            if l == r.id:
                errors.append(f"{r.id}: odkazuje sám na seba")
                print(f"{RED}CHYBA{RESET} {r.id} odkazuje sám na seba")
                broken += 1
            elif l not in ids:
                errors.append(f"{r.id}: odkaz na neexistujúce ID {l}")
                print(f"{RED}CHYBA{RESET} {r.id} -> {l} (cieľ neexistuje)")
                broken += 1
            elif r.prefix == "REQ-INF" and not l.startswith("REQ-INF"):
                warnings.append(f"{r.id}: predpis by nemal odkazovať na špecifikáciu {l}")
                print(f"{YELLOW}UPOZORNENIE{RESET} Predpis {r.id} odkazuje na špecifikáciu {l} (opačný smer väzby)")
    if not broken:
        print(f"{GREEN}OK{RESET} Všetky odkazy sú platné.")

    # c) Gap analýza
    section("c) Gap analýza – nepokryté predpisy")
    rev = reverse_index(reqs)
    gaps = []
    for p in by_prefix(reqs, "REQ-INF"):
        covering = [x for x in rev.get(p.id, []) if x.startswith(("SPEC-LOG", "SPEC-OVL"))]
        if not covering:
            gaps.append(p)
            warnings.append(f"{p.id} nie je pokrytý žiadnou špecifikáciou")
            print(f"{YELLOW}GAP{RESET} {p.id} – {p.nazov} [{p.zdroj}]")
    if not gaps:
        print(f"{GREEN}OK{RESET} Všetky predpisy sú pokryté.")

    section("c) Zlatenie – špecifikácie bez väzby na predpis")
    orphans = []
    for s in by_prefix(reqs, "SPEC-LOG") + by_prefix(reqs, "SPEC-OVL"):
        if not any(l.startswith("REQ-INF") for l in s.links):
            orphans.append(s)
            warnings.append(f"{s.id} nemá odkaz na žiadny predpis REQ-INF")
            print(f"{YELLOW}ZLATENIE{RESET} {s.id} – {s.nazov} (bez odkazu na REQ-INF)")
    if not orphans:
        print(f"{GREEN}OK{RESET} Každá špecifikácia je odvodená z predpisu.")

    # d) Konzistencia stavov
    section("d) Konzistencia stavov")
    status_by_id = {r.id: r.status for r in reqs}
    inconsistent = 0
    for r in reqs:
        if r.status != "schvalene":
            continue
        for l in r.links:
            # neexistujúce ciele už hlási kontrola b)
            if l in status_by_id and status_by_id[l] != "schvalene":
                inconsistent += 1
                warnings.append(f"{r.id} je schvalene, ale odkazuje na {l} ({status_by_id[l]})")
                print(f"{YELLOW}STAV{RESET} {r.id} (schvalene) -> {l} ({status_by_id[l]})")
    if not inconsistent:
        print(f"{GREEN}OK{RESET} Schválené požiadavky odkazujú len na schválené.")

    # Pokrytie
    total = len(by_prefix(reqs, "REQ-INF"))
    if total:
        pct = 100 * (total - len(gaps)) / total
        print(f"\nPokrytie predpisov: {total - len(gaps)}/{total} ({pct:.0f} %)")

    # Súhrn
    section("Súhrn")
    if schema_errors:
        for e in schema_errors:
            print(f"{RED}CHYBA SCHÉMY{RESET} {e}")
    print(f"Chyby: {len(errors)}, upozornenia: {len(warnings)}")

    if errors:
        print(f"{RED}{BOLD}VALIDÁCIA ZLYHALA{RESET}")
        return 1
    if args.strict and warnings:
        print(f"{RED}{BOLD}VALIDÁCIA ZLYHALA (--strict){RESET}")
        return 1
    print(f"{GREEN}{BOLD}VALIDÁCIA ÚSPEŠNÁ{RESET}" + (" (s upozorneniami)" if warnings else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
