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
PREFS_PATH = ROOT / "progress" / "preferences.json"
JOURNAL_PATH = ROOT / "progress" / "journal-seances.md"
EXERCISES_DIR = ROOT / "exercises"

# Jugement du coach (LLM), enregistré puis intégré dans la colonne Analyse.
MOTIVATION_KEYS = ("pas", "peu", "tres")
MOTIVATION_LABELS = {
    "pas": "pas motivée",
    "peu": "peu motivée",
    "tres": "très motivée",
}

ITEM_TYPES = ("choix", "completer", "corriger", "expliquer", "transformer", "dictee")

CITATION_LABEL = "Mémento CO Veveyse (juin 2021)"

# Greedy on the quote: the memento itself uses « » inside its sentences, so the
# closing guillemet is the last one before the source label.
CITATION_RE = re.compile(
    r"^«\s*(?P<quote>.+)\s*»\s*[—-]\s*"
    r"Mémento CO Veveyse \(juin 2021\),\s*"
    r"(?P<ref>Règle\s*\d+|Mots à savoir|Trucs mnémotechniques),\s*"
    r"p\.\s*(?P<pages>\d+(?:\s*[,–-]\s*\d+)*)\s*$"
)

# Une ligne n'est une tentative de citation que si elle nomme la source : une
# phrase d'exercice entre guillemets n'en est pas une.
SOURCE_MARKER = "Mémento CO Veveyse"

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

SECTION_LABELS = {
    "regles-generales": "Règles générales",
    "accords": "Accords",
    "debuts-de-mots": "Débuts de mots",
    "terminaisons": "Terminaisons",
    "homophones": "Homophones",
}

SECTION_TOTALS = {
    "regles-generales": 5,
    "accords": 10,
    "debuts-de-mots": 5,
    "terminaisons": 13,
    "homophones": 26,
}

# A gap longer than this between two items is a pause, not work time.
MAX_ITEM_GAP_S = 300

# Attente de séance : au moins 30 minutes, davantage si l'élan est là.
DEFAULT_TARGET_MINUTES = 30

# Sans activité depuis ce délai, une séance est considérée comme terminée :
# Ella ne dit pas toujours qu'elle s'arrête.
DEFAULT_STALE_MINUTES = 20

# Rappel de sauvegarde tous les N items, pour qu'une séance abandonnée ne
# perde presque rien.
CHECKPOINT_EVERY = 5

# Paliers annoncés à Ella : ils rendent la progression tangible sans note.
MILESTONES_RULES_AT_N3 = (5, 10, 20, 30, 40, 50, 59)
MILESTONES_ITEMS = (25, 50, 100, 250, 500, 1000)
MILESTONES_DAY_STREAK = (2, 3, 5, 7, 14, 30)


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
            "Lancer : python3 scripts/extract_memento.py"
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
# Préférences : ce qu'Ella peut faire changer, et ce qui ne se négocie pas
# --------------------------------------------------------------------------

PREF_SPEC: dict[str, dict] = {
    "target_minutes": {
        "kind": "int",
        "min": 10,
        "max": 60,
        "default": DEFAULT_TARGET_MINUTES,
        "label": "Durée visée d’une séance (minutes)",
    },
    "items_per_session": {
        "kind": "int",
        "min": 6,
        "max": 30,
        "default": 14,
        "label": "Nombre d’items par séance",
    },
    "tone": {
        "kind": "choice",
        "choices": ("sobre", "complice", "enjoue"),
        "default": "complice",
        "label": "Registre du coach",
    },
    "humour": {
        "kind": "choice",
        "choices": ("rare", "normal", "souvent"),
        "default": "normal",
        "label": "Fréquence des touches d’humour",
    },
    "emoji": {
        "kind": "bool",
        "default": False,
        "label": "Emojis autorisés dans les messages",
    },
    "explanation_length": {
        "kind": "choice",
        "choices": ("courte", "detaillee"),
        "default": "courte",
        "label": "Longueur des explications",
    },
    "recap_length": {
        "kind": "choice",
        "choices": ("court", "detaille"),
        "default": "court",
        "label": "Longueur du récap de fin de séance",
    },
    "hint_after": {
        "kind": "int",
        "min": 1,
        "max": 3,
        "default": 1,
        "label": "Indice après N tentatives (jamais avant la 1re)",
    },
    "preferred_types": {
        "kind": "set",
        "choices": ITEM_TYPES,
        "default": [],
        "label": "Types d’exercices à privilégier",
    },
    "avoid_types": {
        "kind": "set",
        "choices": ITEM_TYPES,
        "default": [],
        "label": "Types d’exercices à éviter",
    },
    "example_topics": {
        "kind": "list",
        "max_items": 5,
        "default": [],
        "label": "Thèmes des exemples (sport, musique, …)",
    },
    "session_focus": {
        "kind": "choice",
        "choices": ("auto",) + SECTIONS,
        "default": "auto",
        "label": "Bloc travaillé par défaut",
    },
    "dictation_words": {
        "kind": "int",
        "min": 5,
        "max": 20,
        "default": 10,
        "label": "Nombre de mots par dictée",
    },
    "stale_after_minutes": {
        "kind": "int",
        "min": 10,
        "max": 120,
        "default": DEFAULT_STALE_MINUTES,
        "label": "Inactivité au bout de laquelle la séance est close d’office",
    },
    "celebrate_streaks": {
        "kind": "bool",
        "default": True,
        "label": "Mettre en avant séries et records",
    },
}

