#!/usr/bin/env python3
"""CLI des actions déterministes du coach.

Toute action mécanique (citation, page, niveau, progression, sélection de
règles, tirage de mots) passe par ce script — jamais par le LLM. Voir
CLAUDE.md §7.

Exemples :
  python3 scripts/coach.py cite 39 --contains "devant un verbe"
  python3 scripts/coach.py rule 7
  python3 scripts/coach.py verify brouillon.md
  python3 scripts/coach.py plan --items 8 --section homophones
  python3 scripts/coach.py record 39 --incorrect
  python3 scripts/coach.py next --count 3
  python3 scripts/coach.py report
  python3 scripts/coach.py words --count 10 --seed 20260801
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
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
    print(f"# Citer via : python3 scripts/coach.py cite {int(args.rule):d} --contains \"…\"")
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
    prefs = lib.load_prefs(args.prefs)
    if args.items is None:
        args.items = lib.pref(prefs, "items_per_session")
    section = args.section
    if section is None:
        focus = lib.pref(prefs, "session_focus")
        section = None if focus == "auto" else focus
    rows = lib.next_rules(
        index, state, count=args.rules, section=section, covered_only=args.covered
    )
    if not rows:
        print("Aucune règle à proposer.")
        return 1

    per_rule = max(1, args.items // len(rows))
    remainder = args.items - per_rule * len(rows)
    bank = lib.bank_index()

    print(f"# Séance — {args.items} items, {len(rows)} règle(s)")
    print(f"# Apprenante : {state.get('learner', 'Ella')} ({state.get('grade', '11e CO')})")
    print("# Coulisses (D30) — ne pas coller ce bloc dans le chat ; Ella ne voit que"
          " l’ouverture, les items, le feedback, le récap, ou « Juste un instant… »")
    print("# « Juste un instant… » UNIQUEMENT si une règle affiche « aucun item »."
          " Si la banque est listée → démarrer tout de suite, sans attendre.")
    print()
    available = 0
    missing_bank = []
    for position, row in enumerate(rows):
        items = per_rule + (1 if position < remainder else 0)
        print(f"{row['ref']} — {row['title']}")
        print(f"  niveau     : {lib.LEVEL_LABELS[row['level']]}")
        print(f"  fichier    : content/memento/{row['file']} (p. {lib.format_pages(row['pages'])})")
        mastery = row["mastery"]
        seen = "jamais travaillée" if not row["attempts"] else (
            f"{row['attempts']} items, {mastery:.0%} de réussite"
        )
        print(f"  historique : {seen}")
        counts = bank.get(row["rule"])
        if counts and counts.get(row["level"], 0) > 0:
            stock = counts[row["level"]]
            draw = min(items, stock)
            available += draw
            print(f"  banque     : prête — {counts['N3']} N3, {counts['N2']} N2, {counts['N1']} N1")
            print(f"  items      : {draw}"
                  + (f" (demandé {items}, plafonné au stock — ne pas rédiger)" if draw < items else ""))
            print(f"  commande   : python3 scripts/coach.py items {int(row['rule'])}"
                  f" --level {row['level']} --count {draw}")
        elif counts:
            missing_bank.append(row["ref"])
            print(f"  items      : {items}")
            print(f"  banque     : présente mais 0 item {row['level']} — rédiger ce niveau"
                  " en coulisses (à Ella : « Juste un instant, je prépare la suite ! »)")
        else:
            missing_bank.append(row["ref"])
            print(f"  items      : {items}")
            print("  banque     : aucun item — rédiger exercises/ en coulisses"
                  " (à Ella : seulement « Juste un instant, je prépare la suite ! » ;"
                  " puis valider, committer — D29/D30 / CLAUDE.md §3 et §5.1)")
        print()
    if missing_bank:
        print(f"# Banque manquante pour : {', '.join(missing_bank)} — préparer"
              " avant le premier message pédagogique (D29).")
        print("# Rappel D30 : à Ella, uniquement la phrase d’attente.")
    elif available < args.items:
        print(f"# Stock disponible : {available} items sur {args.items} prévus —"
              f" ajouter une règle (--rules {args.rules + 1}) ou baisser --items."
              " Banque déjà là → démarrer sans attendre, sans rédiger.")
    else:
        print("# Banque prête pour tout le plan → démarrer immédiatement"
              " (session start → encouragement → items). Aucune attente à Ella.")
    print("# Rappel : items au niveau indiqué, justification exigée, citation obligatoire.")
    custom = lib.customised(prefs)
    if custom:
        print("# Préférences d’Ella à appliquer : "
              + " ; ".join(f"{key} = {_format_pref(value)}" for key, value in custom.items()))
    return 0


def cmd_record(args: argparse.Namespace) -> int:
    index = lib.load_index()
    state = lib.load_progress(args.progress)
    prefs = lib.load_prefs(args.prefs)
    rule = lib.get_rule(index, args.rule)
    correct = not args.incorrect
    result = lib.record_attempt(
        state,
        args.rule,
        correct,
        justified=args.justified and correct,
        item_level=args.level,
    )
    if not args.dry_run:
        lib.save_progress(state, args.progress)

    st = result["stats"]
    verdict = "correct" if correct else "incorrect"
    if correct and args.justified:
        verdict += " (justifié)"
    print(f"{rule['ref']} — {rule['title']}")
    print(f"  résultat   : {verdict}")
    n3 = st["by_level"]["N3"]
    print(f"  item        : niveau {result['item_level']}")
    print(f"  cumul      : {st['correct']}/{st['attempts']} — série {st['streak']},"
          f" erreurs {st['error_streak']} ; dont N3 : {n3['correct']}/{n3['attempts']}")
    if result["level"] != result["previous_level"]:
        print(f"  niveau     : {result['previous_level']} → {lib.LEVEL_LABELS[result['level']]}")
    else:
        print(f"  niveau     : {lib.LEVEL_LABELS[result['level']]} (inchangé)")
    print(f"  consigne   : {result['directive']}")
    if args.dry_run:
        print("  (dry-run : progression non enregistrée)")
        return 0

    running = lib.open_session(state)
    if running is not None:
        done = len(running["items"])
        if done and done % lib.CHECKPOINT_EVERY == 0:
            print(f"  checkpoint : {done} items — conserver l’avancement maintenant,"
                  " au cas où la séance s’arrête sans prévenir :")
            print("               git add progress/ && git commit -m \"progress:"
                  f" séance {running['id']}\"")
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


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" if abs(count) <= 1 else f"{count} {word}s"


def _print_opening_brief(data: dict) -> None:
    """Le message d'encouragement d'ouverture s'écrit avant le premier item (§6.0)."""
    target = data["target_minutes"]
    print("À ÉCRIRE EN PREMIER — message d’encouragement d’ouverture (2 à 3 phrases, ton enjoué)")

    if data["is_first_session"]:
        print("  contexte      : toute première séance — pas d’historique à rappeler")
        print(f"  cap           : 59 règles au mémento, on en attaque les premières aujourd’hui")
    else:
        last = data["last_session"]
        when = {0: "plus tôt aujourd’hui", 1: "hier"}.get(
            last["days_ago"], f"il y a {last['days_ago']} jours"
        )
        accuracy = "—" if last["accuracy"] is None else f"{last['accuracy']:.0%}"
        goal = "objectif atteint" if last["target_reached"] else "objectif non atteint"
        theme = f" sur {last['theme']}" if last["theme"] else ""
        print(f"  dernière fois : {when}{theme} — {lib.format_duration(last['elapsed_seconds'])},"
              f" {last['items']} questions, {accuracy} de réussite, {goal}")
        if last["days_ago"] and last["days_ago"] >= 3:
            print(f"  reprise       : {last['days_ago']} jours de pause — accueillir le retour,"
                  " sans reproche")
        if data["day_streak"]:
            print(f"  élan          : {_plural(data['day_streak'], 'jour')} consécutif"
                  + ("s" if data["day_streak"] > 1 else ""))
        print(f"  acquis        : {_plural(data['sessions'], 'séance')},"
              f" {lib.format_duration(data['total_seconds'])} cumulées,"
              f" {data['rules_seen']}/{data['rules_total']} règles vues,"
              f" {data['rules_solid']} au niveau examen")
        print(f"  objectif tenu : {data['sessions_at_target']}/{data['sessions']} séances"
              f" à {target} min ou plus")
        if data["next_rules_milestone"]:
            missing = data["next_rules_milestone"] - data["rules_solid"]
            print(f"  à portée      : {_plural(missing, 'règle')} pour le palier de"
                  f" {data['next_rules_milestone']} règles au niveau examen")
        if data["carry_over"]:
            refs = " · ".join(
                f"{row['ref']} ({row['mastery']:.0%})" if row["mastery"] is not None else row["ref"]
                for row in data["carry_over"]
            )
            print(f"  à finir       : {refs}")

    if data["focus"]:
        planned = " · ".join(f"{row['ref']} — {row['title']}" for row in data["focus"])
        print(f"  au programme  : {planned}")
    print(f"  objectif      : au moins {target} min, plus si l’élan est là")
    if data["is_first_session"]:
        print("  consignes     : accueillir, expliquer en une phrase comment ça va se passer,")
        print("                  annoncer le programme du jour puis l’objectif de durée ;")
        print("                  ton entraînant, pas de superlatif ni d’emoji.")
    else:
        print("  consignes     : rappeler une réussite concrète de la dernière fois, annoncer le")
        print("                  programme du jour, puis l’objectif de durée sur un ton entraînant ;")
        print("                  pas de superlatif ni d’emoji, formulation différente de la dernière fois.")


