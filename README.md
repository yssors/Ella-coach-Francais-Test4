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

Régénérer l’extraction : `pip install -r scripts/requirements.txt && python scripts/extract_memento.py`

## État actuel

Phase **spec + extraction mémento + contrat coach** — voir [`docs/SPEC.md`](docs/SPEC.md) et [`docs/DECISIONS.md`](docs/DECISIONS.md).

## Démarrage rapide (coaching)

1. Ouvrir le repo dans Claude Code (le contrat [`CLAUDE.md`](CLAUDE.md) s’applique automatiquement)  
2. Pointer le coach vers `content/memento/` (règle ciblée ou `FULL.md`)  
3. Demander une séance : `Séance 15 min — homophones`

Les items sont calibrés **niveau examen 11e (N3)** par défaut, y compris sur les sujets réputés simples ; le coach ne descend en difficulté qu’en réaction à une difficulté observée, et remonte dès deux réussites justifiées.