# Demandes qui toucheraient au contrat : refusées, mais jamais sans contrepartie.
NON_NEGOTIABLE: dict[str, tuple[str, str]] = {
    "citation": (
        "Chaque réponse cite le mémento avec son numéro de règle et sa page.",
        "En revanche on peut raccourcir : une seule citation par item et des explications "
        "courtes (explanation_length=courte).",
    ),
    "source": (
        "Le mémento CO Veveyse est la seule autorité : pas de règle venue d’ailleurs.",
        "Mais tu choisis les règles travaillées (session_focus, ou demande une règle précise).",
    ),
    "niveau": (
        "Le niveau examen (N3) reste le niveau par défaut, c’est l’objectif de l’année.",
        "Le niveau descend automatiquement quand une règle résiste, et remonte dès deux "
        "réussites justifiées : tu peux aussi demander de commencer une règle précise en N2.",
    ),
    "reponse_immediate": (
        "La réponse n’est jamais donnée avant que tu aies essayé.",
        "Tu peux avoir un indice dès la première tentative (hint_after=1).",
    ),
    "note": (
        "Pas de note sur 20 ni de moyenne générale.",
        "Tu as le pourcentage de réussite par règle et les paliers (report, program).",
    ),
    "comparaison": (
        "Aucune comparaison avec d’autres élèves.",
        "Les comparaisons se font avec tes propres records : séries, meilleures séances.",
    ),
    "justification": (
        "Une bonne réponse doit être justifiée pour compter comme acquise.",
        "La justification peut être très courte : le test du mémento suffit.",
    ),
}


def blank_prefs() -> dict:
    return {"learner": "Ella", "updated_at": now_iso(), "values": {}, "history": []}


def load_prefs(path: Path = PREFS_PATH) -> dict:
    if not path.exists():
        return blank_prefs()
    prefs = json.loads(path.read_text(encoding="utf-8"))
    prefs.setdefault("values", {})
    prefs.setdefault("history", [])
    return prefs