def _print_motivation_brief(data: dict) -> None:
    """Le mot de motivation s'écrit d'abord : il ouvre le récap (§6.1)."""
    start = data["since_start"]
    target = data["target_minutes"]
    delta = data["seconds_vs_target"]

    print("À ÉCRIRE EN PREMIER — mot de motivation (2 à 4 phrases, ton enjoué)")
    print("  aujourd’hui   :")
    print(f"    - {lib.format_duration(data['elapsed_seconds'])} de travail"
          f" pour un objectif de {target} min"
          + (f" → dépassé de {lib.format_duration(delta)}" if delta >= 0
             else f" → il a manqué {lib.format_duration(-delta)}"))
    print(f"    - {data['items']} questions, {data['correct']} justes,"
          f" {data['justified']} justifiées")
    for topic in data["improved"][:2]:
        print(f"    - {topic['ref']} : réussite {topic['mastery_before']:.0%}"
              f" → {topic['mastery_after']:.0%}")
    for topic in data["promoted"][:2]:
        print(f"    - {topic['ref']} : niveau {topic['level_before']} → {topic['level_after']}")
    if data["best_justified_run"] >= 2:
        record = ", record personnel" if data["is_personal_best"] else ""
        print(f"    - {data['best_justified_run']} réponses justifiées d’affilée{record}")

    print("  depuis le début:")
    print(f"    - {_plural(start['sessions'], 'séance')},"
          f" {lib.format_duration(start['total_seconds'])} cumulées,"
          f" {start['total_items']} questions")
    print(f"    - objectif de {target} min atteint :"
          f" {start['sessions_at_target']}/{start['sessions']}")
    print(f"    - {start['rules_seen']}/{start['rules_total']} règles vues,"
          f" {start['rules_solid']} au niveau examen")
    if start["previous_accuracy"] is not None and data["accuracy"] is not None:
        print(f"    - réussite {start['previous_accuracy']:.0%} avant"
              f" → {data['accuracy']:.0%} aujourd’hui")
    if data["day_streak"]:
        streak = _plural(data["day_streak"], "jour")
        print(f"    - {streak} consécutif" + ("s" if data["day_streak"] > 1 else ""))

    print("  raison de revenir demain :")
    if data["next_rules_milestone"]:
        missing = data["next_rules_milestone"] - data["rules_at_n3"]
        print(f"    - {_plural(missing, 'règle')} de plus pour atteindre le palier de"
              f" {data['next_rules_milestone']} règles au niveau examen")
    if data["next_streak_milestone"] and data["day_streak"]:
        gap = data["next_streak_milestone"] - data["day_streak"]
        print(f"    - {_plural(gap, 'jour')} de plus pour un palier de série")
    if data["next_focus"]:
        bank = lib.bank_index()
        choices = " ou ".join(
            f"{row['ref']} — {row['title']}"
            + ("" if row["rule"] in bank else " (rédiger banque d’abord — D29)")
            for row in data["next_focus"]
        )
        print(f"    - prochaine séance de {target} min : {choices} (laisser Ella choisir)")
    print("  consignes     : ton enjoué et concret, pas de superlatif ni d’emoji,")
    print("                  formulation différente de la séance précédente ;")
    print("                  si l’objectif de durée n’est pas atteint, encourager sans culpabiliser.")


