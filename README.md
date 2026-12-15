# Requirements Management System – Elektronické stavadlo

Systém na správu požiadaviek postavený na prístupe **Requirements as Code**. Preukazuje súlad
predpisov manažéra železničnej infraštruktúry (**Úroveň 1**) s dvoma samostatnými časťami
funkčnej špecifikácie elektronického stavadla (**Úroveň 2**):

```
                 ┌──────────────────────────────┐
  Úroveň 1       │  Predpisy infraštruktúry     │   requirements/predpisy/      REQ-INF-xxx
                 └──────────────┬───────────────┘
                     links ↑    │    ↑ links
              ┌─────────────────┴─────────────────┐
  Úroveň 2    │ Logika stavadla │ Ovládací systém │   requirements/spec_logika/   SPEC-LOG-xxx
              │   (SPEC-LOG)  ←─┼─→  (SPEC-OVL)   │   requirements/spec_ovladanie/ SPEC-OVL-xxx
              └─────────────────┴─────────────────┘
                       krížové odkazy
```

Väzby sa zapisujú **zdola nahor**: každá špecifikácia v poli `links` uvádza ID predpisov,
z ktorých vychádza (prípadne aj krížový odkaz medzi logikou a ovládaním).

> Vzorové dáta (čísla článkov predpisov, parametre) sú ilustračné a slúžia na demonštráciu.

## Štruktúra repozitára

```
.
├── requirements/
│   ├── predpisy/          REQ-INF-001.yaml …   požiadavky z predpisov (Úroveň 1)
│   ├── spec_logika/       SPEC-LOG-001.yaml …  zabezpečovacia logika stavadla (Úroveň 2)
│   └── spec_ovladanie/    SPEC-OVL-001.yaml …  ovládací systém / pracovisko výpravcu (Úroveň 2)
├── scripts/
│   ├── common.py          načítanie a kontrola schémy YAML
│   ├── validate.py        kontrola integrity, Gap analýza, zlatenie, stavy
│   ├── export.py          generovanie .docx a .xlsx do output/
│   └── build_web.py       generovanie webového dashboardu docs/index.html
├── tests/test_validate.py  automatické testy validátora
├── docs/index.html        interaktívny prehľad požiadaviek (GitHub Pages)
├── .github/workflows/check_requirements.yml   CI pipeline
├── requirements.txt
└── output/                vygenerované výstupy (nie sú vo verzionovaní)
```

## Formát požiadavky (YAML)

```yaml
id: SPEC-LOG-001                 # musí sa zhodovať s názvom súboru a prefixom priečinka
nazov: Overenie voľnosti úsekov
kapitola: Vlakové cesty          # voliteľné – kapitola vo Word dokumente
text: >-
  Znenie požiadavky ...
zdroj: "STN EN 50126; TNŽ 34 2620"   # článok predpisu alebo technická norma
status: schvalene                # navrhnute | schvalene
links:                           # nadradené REQ-INF, príp. krížový odkaz SPEC-LOG/SPEC-OVL
  - REQ-INF-001
```

Pri predpisoch (`REQ-INF`) je `links` zvyčajne prázdny zoznam `[]`.

## Inštalácia a použitie (Linux)

```bash
git clone <url-repozitara> && cd <repozitar>

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python scripts/validate.py          # kontrola integrity
python scripts/validate.py --strict # zlyhá aj pri upozorneniach (gapy, zlatenie, stavy)
python -m unittest discover -s tests  # testy validátora
python scripts/export.py            # vygeneruje výstupy do output/
python scripts/build_web.py         # vygeneruje docs/index.html
xdg-open docs/index.html            # otvorí dashboard v prehliadači
```

(Na Debian/Ubuntu môže byť potrebné `sudo apt install python3-venv`.)

### Čo kontroluje `validate.py`

| Kontrola | Výsledok | Zlyhanie buildu |
|---|---|---|
| Schéma YAML (povinné polia, status, ID ↔ súbor ↔ priečinok) | CHYBA | áno |
| a) Duplicitné ID naprieč všetkými priečinkami | CHYBA | áno |
| b) Odkaz v `links` na neexistujúce ID / sám na seba | CHYBA | áno |
| c) Gap analýza – `REQ-INF` nepokrytý v `SPEC-LOG` ani `SPEC-OVL` | GAP | len s `--strict` |
| c) Zlatenie – špecifikácia bez odkazu na žiadny `REQ-INF` | ZLATENIE | len s `--strict` |
| d) Konzistencia stavov – `schvalene` odkazuje na `navrhnute` | STAV | len s `--strict` |

Návratový kód: `0` = OK, `1` = chyba.

### Výstupy `export.py` (`output/`)