def save_prefs(prefs: dict, path: Path = PREFS_PATH) -> None:
    prefs["updated_at"] = now_iso()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(prefs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def effective_prefs(prefs: dict) -> dict:
    values = {key: spec["default"] for key, spec in PREF_SPEC.items()}
    values.update({k: v for k, v in prefs.get("values", {}).items() if k in PREF_SPEC})
    return values


def pref(prefs: dict, key: str):
    if key not in PREF_SPEC:
        raise CoachError(f"Préférence inconnue : {key}")
    return effective_prefs(prefs)[key]


def parse_pref_value(key: str, raw: str):
    """Valide une valeur venue de la ligne de commande."""
    if key in NON_NEGOTIABLE:
        rule, alternative = NON_NEGOTIABLE[key]
        raise CoachError(
            f"Non négociable — {rule}\nContre-proposition : {alternative}\n"
            "Enregistre quand même la demande d’Ella : coach.py feedback \"…\""
        )
    spec = PREF_SPEC.get(key)
    if spec is None:
        raise CoachError(
            f"Préférence inconnue : {key}. Ajustables : {', '.join(sorted(PREF_SPEC))}. "
            f"Non négociables : {', '.join(sorted(NON_NEGOTIABLE))}."
        )

    text = raw.strip()
    if spec["kind"] == "int":
        if not re.fullmatch(r"-?\d+", text):
            raise CoachError(f"{key} attend un nombre entier (reçu : {raw!r})")
        value = int(text)
        if not spec["min"] <= value <= spec["max"]:
            raise CoachError(f"{key} doit être entre {spec['min']} et {spec['max']}")
        return value
    if spec["kind"] == "bool":
        if text.lower() in {"oui", "true", "1", "vrai"}:
            return True
        if text.lower() in {"non", "false", "0", "faux"}:
            return False
        raise CoachError(f"{key} attend oui ou non (reçu : {raw!r})")
    if spec["kind"] == "choice":
        if text not in spec["choices"]:
            raise CoachError(f"{key} attend : {', '.join(spec['choices'])}")
        return text
    if spec["kind"] == "set":
        parts = [part.strip() for part in text.split(",") if part.strip()]
        unknown = [part for part in parts if part not in spec["choices"]]
        if unknown:
            raise CoachError(
                f"{key} : valeur(s) inconnue(s) {', '.join(unknown)}. "
                f"Attendu parmi : {', '.join(spec['choices'])}"
            )
        return sorted(set(parts))
    parts = [part.strip() for part in text.split(",") if part.strip()]
    if len(parts) > spec.get("max_items", 5):
        raise CoachError(f"{key} : {spec.get('max_items', 5)} entrées au maximum")
    return parts


def set_prefs(prefs: dict, assignments: dict[str, str]) -> dict[str, dict]:
    """Applique des `clé=valeur`. Retourne {clé: {avant, après}}."""
    changes: dict[str, dict] = {}
    current = effective_prefs(prefs)
    for key, raw in assignments.items():
        value = parse_pref_value(key, raw)
        if value == current[key]:
            continue
        prefs.setdefault("values", {})[key] = value
        changes[key] = {"avant": current[key], "apres": value}
    return changes


def unset_pref(prefs: dict, key: str) -> dict:
    if key not in PREF_SPEC:
        raise CoachError(f"Préférence inconnue : {key}")
    values = prefs.setdefault("values", {})
    if key not in values:
        raise CoachError(f"{key} est déjà au réglage par défaut ({PREF_SPEC[key]['default']})")
    before = values.pop(key)
    return {"avant": before, "apres": PREF_SPEC[key]["default"]}


def record_feedback(
    prefs: dict,
    quote: str,
    changes: dict | None = None,
    status: str = "applique",
    session: str | None = None,
) -> dict:
    """Journalise une demande d'Ella, mot pour mot, avec son effet."""
    quote = quote.strip()
    if not quote:
        raise CoachError("Le retour d’Ella ne peut pas être vide : le citer mot pour mot")
    entry = {
        "at": now_iso(),
        "session": session,
        "quote": quote,
        "status": status,
        "changes": changes or {},
    }
    prefs.setdefault("history", []).append(entry)
    return entry


def customised(prefs: dict) -> dict:
    """Seules les préférences qui s'écartent du réglage par défaut."""
    values = prefs.get("values", {})
    return {
        key: values[key]
        for key in PREF_SPEC
        if key in values and values[key] != PREF_SPEC[key]["default"]
    }


def sessions_since_feedback(state: dict, prefs: dict) -> int:
    sessions = [s for s in state.get("sessions", []) if s.get("items")]
    history = prefs.get("history", [])
    if not history:
        return len(sessions)
    last = parse_iso(history[-1]["at"])
    if last is None:
        return len(sessions)
    return sum(
        1
        for session in sessions
        if (parse_iso(session.get("ended_at")) or parse_iso(session.get("started_at")) or last) > last
    )


# --------------------------------------------------------------------------
# Banque d'exercices
# --------------------------------------------------------------------------


def bank_path(rule_id: str | int) -> Path | None:
    key = rule_key(rule_id)
    matches = sorted(EXERCISES_DIR.glob(f"{key}-*.json"))
    return matches[0] if matches else None


def load_bank(rule_id: str | int) -> dict:
    path = bank_path(rule_id)
    if path is None:
        key = rule_key(rule_id)
        available = ", ".join(sorted(p.name[:2] for p in EXERCISES_DIR.glob("*.json"))) or "aucune"
        raise CoachError(
            f"Pas d’items pour la règle {key} dans exercises/. Règles couvertes : {available}. "
            "Rédiger les items au niveau N3 avant la séance, ou choisir une règle couverte."
        )
    bank = json.loads(path.read_text(encoding="utf-8"))
    bank["path"] = str(path.relative_to(ROOT))
    return bank


def bank_index() -> dict[str, dict[str, int]]:
    """{rule_key: {N1: n, N2: n, N3: n, total: n}} pour toute la banque."""
    counts: dict[str, dict[str, int]] = {}
    if not EXERCISES_DIR.exists():
        return counts
    for path in sorted(EXERCISES_DIR.glob("*.json")):
        bank = json.loads(path.read_text(encoding="utf-8"))
        key = rule_key(bank["rule"])
        per_level = {level: 0 for level in LEVELS}
        for item in bank["items"]:
            if item.get("level") in per_level:
                per_level[item["level"]] += 1
        per_level["total"] = sum(per_level[level] for level in LEVELS)
        counts[key] = per_level
    return counts


def _take(pool: list[dict], count: int, seed: int | None) -> list[dict]:
    if count <= 0:
        return []
    if seed is None:
        return pool[:count]
    return random.Random(seed).sample(pool, min(count, len(pool)))


def pick_items(
    index: dict,
    rule_id: str | int,
    level: str = DEFAULT_LEVEL,
    count: int = 4,
    seed: int | None = None,
    prefs: dict | None = None,
) -> list[dict]:
    """Tirage reproductible d'items du bon niveau, citation attachée.

    Les préférences d'Ella orientent le tirage : les types qu'elle préfère
    passent devant, ceux qu'elle évite ne sont écartés que s'il reste assez
    d'items pour la séance.
    """
    if level not in LEVELS:
        raise CoachError(f"Niveau inconnu : {level}. Attendu : {', '.join(LEVELS)}")
    bank = load_bank(rule_id)
    pool = [item for item in bank["items"] if item.get("level") == level]
    if not pool:
        raise CoachError(
            f"{bank['ref']} : aucun item de niveau {level} dans {bank['path']}"
        )
    if count > len(pool):
        raise CoachError(
            f"{bank['ref']} : {count} items {level} demandés, {len(pool)} disponibles dans {bank['path']}"
        )

    if prefs is None:
        chosen = _take(pool, count, seed)
    else:
        values = effective_prefs(prefs)
        avoided = set(values["avoid_types"])
        kept = [item for item in pool if item["type"] not in avoided]
        if avoided and len(kept) >= count:
            pool = kept
        preferred = set(values["preferred_types"])
        ahead = [item for item in pool if item["type"] in preferred]
        behind = [item for item in pool if item["type"] not in preferred]
        chosen = _take(ahead, count, seed)
        chosen += _take(behind, count - len(chosen), seed)

    out = []
    for item in chosen:
        rule = get_rule(index, item["cite"]["rule"])
        quote, pages = find_citations(rule, item["cite"]["contains"], limit=1)[0]
        out.append({**item, "citation": format_citation(quote, rule["ref"], pages)})
    return out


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
        while line.startswith(">"):  # blockquotes imbriqués
            line = line[1:].lstrip()
        # Le code inline montre le format ; seule une citation hors code compte.
        if SOURCE_MARKER not in re.sub(r"`[^`]*`", "", line):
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
        # Réussir des items faciles ne prouve rien du niveau examen : on compte
        # séparément ce qui a été réussi à chaque niveau.
        "by_level": {level: {"attempts": 0, "correct": 0} for level in LEVELS},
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


def mastery_at(st: dict, level: str) -> float | None:
    counts = st.get("by_level", {}).get(level)
    if not counts or not counts["attempts"]:
        return None
    return counts["correct"] / counts["attempts"]


def is_solid(st: dict) -> bool:
    """Acquis *au niveau examen* : exige des réussites sur des items N3.

    Sans cette condition, une série de questions faciles suffirait à déclarer une
    règle maîtrisée — ce qui fausserait les jalons et le programme.
    """
    if st.get("level") != "N3":
        return False
    counts = st.get("by_level", {}).get("N3", {})
    if counts.get("attempts", 0) < 3:
        return False
    return (mastery_at(st, "N3") or 0) >= 0.8


def record_attempt(
    state: dict,
    rule_id: str | int,
    correct: bool,
    justified: bool,
    item_level: str | None = None,
) -> dict:
    """Apply one item result. Returns {level, previous_level, directive, stats}."""
    key = rule_key(rule_id)
    rules = state.setdefault("rules", {})
    st = {**blank_rule_state(), **rules.get(key, {})}
    st.setdefault("by_level", {level: {"attempts": 0, "correct": 0} for level in LEVELS})
    previous = st["level"]

    if item_level is None:
        item_level = st["level"]
    if item_level not in LEVELS:
        raise CoachError(f"Niveau d’item inconnu : {item_level}. Attendu : {', '.join(LEVELS)}")

    stamp = now_iso()
    st["attempts"] += 1
    st["last_seen"] = stamp
    counts = st["by_level"].setdefault(item_level, {"attempts": 0, "correct": 0})
    counts["attempts"] += 1

    below_target = LEVELS.index(item_level) < LEVELS.index(st["level"])

    if correct:
        st["correct"] += 1
        st["streak"] += 1
        st["error_streak"] = 0
        counts["correct"] += 1
        counts_toward_promotion = justified and not below_target
        st["justified_streak"] = st["justified_streak"] + 1 if counts_toward_promotion else 0
        if not justified:
            directive = (
                "Réponse juste mais non justifiée : demande la règle et le test de "
                "vérification avant de valider. Le niveau ne remonte pas."
            )
        elif below_target:
            directive = (
                f"Juste, mais l’item était en {item_level} alors que la règle est visée en "
                f"{st['level']} : cela ne prouve rien du niveau examen et ne fait pas monter "
                f"le compteur. Repasse en {st['level']}."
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

    session = open_session(state)
    if session is not None:
        session["items"].append(
            {
                "rule": key,
                "correct": correct,
                "justified": bool(justified and correct),
                "at": stamp,
                "item_level": item_level,
                "level_before": previous,
                "level_after": st["level"],
            }
        )

    return {
        "rule": key,
        "level": st["level"],
        "item_level": item_level,
        "previous_level": previous,
        "directive": directive,
        "stats": st,
        "session": session["id"] if session else None,
    }


def mastery(st: dict) -> float | None:
    return st["correct"] / st["attempts"] if st.get("attempts") else None


# --------------------------------------------------------------------------
# Sessions : journal, récap, programme
# --------------------------------------------------------------------------


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(value)
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def format_duration(seconds: float) -> str:
    seconds = int(round(seconds))
    if seconds < 60:
        return f"{seconds} s"
    minutes, rest = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes} min" if rest < 30 else f"{minutes} min {rest} s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes:02d}"


