#!/usr/bin/env python3
"""Extract memento_2021.pdf into LLM-friendly Markdown.

Output layout:
  content/memento/INDEX.md
  content/memento/FULL.md
  content/memento/rules/NN-slug.md
  content/memento/mots-a-savoir.md
  content/memento/mnemoniques.md
  content/memento/citations.json   # line -> booklet page, for scripted citations
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

try:
    import fitz
except ModuleNotFoundError:  # pragma: no cover - dépend de l'environnement
    raise SystemExit(
        "pymupdf est requis pour ré-extraire le PDF (et seulement pour cela) :\n"
        "  python3 -m pip install -r scripts/requirements.txt\n"
        "Le coaching ne nécessite aucune installation : content/memento/ est déjà "
        "dans le dépôt et scripts/coach.py n’utilise que la bibliothèque standard."
    ) from None

ROOT = Path(__file__).resolve().parents[1]
PDF_PATH = ROOT / "content" / "source" / "memento_2021.pdf"
OUT_DIR = ROOT / "content" / "memento"
RULES_DIR = OUT_DIR / "rules"

CITATION_LABEL = "Mémento CO Veveyse (juin 2021)"

# (id, title, slug, section, booklet_page_start)
RULE_META: list[tuple[int, str, str, str, int]] = [
    (1, "Comment trouver le sujet et le complément d’un verbe ?", "sujet-complements", "regles-generales", 5),
    (2, "Coupure des mots", "coupure-des-mots", "regles-generales", 6),
    (3, "Les accents", "les-accents", "regles-generales", 7),
    (4, "mb / mm / mp", "mb-mm-mp", "regles-generales", 7),
    (5, "Les adverbes en –ment", "adverbes-en-ment", "regles-generales", 8),
    (6, "L’accord du verbe avec le sujet", "accord-verbe-sujet", "accords", 9),
    (7, "Accord des participes passés", "participes-passes", "accords", 11),
    (8, "Pluriel des noms", "pluriel-des-noms", "accords", 12),
    (9, "Pluriel des noms composés", "pluriel-noms-composes", "accords", 14),
    (10, "Féminin des noms", "feminin-des-noms", "accords", 15),
    (11, "Masculin ou féminin ?", "masculin-ou-feminin", "accords", 16),
    (12, "Féminin des adjectifs", "feminin-des-adjectifs", "accords", 17),
    (13, "Pluriel des adjectifs", "pluriel-des-adjectifs", "accords", 18),
    (14, "Accord des adjectifs de couleur", "adjectifs-de-couleur", "accords", 18),
    (15, "Accord des déterminants numéraux cardinaux", "determinants-numeraux", "accords", 19),
    (16, "Mots commençant par ac-", "debut-ac", "debuts-de-mots", 20),
    (17, "Mots commençant par af-", "debut-af", "debuts-de-mots", 20),
    (18, "Verbes commençant par ap-", "debut-ap", "debuts-de-mots", 20),
    (19, "Mots commençant par at-", "debut-at", "debuts-de-mots", 21),
    (20, "Mots commençant par ir-", "debut-ir", "debuts-de-mots", 21),
    (21, "Terminaison -é / -er", "terminaison-e-er", "terminaisons", 21),
    (22, "Noms masculins terminés par -é", "noms-masculins-en-e", "terminaisons", 22),
    (23, "Noms terminés par -el / -elle / -èle / -êle", "noms-el-elle-ele", "terminaisons", 22),
    (24, "Adjectifs terminés par -èle / -êle", "adjectifs-ele", "terminaisons", 22),
    (25, "Noms terminés par -euil / -ueil", "noms-euil-ueil", "terminaisons", 23),
    (26, "Noms terminés par -eur", "noms-en-eur", "terminaisons", 23),
    (27, "Noms féminins en -i", "noms-feminins-en-i", "terminaisons", 24),
    (28, "Noms masculins en -i", "noms-masculins-en-i", "terminaisons", 24),
    (29, "Participes passés terminés par le son /i/", "pp-son-i", "terminaisons", 24),
    (30, "Noms terminés par le son /o/", "noms-son-o", "terminaisons", 25),
    (31, "Noms terminés par -oir / -oire", "noms-oir-oire", "terminaisons", 26),
    (32, "Noms féminins terminés par -té ou -tié", "noms-te-tie", "terminaisons", 26),
    (33, "Mots qui se terminent par -s", "mots-termines-par-s", "terminaisons", 26),
    (34, "a / à", "a-a-grave", "homophones", 27),
    (35, "et / est", "et-est", "homophones", 27),
    (36, "ce / se – c’est / s’est", "ce-se-cest-sest", "homophones", 27),
    (37, "ces / ses", "ces-ses", "homophones", 28),
    (38, "la / l’a / l’as / là / las", "la-la-las", "homophones", 28),
    (39, "leur / leurs", "leur-leurs", "homophones", 29),
    (40, "ma / m’a / m’as – mon / m’ont – ta / t’a – ton / t’ont", "ma-mon-ta-ton", "homophones", 29),
    (41, "mes / mets / met / m’es / m’est / mais", "mes-mets-mais", "homophones", 30),
    (42, "même", "meme", "homophones", 30),
    (43, "notre, le nôtre / votre, le vôtre", "notre-votre", "homophones", 31),
    (44, "on / on n’", "on-on-n", "homophones", 31),
    (45, "on / ont", "on-ont", "homophones", 31),
    (46, "ou / où", "ou-ou", "homophones", 32),
    (47, "peu / peux / peut", "peu-peux-peut", "homophones", 32),
    (48, "plus tôt / plutôt", "plus-tot-plutot", "homophones", 32),
    (49, "près de / prêt à", "pres-de-pret-a", "homophones", 34),
    (50, "quand / quant / qu’en", "quand-quant-quen", "homophones", 34),
    (51, "quel / quelle / quels / quelles / qu’elle / qu’elles", "quel-quelle", "homophones", 34),
    (52, "quelque", "quelque", "homophones", 35),
    (53, "quelquefois / quelques fois", "quelquefois", "homophones", 35),
    (54, "quoique / quoi que", "quoique-quoi-que", "homophones", 36),
    (55, "sa / ça", "sa-ca", "homophones", 36),
    (56, "s’en / sens / sent / sans / c’en", "sen-sens-sans", "homophones", 36),
    (57, "si / s’y / -ci / ci-", "si-sy-ci", "homophones", 37),
    (58, "tout", "tout", "homophones", 38),
    (59, "Participes présents et adjectifs verbaux", "participes-presents", "homophones", 39),
]

SECTION_LABELS = {
    "regles-generales": "Règles générales",
    "accords": "Accords",
    "debuts-de-mots": "Débuts de mots particuliers",
    "terminaisons": "Terminaisons de mots particulières",
    "homophones": "Homophones",
}


def normalize(text: str) -> str:
    text = text.replace("\u00a0", " ")
    text = unicodedata.normalize("NFC", text)
    return text


def clean_page_text(text: str, booklet_page: int) -> str:
    text = normalize(text)
    # Drop trailing booklet page number alone on last line(s).
    text = re.sub(rf"(?m)^\s*{booklet_page}\s*$", "", text)
    # Normalize PDF bullet glyphs to markdown list markers.
    text = text.replace("➢", "-")
    # The memento uses "!" as a bullet; keep real exclamations, convert
    # line-leading "!" used as bullets.
    text = re.sub(r"(?m)^!\s+", "- ", text)
    text = re.sub(r"(?m)^!\s*$", "", text)
    # Collapse excess blank lines / spaces.
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pages(doc: fitz.Document) -> dict[int, str]:
    """Map booklet page number -> cleaned text.

    PDF page index 0 = cover; booklet page N is typically PDF index N
    for this file (page 5 content is at index 4, etc.). Verified: PDF
    page index i contains booklet page footer i for content pages.
    """
    pages: dict[int, str] = {}
    for i in range(doc.page_count):
        booklet = i  # cover=0/1 quirks; content pages align with footer
        raw = doc[i].get_text("text")
        # Prefer footer page number when present.
        footer = re.findall(r"(?m)^\s*(\d{1,2})\s*$", raw)
        if footer:
            booklet = int(footer[-1])
        pages[booklet] = clean_page_text(raw, booklet)
        # Also keep by index for cover pages without useful footer.
        if i + 1 not in pages:
            pages[i + 1] = clean_page_text(raw, i + 1)
    return pages


def stitch_rules_corpus(pages: dict[int, str]) -> str:
    """Concatenate booklet pages 5–39 with page anchors."""
    parts: list[str] = []
    for p in range(5, 40):
        if p not in pages:
            continue
        parts.append(f"<!-- booklet_page: {p} -->\n{pages[p]}")
    return "\n\n".join(parts)


def _normalize_heading(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.category(c).startswith("M"))
    text = text.casefold()
    text = text.replace("’", "'").replace("`", "'")
    text = re.sub(r"\s+", " ", text)
    return text.strip(" .:?!")


def _title_prefixes(title: str) -> list[str]:
    """Accept PDF line wraps by matching a stable prefix of the TOC title."""
    norm = _normalize_heading(title)
    # Prefer a reasonably long prefix; keep shorter fallbacks for short titles.
    prefixes = [norm]
    for n in (40, 28, 18, 12):
        if len(norm) >= n:
            prefixes.append(norm[:n])
    # Deduplicate while preserving order
    seen: set[str] = set()
    out: list[str] = []
    for p in prefixes:
        if p and p not in seen:
            seen.add(p)
            out.append(p)
    return out


def tidy_body(body: str) -> str:
    """Normalize layout artefacts that hurt LLM readability."""
    # Join orphan "?" lines left by icon/layout extraction:
    #   "a) Comment trouver le sujet\n\n  ?" -> "a) Comment trouver le sujet ?"
    body = re.sub(r"([^\n?])\n+\s*\?\s*(?=\n|$)", r"\1 ?", body)
    # Tighten blank lines around list items / short labels.
    body = re.sub(r"\n{3,}", "\n\n", body)
    # Normalize " -  text" bullets.
    body = re.sub(r"(?m)^-\s+", "- ", body)
    # Collapse spaces before punctuation leftovers.
    body = re.sub(r" +([,.;:])", r"\1", body)
    return body.strip()


def split_rules(corpus: str) -> dict[int, tuple[list[int], str]]:
    """Split corpus into {rule_id: (pages, body_without_heading)}.

    Only accepts headings that match the known TOC title for that rule id.
    This avoids false splits on subsections like ``1. sans auxiliaire``.
    """
    starts: list[tuple[int, int, int]] = []  # (rule_id, heading_start, body_start)
    search_from = 0

    for rule_id, title, *_rest in RULE_META:
        heading_re = re.compile(rf"(?m)^(?:<!-- booklet_page: \d+ -->\n)?{rule_id}\.\s+(.+)$")
        match = None
        for candidate in heading_re.finditer(corpus, search_from):
            line_title = candidate.group(1)
            end = candidate.end()
            rest = corpus[end:]
            wrap = re.match(
                r"\n(?!<!--)(?!\d{1,2}\.\s)(?![A-Z]\.\s)(?![-•])(?![a-d]\))([^\n]{1,60})\n",
                rest,
            )
            combined = line_title
            body_start = end
            if wrap:
                wrapped = wrap.group(1).strip()
                if len(wrapped) <= 40:
                    trial = _normalize_heading(f"{line_title} {wrapped}")
                    prefixes = _title_prefixes(title)
                    if any(trial.startswith(p) or p.startswith(trial[:12]) for p in prefixes) or wrapped.endswith("?"):
                        combined = f"{line_title} {wrapped}"
                        body_start = end + wrap.end() - 1

            cand_norm = _normalize_heading(combined)
            prefixes = _title_prefixes(title)
            if any(cand_norm.startswith(p) or p.startswith(cand_norm[: min(12, len(cand_norm))]) for p in prefixes):
                match = candidate
                starts.append((rule_id, candidate.start(), body_start))
                search_from = body_start
                break
        if match is None:
            raise SystemExit(f"Could not locate heading for rule {rule_id}: {title}")

    by_id: dict[int, tuple[list[int], str]] = {}
    for idx, (rule_id, heading_start, body_start) in enumerate(starts):
        end = starts[idx + 1][1] if idx + 1 < len(starts) else len(corpus)
        chunk = corpus[heading_start:end]
        pages_in_chunk = {int(p) for p in re.findall(r"booklet_page:\s*(\d+)", chunk)}
        # If the rule starts mid-page, inherit the nearest preceding page marker.
        preceding = re.findall(r"booklet_page:\s*(\d+)", corpus[: body_start])
        if preceding:
            pages_in_chunk.add(int(preceding[-1]))
        pages = sorted(pages_in_chunk)
        body = corpus[body_start:end]
        body = re.sub(r"(?m)^<!-- booklet_page: \d+ -->\s*", "", body)
        body = re.sub(r"^(?:verbe\s*\?)\s*", "", body, flags=re.IGNORECASE)
        body = tidy_body(body)
        by_id[rule_id] = (pages, body)
    return by_id


def render_rule_md(rule_id: int, body: str, pages: list[int]) -> str:
    meta = next(r for r in RULE_META if r[0] == rule_id)
    _, title, slug, section, page_start = meta
    if not pages:
        pages = [page_start]
    page_list = ", ".join(str(p) for p in pages)
    section_label = SECTION_LABELS[section]
    return f"""---
