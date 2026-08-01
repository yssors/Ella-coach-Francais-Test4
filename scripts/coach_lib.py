"""Deterministic helpers for the coach: citations, sélection, progression.

Everything in this module is intentionally mechanical. The LLM must call it
instead of computing the same things by hand (see CLAUDE.md §7).
"""

from __future__ import annotations

import json
import random
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
MEMENTO_DIR = ROOT / "content" / "memento"
CITATIONS_PATH = MEMENTO_DIR / "citations.json"
PROGRESS_PATH = ROOT / "progress" / "ella.json"

CITATION_LABEL = "Mémento CO Veveyse (juin 2021)"

# Greedy on the quote: the memento itself uses « » inside its sentences, so the
# closing guillemet is the last one before the source label.
CITATION_RE = re.compile(
    r"^>\s*«\s*(?P<quote>.+)\s*»\s*[—-]\s*"
    r"Mémento CO Veveyse \(juin 2021\),\s*"
    r"(?P<ref>Règle\s*\d+|Mots à savoir|Trucs mnémotechniques),\s*"
    r"p\.\s*(?P<pages>\d+(?:\s*[,–-]\s*\d+)*)\s*$"
)

LEVELS = ("N1", "N2", "N3")
DEFAULT_LEVEL = "N3"

LEVEL_LABELS = {
    "N1": "N1 — Consolidation",
    "N2": "N2 — Application",
    "N3": "N3 — Examen (11e)",
}

# Rules the memento treats at length / that historically trip learners up.
HARD_RULES = frozenset({6, 7, 9, 10, 14, 36, 38, 40, 41, 51, 56, 57, 58, 59})

SECTIONS = (
    "regles-generales",
    "accords",
    "debuts-de-mots",
    "terminaisons",
    "homophones",
)


class CoachError(Exception):
    """Raised for user-facing errors (bad rule id, missing quote, …)."""


# --------------------------------------------------------------------------
# Content access
# --------------------------------------------------------------------------


def flat(text: str) -> str:
    """Whitespace-insensitive form used for all text comparisons."""
    text = unicodedata.normalize("NFC", text.replace("\u00a0", " "))
    return re.sub(r"\s+", " ", text).strip()


def fold(text: str) -> str:
    """Case- and accent-insensitive form, for searching only (never for output)."""
    text = unicodedata.normalize("NFKD", flat(text).casefold())
    text = "".join(c for c in text if not unicodedata.category(c).startswith("M"))
    return text.replace("’", "'").replace("«", '"').replace("»", '"')


def load_index() -> dict:
    if not CITATIONS_PATH.exists():
        raise CoachError(
            f"Index de citations absent ({CITATIONS_PATH.relative_to(ROOT)}). "
            "Lancer : python scripts/extract_memento.py"
        )
    return json.loads(CITATIONS_PATH.read_text(encoding="utf-8"))


def rule_key(raw: str | int) -> str:
    """Normalise 7, '7', '07', 'r7', 'règle 7' -> '07'."""
    digits = re.sub(r"\D", "", str(raw))
    if not digits:
        raise CoachError(f"Numéro de règle illisible : {raw!r}")
    num = int(digits)
    if not 1 <= num <= 59:
        raise CoachError(f"Règle hors mémento : {num} (les règles vont de 1 à 59)")
    return f"{num:02d}"


def get_rule(index: dict, raw: str | int) -> dict:
    key = rule_key(raw)
    rule = index["rules"].get(key)
    if rule is None:
        raise CoachError(f"Règle {key} absente de l’index")
    return rule


def format_pages(pages: Iterable[int]) -> str:
    return ", ".join(str(p) for p in sorted(set(pages)))


def format_citation(quote: str, ref: str, pages: Iterable[int]) -> str:
    return f"> « {flat(quote)} » — {CITATION_LABEL}, {ref}, p. {format_pages(pages)}"


_SENTENCE_END = (".", "!", "?", ":", ")")
# "A." / "B." / "C." head the sections of a rule: never absorbed into a quote.
_SECTION_START = re.compile(r"^[A-Z]\.\s")
# Bullets and numbered labels do open a sentence: absorbed when relevant.
_ITEM_START = re.compile(r"^(?:[-•]|\d+\.\s|[a-d]\)\s)")
_LEADING_MARKER = re.compile(r"^(?:[-•]\s+)")


def line_spans(lines: list[dict]) -> tuple[str, list[tuple[int, int, int]]]:
    """Flatten citable lines into one string + (start, end, page) spans."""
    parts: list[str] = []
    spans: list[tuple[int, int, int]] = []
    pos = 0
    for item in lines:
        text = flat(item["text"])
        if not text:
            continue
        if parts:
            pos += 1  # the space used to join lines
        spans.append((pos, pos + len(text), item["page"]))
        pos += len(text)
        parts.append(text)
    return " ".join(parts), spans


