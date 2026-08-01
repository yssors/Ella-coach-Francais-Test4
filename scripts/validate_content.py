#!/usr/bin/env python3
"""Contrôles déterministes du contenu extrait.

Vérifie ce qu'un relecteur ne doit pas avoir à vérifier à la main :
frontmatter, couverture des 59 règles, cohérence de l'index de citations
(ligne → page), lexique, INDEX/FULL. Sortie non nulle si un contrôle échoue.

    python scripts/validate_content.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import coach_lib as lib

ROOT = lib.ROOT
MEMENTO = lib.MEMENTO_DIR
RULES_DIR = MEMENTO / "rules"

REQUIRED_KEYS = (
    "id",
    "slug",
    "title",
    "section",
    "section_label",
    "source_pdf",
    "booklet_pages",
    "memento_ref",
)


def parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---\n", 3)
    if end == -1:
        return {}
    data: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        data[key.strip()] = value.strip().strip('"')
    return data


def check_rule_files(problems: list[str]) -> dict[str, Path]:
    files = sorted(RULES_DIR.glob("*.md"))
    if len(files) != 59:
        problems.append(f"{len(files)} fichiers de règle trouvés, 59 attendus")

    by_key: dict[str, Path] = {}
    for path in files:
        text = path.read_text(encoding="utf-8")
        meta = parse_frontmatter(text)
        if not meta:
            problems.append(f"{path.name} : frontmatter illisible")
            continue

        missing = [key for key in REQUIRED_KEYS if key not in meta]
        if missing:
            problems.append(f"{path.name} : champs manquants {', '.join(missing)}")
            continue

        key = meta["id"]
        by_key[key] = path
        if not path.name.startswith(f"{key}-"):
            problems.append(f"{path.name} : id {key} incohérent avec le nom de fichier")
        if meta["slug"] != path.stem.split("-", 1)[1]:
            problems.append(f"{path.name} : slug {meta['slug']} incohérent avec le nom de fichier")

        pages = [int(p) for p in re.findall(r"\d+", meta["booklet_pages"])]
        if not pages:
            problems.append(f"{path.name} : booklet_pages vide")
        elif not all(5 <= p <= 39 for p in pages):
            problems.append(f"{path.name} : pages hors du corps du mémento {pages}")

        source_line = next(
            (line for line in text.splitlines() if line.startswith("> Source :")), ""
        )
        cited = [int(p) for p in re.findall(r"\d+", source_line.split("p.")[-1])]
        if cited != pages:
            problems.append(
                f"{path.name} : ligne Source (p. {cited}) ≠ frontmatter (p. {pages})"
            )

    expected = {f"{i:02d}" for i in range(1, 60)}
    for key in sorted(expected - set(by_key)):
        problems.append(f"Règle {key} absente de content/memento/rules/")
    return by_key


def check_citation_index(problems: list[str], rule_paths: dict[str, Path]) -> None:
    try:
        index = lib.load_index()
    except lib.CoachError as exc:
        problems.append(str(exc))
        return

    if len(index["rules"]) != 59:
        problems.append(f"citations.json : {len(index['rules'])} règles, 59 attendues")

    for key, rule in sorted(index["rules"].items()):
        path = rule_paths.get(key)
        if path is None:
            problems.append(f"citations.json : règle {key} sans fichier Markdown")
            continue

        lines = path.read_text(encoding="utf-8").splitlines()
        if not rule["lines"]:
            problems.append(f"citations.json : règle {key} sans ligne citable")
            continue

        for entry in rule["lines"]:
            number = entry["n"]
            if not 1 <= number <= len(lines):
                problems.append(f"citations.json : {path.name} ligne {number} hors fichier")
                continue
            if lib.flat(lines[number - 1]) != lib.flat(entry["text"]):
                problems.append(
                    f"citations.json désynchronisé : {path.name} ligne {number} "
                    "diffère du fichier — relancer scripts/extract_memento.py"
                )

        declared = set(rule["pages"])
        used = {entry["page"] for entry in rule["lines"]}
        if not used <= declared:
            problems.append(
                f"citations.json : règle {key} référence des pages {sorted(used - declared)} "
                f"hors booklet_pages {sorted(declared)}"
            )

        pages_sequence = [entry["page"] for entry in rule["lines"]]
        if pages_sequence != sorted(pages_sequence):
            problems.append(f"citations.json : règle {key} pages non croissantes")

    entries = index["mots_a_savoir"]["entries"]
    words_md = (MEMENTO / "mots-a-savoir.md").read_text(encoding="utf-8")
    bullets = [line[2:].strip() for line in words_md.splitlines() if line.startswith("- ")]
    if len(entries) != len(bullets):
        problems.append(
            f"citations.json : {len(entries)} mots à savoir vs {len(bullets)} dans le Markdown"
        )
    if not all(40 <= entry["page"] <= 48 for entry in entries):
        problems.append("citations.json : mots à savoir hors des pages 40–48")


def check_index_and_full(problems: list[str]) -> None:
    index_md = (MEMENTO / "INDEX.md").read_text(encoding="utf-8")
    links = re.findall(r"\(rules/([^)]+\.md)\)", index_md)
    if len(links) != 59:
        problems.append(f"INDEX.md : {len(links)} liens de règle, 59 attendus")
    for link in links:
        if not (RULES_DIR / link).exists():
            problems.append(f"INDEX.md : lien mort rules/{link}")

    full = (MEMENTO / "FULL.md").read_text(encoding="utf-8")
    for i in range(1, 60):
        if f"# Règle {i} —" not in full:
            problems.append(f"FULL.md : titre de la règle {i} manquant")


def check_self_citations(problems: list[str]) -> None:
    """Les citations écrites dans les docs du repo doivent aussi être valides."""
    try:
        index = lib.load_index()
    except lib.CoachError:
        return
    for rel in ("CLAUDE.md", "README.md", "docs/SPEC.md", "docs/DECISIONS.md"):
        path = ROOT / rel
        if not path.exists():
            continue
        found_problems, _ = lib.verify_text(index, path.read_text(encoding="utf-8"))
        problems.extend(f"{rel} : {problem}" for problem in found_problems)


def main() -> int:
    problems: list[str] = []
    rule_paths = check_rule_files(problems)
    check_citation_index(problems, rule_paths)
    check_index_and_full(problems)
    check_self_citations(problems)

    if problems:
        print(f"ÉCHEC : {len(problems)} problème(s)")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("OK : 59 règles, index de citations synchronisé, lexique et INDEX/FULL cohérents.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
