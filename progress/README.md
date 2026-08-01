# Progression

`ella.json` porte deux choses :

- `rules` — état par règle : tentatives, réussites, séries, niveau courant.
- `sessions` — **journal des séances** : identifiant, thème, horodatages, et un enregistrement par item (règle, juste/faux, justifié, heure, niveau avant/après). C’est ce journal qui rend le récap calculable : temps par sujet, nombre de questions, progrès de la séance.

**Fichier écrit uniquement par script.** Ne pas l’éditer à la main (voir [`../CLAUDE.md`](../CLAUDE.md) §7) :

```bash
python3 scripts/coach.py session start --theme "homophones"   # ouvre le journal
python3 scripts/coach.py record 39 --incorrect                # enregistre un item, calcule le niveau
python3 scripts/coach.py session end                          # clôture + chiffres du récap
python3 scripts/coach.py program                              # couverture des 59 règles
python3 scripts/coach.py next --count 3                       # règles à revoir en priorité
python3 scripts/coach.py report                               # chiffres du bilan par règle
```

Le niveau par règle suit la machine à états de `CLAUDE.md` §4 : départ en **N3**, descente à N2 après 2 erreurs consécutives, N1 après 3, remontée d’un niveau après 2 réussites justifiées.

Pour garder ces données hors du dépôt, ajouter `progress/ella.json` à `.gitignore` et travailler avec `--progress <chemin>`.