def pages_for_quote(lines: list[dict], quote: str) -> list[int] | None:
    """Booklet pages actually covered by a verbatim quote, or None if absent."""
    haystack, spans = line_spans(lines)
    needle = flat(quote)
    start = haystack.find(needle)
    if start < 0:
        return None
    end = start + len(needle)
    return sorted({page for span_start, span_end, page in spans if span_start < end and span_end > start})


def _folded_spans(lines: list[dict]) -> tuple[str, list[tuple[int, int, int]]]:
    """Same as `line_spans`, folded for search, mapping to line indexes."""
    parts: list[str] = []
    spans: list[tuple[int, int, int]] = []
    pos = 0
    for idx, item in enumerate(lines):
        text = fold(item["text"])
        if not text:
            continue
        if parts:
            pos += 1
        spans.append((pos, pos + len(text), idx))
        pos += len(text)
        parts.append(text)
    return " ".join(parts), spans


def _first_line_containing(lines: list[dict], needle: str) -> int | None:
    """Index of the first line covered by `needle`, even across line breaks."""
    haystack, spans = _folded_spans(lines)
    target = fold(needle)
    start = haystack.find(target)
    if start < 0:
        return None
    end = start + len(target)
    for span_start, span_end, idx in spans:
        if span_start < end and span_end > start:
            return idx
    return None


def _expand_sentence(lines: list[dict], idx: int) -> tuple[str, list[int]]:
    """Grow a single index line into a complete, verbatim sentence.

    The PDF wraps sentences across lines, so citing one raw line often yields a
    truncated quote. Expansion stays strictly verbatim: lines are joined with a
    single space, nothing is rewritten; only a leading bullet glyph is dropped.
    """
    start = idx
    while start > 0:
        prev = lines[start - 1]["text"].rstrip()
        if prev.endswith(_SENTENCE_END) or _SECTION_START.match(prev):
            break
        if _ITEM_START.match(lines[start]["text"]):
            break
        start -= 1

    end = start
    while end < len(lines) - 1:
        if lines[end]["text"].rstrip().endswith(_SENTENCE_END):
            break
        nxt = lines[end + 1]["text"]
        if _ITEM_START.match(nxt) or _SECTION_START.match(nxt):
            break
        end += 1

    chunk = lines[start : end + 1]
    quote = flat(" ".join(item["text"] for item in chunk))
    quote = _LEADING_MARKER.sub("", quote)
    pages = pages_for_quote(lines, quote) or [item["page"] for item in chunk]
    return quote, pages


def first_citation(rule: dict) -> tuple[str, list[int]]:
    if not rule["lines"]:
        raise CoachError(f"{rule['ref']} n’a aucune ligne citable")
    return _expand_sentence(rule["lines"], 0)


def find_citations(rule: dict, needle: str, limit: int = 3) -> list[tuple[str, list[int]]]:
    """Return verbatim quotes from `rule` matching `needle`, with their pages."""
    lines = rule["lines"]
    target = fold(needle)
    if not target:
        raise CoachError("Texte de recherche vide")

    hits: list[tuple[str, list[int]]] = []
    seen: set[str] = set()
    for idx, line in enumerate(lines):
        if target not in fold(line["text"]):
            continue
        quote, pages = _expand_sentence(lines, idx)
        if quote in seen:
            continue
        seen.add(quote)
        hits.append((quote, pages))
        if len(hits) >= limit:
            break

    if not hits:
        # The PDF wraps lines, so the fragment may straddle a line break.
        idx = _first_line_containing(lines, needle)
        if idx is not None:
            hits.append(_expand_sentence(lines, idx))

    if not hits:
        raise CoachError(
            f"Introuvable dans {rule['ref']} : « {needle} ». "
            "Le mémento ne dit peut-être pas cela — ne pas l’inventer."
        )
    return hits


def citation_for_line(rule: dict, line_no: int) -> tuple[str, list[int]]:
    for idx, line in enumerate(rule["lines"]):
        if line["n"] == line_no:
            return _expand_sentence(rule["lines"], idx)
    available = ", ".join(str(item["n"]) for item in rule["lines"][:12])
    raise CoachError(f"Ligne {line_no} non citable dans {rule['ref']}. Lignes : {available}…")


def rule_body(rule: dict) -> str:
    return "\n".join(item["text"] for item in rule["lines"])


# --------------------------------------------------------------------------
# Citation verification
# --------------------------------------------------------------------------