def _print_recap(data: dict, prefs: dict | None = None, state: dict | None = None) -> None:
    _print_motivation_brief(data)
    print()

    accuracy = "—" if data["accuracy"] is None else f"{data['accuracy']:.0%}"
    print(f"Récap — séance {data['session']}" + (f" ({data['theme']})" if data["theme"] else ""))
    if data.get("source"):
        print(f"  provenance    : {data['source']}"
              + (" — séance close d’office" if data["ended_by"] == "auto" else ""))
    if data.get("note"):
        print(f"  contexte      : {data['note']}")
    goal = "atteint" if data["target_reached"] else "non atteint"
    print(f"  durée         : {lib.format_duration(data['elapsed_seconds'])}"
          f" (temps actif {lib.format_duration(data['active_seconds'])})"
          f" — objectif {data['target_minutes']} min {goal}")
    print(f"  questions     : {data['items']} — {data['correct']} justes ({accuracy}),"
          f" {data['justified']} justifiées")

    if data["topics"]:
        print("  sujets        :")
        for topic in data["topics"]:
            before = "—" if topic["mastery_before"] is None else f"{topic['mastery_before']:.0%}"
            after = "—" if topic["mastery_after"] is None else f"{topic['mastery_after']:.0%}"
            print(f"    - {topic['ref']} — {topic['title']}")
            print(f"      {topic['items']} questions, {lib.format_duration(topic['seconds'])},"
                  f" réussite {before} → {after}, niveau {topic['level_before']} → {topic['level_after']}")

    print("  progrès       :")
    for topic in data["promoted"]:
        print(f"    - {topic['ref']} : niveau {topic['level_before']} → {topic['level_after']}")
    for topic in data["improved"]:
        if topic in data["promoted"]:
            continue
        print(f"    - {topic['ref']} : réussite {topic['mastery_before']:.0%} → {topic['mastery_after']:.0%}")
    if data["discovered"]:
        refs = ", ".join(topic["ref"] for topic in data["discovered"])
        print(f"    - règles abordées pour la première fois : {refs}")
    if data["best_justified_run"] >= 2:
        record = " (record personnel)" if data["is_personal_best"] else ""
        print(f"    - meilleure série : {data['best_justified_run']} réponses justifiées d’affilée{record}")
    if not any((data["promoted"], data["improved"], data["discovered"])) and data["best_justified_run"] < 2:
        print("    - séance de consolidation : pas de progrès chiffré, notions retravaillées")

    plural = "règle" if data["rules_at_n3"] == 1 else "règles"
    print(f"  jalon         : {data['rules_at_n3']} {plural} au niveau examen sur 59"
          + (f" (prochain palier : {data['next_rules_milestone']})" if data["next_rules_milestone"] else ""))
    print(f"  total         : {data['total_items']} questions depuis le début"
          + (f" (prochain palier : {data['next_items_milestone']})" if data["next_items_milestone"] else ""))
    if data["day_streak"]:
        print(f"  série de jours: {data['day_streak']}"
              + (f" (prochain palier : {data['next_streak_milestone']})" if data["next_streak_milestone"] else ""))
    if data["revisit"]:
        refs = " · ".join(f"{topic['ref']} ({topic['level_after']})" for topic in data["revisit"])
        print(f"  à consolider  : {refs}")
    if data["next_focus"]:
        focus = " · ".join(f"{row['ref']} ({row['level']})" for row in data["next_focus"])
        print(f"  prochaine fois: {focus}")

    start = data["since_start"]
    print()
    print("Depuis le début")
    print(f"  séances       : {start['sessions']} (première : {start['first_session']})")
    print(f"  temps cumulé  : {lib.format_duration(start['total_seconds'])}"
          f" — {start['total_items']} questions")
    print(f"  couverture    : {start['rules_seen']}/{start['rules_total']} règles vues,"
          f" {start['rules_solid']} au niveau examen")
    if start["sections_started"]:
        print(f"  blocs entamés : {', '.join(start['sections_started'])}")
    if start["previous_accuracy"] is not None and data["accuracy"] is not None:
        print(f"  réussite      : {start['previous_accuracy']:.0%} sur les séances précédentes"
              f" → {data['accuracy']:.0%} aujourd’hui")
    if start["first_session_accuracy"] is not None and start["sessions"] > 1:
        print(f"  1re séance    : {start['first_session_accuracy']:.0%} de réussite")
    print(f"  objectif durée: {start['sessions_at_target']}/{start['sessions']} séances"
          f" à {data['target_minutes']} min ou plus")

    if prefs is not None:
        print()
        _print_active_prefs(prefs)
        if state is not None:
            gap = lib.sessions_since_feedback(state, prefs)
            if gap >= 3:
                print(f"  à demander     : {gap} séances sans retour d’Ella — lui demander ce"
                      " qu’elle voudrait changer, puis `coach.py feedback \"…\"`")

    print()
    print("# Ordre imposé du message à Ella (§6.1 de CLAUDE.md) :")
    print("#   1. le mot de motivation ci-dessus — il ouvre le message")
    print("#   2. puis les informations : durée et objectif, questions, sujets, progrès")
    print("#   3. un point fort nommé précisément, une erreur devenue acquis")
    print("#   4. jalon /59, séries, et l’objectif suivant au choix entre deux règles")
    print("# Les chiffres ne sont ni recalculés ni arrondis autrement que par le script.")
    print("#")
    print("# Journal MD (progress/journal-seances.md) — passer récap + motivation :")
    print("#   python3 scripts/coach.py session end --recap \"…\" --motivation tres")
    print("#   (ou session journal --id … si la séance est déjà close)")
    print("# Motivation : pas | peu | tres — jugement du coach, pas un calcul.")
    print("#")
    print("# Puis conserver la progression, sinon la séance sera perdue (§6.4) :")
    print("#   git add progress/ && git commit -m \"progress: séance"
          f" {data['session']}\" && git push")


