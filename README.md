# Ella Coach Français

Coach d’orthographe et de grammaire pour Ella, **11e année du CO en préparation d’examens**, fondé **strictement** sur le Mémento d’orthographe du CO de la Veveyse (2021).

Conçu pour être utilisé au quotidien avec **Claude Code**.

Contrat du coach : [`CLAUDE.md`](CLAUDE.md) — niveau examen par défaut, citation du mémento (guillemets + règle + page) à chaque réponse, descente de niveau progressive en cas de difficulté.

## Contenu pédagogique (contexte LLM)

| Chemin | Description |
|--------|-------------|
| [`content/source/memento_2021.pdf`](content/source/memento_2021.pdf) | PDF original (autorité) |
| [`content/memento/INDEX.md`](content/memento/INDEX.md) | Index des 59 règles |
| [`content/memento/FULL.md`](content/memento/FULL.md) | Mémento complet en Markdown |
| [`content/memento/rules/`](content/memento/rules/) | Une règle = un fichier Markdown |
| [`content/memento/citations.json`](content/memento/citations.json) | Index généré : ligne → page du livret |

Régénérer l’extraction : `pip install -r scripts/requirements.txt && python scripts/extract_memento.py`

## Scripts — toutes les actions déterministes

Le LLM rédige et explique ; **tout ce qui est calculable passe par un script** (voir [`CLAUDE.md`](CLAUDE.md) §7).

| Commande | Rôle |
|----------|------|
| `python scripts/coach.py cite 39 --contains "devant un verbe"` | Citation littérale + page (jamais recopiée à la main) |
| `python scripts/coach.py rule 7` | Règle avec ses lignes citables et leur page |
| `python scripts/coach.py verify brouillon.md` | Vérifie qu’une réponse cite le mémento, littéralement et à la bonne page |
| `python scripts/coach.py plan --items 8 --section homophones` | Compose une séance (règles, niveaux, nombre d’items) |
| `python scripts/coach.py session start --theme "homophones"` | Ouvre le journal, fixe l’objectif de 30 min et sort les chiffres de l’encouragement d’ouverture |
| `python scripts/coach.py session status` | Temps écoulé et reste à courir avant les 30 min |
| `python scripts/coach.py record 39 --incorrect` | Enregistre un item, calcule le niveau et la consigne |
| `python scripts/coach.py session end` | Clôture et sort les chiffres du récap (durée, questions, sujets, progrès, jalons, cumul depuis le début) |
| `python scripts/coach.py program` | Vue programme : couverture des 59 règles, temps cumulé, séries |
| `python scripts/coach.py next --count 3` | Règles à revoir en priorité |
| `python scripts/coach.py report` | Chiffres du bilan par règle |
| `python scripts/coach.py words --count 10 --seed 20260801` | Tirage reproductible de mots à savoir (dictée) |
| `python scripts/extract_memento.py` | Régénère `content/memento/` depuis le PDF |
| `python scripts/validate_content.py` | Contrôle 59 règles, index de citations, INDEX/FULL, lexique |
| `python scripts/test_coach.py` | Tests de la logique déterministe |

## État actuel

Phase **spec + extraction mémento + contrat coach** — voir [`docs/SPEC.md`](docs/SPEC.md) et [`docs/DECISIONS.md`](docs/DECISIONS.md).

## Démarrage rapide (coaching)

1. Ouvrir le repo dans Claude Code (le contrat [`CLAUDE.md`](CLAUDE.md) s’applique automatiquement)  
2. Pointer le coach vers `content/memento/` (règle ciblée ou `FULL.md`)  
3. Demander une séance : `Séance 30 min — homophones`

Les items sont calibrés **niveau examen 11e (N3)** par défaut, y compris sur les sujets réputés simples ; le coach ne descend en difficulté qu’en réaction à une difficulté observée, et remonte dès deux réussites justifiées.

Chaque séance est encadrée par deux messages : un **encouragement d’ouverture** (un acquis concret rappelé, le programme du jour, l’objectif d’**au moins 30 minutes**) et un récap final qui **commence par un mot de motivation** (aujourd’hui, l’effet cumulé depuis le début, une raison de revenir demain), suivi des informations : temps passé et objectif, nombre de questions, sujets traités, progrès, jalons, objectif suivant. Tout est **journalisé** dans `progress/ella.json`, et `coach.py program` situe ces séances dans le programme complet des 59 règles.
