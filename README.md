# Ella Coach Français

Coach d’orthographe et de grammaire pour Ella, fondé **strictement** sur le Mémento d’orthographe du CO de la Veveyse (2021).

Conçu pour être utilisé au quotidien avec **Claude Code**.

## Contenu pédagogique (contexte LLM)

| Chemin | Description |
|--------|-------------|
| [`content/source/memento_2021.pdf`](content/source/memento_2021.pdf) | PDF original (autorité) |
| [`content/memento/INDEX.md`](content/memento/INDEX.md) | Index des 59 règles |
| [`content/memento/FULL.md`](content/memento/FULL.md) | Mémento complet en Markdown |
| [`content/memento/rules/`](content/memento/rules/) | Une règle = un fichier Markdown |

Régénérer l’extraction : `pip install -r scripts/requirements.txt && python scripts/extract_memento.py`

## État actuel

Phase **spec + extraction mémento** — voir [`docs/SPEC.md`](docs/SPEC.md) et [`docs/DECISIONS.md`](docs/DECISIONS.md).

## Démarrage rapide (coaching)

1. Ouvrir le repo dans Claude Code  
2. Pointer le coach vers `content/memento/` (règle ciblée ou `FULL.md`)  
3. Demander une séance : `Séance 15 min — homophones`