def _write_journal_md(state: dict, index: dict | None = None) -> Path:
    if index is None:
        index = lib.load_index()
    path = lib.write_sessions_journal(state, index)
    return path


def _apply_journal_args(session: dict, args: argparse.Namespace) -> None:
    recap = getattr(args, "recap", None)
    motivation = getattr(args, "motivation", None)
    if recap is None and motivation is None:
        return
    lib.set_session_journal(session, recap=recap, motivation=motivation)


def _git_save_progress(message: str, push: bool = False) -> str:
    """Enregistre `progress/` dans git. Ne lève jamais : appelé depuis un hook."""

    def run(*command: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            command, cwd=lib.ROOT, capture_output=True, text=True, timeout=20, check=False
        )

    try:
        if run("git", "rev-parse", "--is-inside-work-tree").returncode != 0:
            return "hors dépôt git : progression laissée sur le disque"
        if run("git", "add", "progress").returncode != 0:
            return "git add impossible"
        if not run("git", "diff", "--cached", "--name-only").stdout.strip():
            return "aucun changement à enregistrer"
        commit = run("git", "commit", "-m", message)
        if commit.returncode != 0:
            detail = (commit.stderr or commit.stdout).strip().splitlines()
            return f"commit impossible : {detail[0] if detail else 'raison inconnue'}"
        if not push:
            return "progression enregistrée (commit local ; pousser pour la conserver ailleurs)"
        pushed = run("git", "push")
        if pushed.returncode != 0:
            return "progression commitée, mais push impossible — la pousser à la main"
        return "progression enregistrée et poussée"
    except (OSError, subprocess.SubprocessError) as exc:
        return f"enregistrement git impossible : {exc}"


def cmd_session(args: argparse.Namespace) -> int:
    state = lib.load_progress(args.progress)
    prefs = lib.load_prefs(args.prefs)
    stale_after = lib.pref(prefs, "stale_after_minutes")

    # `check` et `autoclose` servent de hooks Claude Code : pas d'index requis,
    # et silence complet quand il n'y a rien à signaler.
    if args.action == "check":
        closed = lib.autoclose_stale(state, stale_after)
        if closed is None:
            return 0
        lib.save_progress(state, args.progress)
        journal_path = _write_journal_md(state)
        print(f"[coach] Séance {closed['id']} clôturée d’office :"
              f" {closed['idle_minutes_at_close']} min d’inactivité,"
              f" {len(closed['items'])} questions, fin fixée au dernier item."
              " Livrer son récap avant de reprendre :"
              f" python3 scripts/coach.py session recap --id {closed['id']}"
              f" puis compléter le journal :"
              f" python3 scripts/coach.py session journal --id {closed['id']}"
              " --recap \"…\" --motivation peu")
        print(f"[coach] Journal MD mis à jour : {journal_path.relative_to(lib.ROOT)}")
        return 0

    if args.action == "autoclose":
        session = lib.open_session(state)
        if session is not None:
            lib.end_session(state, stale_after)
            lib.save_progress(state, args.progress)
            journal_path = _write_journal_md(state)
            print(f"[coach] Séance {session['id']} clôturée"
                  f" ({len(session['items'])} questions,"
                  f" fin {session.get('ended_by', 'auto')}).")
            print(f"[coach] Journal MD mis à jour : {journal_path.relative_to(lib.ROOT)}")
            print(f"[coach] Compléter récap/motivation :"
                  f" python3 scripts/coach.py session journal --id {session['id']}"
                  " --recap \"…\" --motivation peu")
        if args.commit:
            label = session["id"] if session is not None else "hors séance"
            print(f"[coach] {_git_save_progress(f'progress: séance {label}', push=args.push)}")
        return 0

    index = lib.load_index()

    if args.action == "start":
        # Ella n'a pas toujours dit qu'elle arrêtait : solder l'ancienne séance.
        abandoned = lib.autoclose_stale(state, stale_after)
        if abandoned is not None:
            lib.save_progress(state, args.progress)
            journal_path = _write_journal_md(state, index)
            print(f"Séance {abandoned['id']} clôturée d’office :"
                  f" inactive depuis {abandoned['idle_minutes_at_close']} min,"
                  " fin fixée à son dernier item.")
            print(f"  son récap reste disponible : python3 scripts/coach.py"
                  f" session recap --id {abandoned['id']}")
            print(f"  journal MD : {journal_path.relative_to(lib.ROOT)}"
                  f" — compléter avec session journal --id {abandoned['id']}"
                  " --recap \"…\" --motivation …")
            print()
        target = args.target if args.target is not None else lib.pref(prefs, "target_minutes")
        section = args.section
        if section is None:
            focus = lib.pref(prefs, "session_focus")
            section = None if focus == "auto" else focus
        brief = lib.opening_brief(index, state, target_minutes=target, section=section)
        session = lib.start_session(
            state, theme=args.theme, section=section, target_minutes=target
        )
        lib.save_progress(state, args.progress)
        if args.json:
            print(json.dumps(brief, ensure_ascii=False, indent=2))
            return 0

        label = f" — {session['theme']}" if session["theme"] else ""
        print(f"Séance {session['id']} ouverte{label} ({session['started_at']}).")
        print()
        _print_opening_brief(brief)
        _print_active_prefs(prefs)
        print()
        print("Exemple d’ouverture à reformuler :")
        print(f"  « C’est parti pour la séance d’aujourd’hui ! On s’encourage :"
              f" au moins {target} minutes, et plus si possible. »")
        print()
        print("Chaque item enregistré avec `coach.py record` y sera rattaché.")
        print("Où en est-on de l’objectif : python3 scripts/coach.py session status")
        print("Clôture et récap : python3 scripts/coach.py session end"
              " --recap \"…\" --motivation tres")
        return 0

    if args.action == "status":
        status = lib.session_status(state, stale_after)
        if args.json:
            print(json.dumps(status, ensure_ascii=False, indent=2))
            return 0
        target = status["target_seconds"] // 60
        print(f"Séance {status['session']} en cours"
              + (f" ({status['theme']})" if status["theme"] else ""))
        print(f"  écoulé        : {lib.format_duration(status['elapsed_seconds'])}"
              f" sur un objectif de {target} min")
        print(f"  questions     : {status['items']} — {status['correct']} justes")
        if status["target_reached"]:
            print("  objectif      : atteint — proposer de continuer si l’élan est là,"
                  " ou clôturer proprement")
        else:
            print(f"  reste         : {lib.format_duration(status['remaining_seconds'])}"
                  " avant l’objectif — encourager à tenir jusque-là")
        if status["stale"]:
            print(f"  inactive      : {status['idle_minutes']} min sans réponse"
                  f" (seuil {status['stale_after_minutes']} min) — considérer la séance"
                  " terminée : session end, puis récap et commit")
        elif status["idle_minutes"] >= 5:
            print(f"  inactive      : {status['idle_minutes']} min sans réponse — relancer,"
                  " ou clôturer si Ella a décroché")
        return 0

    if args.action == "end":
        session = lib.end_session(state, stale_after)
        if session.get("ended_by") == "auto":
            print(f"Séance close à l’heure de son dernier item :"
                  f" {session['idle_minutes_at_close']} min d’inactivité,"
                  " la durée mesurée reste donc juste.")
            print()
        _apply_journal_args(session, args)
        data = lib.session_recap(index, state, session["id"])
        lib.save_progress(state, args.progress)
        journal_path = _write_journal_md(state, index)
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            _print_recap(data, prefs, state)
            print(f"# Journal MD : {journal_path.relative_to(lib.ROOT)}")
            if not (session.get("journal") or {}).get("recap"):
                print("# Récap/motivation manquants — compléter avec :")
                print(f"#   python3 scripts/coach.py session journal --id {session['id']}"
                      " --recap \"…\" --motivation tres")
        return 0

    if args.action == "journal":
        session = lib.get_session(state, args.id)
        _apply_journal_args(session, args)
        if args.recap is None and args.motivation is None:
            raise lib.CoachError("Indiquer --recap et/ou --motivation")
        lib.save_progress(state, args.progress)
        journal_path = _write_journal_md(state, index)
        entry = session.get("journal") or {}
        if args.json:
            print(json.dumps(
                {"session": session["id"], "journal": entry,
                 "path": str(journal_path.relative_to(lib.ROOT))},
                ensure_ascii=False,
                indent=2,
            ))
            return 0
        print(f"Journal de la séance {session['id']} mis à jour.")
        if entry.get("recap"):
            print(f"  récap         : {entry['recap']}")
        if entry.get("motivation"):
            print(f"  motivation    : {lib.MOTIVATION_LABELS[entry['motivation']]}")
        print(f"  fichier       : {journal_path.relative_to(lib.ROOT)}")
        print("# Conserver : git add progress/ && git commit && git push")
        return 0

    data = lib.session_recap(index, state, args.id)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        _print_recap(data, prefs, state)
    return 0


