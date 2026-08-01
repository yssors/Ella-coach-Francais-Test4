# Source pédagogique

## Document de référence (autorité unique)

- **Titre :** Mémento d’orthographe — Cycle d’Orientation de la Veveyse  
- **Date :** Juin 2021  
- **Fichier local :** [`memento_2021.pdf`](memento_2021.pdf)  
- **URL d’origine :** https://coveveyse.ch/wp-content/uploads/2024/03/memento_2021.pdf  
- **Illustrations / couverture :** Christophe Genoud  

## Extraction LLM

Le PDF est extrait en Markdown structuré sous [`../memento/`](../memento/) :

| Fichier | Rôle |
|---------|------|
| `../memento/INDEX.md` | Table des matières |
| `../memento/FULL.md` | Mémento complet (un seul fichier) |
| `../memento/rules/NN-*.md` | Une règle = un fichier (contexte ciblé) |
| `../memento/mots-a-savoir.md` | Lexique |
| `../memento/mnemoniques.md` | Trucs mnémotechniques |

Régénération (utile seulement si le PDF change ; seule étape du dépôt à dépendance externe) :

```bash
python3 -m pip install -r scripts/requirements.txt
python3 scripts/extract_memento.py
```

## Règle d’usage dans ce projet

1. Toute règle enseignée, expliquée ou testée **doit** provenir de ce mémento.
2. Les reformulations sont autorisées pour la clarté ; **l’ajout de cas ou d’exceptions absents du mémento est interdit**.
3. En cas de doute d’extraction : comparer avec le PDF local et corriger via le script / relecture.

## Structure du mémento (aperçu)

- Règles générales : 1–5  
- Accords : 6–15  
- Débuts de mots : 16–20  
- Terminaisons : 21–33  
- Homophones : 34–59  
- Mots à savoir  
- Trucs mnémotechniques  

## Licence / droits

Usage pédagogique personnel dans le cadre familial. Ne pas redistribuer le PDF tel quel hors du cadre prévu par l’établissement d’origine. Le Markdown du repo est une **extraction traçable** pour le coaching, pas une republication graphique du PDF.
