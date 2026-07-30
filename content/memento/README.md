# Contenu mémento (format LLM)

## Fichiers

| Fichier | Usage |
|---------|--------|
| `INDEX.md` | Navigation / table des matières |
| `FULL.md` | Tout le mémento en un seul Markdown (contexte large) |
| `rules/NN-*.md` | Une règle = un fichier (contexte ciblé) |
| `mots-a-savoir.md` | Lexique |
| `mnemoniques.md` | Trucs mnémotechniques |
| `../source/memento_2021.pdf` | PDF original (autorité) |

## Régénération

```bash
pip install pymupdf
python scripts/extract_memento.py
```

Ne pas éditer manuellement le fond des règles sans relecture vs PDF :
toute correction de fond doit rester fidèle au mémento.