def cmd_resume(args: argparse.Namespace) -> int:
    index = lib.load_index()
    state = lib.load_progress(args.progress)
    prefs = lib.load_prefs(args.prefs)
    data = lib.resume(index, state, prefs)
    journal_path = None
    if data["closed_automatically"]:
        lib.save_progress(state, args.progress)
        journal_path = _write_journal_md(state, index)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    print("Reprise — où Ella s’est arrêtée")
    print("# Coulisses (D30) — ne pas coller ce bloc ; en tirer le récap / la suite,"
          " puis parler à Ella sans jargon technique")

    closed = data["closed_automatically"]
    if closed:
        print(f"  séance close   : {closed['id']} — inactive depuis"
              f" {closed['idle_minutes_at_close']} min, clôturée d’office")
        print(f"                   fin fixée à son dernier item :"
              f" {lib.format_duration(closed['elapsed_seconds'])} de travail,"
              f" {closed['items']} questions")
        print(f"  à faire        : livrer son récap — python3 scripts/coach.py"
              f" session recap --id {closed['id']}")
        print(f"                   puis journal — python3 scripts/coach.py"
              f" session journal --id {closed['id']}"
              " --recap \"…\" --motivation peu")
        if journal_path is not None:
            print(f"  journal MD     : {journal_path.relative_to(lib.ROOT)}")

    running = data["open_session"]
    if running:
        print(f"  séance en cours: {running['id']}"
              + (f" ({running['theme']})" if running["theme"] else ""))
        print(f"                   {lib.format_duration(running['elapsed_seconds'])} écoulées,"
              f" {running['items']} questions, inactive depuis {running['idle_minutes']} min")
        print("  à faire        : on continue cette séance (session status pour l’objectif)")

    last = data["last_session"]
    if last and not running:
        when = {0: "aujourd’hui", 1: "hier"}.get(last["days_ago"], f"il y a {last['days_ago']} jours")
        closure = "clôturée d’office" if last["ended_by"] == "auto" else "terminée normalement"
        accuracy = "—" if last["accuracy"] is None else f"{last['accuracy']:.0%}"
        print(f"  dernière séance: {last['id']} — {when}, {closure}")
        print(f"                   {lib.format_duration(last['elapsed_seconds'])},"
              f" {last['items']} questions, {accuracy} de réussite")

    stopped = data["stopped_on"]
    bank = lib.bank_index()
    if stopped:
        score = "—" if stopped["mastery"] is None else f"{stopped['mastery']:.0%}"
        label = "dernier item   " if running else "arrêtée sur    "
        ready = stopped["rule"] in bank
        print(f"  {label}: {stopped['ref']} — {stopped['title']}")
        print(f"                   niveau {stopped['level']}, réussite {score},"
              f" {stopped['items_on_that_rule']} question(s) sur cette règle")
        print(f"  banque suite   : {'prête — démarrer tout de suite' if ready else 'absente — préparer en coulisses (D29)'}")
        if stopped["finished"]:
            print("  suite          : cette règle est acquise — passer à la suivante")
        else:
            verbe = "continuer" if running else "reprendre"
            print(f"  suite          : {verbe} {stopped['ref']} en {stopped['level']},"
                  " puis enchaîner")

    if data["focus"]:
        focus = " ou ".join(
            f"{row['ref']} — {row['title']}"
            + (" (banque prête)" if row["rule"] in bank else " (rédiger banque d’abord — D29)")
            for row in data["focus"]
        )
        print(f"  ensuite        : {focus}")

    if not last and not running:
        print("  aucune séance encore enregistrée — première séance à démarrer")

    print()
    suite_ready = bool(
        (stopped and stopped["rule"] in bank)
        or (data["focus"] and all(row["rule"] in bank for row in data["focus"]))
    )
    if running:
        print("# Poursuivre : record après chaque item, session end à la fin.")
    elif suite_ready:
        print("# Démarrage immédiat (banque déjà là) :")
        print("#   1. python3 scripts/coach.py session start --theme \"…\"")
        print("#   2. Premier message à Ella = encouragement d’ouverture (§6.0)")
        print("#   3. Puis items via coach.py items — AUCUNE phrase d’attente")
        print("# Interdit : « Juste un instant… » tant que la banque de la règle est prête.")
    else:
        print("# Démarrer : python3 scripts/coach.py session start --theme \"…\"")
        print("# Banque manquante sur la suite : préparer en coulisses avant le 1er item (D29).")
    if data["needs_commit"]:
        print("# Puis conserver la séance close : git add progress/ && git commit && git push")
    return 0