def _entry_pages(index: dict, ref: str) -> tuple[list[dict], str]:
    if ref.startswith("Règle"):
        rule = get_rule(index, ref)
        return rule["lines"], rule["ref"]
    if ref == "Mots à savoir":
        entries = index["mots_a_savoir"]["entries"]
        return [{"n": 0, "page": e["page"], "text": e["text"]} for e in entries], ref
    return index["mnemoniques"]["lines"], ref


def verify_text(index: dict, text: str) -> tuple[list[str], int]:
    """Check every citation block in `text`. Returns (problems, citations_found)."""
    problems: list[str] = []
    found = 0
    in_fence = False

    for raw_line in text.splitlines():
        line = raw_line.strip()
        # Fenced blocks hold templates and shell commands, not actual claims.
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not line.startswith(">") or "«" not in line:
            continue
        found += 1
        match = CITATION_RE.match(line)
        if not match:
            problems.append(f"Format de citation invalide : {line}")
            continue

        quote = flat(match.group("quote"))
        ref = re.sub(r"\s+", " ", match.group("ref"))
        cited_pages = {int(p) for p in re.findall(r"\d+", match.group("pages"))}

        try:
            lines, ref_label = _entry_pages(index, ref)
        except CoachError as exc:
            problems.append(str(exc))
            continue

        covered = pages_for_quote(lines, quote)
        if covered is None:
            problems.append(
                f"Citation non littérale pour {ref_label} : « {quote} » "
                "n’apparaît pas telle quelle dans le mémento."
            )
            continue

        if not cited_pages <= set(covered):
            problems.append(
                f"Page erronée pour {ref_label} : citée p. {format_pages(cited_pages)}, "
                f"attendue p. {format_pages(covered)}."
            )

    return problems, found


# --------------------------------------------------------------------------
# Progress (state machine of CLAUDE.md §4)
# --------------------------------------------------------------------------


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def blank_state() -> dict:
    return {
        "learner": "Ella",
        "grade": "11e CO",
        "default_level": DEFAULT_LEVEL,
        "updated_at": now_iso(),
        "rules": {},
        "sessions": [],
    }


def blank_rule_state() -> dict:
    return {
        "attempts": 0,
        "correct": 0,
        "streak": 0,
        "error_streak": 0,
        "justified_streak": 0,
        "level": DEFAULT_LEVEL,
        "last_seen": None,
    }


def load_progress(path: Path = PROGRESS_PATH) -> dict:
    if not path.exists():
        return blank_state()
    state = json.loads(path.read_text(encoding="utf-8"))
    state.setdefault("rules", {})
    state.setdefault("sessions", [])
    state.setdefault("default_level", DEFAULT_LEVEL)
    return state


def save_progress(state: dict, path: Path = PROGRESS_PATH) -> None:
    state["updated_at"] = now_iso()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _level_down(level: str, floor: str) -> str:
    return floor if LEVELS.index(floor) < LEVELS.index(level) else level


def _level_up(level: str) -> str:
    idx = min(LEVELS.index(level) + 1, len(LEVELS) - 1)
    return LEVELS[idx]


def record_attempt(state: dict, rule_id: str | int, correct: bool, justified: bool) -> dict:
    """Apply one item result. Returns {level, previous_level, directive, stats}."""
    key = rule_key(rule_id)
    rules = state.setdefault("rules", {})
    st = {**blank_rule_state(), **rules.get(key, {})}
    previous = st["level"]

    st["attempts"] += 1
    st["last_seen"] = now_iso()

    if correct:
        st["correct"] += 1
        st["streak"] += 1
        st["error_streak"] = 0
        st["justified_streak"] = st["justified_streak"] + 1 if justified else 0
        if not justified:
            directive = (
                "Réponse juste mais non justifiée : demande la règle et le test de "
                "vérification avant de valider. Le niveau ne remonte pas."
            )
        elif st["justified_streak"] >= 2 and st["level"] != "N3":
            st["level"] = _level_up(st["level"])
            st["justified_streak"] = 0
            directive = f"Deux réussites justifiées : remonte à {st['level']}."
        else:
            directive = f"Enchaîne en {st['level']}, difficulté croissante."
    else:
        st["streak"] = 0
        st["justified_streak"] = 0
        st["error_streak"] += 1
        if st["error_streak"] >= 3:
            st["level"] = "N1"
            directive = (
                "3 erreurs : passe en N1, remonte au prérequis (Règle 1 avant les règles 6 et 7), "
                "change de format d’item, puis reconstruis."
            )
        elif st["error_streak"] == 2:
            st["level"] = _level_down(st["level"], "N2")
            directive = (
                "2 erreurs consécutives : annonce la descente en N2, découpe la règle en une "
                "seule opération et montre un exemple du mémento avant l’item suivant. "
                "Une touche d’humour est autorisée ici."
            )
        else:
            directive = (
                "1 erreur : cite la règle et pose une question guidée (test de remplacement). "
                "Ne donne pas la réponse ; niveau maintenu."
            )

    rules[key] = st
    return {
        "rule": key,
        "level": st["level"],
        "previous_level": previous,
        "directive": directive,
        "stats": st,
    }