def normalize_motivation(value: str) -> str:
    """Accepte pas|peu|tres (accents et libellés longs tolérés)."""
    raw = unicodedata.normalize("NFD", (value or "").strip().lower())
    folded = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")
    folded = folded.replace(" ", "").replace("_", "").replace("-", "")
    aliases = {
        "pas": "pas",
        "pasmotivee": "pas",
        "peu": "peu",
        "peumotivee": "peu",
        "tres": "tres",
        "tresmotivee": "tres",
    }
    key = aliases.get(folded)
    if key is None:
        raise CoachError(
            "Motivation invalide : attendu pas, peu ou tres"
            f" (reçu « {value} »)"
        )
    return key


def set_session_journal(
    session: dict,
    *,
    recap: str | None = None,
    motivation: str | None = None,
) -> dict:
    """Enregistre le texte LLM sur la séance (pour régénérer le MD)."""
    if session.get("ended_at") is None:
        raise CoachError(
            f"Séance {session.get('id', '?')} encore ouverte —"
            " la clôturer avant d’écrire le journal"
        )
    entry = dict(session.get("journal") or {})
    if recap is not None:
        entry["recap"] = recap.strip()
    if motivation is not None:
        entry["motivation"] = normalize_motivation(motivation)
    if not entry:
        raise CoachError("Indiquer au moins --recap ou --motivation")
    session["journal"] = entry
    return entry


