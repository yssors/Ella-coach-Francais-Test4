#!/usr/bin/env python3
"""CLI des actions déterministes du coach.

Toute action mécanique (citation, page, niveau, progression, sélection de
règles, tirage de mots) passe par ce script — jamais par le LLM. Voir
CLAUDE.md §7.

Exemples :
  python scripts/coach.py cite 39 --contains "devant un verbe"
  python scripts/coach.py rule 7
  python scripts/coach.py verify brouillon.md
  python scripts/coach.py plan --items 8 --section homophones
  python scripts/coach.py record 39 --incorrect
  python scripts/coach.py next --count 3
  python scripts/coach.py report
  python scripts/coach.py words --count 10 --seed 20260801
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import coach_lib as lib


def _print_citations(hits: list[tuple[str, list[int]]], ref: str) -> None:
    for quote, pages in hits:
        print(lib.format_citation(quote, ref, pages))


def cmd_cite(args: argparse.Namespace) -> int:
    index = lib.load_index()
    rule = lib.get_rule(index, args.rule)
    if args.line:
        hits = [lib.citation_for_line(rule, args.line)]
    elif args.contains:
        hits = lib.find_citations(rule, args.contains, limit=args.limit)
    else:
        hits = [lib.first_citation(rule)]
    _print_citations(hits, rule["ref"])
    return 0


def cmd_rule(args: argparse.Namespace) -> int:
    index = lib.load_index()
    rule = lib.get_rule(index, args.rule)
    path = lib.MEMENTO_DIR / rule["file"]
    if args.json:
        print(json.dumps(rule, ensure_ascii=False, indent=2))
        return 0
    print(f"# {rule['ref']} — {rule['title']}")
    print(f"# fichier : content/memento/{rule['file']}  |  pages : {lib.format_pages(rule['pages'])}")
    print()
    for line in rule["lines"]:
        print(f"{line['n']:>3} | p.{line['page']} | {line['text']}")
    print()
    print(f"# Citer via : python scripts/coach.py cite {int(args.rule):d} --contains \"…\"")
    if not path.exists():
        print(f"# ATTENTION : {path} manquant, relancer scripts/extract_memento.py")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    index = lib.load_index()
    text = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
    problems, found = lib.verify_text(index, text)

    if not found and args.require:
        print("ÉCHEC : aucune citation trouvée. Toute réponse doit citer le mémento.")
        return 1
    if problems:
        print(f"ÉCHEC : {len(problems)} problème(s) sur {found} citation(s).")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(f"OK : {found} citation(s) conforme(s) (texte littéral + page vérifiés).")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    index = lib.load_index()
    state = lib.load_progress(args.progress)
    rows = lib.next_rules(index, state, count=args.rules, section=args.section)
    if not rows:
        print("Aucune règle à proposer.")
        return 1

    per_rule = max(1, args.items // len(rows))
    remainder = args.items - per_rule * len(rows)

    print(f"# Séance — {args.items} items, {len(rows)} règle(s)")
    print(f"# Apprenante : {state.get('learner', 'Ella')} ({state.get('grade', '11e CO')})")
    print()
    for position, row in enumerate(rows):
        items = per_rule + (1 if position < remainder else 0)
        print(f"{row['ref']} — {row['title']}")
        print(f"  niveau     : {lib.LEVEL_LABELS[row['level']]}")
        print(f"  items      : {items}")
        print(f"  fichier    : content/memento/{row['file']} (p. {lib.format_pages(row['pages'])})")
        mastery = row["mastery"]
        seen = "jamais travaillée" if not row["attempts"] else (
            f"{row['attempts']} items, {mastery:.0%} de réussite"
        )
        print(f"  historique : {seen}")
        print()
    print("# Rappel : items au niveau indiqué, justification exigée, citation obligatoire.")
    return 0


def cmd_record(args: argparse.Namespace) -> int:
    index = lib.load_index()
    state = lib.load_progress(args.progress)
    rule = lib.get_rule(index, args.rule)
    correct = not args.incorrect
    result = lib.record_attempt(state, args.rule, correct, justified=args.justified and correct)
    if not args.dry_run:
        lib.save_progress(state, args.progress)

    st = result["stats"]
    verdict = "correct" if correct else "incorrect"
    if correct and args.justified:
        verdict += " (justifié)"
    print(f"{rule['ref']} — {rule['title']}")
    print(f"  résultat   : {verdict}")
    print(f"  cumul      : {st['correct']}/{st['attempts']} — série {st['streak']}, erreurs {st['error_streak']}")
    if result["level"] != result["previous_level"]:
        print(f"  niveau     : {result['previous_level']} → {lib.LEVEL_LABELS[result['level']]}")
    else:
        print(f"  niveau     : {lib.LEVEL_LABELS[result['level']]} (inchangé)")
    print(f"  consigne   : {result['directive']}")
    if args.dry_run:
        print("  (dry-run : progression non enregistrée)")
    return 0


def cmd_next(args: argparse.Namespace) -> int:
    index = lib.load_index()
    state = lib.load_progress(args.progress)
    rows = lib.next_rules(index, state, count=args.count, section=args.section)
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    print(f"{'Règle':<9} {'Niv.':<5} {'Réussite':<9} {'Prio':<6} Titre")
    for row in rows:
        mastery = "—" if row["mastery"] is None else f"{row['mastery']:.0%}"
        print(f"{row['ref']:<9} {row['level']:<5} {mastery:<9} {row['priority']:<6} {row['title']}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    index = lib.load_index()
    state = lib.load_progress(args.progress)
    data = lib.report(index, state)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    accuracy = "—" if data["accuracy"] is None else f"{data['accuracy']:.0%}"
    print(f"Bilan — {data['learner']}")
    print(f"  items        : {data['attempts']} ({data['correct']} justes, {accuracy})")
    print(f"  règles vues  : {data['rules_seen']}")
    print(f"  niveau bas   : {lib.LEVEL_LABELS[data['level_reached']]}")
    if data["weakest"]:
        print("  à revoir     :")
        for row in data["weakest"]:
            mastery = "—" if row["mastery"] is None else f"{row['mastery']:.0%}"
            print(f"    - {row['ref']} ({row['level']}, {mastery}) {row['title']}")
    if data["solid"]:
        acquired = ", ".join(row["ref"] for row in data["solid"])
        print(f"  acquis (N3)  : {acquired}")
    return 0


def cmd_words(args: argparse.Namespace) -> int:
    index = lib.load_index()
    words = lib.sample_words(index, args.count, args.seed, args.page)
    ref = index["mots_a_savoir"]["ref"]
    for entry in words:
        print(lib.format_citation(entry["text"], ref, [entry["page"]]))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="coach.py",
        description="Actions déterministes du coach (citations, niveau, progression).",
    )
    parser.add_argument(
        "--progress",
        type=Path,
        default=lib.PROGRESS_PATH,
        help="Fichier de progression (défaut : progress/ella.json)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_cite = sub.add_parser("cite", help="Citation littérale + page (jamais recopiée à la main)")
    p_cite.add_argument("rule", help="Numéro de règle (1–59)")
    p_cite.add_argument("--contains", help="Fragment à retrouver dans la règle")
    p_cite.add_argument("--line", type=int, help="Numéro de ligne du fichier de règle")
    p_cite.add_argument("--limit", type=int, default=3, help="Nombre max de citations")
    p_cite.set_defaults(func=cmd_cite)

    p_rule = sub.add_parser("rule", help="Afficher une règle avec ses lignes citables et leurs pages")
    p_rule.add_argument("rule")
    p_rule.add_argument("--json", action="store_true")
    p_rule.set_defaults(func=cmd_rule)

    p_verify = sub.add_parser("verify", help="Vérifier les citations d’un brouillon de réponse")
    p_verify.add_argument("file", nargs="?", help="Fichier à vérifier (stdin par défaut)")
    p_verify.add_argument(
        "--allow-empty",
        dest="require",
        action="store_false",
        help="Ne pas échouer si le texte ne contient aucune citation",
    )
    p_verify.set_defaults(func=cmd_verify, require=True)

    p_plan = sub.add_parser("plan", help="Composer une séance (règles, niveaux, nombre d’items)")
    p_plan.add_argument("--items", type=int, default=8)
    p_plan.add_argument("--rules", type=int, default=2)
    p_plan.add_argument("--section", choices=lib.SECTIONS)
    p_plan.set_defaults(func=cmd_plan)

    p_record = sub.add_parser("record", help="Enregistrer un item et calculer le niveau suivant")
    p_record.add_argument("rule")
    p_record.add_argument("--incorrect", action="store_true", help="Réponse fausse")
    p_record.add_argument("--justified", action="store_true", help="Réponse justifiée par la règle")
    p_record.add_argument("--dry-run", action="store_true")
    p_record.set_defaults(func=cmd_record)

    p_next = sub.add_parser("next", help="Règles à travailler en priorité")
    p_next.add_argument("--count", type=int, default=5)
    p_next.add_argument("--section", choices=lib.SECTIONS)
    p_next.add_argument("--json", action="store_true")
    p_next.set_defaults(func=cmd_next)

    p_report = sub.add_parser("report", help="Chiffres du bilan de fin de séance")
    p_report.add_argument("--json", action="store_true")
    p_report.set_defaults(func=cmd_report)

    p_words = sub.add_parser("words", help="Tirage reproductible de mots à savoir (dictée)")
    p_words.add_argument("--count", type=int, default=10)
    p_words.add_argument("--seed", type=int, required=True, help="Graine (ex. date : 20260801)")
    p_words.add_argument("--page", type=int, help="Restreindre à une page du lexique (40–48)")
    p_words.set_defaults(func=cmd_words)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except lib.CoachError as exc:
        print(f"ERREUR : {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
