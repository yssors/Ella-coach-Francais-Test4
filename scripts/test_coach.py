#!/usr/bin/env python3
"""Tests de la logique déterministe du coach.

    python3 scripts/test_coach.py
"""

from __future__ import annotations

import ast
import json
import shlex
import sys
import unittest
from pathlib import Path

import coach_lib as lib

SCRIPTS = Path(__file__).resolve().parent
# Modules utilisés pendant une séance : ils doivent tourner sans rien installer.
SESSION_MODULES = ("coach.py", "coach_lib.py", "validate_content.py", "test_coach.py")


class HookTests(unittest.TestCase):
    """Les hooks Claude Code doivent appeler des commandes qui existent."""

    SETTINGS = lib.ROOT / ".claude" / "settings.json"

    def setUp(self) -> None:
        if not self.SETTINGS.exists():
            self.skipTest("pas de .claude/settings.json")
        self.config = json.loads(self.SETTINGS.read_text(encoding="utf-8"))

    def _commands(self) -> list[list[str]]:
        found: list[list[str]] = []
        for entries in self.config.get("hooks", {}).values():
            for entry in entries:
                for hook in entry.get("hooks", []):
                    command = shlex.split(hook["command"].replace("${CLAUDE_PROJECT_DIR}", "."))
                    self.assertEqual(command[0], "python3", command)
                    self.assertTrue(command[1].endswith("scripts/coach.py"), command)
                    found.append(command[2:])
        return found

    def test_every_hook_maps_to_a_real_subcommand(self) -> None:
        import coach

        parser = coach.build_parser()
        commands = self._commands()
        self.assertTrue(commands, "aucun hook configuré")
        for arguments in commands:
            with self.subTest(arguments=arguments):
                parsed = parser.parse_args(arguments)
                self.assertTrue(callable(parsed.func))

    def test_session_lifecycle_is_covered(self) -> None:
        events = set(self.config.get("hooks", {}))
        self.assertLessEqual({"SessionStart", "SessionEnd", "UserPromptSubmit"}, events)

    def test_session_end_saves_progress_and_has_room_to_run(self) -> None:
        for entry in self.config["hooks"]["SessionEnd"]:
            for hook in entry["hooks"]:
                self.assertIn("--commit", hook["command"])
                # Le budget par défaut de SessionEnd est de 1,5 s : trop court pour git.
                self.assertGreaterEqual(hook.get("timeout", 0), 10)


class RuntimeTests(unittest.TestCase):
    """Le coaching doit démarrer sans installation (docs/SPEC.md §6, D20)."""

    def _imported_roots(self, name: str) -> set[str]:
        tree = ast.parse((SCRIPTS / name).read_text(encoding="utf-8"))
        roots: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                roots.add(node.module.split(".")[0])
        return roots

    def test_session_modules_use_only_the_standard_library(self) -> None:
        local = {path.stem for path in SCRIPTS.glob("*.py")}
        allowed = set(sys.stdlib_module_names) | local
        for name in SESSION_MODULES:
            extra = self._imported_roots(name) - allowed
            self.assertEqual(extra, set(), f"{name} importe hors stdlib : {extra}")

    def test_only_the_extractor_depends_on_pymupdf(self) -> None:
        self.assertIn("fitz", self._imported_roots("extract_memento.py"))
        for name in SESSION_MODULES:
            self.assertNotIn("fitz", self._imported_roots(name), name)

    def test_extracted_content_is_versioned(self) -> None:
        self.assertTrue(lib.CITATIONS_PATH.exists(), "citations.json doit être dans le dépôt")
        self.assertEqual(len(list((lib.MEMENTO_DIR / "rules").glob("*.md"))), 59)


class CitationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = lib.load_index()

    def test_rule_key_normalisation(self) -> None:
        self.assertEqual(lib.rule_key(7), "07")
        self.assertEqual(lib.rule_key("Règle 39"), "39")
        with self.assertRaises(lib.CoachError):
            lib.rule_key(99)

    def test_citation_is_verbatim_and_verifiable(self) -> None:
        for rule_id in range(1, 60):
            rule = lib.get_rule(self.index, rule_id)
            quote, pages = lib.first_citation(rule)
            citation = lib.format_citation(quote, rule["ref"], pages)
            problems, found = lib.verify_text(self.index, citation)
            self.assertEqual(found, 1, citation)
            self.assertEqual(problems, [], citation)

    def test_cited_page_is_the_passage_page_not_the_first(self) -> None:
        rule = lib.get_rule(self.index, 7)
        self.assertEqual(rule["pages"], [11, 12])
        quote, pages = lib.find_citations(rule, "verbe pronominal par construction")[0]
        self.assertEqual(pages, [12], quote)

    def test_missing_quote_is_refused(self) -> None:
        rule = lib.get_rule(self.index, 34)
        with self.assertRaises(lib.CoachError):
            lib.find_citations(rule, "cette règle n’existe pas dans le mémento")

    def test_verify_rejects_invented_quote(self) -> None:
        citation = lib.format_citation("leur est toujours invariable", "Règle 39", [29])
        problems, _ = lib.verify_text(self.index, citation)
        self.assertTrue(problems)

    def test_verify_rejects_wrong_page(self) -> None:
        rule = lib.get_rule(self.index, 39)
        quote, _ = lib.first_citation(rule)
        problems, _ = lib.verify_text(self.index, lib.format_citation(quote, "Règle 39", [28]))
        self.assertTrue(any("Page erronée" in p for p in problems))

    def test_verify_ignores_fenced_templates(self) -> None:
        text = "```\n> « gabarit » — Mémento CO Veveyse (juin 2021), Règle 1, p. 5\n```\n"
        problems, found = lib.verify_text(self.index, text)
        self.assertEqual((problems, found), ([], 0))

    def test_words_sample_is_reproducible(self) -> None:
        first = lib.sample_words(self.index, 8, seed=20260801)
        second = lib.sample_words(self.index, 8, seed=20260801)
        self.assertEqual(first, second)
        self.assertNotEqual(first, lib.sample_words(self.index, 8, seed=20260802))