def _escape_md_cell(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ").strip()


def _format_clock(stamp: datetime | None) -> str:
    if stamp is None:
        return "—"
    return stamp.strftime("%H:%M")


def _session_elapsed_seconds(session: dict) -> float:
    started = parse_iso(session.get("started_at"))
    ended = parse_iso(session.get("ended_at"))
    if started is None or ended is None:
        return 0.0
    return max(0.0, (ended - started).total_seconds())


def build_session_analysis(session: dict, index: dict) -> str:
    """Durée + éléments appris + motivation — composé par script."""
    duration = format_duration(_session_elapsed_seconds(session))
    rule_keys = sorted({item["rule"] for item in session.get("items", [])}, key=int)
    if rule_keys:
        nums = ", ".join(str(int(k)) for k in rule_keys)
        titles = ", ".join(
            (index.get("rules", {}).get(k, {}).get("title") or f"Règle {int(k)}")
            for k in rule_keys
        )
        learned = f"Règles {nums} ({titles})"
    else:
        learned = "aucune règle"
    motivation = (session.get("journal") or {}).get("motivation")
    if motivation in MOTIVATION_LABELS:
        mood = MOTIVATION_LABELS[motivation]
    else:
        mood = "motivation : à renseigner"
    return f"{duration} ; {learned} ; {mood}"


def session_journal_row(session: dict, index: dict) -> dict[str, str]:
    started = parse_iso(session.get("started_at"))
    ended = parse_iso(session.get("ended_at"))
    journal = session.get("journal") or {}
    recap = journal.get("recap") or "—"
    return {
        "date": started.strftime("%Y-%m-%d") if started else session.get("id", "—")[:10],
        "debut": _format_clock(started),
        "fin": _format_clock(ended),
        "duree": format_duration(_session_elapsed_seconds(session)),
        "recap": recap,
        "analyse": build_session_analysis(session, index),
    }


def render_sessions_journal(state: dict, index: dict) -> str:
    """Markdown du journal — régénéré entièrement depuis les séances closes."""
    lines = [
        "# Journal des séances — Ella",
        "",
        "> Fichier généré par `coach.py` à chaque clôture. Ne pas éditer à la main.",
        "",
        "| Date | Début | Fin | Durée | Récap | Analyse |",
        "|------|-------|-----|-------|-------|---------|",
    ]
    closed = [s for s in state.get("sessions", []) if s.get("ended_at")]
    closed.sort(key=lambda s: (s.get("started_at") or "", s.get("id") or ""))
    if not closed:
        lines.append("| — | — | — | — | Aucune séance close pour l’instant. | — |")
    else:
        for session in closed:
            row = session_journal_row(session, index)
            lines.append(
                "| {date} | {debut} | {fin} | {duree} | {recap} | {analyse} |".format(
                    date=_escape_md_cell(row["date"]),
                    debut=_escape_md_cell(row["debut"]),
                    fin=_escape_md_cell(row["fin"]),
                    duree=_escape_md_cell(row["duree"]),
                    recap=_escape_md_cell(row["recap"]),
                    analyse=_escape_md_cell(row["analyse"]),
                )
            )
    lines.append("")
    return "\n".join(lines)


def write_sessions_journal(
    state: dict,
    index: dict,
    path: Path = JOURNAL_PATH,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_sessions_journal(state, index), encoding="utf-8")
    return path


def open_session(state: dict) -> dict | None:
    for session in reversed(state.get("sessions", [])):
        if not session.get("ended_at"):
            return session
    return None


def start_session(
    state: dict,
    theme: str | None = None,
    section: str | None = None,
    target_minutes: int = DEFAULT_TARGET_MINUTES,
) -> dict:
    if section and section not in SECTIONS:
        raise CoachError(f"Section inconnue : {section}. Attendu : {', '.join(SECTIONS)}")
    if target_minutes <= 0:
        raise CoachError("L’objectif de durée doit être positif (attendu : au moins 30 min)")
    running = open_session(state)
    if running is not None:
        raise CoachError(
            f"Séance {running['id']} déjà ouverte (démarrée {running['started_at']}). "
            "La clôturer avec : coach.py session end"
        )

    sessions = state.setdefault("sessions", [])
    day = now_iso()[:10]
    rank = sum(1 for s in sessions if s.get("id", "").startswith(day)) + 1
    session = {
        "id": f"{day}-{rank}",
        "theme": theme or (SECTION_LABELS[section] if section else None),
        "section": section,
        "started_at": now_iso(),
        "ended_at": None,
        "target_minutes": target_minutes,
        "items": [],
    }
    sessions.append(session)
    return session


def opening_brief(
    index: dict,
    state: dict,
    target_minutes: int = DEFAULT_TARGET_MINUTES,
    section: str | None = None,
    focus_count: int = 2,
) -> dict:
    """Faits disponibles **avant** la séance, pour l'encouragement d'ouverture.

    Ne regarde que les séances ayant des items : la séance du jour, encore vide,
    n'est donc jamais comptée dans son propre encouragement.
    """
    past = [s for s in state.get("sessions", []) if s.get("items")]
    program = program_view(index, state)
    today = parse_iso(now_iso()[:10] + "T00:00:00+00:00")

    last = None
    if past:
        session = past[-1]
        items = session["items"]
        started = parse_iso(session.get("started_at"))
        ended = parse_iso(session.get("ended_at"))
        elapsed = (ended - started).total_seconds() if started and ended else 0.0
        target = session.get("target_minutes", DEFAULT_TARGET_MINUTES) * 60
        day = parse_iso(session["id"][:10] + "T00:00:00+00:00")
        correct = sum(1 for item in items if item["correct"])
        last = {
            "id": session["id"],
            "theme": session.get("theme"),
            "days_ago": (today - day).days if today and day else None,
            "elapsed_seconds": round(elapsed),
            "target_reached": elapsed >= target,
            "items": len(items),
            "correct": correct,
            "accuracy": correct / len(items) if items else None,
            "rules": sorted({item["rule"] for item in items}, key=int),
        }

    carry_over = []
    if last:
        for key in last["rules"]:
            st = {**blank_rule_state(), **state.get("rules", {}).get(key, {})}
            score = mastery(st)
            if not is_solid(st):
                carry_over.append(
                    {
                        "rule": key,
                        "ref": index["rules"][key]["ref"],
                        "title": index["rules"][key]["title"],
                        "level": st["level"],
                        "mastery": score,
                    }
                )

    rules_at_n3 = program["rules_solid"]
    return {
        "learner": state.get("learner", "Ella"),
        "grade": state.get("grade", "11e CO"),
        "target_minutes": target_minutes,
        "is_first_session": not past,
        "last_session": last,
        "day_streak": day_streak(state),
        "sessions": program["sessions"],
        "sessions_at_target": program["sessions_at_target"],
        "total_seconds": program["total_seconds"],
        "total_items": program["total_items"],
        "rules_seen": program["rules_seen"],
        "rules_solid": rules_at_n3,
        "rules_total": program["rules_total"],
        "next_rules_milestone": _next_milestone(rules_at_n3, MILESTONES_RULES_AT_N3),
        "carry_over": carry_over,
        "focus": next_rules(index, state, count=focus_count, section=section),
    }


def session_status(state: dict, stale_after: int = DEFAULT_STALE_MINUTES) -> dict:
    """Où en est la séance en cours par rapport à l'objectif de durée."""
    session = open_session(state)
    if session is None:
        raise CoachError("Aucune séance ouverte. Démarrer avec : coach.py session start")
    started = parse_iso(session["started_at"])
    elapsed = (parse_iso(now_iso()) - started).total_seconds() if started else 0.0
    target = session.get("target_minutes", DEFAULT_TARGET_MINUTES) * 60
    items = session["items"]
    idle = idle_minutes(session) or 0.0
    return {
        "session": session["id"],
        "theme": session.get("theme"),
        "elapsed_seconds": round(elapsed),
        "target_seconds": target,
        "remaining_seconds": max(0, round(target - elapsed)),
        "target_reached": elapsed >= target,
        "items": len(items),
        "correct": sum(1 for item in items if item["correct"]),
        "idle_minutes": round(idle),
        "stale": idle >= stale_after,
        "stale_after_minutes": stale_after,
    }


def last_activity(session: dict) -> datetime | None:
    """Dernier signe de vie : le dernier item, sinon l'ouverture."""
    if session.get("items"):
        return parse_iso(session["items"][-1].get("at"))
    return parse_iso(session.get("started_at"))


def idle_minutes(session: dict) -> float | None:
    last = last_activity(session)
    if last is None:
        return None
    now = parse_iso(now_iso())
    return max(0.0, (now - last).total_seconds() / 60) if now else None


def _close_at_last_activity(session: dict, idle: float) -> None:
    last = last_activity(session)
    session["ended_at"] = (last or parse_iso(now_iso())).replace(microsecond=0).isoformat()
    session["ended_by"] = "auto"
    session["idle_minutes_at_close"] = round(idle)


def autoclose_stale(state: dict, after_minutes: int = DEFAULT_STALE_MINUTES) -> dict | None:
    """Clôt une séance abandonnée, à l'heure de son dernier item.

    Ella ne signale pas toujours qu'elle s'arrête. Fixer la fin au dernier item
    (et non à maintenant) garde la durée mesurée honnête.
    """
    session = open_session(state)
    if session is None:
        return None
    idle = idle_minutes(session)
    if idle is None or idle < after_minutes:
        return None
    _close_at_last_activity(session, idle)
    return session


def end_session(state: dict, after_minutes: int = DEFAULT_STALE_MINUTES) -> dict:
    session = open_session(state)
    if session is None:
        raise CoachError("Aucune séance ouverte. Démarrer avec : coach.py session start")
    idle = idle_minutes(session)
    if idle is not None and idle >= after_minutes:
        _close_at_last_activity(session, idle)
    else:
        session["ended_at"] = now_iso()
        session["ended_by"] = "manuel"
    return session


def get_session(state: dict, session_id: str | None = None) -> dict:
    sessions = state.get("sessions", [])
    if not sessions:
        raise CoachError("Aucune séance enregistrée. Démarrer avec : coach.py session start")
    if session_id is None:
        return sessions[-1]
    for session in sessions:
        if session["id"] == session_id:
            return session
    known = ", ".join(s["id"] for s in sessions[-5:])
    raise CoachError(f"Séance {session_id} inconnue. Dernières séances : {known}")


def _item_seconds(session: dict) -> tuple[dict[str, float], float]:
    """Time attributed to each rule, and total active time (pauses excluded)."""
    per_rule: dict[str, float] = {}
    previous = parse_iso(session.get("started_at"))
    total = 0.0
    for item in session["items"]:
        stamp = parse_iso(item.get("at"))
        if stamp is None or previous is None:
            previous = stamp or previous
            continue
        delta = min(max((stamp - previous).total_seconds(), 0.0), MAX_ITEM_GAP_S)
        per_rule[item["rule"]] = per_rule.get(item["rule"], 0.0) + delta
        total += delta
        previous = stamp
    return per_rule, total


def _next_milestone(value: int, thresholds: Iterable[int]) -> int | None:
    return next((threshold for threshold in thresholds if threshold > value), None)


def day_streak(state: dict) -> int:
    """Consecutive calendar days ending today (or yesterday) with a session."""
    days = sorted({s["id"][:10] for s in state.get("sessions", []) if s.get("items")}, reverse=True)
    if not days:
        return 0
    today = now_iso()[:10]
    cursor = parse_iso(days[0] + "T00:00:00+00:00")
    if cursor is None:
        return 0
    if (parse_iso(today + "T00:00:00+00:00") - cursor).days > 1:
        return 0

    streak = 1
    for day in days[1:]:
        previous = parse_iso(day + "T00:00:00+00:00")
        if previous is None:
            break
        if (cursor - previous).days != 1:
            break
        streak += 1
        cursor = previous
    return streak


def _best_justified_run(items: list[dict]) -> int:
    best = run = 0
    for item in items:
        run = run + 1 if item["correct"] and item["justified"] else 0
        best = max(best, run)
    return best


def session_recap(index: dict, state: dict, session_id: str | None = None) -> dict:
    """All the figures of the end-of-session recap. Deterministic by construction."""
    session = get_session(state, session_id)
    items = session["items"]
    started = parse_iso(session.get("started_at"))
    ended = parse_iso(session.get("ended_at")) or parse_iso(now_iso())
    elapsed = (ended - started).total_seconds() if started and ended else 0.0
    per_rule_seconds, active = _item_seconds(session)

    topics = []
    for key in sorted({item["rule"] for item in items}, key=int):
        rule_items = [item for item in items if item["rule"] == key]
        after = {**blank_rule_state(), **state.get("rules", {}).get(key, {})}
        attempts_before = after["attempts"] - len(rule_items)
        correct_before = after["correct"] - sum(1 for i in rule_items if i["correct"])
        rule = index["rules"].get(key, {})
        topics.append(
            {
                "rule": key,
                "ref": rule.get("ref", f"Règle {int(key)}"),
                "title": rule.get("title", ""),
                "items": len(rule_items),
                "correct": sum(1 for i in rule_items if i["correct"]),
                "seconds": round(per_rule_seconds.get(key, 0.0)),
                "mastery_before": (correct_before / attempts_before) if attempts_before else None,
                "mastery_after": mastery(after),
                "level_before": rule_items[0]["level_before"],
                "level_after": rule_items[-1]["level_after"],
            }
        )

    promoted = [t for t in topics if LEVELS.index(t["level_after"]) > LEVELS.index(t["level_before"])]
    improved = [
        t
        for t in topics
        if t["mastery_before"] is not None
        and t["mastery_after"] is not None
        and t["mastery_after"] > t["mastery_before"]
    ]
    discovered = [t for t in topics if t["mastery_before"] is None]
    revisit = [
        t
        for t in topics
        if not is_solid({**blank_rule_state(), **state.get("rules", {}).get(t["rule"], {})})
    ]
    rules_at_n3 = sum(
        1
        for st in state.get("rules", {}).values()
        if is_solid({**blank_rule_state(), **st})
    )
    total_items = sum(len(s["items"]) for s in state.get("sessions", []))
    streak = day_streak(state)
    best_run = _best_justified_run(items)
    earlier = [s for s in state.get("sessions", []) if s is not session and s.get("items")]
    previous_best = max((_best_justified_run(s["items"]) for s in earlier), default=0)

    # « Depuis le début » : l'effet cumulé est le principal levier pour donner
    # envie de revenir, il doit donc être chiffré et non estimé.
    program = program_view(index, state)
    earlier_items = [item for s in earlier for item in s["items"]]
    previous_accuracy = (
        sum(1 for item in earlier_items if item["correct"]) / len(earlier_items)
        if earlier_items
        else None
    )
    first_items = earlier[0]["items"] if earlier else items
    first_accuracy = (
        sum(1 for item in first_items if item["correct"]) / len(first_items) if first_items else None
    )
    since_start = {
        "sessions": program["sessions"],
        "sessions_at_target": program["sessions_at_target"],
        "first_session": program["first_session"],
        "total_seconds": program["total_seconds"],
        "total_items": program["total_items"],
        "rules_seen": program["rules_seen"],
        "rules_solid": program["rules_solid"],
        "rules_total": program["rules_total"],
        "day_streak": streak,
        "first_session_accuracy": first_accuracy,
        "previous_accuracy": previous_accuracy,
        "sections_started": [row["label"] for row in program["by_section"] if row["seen"]],
    }

    target_minutes = session.get("target_minutes", DEFAULT_TARGET_MINUTES)
    target_seconds = target_minutes * 60

    return {
        "session": session["id"],
        "theme": session.get("theme"),
        "note": session.get("note"),
        "source": session.get("source"),
        "ended_by": session.get("ended_by", "manuel"),
        "elapsed_seconds": round(elapsed),
        "active_seconds": round(active),
        "target_minutes": target_minutes,
        "target_reached": elapsed >= target_seconds,
        "seconds_vs_target": round(elapsed - target_seconds),
        "items": len(items),
        "correct": sum(1 for item in items if item["correct"]),
        "justified": sum(1 for item in items if item["justified"]),
        "accuracy": (sum(1 for i in items if i["correct"]) / len(items)) if items else None,
        "topics": topics,
        "promoted": promoted,
        "improved": improved,
        "discovered": discovered,
        "revisit": revisit,
        "best_justified_run": best_run,
        "is_personal_best": best_run > previous_best and best_run >= 3,
        "rules_at_n3": rules_at_n3,
        "next_rules_milestone": _next_milestone(rules_at_n3, MILESTONES_RULES_AT_N3),
        "total_items": total_items,
        "next_items_milestone": _next_milestone(total_items, MILESTONES_ITEMS),
        "day_streak": streak,
        "next_streak_milestone": _next_milestone(streak, MILESTONES_DAY_STREAK),
        "since_start": since_start,
        "next_focus": next_rules(index, state, count=2),
    }


def _session_digest(session: dict) -> dict:
    items = session["items"]
    started = parse_iso(session.get("started_at"))
    ended = parse_iso(session.get("ended_at"))
    elapsed = (ended - started).total_seconds() if started and ended else 0.0
    target = session.get("target_minutes", DEFAULT_TARGET_MINUTES)
    correct = sum(1 for item in items if item["correct"])
    day = parse_iso(session["id"][:10] + "T00:00:00+00:00")
    today = parse_iso(now_iso()[:10] + "T00:00:00+00:00")
    return {
        "id": session["id"],
        "theme": session.get("theme"),
        "ended_by": session.get("ended_by", "manuel"),
        "idle_minutes_at_close": session.get("idle_minutes_at_close"),
        "items": len(items),
        "correct": correct,
        "accuracy": correct / len(items) if items else None,
        "elapsed_seconds": round(elapsed),
        "target_minutes": target,
        "target_reached": elapsed >= target * 60,
        "days_ago": (today - day).days if today and day else None,
        "rules": sorted({item["rule"] for item in items}, key=int),
    }


def resume(index: dict, state: dict, prefs: dict | None = None) -> dict:
    """Où Ella s'est arrêtée, en clôturant d'office une séance abandonnée.

    Point d'entrée quand on ne sait pas où on en est : la séance précédente a
    pu s'interrompre sans qu'Ella dise qu'elle arrêtait.
    """
    after = pref(prefs, "stale_after_minutes") if prefs else DEFAULT_STALE_MINUTES
    closed = autoclose_stale(state, after)
    running = open_session(state)

    open_info = None
    if running is not None:
        started = parse_iso(running["started_at"])
        now = parse_iso(now_iso())
        open_info = {
            "id": running["id"],
            "theme": running.get("theme"),
            "items": len(running["items"]),
            "elapsed_seconds": round((now - started).total_seconds()) if started and now else 0,
            "idle_minutes": round(idle_minutes(running) or 0),
            "target_minutes": running.get("target_minutes", DEFAULT_TARGET_MINUTES),
        }

    past = [s for s in state.get("sessions", []) if s.get("items")]
    last = past[-1] if past else None
    last_info = _session_digest(last) if last and last.get("ended_at") else None

    stopped_on = None
    if last is not None and last["items"]:
        key = last["items"][-1]["rule"]
        st = {**blank_rule_state(), **state.get("rules", {}).get(key, {})}
        rule = index["rules"].get(key, {})
        stopped_on = {
            "rule": key,
            "ref": rule.get("ref", f"Règle {int(key)}"),
            "title": rule.get("title", ""),
            "level": st["level"],
            "mastery": mastery(st),
            "items_on_that_rule": sum(1 for item in last["items"] if item["rule"] == key),
            "finished": is_solid(st),
        }

    return {
        "stale_after_minutes": after,
        "closed_automatically": _session_digest(closed) if closed else None,
        "open_session": open_info,
        "last_session": last_info,
        "stopped_on": stopped_on,
        "focus": next_rules(index, state, count=2),
        "needs_commit": closed is not None,
    }


def program_view(index: dict, state: dict) -> dict:
    """Longitudinal view: what the sessions add up to, out of the 59 rules."""
    sessions = [s for s in state.get("sessions", []) if s.get("items")]
    total_seconds = 0.0
    at_target = 0
    for session in sessions:
        _, active = _item_seconds(session)
        total_seconds += active
        started = parse_iso(session.get("started_at"))
        ended = parse_iso(session.get("ended_at"))
        target = session.get("target_minutes", DEFAULT_TARGET_MINUTES) * 60
        if started and ended and (ended - started).total_seconds() >= target:
            at_target += 1

    rules = state.get("rules", {})
    seen = {key for key, st in rules.items() if st.get("attempts")}
    solid = {
        key for key, st in rules.items() if is_solid({**blank_rule_state(), **st})
    }

    by_section = []
    for section in SECTIONS:
        keys = {key for key, rule in index["rules"].items() if rule["section"] == section}
        by_section.append(
            {
                "section": section,
                "label": SECTION_LABELS[section],
                "total": SECTION_TOTALS[section],
                "seen": len(keys & seen),
                "solid": len(keys & solid),
            }
        )

    return {
        "learner": state.get("learner", "Ella"),
        "grade": state.get("grade", "11e CO"),
        "sessions": len(sessions),
        "sessions_at_target": at_target,
        "target_minutes": DEFAULT_TARGET_MINUTES,
        "first_session": sessions[0]["id"] if sessions else None,
        "last_session": sessions[-1]["id"] if sessions else None,
        "total_seconds": round(total_seconds),
        "total_items": sum(len(s["items"]) for s in sessions),
        "rules_seen": len(seen),
        "rules_solid": len(solid),
        "rules_total": 59,
        "by_section": by_section,
        "day_streak": day_streak(state),
        "next_focus": next_rules(index, state, count=3),
    }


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
    covered_only: bool = False,
) -> list[dict]:
    if section and section not in SECTIONS:
        raise CoachError(f"Section inconnue : {section}. Attendu : {', '.join(SECTIONS)}")

    covered = set(bank_index()) if covered_only else None
    if covered is not None and not covered:
        raise CoachError("Aucune règle couverte par la banque exercises/")

    rows = []
    for key, rule in index["rules"].items():
        if section and rule["section"] != section:
            continue
        if covered is not None and key not in covered:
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
            "mastery_n3": mastery_at({**blank_rule_state(), **st}, "N3"),
            "solid": is_solid({**blank_rule_state(), **st}),
        }
        for key, st in sorted(rules.items())
        if st.get("attempts")
    ]
    weak = sorted(
        (r for r in seen if not r["solid"]),
        key=lambda r: (r["mastery"] or 0.0, int(r["rule"])),
    )[:3]
    solid = [r for r in seen if r["solid"]]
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
