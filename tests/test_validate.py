"""Testy validate.py nad dočasnými dátami (skutočné požiadavky sa nepoužívajú).

Spustenie: python -m unittest discover -s tests
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
FOLDERS = {"REQ-INF": "predpisy", "SPEC-LOG": "spec_logika", "SPEC-OVL": "spec_ovladanie"}


class ValidateTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        # skripty odvodzujú koreň projektu zo svojho umiestnenia, preto sa kopírujú
        (self.root / "scripts").mkdir()
        for name in ("common.py", "validate.py"):
            shutil.copy(SCRIPTS / name, self.root / "scripts" / name)
        for folder in FOLDERS.values():
            (self.root / "requirements" / folder).mkdir(parents=True)
        # platný základ
        self.add("REQ-INF-001")
        self.add("SPEC-LOG-001", links=["REQ-INF-001"])
        self.add("SPEC-OVL-001", links=["REQ-INF-001", "SPEC-LOG-001"])

    def add(self, rid: str, subor: str | None = None, bez: tuple[str, ...] = (), **polia) -> None:
        """Zapíše požiadavku; `subor` zmení názov súboru, `bez` vynechá polia."""
        data = {"id": rid, "nazov": "Názov", "text": "Text", "zdroj": "Norma",
                "status": "schvalene", "links": [], **polia}
        data = {k: v for k, v in data.items() if k not in bez}
        path = self.root / "requirements" / FOLDERS[rid.rsplit("-", 1)[0]] / f"{subor or rid}.yaml"
        path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")

    def check(self, code: int, *texty: str, strict: bool = False) -> str:
        cmd = [sys.executable, "-X", "utf8", str(self.root / "scripts" / "validate.py")]
        res = subprocess.run(cmd + ["--strict"] * strict, capture_output=True, encoding="utf-8")
        self.assertEqual(res.returncode, code, res.stdout + res.stderr)
        self.assertEqual(res.stderr, "")
        for t in texty:
            self.assertIn(t, res.stdout)
        return res.stdout

    def check_warning(self, text: str) -> None:
        """Upozornenie: bežný beh prejde, --strict zlyhá."""
        self.check(0, text, "Chyby: 0, upozornenia: 1")
        self.check(1, text, strict=True)

    def test_platne_data(self) -> None:
        self.check(0, "Chyby: 0, upozornenia: 0", strict=True)

    # --- chyby ---
    def test_duplicitne_id(self) -> None:
        self.add("SPEC-LOG-001", subor="SPEC-LOG-002", links=["REQ-INF-001"])
        self.check(1, "Duplicitné ID SPEC-LOG-001")

    def test_neplatny_odkaz(self) -> None:
        self.add("SPEC-LOG-001", links=["REQ-INF-001", "REQ-INF-999"])
        self.check(1, "SPEC-LOG-001 -> REQ-INF-999 (cieľ neexistuje)", "Chyby: 1, upozornenia: 0")

    def test_odkaz_sam_na_seba(self) -> None:
        self.add("SPEC-LOG-001", links=["REQ-INF-001", "SPEC-LOG-001"])
        self.check(1, "SPEC-LOG-001 odkazuje sám na seba")

    def test_chybajuce_pole(self) -> None:
        self.add("SPEC-LOG-002", bez=("zdroj",))
        self.check(1, "chýbajú polia zdroj")

    def test_neplatny_status(self) -> None:
        self.add("SPEC-LOG-002", status="hotovo", links=["REQ-INF-001"])
        self.check(1, "neplatný status 'hotovo'")

    def test_nazov_suboru_nezodpoveda_id(self) -> None:
        self.add("SPEC-LOG-002", subor="SPEC-LOG-003", links=["REQ-INF-001"])
        self.check(1, "názov súboru sa nezhoduje s ID 'SPEC-LOG-002'")

    # --- upozornenia ---
    def test_gap(self) -> None:
        self.add("REQ-INF-002")
        self.check_warning("GAP REQ-INF-002")

    def test_zlatenie(self) -> None:
        self.add("SPEC-OVL-002", links=["SPEC-LOG-001"])
        self.check_warning("ZLATENIE SPEC-OVL-002")

    def test_schvalena_odkazuje_na_navrhnutu_specifikaciu(self) -> None:
        self.add("SPEC-LOG-001", status="navrhnute", links=["REQ-INF-001"])
        self.check_warning("STAV SPEC-OVL-001 (schvalene) -> SPEC-LOG-001 (navrhnute)")

    def test_schvalena_odkazuje_na_navrhnuty_predpis(self) -> None:
        self.add("REQ-INF-002", status="navrhnute")
        self.add("SPEC-LOG-002", links=["REQ-INF-002"])
        self.check_warning("STAV SPEC-LOG-002 (schvalene) -> REQ-INF-002 (navrhnute)")

    def test_navrhnuta_moze_odkazovat_na_navrhnutu(self) -> None:
        self.add("REQ-INF-002", status="navrhnute")
        self.add("SPEC-LOG-002", status="navrhnute", links=["REQ-INF-002", "REQ-INF-001"])
        self.check(0, "Chyby: 0, upozornenia: 0", strict=True)


if __name__ == "__main__":
    unittest.main()
