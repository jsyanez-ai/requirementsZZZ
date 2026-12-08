"""Spoločné funkcie pre načítanie požiadaviek (Requirements as Code)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REQ_DIR = ROOT / "requirements"
OUTPUT_DIR = ROOT / "output"

# priečinok -> očakávaný prefix ID
CATEGORIES = {
    "predpisy": "REQ-INF",
    "spec_logika": "SPEC-LOG",
    "spec_ovladanie": "SPEC-OVL",
}

REQUIRED_FIELDS = ("id", "nazov", "text", "zdroj", "status", "links")
VALID_STATUSES = ("navrhnute", "schvalene")


@dataclass
class Requirement:
    id: str
    nazov: str
    text: str
    zdroj: str
    status: str
    links: list[str]
    kategoria: str          # názov priečinka (predpisy / spec_logika / spec_ovladanie)
    subor: Path
    kapitola: str = "Všeobecné požiadavky"
    extra: dict = field(default_factory=dict)

    @property
    def prefix(self) -> str:
        return CATEGORIES[self.kategoria]


def load_all(req_dir: Path = REQ_DIR) -> tuple[list[Requirement], list[str]]:
    """Načíta všetky YAML súbory. Vráti (požiadavky, chyby_schémy)."""
    reqs: list[Requirement] = []
    errors: list[str] = []

    for folder, prefix in CATEGORIES.items():
        path = req_dir / folder
        if not path.is_dir():
            errors.append(f"Chýba priečinok {path.relative_to(ROOT)}")
            continue
        for f in sorted(path.glob("*.y*ml")):
            rel = f.relative_to(ROOT)
            try:
                data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
            except yaml.YAMLError as exc:
                errors.append(f"{rel}: neplatný YAML ({exc})")
                continue
            if not isinstance(data, dict):
                errors.append(f"{rel}: koreň YAML musí byť mapa (slovník)")
                continue

            missing = [k for k in REQUIRED_FIELDS if k not in data]
            if missing:
                errors.append(f"{rel}: chýbajú polia {', '.join(missing)}")
                continue

            rid = str(data["id"]).strip()
            links = data["links"] or []
            if not isinstance(links, list):
                errors.append(f"{rel}: pole 'links' musí byť zoznam")
                links = []

            if not rid.startswith(prefix + "-"):
                errors.append(f"{rel}: ID '{rid}' nezodpovedá priečinku (očakávaný prefix {prefix}-)")
            if f.stem != rid:
                errors.append(f"{rel}: názov súboru sa nezhoduje s ID '{rid}'")
            if data["status"] not in VALID_STATUSES:
                errors.append(
                    f"{rel}: neplatný status '{data['status']}' (povolené: {', '.join(VALID_STATUSES)})"
                )

            extra = {k: v for k, v in data.items() if k not in REQUIRED_FIELDS + ("kapitola",)}
            reqs.append(
                Requirement(
                    id=rid,
                    nazov=str(data["nazov"]).strip(),
                    text=str(data["text"]).strip(),
                    zdroj=str(data["zdroj"]).strip(),
                    status=str(data["status"]),
                    links=[str(l).strip() for l in links],
                    kategoria=folder,
                    subor=f,
                    kapitola=str(data.get("kapitola") or "Všeobecné požiadavky"),
                    extra=extra,
                )
            )
    return reqs, errors


def by_prefix(reqs: list[Requirement], prefix: str) -> list[Requirement]:
    return sorted((r for r in reqs if r.prefix == prefix), key=lambda r: r.id)


def reverse_index(reqs: list[Requirement]) -> dict[str, list[str]]:
    """ID cieľa -> zoznam ID požiadaviek, ktoré naň odkazujú."""
    idx: dict[str, list[str]] = {}
    for r in reqs:
        for l in r.links:
            idx.setdefault(l, []).append(r.id)
    for v in idx.values():
        v.sort()
    return idx