def cmd_program(args: argparse.Namespace) -> int:
    index = lib.load_index()
    state = lib.load_progress(args.progress)
    data = lib.program_view(index, state)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    print(f"Programme — {data['learner']} ({data['grade']})")
    if not data["sessions"]:
        print("  aucune séance enregistrée pour l’instant")
        return 0
    print(f"  séances       : {data['sessions']} (de {data['first_session']} à {data['last_session']})")
    print(f"  temps cumulé  : {lib.format_duration(data['total_seconds'])}"
          f" — {data['total_items']} questions")
    print(f"  objectif durée: {data['sessions_at_target']}/{data['sessions']} séances"
          f" à {data['target_minutes']} min ou plus")
    print(f"  couverture    : {data['rules_seen']}/{data['rules_total']} règles vues,"
          f" {data['rules_solid']} au niveau examen")
    print("  par bloc      :")
    for row in data["by_section"]:
        print(f"    - {row['label']:<18} {row['seen']}/{row['total']} vues,"
              f" {row['solid']} au niveau examen")
    if data["day_streak"]:
        print(f"  série de jours: {data['day_streak']}")
    focus = " · ".join(f"{row['ref']} ({row['level']})" for row in data["next_focus"])
    print(f"  à travailler  : {focus}")
    return 0


def cmd_items(args: argparse.Namespace) -> int:
    index = lib.load_index()
    prefs = lib.load_prefs(args.prefs)
    items = lib.pick_items(
        index, args.rule, level=args.level, count=args.count, seed=args.seed, prefs=prefs
    )
    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return 0

    print(f"# {len(items)} item(s) niveau {args.level} — ne pas montrer les réponses à Ella")
    values = lib.effective_prefs(prefs)
    if values["preferred_types"]:
        print(f"# Types privilégiés par Ella : {', '.join(values['preferred_types'])}")
    clash = sorted({item["type"] for item in items} & set(values["avoid_types"]))
    if clash:
        print(f"# Types évités malgré tout présents ({', '.join(clash)}) : la banque n’en"
              " contient pas assez d’autres à ce niveau")
    if values["example_topics"]:
        print(f"# Thèmes d’exemples appréciés : {', '.join(values['example_topics'])}")
    for position, item in enumerate(items, start=1):
        print()
        print(f"{position}. [{item['id']}] {item['type']} — règles {', '.join(item['rule_ids'])}")
        print(f"   énoncé     : {item['prompt']}")
        print(f"   réponse    : {item['answer']}")
        if item.get("traps"):
            print(f"   pièges     : {' ; '.join(item['traps'])}")
        print(f"   explication: {item['explanation']}")
        print(f"   {item['citation']}")
    return 0


def _format_pref(value) -> str:
    if isinstance(value, bool):
        return "oui" if value else "non"
    if isinstance(value, list):
        return ", ".join(value) if value else "—"
    return str(value)


def _print_active_prefs(prefs: dict, prefix: str = "  ") -> None:
    """Ce que le LLM doit appliquer : uniquement ce qui s'écarte du défaut."""
    custom = lib.customised(prefs)
    if not custom:
        print(f"{prefix}adaptations    : aucune (réglages par défaut)")
        return
    print(f"{prefix}adaptations    : demandées par Ella, à appliquer")
    for key, value in custom.items():
        print(f"{prefix}  - {lib.PREF_SPEC[key]['label']} : {_format_pref(value)}")


def cmd_prefs(args: argparse.Namespace) -> int:
    prefs = lib.load_prefs(args.prefs)

    if args.action == "show":
        values = lib.effective_prefs(prefs)
        if args.json:
            print(json.dumps({"values": values, "custom": lib.customised(prefs),
                              "history": prefs.get("history", [])}, ensure_ascii=False, indent=2))
            return 0
        custom = lib.customised(prefs)
        print(f"Préférences — {prefs.get('learner', 'Ella')} ({args.prefs})")
        for key, spec in lib.PREF_SPEC.items():
            mark = "*" if key in custom else " "
            print(f" {mark} {key:<18} {_format_pref(values[key]):<22} {spec['label']}")
        print("   (* = réglé par Ella ; les autres sont les valeurs par défaut)")
        print()
        print("Non négociable, quoi qu’il soit demandé :")
        for key, (rule, alternative) in lib.NON_NEGOTIABLE.items():
            print(f"  - {key} : {rule}")
            print(f"      contre-proposition : {alternative}")
        history = prefs.get("history", [])
        if history:
            print()
            print(f"Derniers retours d’Ella ({len(history)} au total) :")
            for entry in history[-3:]:
                changes = ", ".join(
                    f"{key} → {_format_pref(change['apres'])}"
                    for key, change in entry["changes"].items()
                ) or "aucun changement"
                print(f"  - {entry['at'][:10]} [{entry['status']}] « {entry['quote']} » ({changes})")
        print()
        print("Changer un réglage : python3 scripts/coach.py feedback \"…\" --set target_minutes=20")
        return 0

    if args.action == "unset":
        if not args.key:
            print("ERREUR : préciser la préférence à réinitialiser", file=sys.stderr)
            return 2
        change = lib.unset_pref(prefs, args.key)
        lib.save_prefs(prefs, args.prefs)
        print(f"{args.key} : {_format_pref(change['avant'])} → "
              f"{_format_pref(change['apres'])} (défaut rétabli)")
        return 0

    assignments = dict(pair.split("=", 1) for pair in args.set) if args.set else {}
    if not assignments:
        print("ERREUR : rien à régler. Exemple : prefs set --set tone=enjoue", file=sys.stderr)
        return 2
    changes = lib.set_prefs(prefs, assignments)
    lib.save_prefs(prefs, args.prefs)
    if not changes:
        print("Aucun changement : ces réglages étaient déjà en place.")
        return 0
    for key, change in changes.items():
        print(f"{key} : {_format_pref(change['avant'])} → {_format_pref(change['apres'])}")
    print("Rappel : le dire à Ella et appliquer dès maintenant (CLAUDE.md §8).")
    return 0