- **`Funkcna_specifikacia_LOGIKA.docx`** – iba `SPEC-LOG`, členené do kapitol (pole `kapitola`),
  pri každej požiadavke ID, status, zdroj, text, väzby na predpisy a krížové odkazy.
- **`Funkcna_specifikacia_OVLADANIE.docx`** – to isté pre `SPEC-OVL`.
- **`Matica_trasovatelnosti.xlsx`**
  - `Forward_Predpisy` – každý `REQ-INF` a pokrývajúce `SPEC-LOG` / `SPEC-OVL` v samostatných stĺpcoch,
    nepokryté predpisy sú zvýraznené.
  - `Backward_Logika` – `SPEC-LOG` → predpisy.
  - `Backward_Ovladanie` – `SPEC-OVL` → predpisy.

### Webový dashboard (`docs/index.html`)

Jeden samostatný HTML súbor (CSS, JavaScript aj dáta sú vložené, bez externých závislostí):

- štatistika: počet predpisov, špecifikácií logiky a ovládania a nepokrytých predpisov
  (kliknutím na dlaždicu sa nastaví filter),
- živé vyhľadávanie podľa ID, názvu alebo textu (nezáleží na diakritike, skratka `/`, `Esc` vymaže),
- filtre Všetky / Predpisy / Logika / Ovládanie / Nepokryté,
- klikateľné väzby: predpis → pokrývajúce špecifikácie a špecifikácia → predpisy aj krížové odkazy.
  Na konkrétnu požiadavku sa dá odkázať priamo, napr. `index.html#SPEC-LOG-004`.

Aktuálna verzia sa po každom pushi na `main` automaticky nasadí na GitHub Pages:
**https://jsyanez-ai.github.io/requirementsZZZ/**

## Ako si zobraziť výsledné dokumenty

Word a Excel sa na GitHube nedajú prezerať priamo, treba ich stiahnuť. V prehliadači sa dá
hneď pozrieť dashboard.

### Word a Excel z GitHubu

1. Prihláste sa na GitHub (bez prihlásenia sa súbory stiahnuť nedajú).
2. V repozitári otvorte záložku [**Actions**](https://github.com/jsyanez-ai/requirementsZZZ/actions)
   a kliknite na najnovší beh vetvy `main` so zelenou fajkou.
3. Na stránke behu zíďte dole do časti **Artifacts**.
4. Kliknite na **`requirements-dokumentacia`** – stiahne sa ZIP súbor.
5. Rozbaľte ho. Obsahuje:
   - `Funkcna_specifikacia_LOGIKA.docx` – špecifikácia logiky stavadla,
   - `Funkcna_specifikacia_OVLADANIE.docx` – špecifikácia ovládacieho systému,
   - `Matica_trasovatelnosti.xlsx` – prehľad, ktorá špecifikácia pokrýva ktorý predpis,
   - `index.html` – dashboard.

Artifact `github-pages` slúži len na nasadenie webu.

Dokumenty sa vytvoria nanovo pri každej zmene, ktorá prejde kontrolou, a GitHub ich uchováva 30 dní.
Potom stačí v **Actions → Kontrola požiadaviek** spustiť kontrolu znova tlačidlom **Run workflow**.

### Dashboard v prehliadači

Otvorte **https://jsyanez-ai.github.io/requirementsZZZ/** – netreba sa prihlasovať ani nič sťahovať.

### Priamo na počítači

Po inštalácii podľa postupu vyššie spustite v priečinku projektu:

```bash
.venv/bin/python scripts/export.py
xdg-open output
```

## Pracovný postup

1. Pridajte / upravte YAML súbor v príslušnom priečinku (nová požiadavka = nový súbor).
2. Lokálne spustite `validate.py` a `export.py`.
3. Commit + push / Pull Request → GitHub Actions spustí kontrolu.
4. Stiahnite si hotové dokumenty – pozri [Ako si zobraziť výsledné dokumenty](#ako-si-zobraziť-výsledné-dokumenty).

## GitHub Actions

Workflow `.github/workflows/check_requirements.yml` sa spúšťa pri každom `push` a `pull_request`
(a ručne cez *workflow_dispatch*). Najprv prebehnú testy validátora. Pri duplicitnom ID alebo neplatnom odkaze `validate.py`
skončí kódom 1 a build zlyhá; inak sa spustí `export.py` a `build_web.py`, výstupy sa uložia ako artifact
a pri pushi na `main` sa dashboard nasadí na GitHub Pages (job `deploy`, akcia `actions/deploy-pages`).
Pull Requesty a iné vetvy sa iba kontrolujú, nenasadzujú.

Jednorazové nastavenie: *Settings → Pages → Build and deployment → Source: **GitHub Actions***.
Odporúčanie: v nastaveniach repozitára zapnite *branch protection* s povinným úspešným behom tohto
workflowu pred zlúčením PR.
