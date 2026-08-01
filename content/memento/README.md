# Contenu mémento (format LLM)

## Fichiers

| Fichier | Usage |
|---------|--------|
| `INDEX.md` | Navigation / table des matières |
| `FULL.md` | Tout le mémento en un seul Markdown (contexte large) |
| `rules/NN-*.md` | Une règle = un fichier (contexte ciblé) |
| `mots-a-savoir.md` | Lexique |
| `mnemoniques.md` | Trucs mnémotechniques |
| `citations.json` | Index généré : ligne → page du livret (citations scriptées) |
| `../source/memento_2021.pdf` | PDF original (autorité) |

## Régénération

```bash
pip install -r scripts/requirements.txt
python scripts/extract_memento.py
```

Fichiers **générés** : ne pas les éditer à la main. Toute correction de fond
passe par le script ou par une relecture vs PDF, et doit rester fidèle au mémento.

Les citations ne se recopient pas à la main : utiliser
`python scripts/coach.py cite <règle> --contains "<texte>"`.