def cmd_feedback(args: argparse.Namespace) -> int:
    prefs = lib.load_prefs(args.prefs)
    state = lib.load_progress(args.progress)
    running = lib.open_session(state)
    session_id = running["id"] if running else None

    assignments: dict[str, str] = {}
    for pair in args.set or []:
        if "=" not in pair:
            print(f"ERREUR : attendu clé=valeur (reçu : {pair!r})", file=sys.stderr)
            return 2
        key, value = pair.split("=", 1)
        assignments[key.strip()] = value

    try:
        changes = lib.set_prefs(prefs, assignments) if assignments else {}
    except lib.CoachError as exc:
        # Demande contraire au contrat : refusée, mais consignée telle quelle.
        lib.record_feedback(prefs, args.quote, changes=None, status="refuse", session=session_id)
        lib.save_prefs(prefs, args.prefs)
        print(f"Demande enregistrée comme refusée : « {args.quote} »")
        print()
        print(str(exc).split("\nEnregistre")[0])
        if len(assignments) > 1:
            print()
            print("Aucun autre réglage de cette demande n’a été appliqué : rejouer la partie")
            print("acceptable dans un `feedback` séparé.")
        print()
        print("À dire à Ella : reconnaître la demande, expliquer la raison en une phrase,")
        print("puis proposer la contrepartie ci-dessus — sans transformer cela en reproche.")
        return 0

    status = "applique" if changes else "note"
    lib.record_feedback(prefs, args.quote, changes=changes, status=status, session=session_id)
    lib.save_prefs(prefs, args.prefs)

    print(f"Retour enregistré : « {args.quote} »")
    if session_id:
        print(f"  séance         : {session_id}")
    if changes:
        for key, change in changes.items():
            print(f"  {key} : {_format_pref(change['avant'])} → {_format_pref(change['apres'])}")
        print("  À faire        : confirmer à Ella ce qui change, et l’appliquer dès maintenant.")
    else:
        print("  aucun réglage modifié — retour conservé pour la suite")
        print("  À faire        : si la demande correspond à un réglage, la rejouer avec --set ;")
        print("                   sinon en tenir compte dans la façon d’animer la séance.")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    problems: list[str] = []
    notes: list[str] = []

    print("Diagnostic — Ella Coach Français")

    version = ".".join(str(part) for part in sys.version_info[:3])
    print(f"  Python            : {version} — bibliothèque standard uniquement")
    if sys.version_info < (3, 9):
        problems.append(f"Python {version} : 3.9 ou plus récent attendu")
    # Détection sans import : le coaching ne doit dépendre d'aucun paquet externe.
    if importlib.util.find_spec("fitz") is not None:
        print("  pymupdf           : présent (ré-extraction possible)")
    else:
        print("  pymupdf           : absent — sans effet, requis seulement par extract_memento.py")

    pdf = lib.ROOT / "content" / "source" / "memento_2021.pdf"
    print(f"  PDF source        : {'ok' if pdf.exists() else 'MANQUANT'}")
    if not pdf.exists():
        problems.append(f"PDF absent ({pdf.relative_to(lib.ROOT)}) — voir content/SOURCE.md")

    rules = sorted((lib.MEMENTO_DIR / "rules").glob("*.md")) if lib.MEMENTO_DIR.exists() else []
    print(f"  Règles extraites  : {len(rules)}/59")
    if len(rules) != 59:
        problems.append("Extraction incomplète — lancer : python3 scripts/extract_memento.py")

    if lib.CITATIONS_PATH.exists():
        index = lib.load_index()
        print(f"  Index citations   : ok ({len(index['rules'])} règles,"
              f" {len(index['mots_a_savoir']['entries'])} mots à savoir)")
    else:
        index = None
        print("  Index citations   : MANQUANT")
        problems.append("citations.json absent — lancer : python3 scripts/extract_memento.py")

    counts = lib.bank_index()
    covered = sorted(counts)
    total_items = sum(c["total"] for c in counts.values())
    print(f"  Banque d’items    : {len(covered)} règles, {total_items} items")
    if covered:
        print(f"    règles couvertes: {', '.join(covered)}")
        thin = [key for key, c in counts.items() if c["N3"] < 3]
        if thin:
            notes.append(f"moins de 3 items N3 pour : {', '.join(thin)}")
    else:
        problems.append(
            "Aucun item dans exercises/ — rédiger la banque avant la séance"
            " (D29 : annoncer, valider, committer — ne pas improviser)"
        )

    state = lib.load_progress(args.progress)
    sessions = [s for s in state.get("sessions", []) if s.get("items")]
    running = lib.open_session(state)
    print(f"  Progression       : {args.progress}"
          f" — {len(sessions)} séance(s), {len(state.get('rules', {}))} règle(s) suivie(s)")
    if running:
        idle = round(lib.idle_minutes(running) or 0)
        stale = idle >= lib.pref(lib.load_prefs(args.prefs), "stale_after_minutes")
        if stale:
            notes.append(f"séance {running['id']} ouverte et inactive depuis {idle} min —"
                         " `coach.py resume` la clôturera d’office")
        else:
            notes.append(f"séance {running['id']} en cours ({idle} min d’inactivité)")

    prefs = lib.load_prefs(args.prefs)
    custom = lib.customised(prefs)
    history = prefs.get("history", [])
    print(f"  Préférences       : {len(custom)} réglage(s) demandé(s) par Ella,"
          f" {len(history)} retour(s) enregistré(s)")
    if custom:
        print(f"    actives         : "
              + " ; ".join(f"{key} = {_format_pref(value)}" for key, value in custom.items()))
    gap = lib.sessions_since_feedback(state, prefs)
    if sessions and gap >= 3:
        notes.append(f"{gap} séances sans retour d’Ella — lui demander ce qu’elle voudrait changer")

    try:
        args.progress.parent.mkdir(parents=True, exist_ok=True)
        probe = args.progress.parent / ".write-probe"
        probe.write_text("", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        problems.append(f"Dossier de progression non inscriptible : {exc}")

    for note in notes:
        print(f"  À noter           : {note}")

    if problems:
        print()
        print(f"ÉCHEC : {len(problems)} point(s) à régler")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    print()
    print("Prêt. Séance de 30 min, dans l’ordre :")
    print("  python3 scripts/coach.py resume                                       # où en est-on ?")
    print("  python3 scripts/coach.py session start --theme \"homophones\" --section homophones")
    print("  python3 scripts/coach.py plan --items 14 --rules 4 --section homophones --covered")
    if covered:
        print(f"  python3 scripts/coach.py items {int(covered[0])} --level N3 --count 4")
    print("  python3 scripts/coach.py record <règle> [--incorrect] [--justified]   # après chaque item")
    print("  python3 scripts/coach.py session status                               # à mi-séance")
    print("  python3 scripts/coach.py session end --recap \"…\" --motivation tres  # récap + journal MD")
    print("  python3 scripts/coach.py session journal --id … --recap \"…\" --motivation peu")
    return 0


def cmd_words(args: argparse.Namespace) -> int:
    index = lib.load_index()
    prefs = lib.load_prefs(args.prefs)
    count = args.count if args.count is not None else lib.pref(prefs, "dictation_words")
    words = lib.sample_words(index, count, args.seed, args.page)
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
    parser.add_argument(
        "--prefs",
        type=Path,
        default=lib.PREFS_PATH,
        help="Fichier de préférences (défaut : progress/preferences.json)",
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
    p_plan.add_argument("--items", type=int, help="Défaut : préférence items_per_session")
    p_plan.add_argument("--rules", type=int, default=2)
    p_plan.add_argument("--section", choices=lib.SECTIONS)
    p_plan.add_argument(
        "--covered",
        action="store_true",
        help="Ne proposer que des règles ayant des items dans exercises/",
    )
    p_plan.set_defaults(func=cmd_plan)

    p_record = sub.add_parser("record", help="Enregistrer un item et calculer le niveau suivant")
    p_record.add_argument("rule")
    p_record.add_argument(
        "--level",
        choices=lib.LEVELS,
        help="Niveau réel de l’item (défaut : le niveau visé pour la règle)",
    )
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

    p_session = sub.add_parser(
        "session",
        help="Journal de séance : start / status / end / journal / recap / check / autoclose",
    )
    p_session.add_argument(
        "action",
        choices=("start", "status", "end", "journal", "recap", "check", "autoclose"),
    )
    p_session.add_argument(
        "--commit",
        action="store_true",
        help="autoclose : enregistrer progress/ dans git",
    )
    p_session.add_argument(
        "--push", action="store_true", help="autoclose --commit : pousser aussi"
    )
    p_session.add_argument("--theme", help="Thème annoncé à Ella (séance start)")
    p_session.add_argument("--section", choices=lib.SECTIONS)
    p_session.add_argument(
        "--target",
        type=int,
        help="Objectif de durée en minutes (défaut : préférence target_minutes)",
    )
    p_session.add_argument(
        "--id",
        help="Identifiant de séance (recap / journal ; défaut : la dernière)",
    )
    p_session.add_argument(
        "--recap",
        help="Résumé textuel de la séance (end / journal) — écrit dans journal-seances.md",
    )
    p_session.add_argument(
        "--motivation",
        help="Jugement du coach : pas | peu | tres (end / journal)",
    )
    p_session.add_argument("--json", action="store_true")
    p_session.set_defaults(func=cmd_session)

    p_resume = sub.add_parser(
        "resume", help="Où Ella s’est arrêtée ; clôt d’office une séance abandonnée"
    )
    p_resume.add_argument("--json", action="store_true")
    p_resume.set_defaults(func=cmd_resume)

    p_program = sub.add_parser("program", help="Vue longitudinale : couverture des 59 règles")
    p_program.add_argument("--json", action="store_true")
    p_program.set_defaults(func=cmd_program)

    p_items = sub.add_parser("items", help="Tirer des items de la banque exercises/")
    p_items.add_argument("rule")
    p_items.add_argument("--level", choices=lib.LEVELS, default=lib.DEFAULT_LEVEL)
    p_items.add_argument("--count", type=int, default=4)
    p_items.add_argument("--seed", type=int, help="Graine pour varier le tirage (ex. date)")
    p_items.add_argument("--json", action="store_true")
    p_items.set_defaults(func=cmd_items)

    p_doctor = sub.add_parser("doctor", help="Vérifier l’installation et afficher les 1res commandes")
    p_doctor.set_defaults(func=cmd_doctor)

    p_prefs = sub.add_parser("prefs", help="Préférences d’Ella : show / set / unset")
    p_prefs.add_argument("action", choices=("show", "set", "unset"))
    p_prefs.add_argument("key", nargs="?", help="Préférence à réinitialiser (unset)")
    p_prefs.add_argument("--set", action="append", metavar="CLÉ=VALEUR")
    p_prefs.add_argument("--json", action="store_true")
    p_prefs.set_defaults(func=cmd_prefs)

    p_feedback = sub.add_parser(
        "feedback", help="Enregistrer un retour d’Ella, et le réglage qui en découle"
    )
    p_feedback.add_argument("quote", help="Ce qu’Ella a dit, mot pour mot")
    p_feedback.add_argument("--set", action="append", metavar="CLÉ=VALEUR")
    p_feedback.set_defaults(func=cmd_feedback)

    p_words = sub.add_parser("words", help="Tirage reproductible de mots à savoir (dictée)")
    p_words.add_argument("--count", type=int, help="Défaut : préférence dictation_words")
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
