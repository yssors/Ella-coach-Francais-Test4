#!/usr/bin/env python3
"""Rejoue les deux séances NotebookLM d’Ella (29 et 30 juillet 2026) dans le suivi.

Source : sessions/notebooklm/2026-07-29_30-diagnostic-fonctions-natures.md

Le transcript est de la prose : les items ci-dessous en ont été extraits à la
main, un par question effectivement posée à Ella, avec sa réponse. Chaque item
porte le numéro de règle du mémento auquel il se rattache et son niveau réel.

Deux partis pris, explicités parce qu’ils changent le suivi :

1. **Tous les items sont en N1.** Restitution d’une définition ou identification
   dans une phrase courte, sans piège ni règle combinée : c’est le niveau
   « consolidation », très en dessous du niveau examen attendu en 11e — ce que
   Ella a elle-même exprimé (« beaucoup trop simples »). Les enregistrer en N1
   évite de créditer une maîtrise au niveau examen qui n’a pas été démontrée.
2. **Les questions sur les classes de mots ne sont pas des items.** Nature d’un
   mot (nom, adjectif, déterminant, préposition, verbe) : le mémento ne traite
   pas cette notion, et rien ne s’enseigne hors mémento. Elles sont comptées
   dans la note de séance, pas dans la progression.

Idempotent : refuse de réimporter une séance déjà présente.

    python3 scripts/import_notebooklm.py [--progress …] [--prefs …] [--force]
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone

import coach_lib as lib

SOURCE = "sessions/notebooklm/2026-07-29_30-diagnostic-fonctions-natures.md"

# (règle, juste, justifié, niveau, ce qui a été demandé)
SESSION_1_ITEMS = [
    ("01", True, True, "N1", "Quelle question pose-t-on pour trouver le sujet ?"),
    ("01", True, True, "N1", "Par quels pronoms remplacer le sujet ?"),
    ("01", True, True, "N1", "Sujet de « Le petit chat noir dort sur le canapé »"),
    ("01", True, True, "N1", "Quelle question pose-t-on pour trouver le CVD ?"),
    ("01", True, True, "N1", "Par quels pronoms remplacer le CVD ?"),
    ("01", True, True, "N1", "Quelles questions pose-t-on pour trouver le CVI ?"),
    ("01", True, True, "N1", "Par quels pronoms remplacer le CVI ?"),
    ("01", True, True, "N1", "Sujet, CVD et CVI de « Le magicien donne un lapin à son assistant »"),
    ("01", True, True, "N1", "Remplacer le CVD par un pronom dans cette phrase"),
    ("01", True, True, "N1", "Remplacer le CVI par un pronom dans cette phrase"),
]

SESSION_2_ITEMS = [
    # « j’en est fini » → « j’en ai fini » : identifier le verbe être « est »
    # par le test de remplacement (mémento, règle 35).
    ("35", True, True, "N1", "« ai » ou « est » dans « j’en ai fini » ?"),
    ("01", True, True, "N1", "Différence entre la nature et la fonction d’un mot"),
    ("01", True, True, "N1", "Fonction du groupe « Le petit chat noir »"),
    ("01", True, True, "N1", "Nature et fonction de « vent » dans « Le vent souffle fort »"),
]

SESSIONS = [
    {
        "id": "2026-07-29-1",
        "theme": "diagnostic — sujet, CVD, CVI",
        "section": "regles-generales",
        "start": datetime(2026, 7, 29, 17, 0, tzinfo=timezone.utc),
        "gap_minutes": 2.5,
        "items": SESSION_1_ITEMS,
        "ended_by": "manuel",  # « j’en ai fini pour aujourd’hui »
        "note": (
            "Séance NotebookLM. Diagnostic des fonctions : 10 questions, aucune erreur. "
            "Items de niveau N1 (restitution et identification simple). La séance s’arrête "
            "sur la question « nature vs fonction », restée sans réponse."
        ),
    },
    {
        "id": "2026-07-30-1",
        "theme": "classes de mots et fonctions",
        "section": "regles-generales",
        "start": datetime(2026, 7, 30, 17, 0, tzinfo=timezone.utc),
        "gap_minutes": 2.5,
        "items": SESSION_2_ITEMS,
        # Le transcript s’arrête sur « quelle est la nature de "souffle" ? » :
        # Ella n’a pas répondu et la séance n’a jamais été clôturée.
        "ended_by": "auto",
        "note": (
            "Séance NotebookLM. Reprise de « j’en ai fini », puis 7 questions sur les classes "
            "de mots (nom, adjectif, déterminant, verbe, préposition) : hors périmètre du "
            "mémento, donc non comptées dans la progression. Séance interrompue sans clôture "
            "sur une question restée sans réponse."
        ),
    },
]

FEEDBACK = {
    "quote": "Ces exercices sont beaucoup trop simples.",
    "session": "2026-07-30-1",
    "at": datetime(2026, 7, 30, 17, 30, tzinfo=timezone.utc),
    "status": "note",
}


def _build_session(spec: dict) -> tuple[dict, list[tuple]]:
    session = {
        "id": spec["id"],
        "theme": spec["theme"],
        "section": spec["section"],
        "started_at": spec["start"].isoformat(timespec="seconds"),
        "ended_at": None,
        "target_minutes": lib.DEFAULT_TARGET_MINUTES,
        "items": [],
        "source": "notebooklm",
        "source_file": SOURCE,
        "note": spec["note"],
    }
    return session, spec["items"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Importe les séances NotebookLM d’Ella.")
    parser.add_argument("--progress", type=lib.Path, default=lib.PROGRESS_PATH)
    parser.add_argument("--prefs", type=lib.Path, default=lib.PREFS_PATH)
    parser.add_argument("--force", action="store_true", help="Réimporter malgré un doublon")
    args = parser.parse_args(argv)

    state = lib.load_progress(args.progress)
    known = {session["id"] for session in state.get("sessions", [])}
    already = [spec["id"] for spec in SESSIONS if spec["id"] in known]
    if already and not args.force:
        print(f"Déjà importé : {', '.join(already)}. Utiliser --force pour recommencer.")
        return 1

    for spec in SESSIONS:
        session, items = _build_session(spec)
        state.setdefault("sessions", []).append(session)

        last = spec["start"]
        for position, (rule, correct, justified, level, _label) in enumerate(items, start=1):
            lib.record_attempt(state, rule, correct, justified, item_level=level)
            last = spec["start"] + timedelta(minutes=spec["gap_minutes"] * position)
            entry = session["items"][-1]
            entry["at"] = last.isoformat(timespec="seconds")

        session["ended_at"] = last.isoformat(timespec="seconds")
        session["ended_by"] = spec["ended_by"]
        if spec["ended_by"] == "auto":
            session["idle_minutes_at_close"] = None  # interruption, durée inconnue

        # Les horodatages sont réécrits après coup : réaligner `last_seen`.
        for rule, *_rest in items:
            state["rules"][lib.rule_key(rule)]["last_seen"] = session["ended_at"]

        print(f"{session['id']} — {len(session['items'])} items, "
              f"fin {session['ended_by']} à {session['ended_at']}")

    lib.save_progress(state, args.progress)

    prefs = lib.load_prefs(args.prefs)
    entry = lib.record_feedback(
        prefs, FEEDBACK["quote"], changes={}, status=FEEDBACK["status"],
        session=FEEDBACK["session"],
    )
    entry["at"] = FEEDBACK["at"].isoformat(timespec="seconds")
    entry["source"] = "notebooklm"
    lib.save_prefs(prefs, args.prefs)
    print(f"Retour d’Ella enregistré : « {FEEDBACK['quote'] }» (statut {FEEDBACK['status']})")

    print()
    print("Vérifier le résultat :")
    print("  python3 scripts/coach.py program")
    print("  python3 scripts/coach.py session recap --id 2026-07-30-1")
    print("  python3 scripts/coach.py resume")
    return 0


if __name__ == "__main__":
    sys.exit(main())