def mastery(st: dict) -> float | None:
    return st["correct"] / st["attempts"] if st.get("attempts") else None


def _days_since(iso: str | None) -> float:
    if not iso:
        return 999.0
    try:
        seen = datetime.fromisoformat(iso)
    except ValueError:
        return 999.0
    if seen.tzinfo is None:
        seen = seen.replace(tzinfo=timezone.utc)
    return max(0.0, (datetime.now(timezone.utc) - seen).total_seconds() / 86400)


def priority(index: dict, state: dict, key: str) -> float:
    """Higher = revise sooner. Weakness, then level, then difficulty, then recency."""
    st = {**blank_rule_state(), **state.get("rules", {}).get(key, {})}
    m = mastery(st)
    score = 0.60 if m is None else (1.0 - m)
    score += {"N1": 0.30, "N2": 0.15, "N3": 0.0}[st["level"]]
    score += 0.15 if int(key) in HARD_RULES else 0.0
    score += min(_days_since(st["last_seen"]), 30.0) / 30.0 * 0.25
    return round(score, 4)


def next_rules(
    index: dict,
    state: dict,
    count: int = 3,
    section: str | None = None,
) -> list[dict]:
    if section and section not in SECTIONS:
        raise CoachError(f"Section inconnue : {section}. Attendu : {', '.join(SECTIONS)}")

    rows = []
    for key, rule in index["rules"].items():
        if section and rule["section"] != section:
            continue
        st = {**blank_rule_state(), **state.get("rules", {}).get(key, {})}
        rows.append(
            {
                "rule": key,
                "ref": rule["ref"],
                "title": rule["title"],
                "section": rule["section"],
                "file": rule["file"],
                "pages": rule["pages"],
                "level": st["level"],
                "attempts": st["attempts"],
                "mastery": mastery(st),
                "priority": priority(index, state, key),
            }
        )
    rows.sort(key=lambda r: (-r["priority"], int(r["rule"])))
    return rows[:count]


def report(index: dict, state: dict) -> dict:
    rules = state.get("rules", {})
    attempts = sum(r.get("attempts", 0) for r in rules.values())
    correct = sum(r.get("correct", 0) for r in rules.values())
    seen = [
        {
            "rule": key,
            "ref": index["rules"][key]["ref"] if key in index["rules"] else f"Règle {int(key)}",
            "title": index["rules"][key]["title"] if key in index["rules"] else "",
            "level": st.get("level", DEFAULT_LEVEL),
            "attempts": st.get("attempts", 0),
            "mastery": mastery({**blank_rule_state(), **st}),
        }
        for key, st in sorted(rules.items())
        if st.get("attempts")
    ]
    weak = sorted(
        (r for r in seen if (r["mastery"] or 0.0) < 0.8 or r["level"] != "N3"),
        key=lambda r: (r["mastery"] or 0.0, int(r["rule"])),
    )[:3]
    solid = [r for r in seen if (r["mastery"] or 0.0) >= 0.8 and r["level"] == "N3"]
    levels = [r["level"] for r in seen] or [DEFAULT_LEVEL]
    reached = LEVELS[min(LEVELS.index(lvl) for lvl in levels)]
    return {
        "learner": state.get("learner", "Ella"),
        "attempts": attempts,
        "correct": correct,
        "accuracy": (correct / attempts) if attempts else None,
        "rules_seen": len(seen),
        "weakest": weak,
        "solid": solid,
        "level_reached": reached,
    }


# --------------------------------------------------------------------------
# Lexique (dictée)
# --------------------------------------------------------------------------


def sample_words(index: dict, count: int, seed: int, page: int | None = None) -> list[dict]:
    entries = index["mots_a_savoir"]["entries"]
    if page is not None:
        entries = [e for e in entries if e["page"] == page]
        if not entries:
            raise CoachError(f"Aucun mot à savoir en p. {page} (le lexique va de 40 à 48)")
    if count > len(entries):
        raise CoachError(f"{count} mots demandés, {len(entries)} disponibles")
    rng = random.Random(seed)
    return rng.sample(entries, count)
