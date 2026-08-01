# Progression

`ella.json` est l’état d’apprentissage : tentatives, réussites, séries, niveau courant par règle.

**Fichier écrit uniquement par script.** Ne pas l’éditer à la main (voir [`../CLAUDE.md`](../CLAUDE.md) §7) :

```bash
python scripts/coach.py record 39 --incorrect      # enregistre un item, calcule le niveau
python scripts/coach.py next --count 3             # règles à revoir en priorité
python scripts/coach.py report                     # chiffres du bilan
```

Le niveau par règle suit la machine à états de `CLAUDE.md` §4 : départ en **N3**, descente à N2 après 2 erreurs consécutives, N1 après 3, remontée d’un niveau après 2 réussites justifiées.

Pour garder ces données hors du dépôt, ajouter `progress/ella.json` à `.gitignore` et travailler avec `--progress <chemin>`.