id: {rule_id:02d}
slug: {slug}
title: "{title}"
section: {section}
section_label: "{section_label}"
source_pdf: content/source/memento_2021.pdf
booklet_pages: [{page_list}]
memento_ref: "Règle {rule_id}"
---

# Règle {rule_id} — {title}

> Source : Mémento d’orthographe CO de la Veveyse (juin 2021), p. {page_list}

{body.strip()}
"""


def extract_mots_a_savoir(pages: dict[int, str]) -> tuple[str, list[tuple[str, int]]]:
    words: list[tuple[str, int]] = []
    for p in range(40, 49):
        text = pages.get(p, "")
        text = re.sub(r"(?i)^Mots à savoir\s*", "", text).strip()
        for line in text.splitlines():
            w = line.strip()
            if not w or w.isdigit():
                continue
            if w.startswith("Trucs"):
                break
            words.append((w, p))
    # Deduplicate while preserving order
    seen: set[str] = set()
    ordered: list[tuple[str, int]] = []
    for w, page in words:
        key = w.casefold()
        if key in seen:
            continue
        seen.add(key)
        ordered.append((w, page))
    lines = "\n".join(f"- {w}" for w, _ in ordered)
    md = f"""---
id: mots-a-savoir
title: "Mots à savoir"
source_pdf: content/source/memento_2021.pdf
booklet_pages: [40, 41, 42, 43, 44, 45, 46, 47, 48]
---