class PreferenceTests(unittest.TestCase):
    """Ella doit pouvoir faire évoluer le système, dans des limites explicites."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.index = lib.load_index()

    def setUp(self) -> None:
        self.prefs = lib.blank_prefs()

    def test_defaults_apply_when_nothing_was_asked(self) -> None:
        values = lib.effective_prefs(self.prefs)
        self.assertEqual(values["target_minutes"], lib.DEFAULT_TARGET_MINUTES)
        self.assertEqual(values["tone"], "complice")
        self.assertEqual(lib.customised(self.prefs), {})

    def test_a_request_changes_the_setting_durably(self) -> None:
        changes = lib.set_prefs(self.prefs, {"target_minutes": "20"})
        self.assertEqual(changes["target_minutes"], {"avant": 30, "apres": 20})
        self.assertEqual(lib.pref(self.prefs, "target_minutes"), 20)
        self.assertEqual(lib.customised(self.prefs), {"target_minutes": 20})

    def test_values_are_validated(self) -> None:
        for key, raw in (
            ("target_minutes", "200"),
            ("target_minutes", "vite"),
            ("tone", "sarcastique"),
            ("emoji", "peut-être"),
            ("preferred_types", "chanter"),
        ):
            with self.assertRaises(lib.CoachError, msg=f"{key}={raw}"):
                lib.parse_pref_value(key, raw)

    def test_contract_breaking_requests_are_refused_with_an_alternative(self) -> None:
        for key in lib.NON_NEGOTIABLE:
            with self.assertRaises(lib.CoachError) as caught:
                lib.parse_pref_value(key, "non")
            message = str(caught.exception)
            self.assertIn("Non négociable", message)
            self.assertIn("Contre-proposition", message)

    def test_refused_request_leaves_every_setting_untouched(self) -> None:
        with self.assertRaises(lib.CoachError):
            lib.set_prefs(self.prefs, {"citation": "non", "target_minutes": "20"})
        self.assertEqual(lib.customised(self.prefs), {})

    def test_feedback_is_logged_verbatim(self) -> None:
        changes = lib.set_prefs(self.prefs, {"tone": "enjoue"})
        entry = lib.record_feedback(
            self.prefs, "  j’aimerais que ce soit plus rigolo  ", changes, session="2026-08-01-1"
        )
        self.assertEqual(entry["quote"], "j’aimerais que ce soit plus rigolo")
        self.assertEqual(entry["status"], "applique")
        self.assertEqual(entry["session"], "2026-08-01-1")
        self.assertEqual(self.prefs["history"][-1]["changes"], changes)
        with self.assertRaises(lib.CoachError):
            lib.record_feedback(self.prefs, "   ")

    def test_unset_restores_the_default(self) -> None:
        lib.set_prefs(self.prefs, {"items_per_session": "8"})
        change = lib.unset_pref(self.prefs, "items_per_session")
        self.assertEqual(change["apres"], lib.PREF_SPEC["items_per_session"]["default"])
        self.assertEqual(lib.customised(self.prefs), {})
        with self.assertRaises(lib.CoachError):
            lib.unset_pref(self.prefs, "items_per_session")

    def test_preferred_types_come_first_in_the_draw(self) -> None:
        lib.set_prefs(self.prefs, {"preferred_types": "expliquer"})
        items = lib.pick_items(self.index, "37", count=2, prefs=self.prefs)
        self.assertEqual(items[0]["type"], "expliquer")

    def test_avoided_types_are_dropped_when_enough_items_remain(self) -> None:
        lib.set_prefs(self.prefs, {"avoid_types": "expliquer"})
        items = lib.pick_items(self.index, "37", count=3, prefs=self.prefs)
        self.assertNotIn("expliquer", {item["type"] for item in items})

    def test_avoided_types_are_kept_when_the_bank_is_too_thin(self) -> None:
        lib.set_prefs(self.prefs, {"avoid_types": "corriger,expliquer,transformer,completer"})
        items = lib.pick_items(self.index, "37", count=4, prefs=self.prefs)
        self.assertEqual(len(items), 4)  # mieux vaut la séance que la préférence

    def test_feedback_is_solicited_after_three_silent_sessions(self) -> None:
        state = lib.blank_state()
        for _ in range(3):
            lib.start_session(state)
            lib.record_attempt(state, "39", True, True)
            lib.end_session(state)
        self.assertEqual(lib.sessions_since_feedback(state, self.prefs), 3)
        lib.record_feedback(self.prefs, "tout va bien", status="note")
        self.assertEqual(lib.sessions_since_feedback(state, self.prefs), 0)


class BankTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = lib.load_index()

    def test_every_item_carries_a_verifiable_citation(self) -> None:
        for key in lib.bank_index():
            bank = lib.load_bank(key)
            for item in bank["items"]:
                rule = lib.get_rule(self.index, item["cite"]["rule"])
                quote, pages = lib.find_citations(rule, item["cite"]["contains"], limit=1)[0]
                citation = lib.format_citation(quote, rule["ref"], pages)
                problems, found = lib.verify_text(self.index, citation)
                self.assertEqual((problems, found), ([], 1), f"{item['id']} : {citation}")

    def test_bank_has_at_least_three_exam_items_per_rule(self) -> None:
        counts = lib.bank_index()
        self.assertTrue(counts)
        for key, per_level in counts.items():
            self.assertGreaterEqual(per_level["N3"], 3, f"règle {key}")

    def test_pick_items_respects_level_and_count(self) -> None:
        items = lib.pick_items(self.index, "39", level="N3", count=3)
        self.assertEqual(len(items), 3)
        self.assertTrue(all(item["level"] == "N3" for item in items))
        self.assertTrue(all(item["citation"].startswith("> «") for item in items))

    def test_pick_items_is_reproducible_with_a_seed(self) -> None:
        first = lib.pick_items(self.index, "38", count=2, seed=7)
        second = lib.pick_items(self.index, "38", count=2, seed=7)
        self.assertEqual([i["id"] for i in first], [i["id"] for i in second])

    def test_pick_items_refuses_impossible_requests(self) -> None:
        with self.assertRaises(lib.CoachError):
            lib.pick_items(self.index, "39", count=99)
        with self.assertRaises(lib.CoachError):
            lib.pick_items(self.index, "39", level="N4")
        with self.assertRaises(lib.CoachError):
            lib.load_bank("59")  # règle non couverte par la banque

    def test_plan_can_be_restricted_to_covered_rules(self) -> None:
        covered = set(lib.bank_index())
        rows = lib.next_rules(self.index, lib.blank_state(), count=4, covered_only=True)
        self.assertTrue(rows)
        self.assertTrue({row["rule"] for row in rows} <= covered)

    def test_cli_plan_ready_bank_does_not_trigger_rewrite(self) -> None:
        import subprocess

        out = subprocess.check_output(
            [
                sys.executable,
                str(SCRIPTS / "coach.py"),
                "plan",
                "--items",
                "14",
                "--rules",
                "3",
                "--covered",
            ],
            text=True,
            cwd=lib.ROOT,
        )
        self.assertIn("banque     : prête", out)
        self.assertNotIn("à rédiger dans exercises/ avant de poser", out)
        self.assertNotIn("Banque manquante pour", out)
        self.assertIn("démarrer", out.lower())

    def test_cli_resume_signals_immediate_start_when_bank_ready(self) -> None:
        import subprocess

        out = subprocess.check_output(
            [sys.executable, str(SCRIPTS / "coach.py"), "resume"],
            text=True,
            cwd=lib.ROOT,
        )
        self.assertIn("banque suite   : prête", out)
        self.assertIn("Démarrage immédiat", out)
        self.assertIn("AUCUNE phrase d’attente", out)


class VerifyFormattingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = lib.load_index()

    def test_nested_blockquote_is_accepted(self) -> None:
        rule = lib.get_rule(self.index, 39)
        quote, pages = lib.first_citation(rule)
        nested = "> > " + lib.format_citation(quote, rule["ref"], pages)[2:]
        problems, found = lib.verify_text(self.index, nested)
        self.assertEqual((problems, found), ([], 1))

    def test_inline_code_template_is_not_a_citation(self) -> None:
        text = "Format : `> « … » — Mémento CO Veveyse (juin 2021), Règle 39, p. 29`\n"
        problems, found = lib.verify_text(self.index, text)
        self.assertEqual((problems, found), ([], 0))

    def test_prose_quoting_an_exercise_is_not_a_citation(self) -> None:
        text = "> Corrige : « Je leurs ai rendu les livres qu’ils m’avaient prêté. »\n"
        problems, found = lib.verify_text(self.index, text)
        self.assertEqual((problems, found), ([], 0))


class ProgressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = lib.load_index()

    def setUp(self) -> None:
        self.state = lib.blank_state()

    def record(self, correct: bool, justified: bool = False, rule: str = "39") -> dict:
        return lib.record_attempt(self.state, rule, correct, justified)

    def test_starts_at_exam_level(self) -> None:
        self.assertEqual(self.record(correct=True, justified=True)["level"], "N3")

    def test_two_errors_drop_to_n2_three_to_n1(self) -> None:
        self.assertEqual(self.record(correct=False)["level"], "N3")
        self.assertEqual(self.record(correct=False)["level"], "N2")
        self.assertEqual(self.record(correct=False)["level"], "N1")

    def test_two_justified_successes_climb_one_level(self) -> None:
        for _ in range(3):
            self.record(correct=False)
        self.record(correct=True, justified=True)
        self.assertEqual(self.record(correct=True, justified=True)["level"], "N2")
        self.record(correct=True, justified=True)
        self.assertEqual(self.record(correct=True, justified=True)["level"], "N3")

    def test_unjustified_success_does_not_promote(self) -> None:
        for _ in range(3):
            self.record(correct=False)
        for _ in range(4):
            result = self.record(correct=True, justified=False)
        self.assertEqual(result["level"], "N1")
        self.assertIn("non justifiée", result["directive"])

    def test_level_never_exceeds_n3(self) -> None:
        for _ in range(6):
            result = self.record(correct=True, justified=True)
        self.assertEqual(result["level"], "N3")

    def test_easy_items_never_prove_exam_level(self) -> None:
        for _ in range(6):
            result = lib.record_attempt(self.state, "01", True, True, item_level="N1")
        st = result["stats"]
        self.assertEqual(st["by_level"]["N1"], {"attempts": 6, "correct": 6})
        self.assertEqual(st["by_level"]["N3"], {"attempts": 0, "correct": 0})
        self.assertEqual(lib.mastery(st), 1.0)
        self.assertFalse(lib.is_solid(st), "6 items N1 réussis ne valent pas le niveau examen")
        self.assertIn("ne prouve rien", result["directive"])
        report = lib.report(self.index, self.state)
        self.assertEqual(report["solid"], [])
        self.assertEqual([row["rule"] for row in report["weakest"]], ["01"])

    def test_easy_items_do_not_promote_a_lowered_rule(self) -> None:
        for _ in range(3):
            self.record(correct=False)  # descend en N1
        self.assertEqual(self.state["rules"]["39"]["level"], "N1")
        # Réussir en N1 quand la règle est visée en N1 fait bien remonter.
        lib.record_attempt(self.state, "39", True, True, item_level="N1")
        result = lib.record_attempt(self.state, "39", True, True, item_level="N1")
        self.assertEqual(result["level"], "N2")
        # Mais une fois en N2, des items N1 ne comptent plus.
        for _ in range(4):
            result = lib.record_attempt(self.state, "39", True, True, item_level="N1")
        self.assertEqual(result["level"], "N2")

    def test_solid_requires_three_exam_items_at_eighty_percent(self) -> None:
        for _ in range(2):
            result = lib.record_attempt(self.state, "39", True, True, item_level="N3")
        self.assertFalse(lib.is_solid(result["stats"]), "2 items N3 : pas encore concluant")
        result = lib.record_attempt(self.state, "39", True, True, item_level="N3")
        self.assertTrue(lib.is_solid(result["stats"]))
        result = lib.record_attempt(self.state, "39", False, False, item_level="N3")
        self.assertEqual(lib.mastery_at(result["stats"], "N3"), 0.75)
        self.assertFalse(lib.is_solid(result["stats"]))

    def test_unknown_item_level_is_refused(self) -> None:
        with self.assertRaises(lib.CoachError):
            lib.record_attempt(self.state, "39", True, True, item_level="N9")

    def test_weak_rules_come_first(self) -> None:
        self.record(correct=False, rule="39")
        self.record(correct=False, rule="39")
        rows = lib.next_rules(self.index, self.state, count=1, section="homophones")
        self.assertEqual(rows[0]["rule"], "39")

    def test_report_counts_attempts(self) -> None:
        self.record(correct=True, justified=True)
        self.record(correct=False)
        data = lib.report(self.index, self.state)
        self.assertEqual((data["attempts"], data["correct"]), (2, 1))
        self.assertAlmostEqual(data["accuracy"], 0.5)


class SessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = lib.load_index()

    def setUp(self) -> None:
        self.state = lib.blank_state()

    def test_items_attach_to_the_open_session(self) -> None:
        session = lib.start_session(self.state, theme="homophones", section="homophones")
        lib.record_attempt(self.state, "39", True, True)
        lib.record_attempt(self.state, "39", False, False)
        self.assertEqual(len(session["items"]), 2)
        self.assertEqual(session["items"][0]["rule"], "39")

    def test_no_second_session_while_one_is_open(self) -> None:
        lib.start_session(self.state)
        with self.assertRaises(lib.CoachError):
            lib.start_session(self.state)

    def test_end_requires_an_open_session(self) -> None:
        with self.assertRaises(lib.CoachError):
            lib.end_session(self.state)

    def test_recap_counts_questions_topics_and_progress(self) -> None:
        lib.start_session(self.state, theme="homophones")
        for _ in range(3):
            lib.record_attempt(self.state, "39", True, True)
        lib.record_attempt(self.state, "36", False, False)
        lib.end_session(self.state)

        recap = lib.session_recap(self.index, self.state)
        self.assertEqual(recap["items"], 4)
        self.assertEqual(recap["correct"], 3)
        self.assertEqual([t["rule"] for t in recap["topics"]], ["36", "39"])
        self.assertEqual(recap["best_justified_run"], 3)
        self.assertEqual({t["rule"] for t in recap["discovered"]}, {"36", "39"})
        self.assertIn("36", {t["rule"] for t in recap["revisit"]})

    def test_recap_shows_mastery_delta_on_a_second_session(self) -> None:
        lib.start_session(self.state)
        lib.record_attempt(self.state, "39", False, False)
        lib.record_attempt(self.state, "39", True, True)
        lib.end_session(self.state)

        lib.start_session(self.state)
        lib.record_attempt(self.state, "39", True, True)
        lib.record_attempt(self.state, "39", True, True)
        lib.end_session(self.state)

        topic = lib.session_recap(self.index, self.state)["topics"][0]
        self.assertAlmostEqual(topic["mastery_before"], 0.5)
        self.assertAlmostEqual(topic["mastery_after"], 0.75)
        self.assertIn("39", {t["rule"] for t in lib.session_recap(self.index, self.state)["improved"]})

    def test_time_attribution_ignores_long_pauses(self) -> None:
        lib.start_session(self.state)
        session = lib.open_session(self.state)
        session["started_at"] = "2026-08-01T10:00:00+00:00"
        session["items"] = [
            {"rule": "39", "correct": True, "justified": True, "at": "2026-08-01T10:02:00+00:00",
             "level_before": "N3", "level_after": "N3"},
            # 40 min later: a pause, capped at MAX_ITEM_GAP_S.
            {"rule": "39", "correct": True, "justified": True, "at": "2026-08-01T10:42:00+00:00",
             "level_before": "N3", "level_after": "N3"},
        ]
        per_rule, active = lib._item_seconds(session)
        self.assertEqual(per_rule["39"], 120 + lib.MAX_ITEM_GAP_S)
        self.assertEqual(active, 120 + lib.MAX_ITEM_GAP_S)

    def test_recap_carries_cumulative_figures_for_the_motivation_text(self) -> None:
        lib.start_session(self.state)
        lib.record_attempt(self.state, "39", False, False)
        lib.record_attempt(self.state, "39", True, True)
        lib.end_session(self.state)

        lib.start_session(self.state)
        for _ in range(4):
            lib.record_attempt(self.state, "36", True, True)
        lib.end_session(self.state)

        start = lib.session_recap(self.index, self.state)["since_start"]
        self.assertEqual(start["sessions"], 2)
        self.assertEqual(start["total_items"], 6)
        self.assertEqual(start["rules_seen"], 2)
        self.assertEqual(start["rules_total"], 59)
        self.assertAlmostEqual(start["previous_accuracy"], 0.5)
        self.assertAlmostEqual(start["first_session_accuracy"], 0.5)
        self.assertEqual(start["sections_started"], ["Homophones"])

    def test_first_session_recap_has_no_previous_accuracy(self) -> None:
        lib.start_session(self.state)
        lib.record_attempt(self.state, "39", True, True)
        lib.end_session(self.state)

        start = lib.session_recap(self.index, self.state)["since_start"]
        self.assertIsNone(start["previous_accuracy"])
        self.assertEqual(start["sessions"], 1)

    def test_program_tracks_coverage_of_the_59_rules(self) -> None:
        lib.start_session(self.state)
        for _ in range(5):
            lib.record_attempt(self.state, "39", True, True)
        lib.record_attempt(self.state, "07", False, False)
        lib.end_session(self.state)

        program = lib.program_view(self.index, self.state)
        self.assertEqual(program["sessions"], 1)
        self.assertEqual(program["rules_seen"], 2)
        self.assertEqual(program["rules_solid"], 1)
        self.assertEqual(program["rules_total"], 59)
        by_section = {row["section"]: row for row in program["by_section"]}
        self.assertEqual(by_section["homophones"]["seen"], 1)
        self.assertEqual(by_section["accords"]["seen"], 1)
        self.assertEqual(sum(row["total"] for row in program["by_section"]), 59)

    def test_opening_brief_on_the_very_first_session(self) -> None:
        brief = lib.opening_brief(self.index, self.state)
        self.assertTrue(brief["is_first_session"])
        self.assertIsNone(brief["last_session"])
        self.assertEqual(brief["rules_seen"], 0)
        self.assertEqual(brief["target_minutes"], 30)
        self.assertTrue(brief["focus"])

    def test_opening_brief_recalls_the_previous_session(self) -> None:
        lib.start_session(self.state, theme="homophones")
        session = lib.open_session(self.state)
        for correct in (False, True, True, True):
            lib.record_attempt(self.state, "39", correct, justified=correct)
        session["id"] = "2026-07-30-1"
        session["started_at"] = "2026-07-30T17:00:00+00:00"
        session["ended_at"] = "2026-07-30T17:34:00+00:00"

        brief = lib.opening_brief(self.index, self.state)
        self.assertFalse(brief["is_first_session"])
        last = brief["last_session"]
        self.assertEqual(last["items"], 4)
        self.assertAlmostEqual(last["accuracy"], 0.75)
        self.assertTrue(last["target_reached"])
        self.assertEqual(last["elapsed_seconds"], 34 * 60)
        self.assertGreater(last["days_ago"], 0)
        # 75 % : la règle reste à consolider, donc annoncée dans « à finir ».
        self.assertEqual([row["rule"] for row in brief["carry_over"]], ["39"])

    def test_opening_brief_ignores_the_session_being_opened(self) -> None:
        lib.start_session(self.state)
        brief = lib.opening_brief(self.index, self.state)
        self.assertTrue(brief["is_first_session"])
        self.assertEqual(brief["sessions"], 0)

    def test_default_target_is_thirty_minutes(self) -> None:
        session = lib.start_session(self.state)
        self.assertEqual(session["target_minutes"], lib.DEFAULT_TARGET_MINUTES)
        self.assertEqual(lib.DEFAULT_TARGET_MINUTES, 30)

    def test_status_reports_time_left_before_the_target(self) -> None:
        lib.start_session(self.state)
        session = lib.open_session(self.state)
        session["started_at"] = lib.now_iso()
        status = lib.session_status(self.state)
        self.assertFalse(status["target_reached"])
        self.assertGreater(status["remaining_seconds"], 29 * 60)

    def test_recap_flags_the_target_as_reached_or_missed(self) -> None:
        lib.start_session(self.state)
        session = lib.open_session(self.state)
        lib.record_attempt(self.state, "39", True, True)
        session["started_at"] = "2026-08-01T17:00:00+00:00"
        session["items"][0]["at"] = "2026-08-01T17:10:00+00:00"
        session["ended_at"] = "2026-08-01T17:38:00+00:00"

        recap = lib.session_recap(self.index, self.state)
        self.assertTrue(recap["target_reached"])
        self.assertEqual(recap["target_minutes"], 30)
        self.assertEqual(recap["seconds_vs_target"], 8 * 60)

        session["ended_at"] = "2026-08-01T17:22:00+00:00"
        short = lib.session_recap(self.index, self.state)
        self.assertFalse(short["target_reached"])
        self.assertEqual(short["seconds_vs_target"], -8 * 60)

    def test_program_counts_sessions_reaching_the_target(self) -> None:
        for ended, expected in (("17:34:00", 1), ("17:12:00", 1)):
            lib.start_session(self.state)
            session = lib.open_session(self.state)
            lib.record_attempt(self.state, "39", True, True)
            session["started_at"] = "2026-08-01T17:00:00+00:00"
            session["ended_at"] = f"2026-08-01T{ended}+00:00"
            self.assertEqual(lib.program_view(self.index, self.state)["sessions_at_target"], expected)

    def _stale_session(self, idle_minutes: int, items: int = 3) -> dict:
        """Séance dont le dernier item date de `idle_minutes` minutes."""
        from datetime import timedelta

        session = lib.start_session(self.state)
        start = lib.parse_iso(lib.now_iso()) - timedelta(minutes=idle_minutes + 5 * items)
        session["started_at"] = start.isoformat(timespec="seconds")
        for position in range(1, items + 1):
            lib.record_attempt(self.state, "39", True, True)
            session["items"][-1]["at"] = (
                start + timedelta(minutes=5 * position)
            ).isoformat(timespec="seconds")
        return session

    def test_idle_session_is_detected_as_finished(self) -> None:
        session = self._stale_session(idle_minutes=45)
        self.assertGreaterEqual(lib.idle_minutes(session), 45)
        self.assertTrue(lib.session_status(self.state)["stale"])

    def test_autoclose_ends_at_the_last_item_not_now(self) -> None:
        session = self._stale_session(idle_minutes=60, items=3)
        last_item = session["items"][-1]["at"]
        closed = lib.autoclose_stale(self.state)
        self.assertIsNotNone(closed)
        self.assertEqual(closed["ended_at"], last_item)
        self.assertEqual(closed["ended_by"], "auto")
        self.assertGreaterEqual(closed["idle_minutes_at_close"], 60)
        # 3 items espacés de 5 min à partir de l'ouverture : 15 min, pas 75.
        self.assertEqual(lib.session_recap(self.index, self.state)["elapsed_seconds"], 15 * 60)

    def test_a_recent_session_is_left_open(self) -> None:
        self._stale_session(idle_minutes=3)
        self.assertIsNone(lib.autoclose_stale(self.state))
        self.assertIsNotNone(lib.open_session(self.state))

    def test_explicit_end_of_an_idle_session_stays_honest(self) -> None:
        session = self._stale_session(idle_minutes=40)
        last_item = session["items"][-1]["at"]
        ended = lib.end_session(self.state)
        self.assertEqual(ended["ended_at"], last_item)
        self.assertEqual(ended["ended_by"], "auto")

    def test_explicit_end_of_a_live_session_is_marked_manual(self) -> None:
        self._stale_session(idle_minutes=1)
        ended = lib.end_session(self.state)
        self.assertEqual(ended["ended_by"], "manuel")

    def test_resume_closes_the_abandoned_session_and_says_where_she_stopped(self) -> None:
        self._stale_session(idle_minutes=50, items=2)
        data = lib.resume(self.index, self.state)
        self.assertIsNotNone(data["closed_automatically"])
        self.assertTrue(data["needs_commit"])
        self.assertIsNone(data["open_session"])
        self.assertEqual(data["stopped_on"]["rule"], "39")
        self.assertEqual(data["last_session"]["ended_by"], "auto")

    def test_resume_keeps_a_live_session_running(self) -> None:
        self._stale_session(idle_minutes=2)
        data = lib.resume(self.index, self.state)
        self.assertIsNone(data["closed_automatically"])
        self.assertIsNotNone(data["open_session"])
        self.assertFalse(data["needs_commit"])

    def test_resume_on_an_empty_history(self) -> None:
        data = lib.resume(self.index, lib.blank_state())
        self.assertIsNone(data["closed_automatically"])
        self.assertIsNone(data["last_session"])
        self.assertIsNone(data["stopped_on"])
        self.assertTrue(data["focus"])

    def test_stale_threshold_follows_the_preference(self) -> None:
        self._stale_session(idle_minutes=30)
        prefs = lib.blank_prefs()
        lib.set_prefs(prefs, {"stale_after_minutes": "60"})
        self.assertIsNone(lib.resume(self.index, self.state, prefs)["closed_automatically"])
        lib.set_prefs(prefs, {"stale_after_minutes": "15"})
        self.assertIsNotNone(lib.resume(self.index, self.state, prefs)["closed_automatically"])

    def test_starting_a_new_session_after_an_abandoned_one(self) -> None:
        self._stale_session(idle_minutes=90)
        self.assertIsNotNone(lib.autoclose_stale(self.state))
        session = lib.start_session(self.state)  # ne doit plus être bloqué
        self.assertIsNone(session["ended_at"])
        self.assertEqual(len(self.state["sessions"]), 2)

    def test_duration_formatting(self) -> None:
        self.assertEqual(lib.format_duration(45), "45 s")
        self.assertEqual(lib.format_duration(15 * 60), "15 min")
        self.assertEqual(lib.format_duration(75 * 60), "1 h 15")


class JournalMarkdownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = lib.load_index()

    def setUp(self) -> None:
        self.state = lib.blank_state()

    def _closed_session(self) -> dict:
        lib.start_session(self.state, theme="homophones")
        session = lib.open_session(self.state)
        session["started_at"] = "2026-08-01T16:00:00+00:00"
        lib.record_attempt(self.state, "36", True, True)
        lib.record_attempt(self.state, "39", True, True)
        session["items"][0]["at"] = "2026-08-01T16:10:00+00:00"
        session["items"][1]["at"] = "2026-08-01T16:20:00+00:00"
        lib.end_session(self.state)
        session["ended_at"] = "2026-08-01T16:38:00+00:00"
        return session

    def test_analysis_marks_motivation_as_pending_without_journal(self) -> None:
        session = self._closed_session()
        analysis = lib.build_session_analysis(session, self.index)
        self.assertIn("38 min", analysis)
        self.assertIn("Règles 36, 39", analysis)
        self.assertIn("motivation : à renseigner", analysis)

    def test_analysis_embeds_motivation_label(self) -> None:
        session = self._closed_session()
        lib.set_session_journal(session, recap="Bon travail sur ce/se.", motivation="tres")
        analysis = lib.build_session_analysis(session, self.index)
        self.assertIn("très motivée", analysis)
        self.assertNotIn("à renseigner", analysis)

    def test_invalid_motivation_is_rejected(self) -> None:
        session = self._closed_session()
        with self.assertRaises(lib.CoachError):
            lib.set_session_journal(session, motivation="super")

    def test_journal_escapes_pipes_in_recap(self) -> None:
        session = self._closed_session()
        lib.set_session_journal(session, recap="A | B", motivation="peu")
        md = lib.render_sessions_journal(self.state, self.index)
        self.assertIn("A \\| B", md)
        self.assertIn("peu motivée", md)

    def test_journal_regeneration_is_idempotent(self) -> None:
        session = self._closed_session()
        lib.set_session_journal(session, recap="Premier passage", motivation="pas")
        first = lib.render_sessions_journal(self.state, self.index)
        second = lib.render_sessions_journal(self.state, self.index)
        self.assertEqual(first, second)
        self.assertEqual(first.count("| 2026-08-01 |"), 1)

    def test_journal_update_fills_recap_after_autoclose(self) -> None:
        session = self._closed_session()
        md_pending = lib.render_sessions_journal(self.state, self.index)
        self.assertIn("| — |", md_pending)
        self.assertIn("motivation : à renseigner", md_pending)

        lib.set_session_journal(
            session,
            recap="Reprise après abandon",
            motivation="peu",
        )
        md = lib.render_sessions_journal(self.state, self.index)
        self.assertIn("Reprise après abandon", md)
        self.assertIn("peu motivée", md)
        self.assertNotIn("motivation : à renseigner", md)

    def test_write_sessions_journal_creates_file(self) -> None:
        import tempfile

        session = self._closed_session()
        lib.set_session_journal(session, recap="Écriture fichier", motivation="tres")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "journal-seances.md"
            written = lib.write_sessions_journal(self.state, self.index, path)
            self.assertTrue(written.exists())
            text = written.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("# Journal des séances — Ella"))
            self.assertIn("Écriture fichier", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
