#!/usr/bin/env python3
"""Contrôles déterministes du contenu extrait.

Vérifie ce qu'un relecteur ne doit pas avoir à vérifier à la main :
frontmatter, couverture des 59 règles, cohérence de l'index de citations
(ligne → page), lexique, INDEX/FULL. Sortie non nulle si un contrôle échoue.

    python3 scripts/validate_content.py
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


ITEM_TYPES = set(lib.ITEM_TYPES)
ITEM_KEYS = ("id", "level", "type", "prompt", "answer", "rule_ids", "explanation", "cite")


def check_exercises(problems: list[str]) -> None:
    """La banque d'items doit être exploitable telle quelle par le coach."""
    if not lib.EXERCISES_DIR.exists():
        problems.append("Dossier exercises/ absent")
        return

    files = sorted(lib.EXERCISES_DIR.glob("*.json"))
    if not files:
        problems.append("Aucun fichier d’items dans exercises/")
        return

    try:
        index = lib.load_index()
    except lib.CoachError as exc:
        problems.append(str(exc))
        return

    seen_ids: set[str] = set()
    for path in files:
        try:
            bank = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"{path.name} : JSON invalide ({exc})")
            continue

        for key in ("rule", "ref", "title", "items"):
            if key not in bank:
                problems.append(f"{path.name} : champ « {key} » manquant")
        if "rule" not in bank or "items" not in bank:
            continue

        rule_key = lib.rule_key(bank["rule"])
        if not path.name.startswith(f"{rule_key}-"):
            problems.append(f"{path.name} : nom de fichier incohérent avec la règle {rule_key}")
        if bank.get("ref") != index["rules"][rule_key]["ref"]:
            problems.append(f"{path.name} : « ref » ne correspond pas à {rule_key}")

        levels = {level: 0 for level in lib.LEVELS}
        for item in bank["items"]:
            label = f"{path.name}:{item.get('id', '?')}"
            missing = [key for key in ITEM_KEYS if not item.get(key)]
            if missing:
                problems.append(f"{label} : champs manquants {', '.join(missing)}")
                continue

            if item["id"] in seen_ids:
                problems.append(f"{label} : identifiant en doublon")
            seen_ids.add(item["id"])
            if not item["id"].startswith(f"{rule_key}-"):
                problems.append(f"{label} : identifiant sans préfixe {rule_key}-")
            if item["level"] not in lib.LEVELS:
                problems.append(f"{label} : niveau inconnu {item['level']}")
            else:
                levels[item["level"]] += 1
            if item["type"] not in ITEM_TYPES:
                problems.append(f"{label} : type inconnu {item['type']}")

            for rid in item["rule_ids"]:
                try:
                    lib.rule_key(rid)
                except lib.CoachError as exc:
                    problems.append(f"{label} : {exc}")
            if rule_key not in [lib.rule_key(r) for r in item["rule_ids"]]:
                problems.append(f"{label} : la règle {rule_key} manque dans rule_ids")
            if item["level"] == "N3" and len(item["rule_ids"]) < 2 and not item.get("traps"):
                problems.append(
                    f"{label} : item N3 sans règle combinée ni piège explicite (voir CLAUDE.md §3)"
                )

            cite = item["cite"]
            if not isinstance(cite, dict) or "rule" not in cite or "contains" not in cite:
                problems.append(f"{label} : « cite » doit contenir « rule » et « contains »")
                continue
            try:
                rule = lib.get_rule(index, cite["rule"])
                lib.find_citations(rule, cite["contains"], limit=1)
            except lib.CoachError as exc:
                problems.append(f"{label} : citation introuvable — {exc}")

        if levels["N3"] < 3:
            problems.append(
                f"{path.name} : {levels['N3']} item(s) N3, 3 minimum attendus (docs/SPEC.md §7)"
            )


def check_preferences(problems: list[str]) -> None:
    """Un fichier de préférences édité à la main ne doit pas passer inaperçu."""
    if not lib.PREFS_PATH.exists():
        return
    try:
        prefs = json.loads(lib.PREFS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        problems.append(f"progress/preferences.json : JSON invalide ({exc})")
        return

    for key, value in prefs.get("values", {}).items():
        if key in lib.NON_NEGOTIABLE:
            problems.append(
                f"progress/preferences.json : « {key} » n’est pas réglable (CLAUDE.md §8.3)"
            )
            continue
        spec = lib.PREF_SPEC.get(key)
        if spec is None:
            problems.append(f"progress/preferences.json : préférence inconnue « {key} »")
            continue
        raw = ",".join(value) if isinstance(value, list) else str(value)
        if isinstance(value, bool):
            raw = "oui" if value else "non"
        try:
            lib.parse_pref_value(key, raw)
        except lib.CoachError as exc:
            problems.append(f"progress/preferences.json : {exc}")

    for entry in prefs.get("history", []):
        missing = [field for field in ("at", "quote", "status") if not entry.get(field)]
        if missing:
            problems.append(
                f"progress/preferences.json : retour incomplet, champs {', '.join(missing)}"
            )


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
    check_exercises(problems)
    check_preferences(problems)
    check_self_citations(problems)

    if problems:
        print(f"ÉCHEC : {len(problems)} problème(s)")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    counts = lib.bank_index()
    items = sum(c["total"] for c in counts.values())
    print(
        "OK : 59 règles, index de citations synchronisé, lexique et INDEX/FULL cohérents ; "
        f"banque de {items} items sur {len(counts)} règles."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