# Mots à savoir

> Source : Mémento d’orthographe CO de la Veveyse (juin 2021), p. 40–48  
> Liste lexicale à savoir écrire. Une entrée = une forme telle qu’imprimée dans le mémento.

**Total : {len(ordered)} entrées**

{lines}
"""
    return md, ordered


def extract_mnemoniques(pages: dict[int, str]) -> str:
    text = pages.get(49, "")
    text = re.sub(r"(?i)^Trucs mnémotechniques\s*", "", text).strip()
    text = re.sub(r"(?m)^Notes personnelles[\s\S]*", "", text).strip()
    return f"""---
id: mnemoniques
title: "Trucs mnémotechniques"
source_pdf: content/source/memento_2021.pdf
booklet_pages: [49]
---

# Trucs mnémotechniques

> Source : Mémento d’orthographe CO de la Veveyse (juin 2021), p. 49

{text}
"""


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", normalize(text)).strip()


def page_of_line(
    line: str,
    candidates: list[int],
    pages: dict[int, str],
    prefer: int | None = None,
) -> int | None:
    """Find which booklet page a rendered Markdown line comes from.

    Lines are extracted verbatim from the PDF, so a whitespace-insensitive
    containment test is enough. ``tidy_body`` merges a few wrapped lines, hence
    the relaxed second pass. Short lines can appear on both pages of a
    two-page rule (``s’accorde avec le sujet.``), so the page of the previous
    line wins ties — the text is read sequentially.
    """
    key = _flat(line)
    if not key:
        return None
    ordered = candidates if prefer is None else [prefer] + [p for p in candidates if p != prefer]
    variants = [key, key.lstrip("- ").rstrip(" ?").strip()]
    for variant in variants:
        if len(variant) < 3:
            continue
        for page in ordered:
            if variant in _flat(pages.get(page, "")):
                return page
    return None


def body_line_pages(md: str, candidates: list[int], pages: dict[int, str]) -> list[dict]:
    """Map each non-empty body line of a rendered file to its booklet page.

    Returns ``[{"n": <1-based line number in the file>, "page": int,
    "text": str}]``. Unresolved lines inherit the previous resolved page so
    every citable line always carries a page.
    """
    lines = md.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.startswith("> Source :")) + 1
    except StopIteration:
        start = 0
    current = candidates[0] if candidates else None
    out: list[dict] = []
    for offset, line in enumerate(lines[start:], start=start):
        if not line.strip():
            continue
        page = page_of_line(line, candidates, pages, prefer=current)
        if page is not None:
            current = page
        if current is None:
            continue
        out.append({"n": offset + 1, "page": current, "text": line.strip()})
    return out


def build_citation_index(
    rules: list[dict],
    mots: list[tuple[str, int]],
    mnemo_lines: list[dict],
) -> str:
    index = {
        "generated_by": "scripts/extract_memento.py",
        "source": {
            "title": "Mémento d’orthographe — CO de la Veveyse",
            "date": "juin 2021",
            "citation_label": CITATION_LABEL,
            "pdf": "content/source/memento_2021.pdf",
        },
        "rules": {
            f"{r['id']:02d}": {
                "ref": f"Règle {r['id']}",
                "title": r["title"],
                "file": r["file"],
                "section": r["section"],
                "pages": r["pages"],
                "lines": r["lines"],
            }
            for r in rules
        },
        "mots_a_savoir": {
            "ref": "Mots à savoir",
            "file": "mots-a-savoir.md",
            "entries": [{"text": w, "page": p} for w, p in mots],
        },
        "mnemoniques": {
            "ref": "Trucs mnémotechniques",
            "file": "mnemoniques.md",
            "pages": [49],
            "lines": mnemo_lines,
        },
    }
    return json.dumps(index, ensure_ascii=False, indent=1) + "\n"


def write_index(rule_files: list[tuple[int, str, str]]) -> str:
    lines = [
        "# Mémento CO Veveyse — Index LLM",
        "",
        "Source PDF : [`content/source/memento_2021.pdf`](../source/memento_2021.pdf)",
        "",
        "Fichier concaténé (contexte large) : [`FULL.md`](FULL.md)",
        "",
        "Charger **une règle à la fois** via `content/memento/rules/NN-*.md` pour un coaching ciblé.",
        "",
    ]
    current_section = None
    meta_by_id = {r[0]: r for r in RULE_META}
    for rule_id, slug, path in rule_files:
        section = meta_by_id[rule_id][3]
        title = meta_by_id[rule_id][1]
        if section != current_section:
            current_section = section
            lines.append(f"## {SECTION_LABELS[section]}")
            lines.append("")
        lines.append(f"- [{rule_id:02d}. {title}]({path})")
    lines.extend(
        [
            "",
            "## Lexique et annexes",
            "",
            "- [Mots à savoir](mots-a-savoir.md)",
            "- [Trucs mnémotechniques](mnemoniques.md)",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    if not PDF_PATH.exists():
        raise SystemExit(f"Missing PDF: {PDF_PATH}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RULES_DIR.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(PDF_PATH)
    pages = extract_pages(doc)

    corpus = stitch_rules_corpus(pages)
    split = split_rules(corpus)

    missing = [r[0] for r in RULE_META if r[0] not in split]
    if missing:
        raise SystemExit(f"Failed to extract rules: {missing}")

    rule_files: list[tuple[int, str, str]] = []
    full_parts: list[str] = [
        "# Mémento d’orthographe — CO de la Veveyse (juin 2021)",
        "",
        "Extraction fidèle pour contexte LLM. Autorité : le PDF source.",
        "",
        "---",
        "",
    ]

    citation_rules: list[dict] = []

    for rule_id, title, slug, section, page_start in RULE_META:
        pages_found, body = split[rule_id]
        if not pages_found:
            pages_found = [page_start]
        md = render_rule_md(rule_id, body, pages_found)
        rel = f"rules/{rule_id:02d}-{slug}.md"
        (OUT_DIR / rel).write_text(md, encoding="utf-8")
        rule_files.append((rule_id, slug, rel))
        full_parts.append(md)
        full_parts.append("\n---\n")
        citation_rules.append(
            {
                "id": rule_id,
                "title": title,
                "section": section,
                "file": rel,
                "pages": pages_found,
                "lines": body_line_pages(md, pages_found, pages),
            }
        )

    mots, mots_pages = extract_mots_a_savoir(pages)
    (OUT_DIR / "mots-a-savoir.md").write_text(mots, encoding="utf-8")
    full_parts.append(mots)
    full_parts.append("\n---\n")

    mnemo = extract_mnemoniques(pages)
    (OUT_DIR / "mnemoniques.md").write_text(mnemo, encoding="utf-8")
    full_parts.append(mnemo)

    (OUT_DIR / "citations.json").write_text(
        build_citation_index(citation_rules, mots_pages, body_line_pages(mnemo, [49], pages)),
        encoding="utf-8",
    )

    index = write_index(rule_files)
    (OUT_DIR / "INDEX.md").write_text(index, encoding="utf-8")
    (OUT_DIR / "FULL.md").write_text("\n".join(full_parts).strip() + "\n", encoding="utf-8")

    # README for the folder
    (OUT_DIR / "README.md").write_text(
        """# Contenu mémento (format LLM)

## Fichiers

| Fichier | Usage |
|---------|--------|
| `INDEX.md` | Navigation / table des matières |
| `FULL.md` | Tout le mémento en un seul Markdown (contexte large) |
| `rules/NN-*.md` | Une règle = un fichier (contexte ciblé) |
| `mots-a-savoir.md` | Lexique |
| `mnemoniques.md` | Trucs mnémotechniques |
| `citations.json` | Index généré : ligne → page du livret (citations scriptées) |
| `../source/memento_2021.pdf` | PDF original (autorité) |

## Régénération

Seule opération du dépôt qui demande une dépendance externe (pymupdf) :

```bash
python3 -m pip install -r scripts/requirements.txt
python3 scripts/extract_memento.py
```

Fichiers **générés** : ne pas les éditer à la main. Toute correction de fond
passe par le script ou par une relecture vs PDF, et doit rester fidèle au mémento.

Les citations ne se recopient pas à la main : utiliser
`python3 scripts/coach.py cite <règle> --contains "<texte>"`.
""",
        encoding="utf-8",
    )

    print(f"Extracted {len(rule_files)} rules → {OUT_DIR}")
    for rule_id, _, rel in rule_files:
        print(f"  {rel}")


if __name__ == "__main__":
    main()
