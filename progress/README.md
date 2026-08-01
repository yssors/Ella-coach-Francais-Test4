# Progression

`ella.json` porte deux choses :

- `rules` — état par règle : tentatives, réussites, séries, niveau courant.
- `sessions` — **journal des séances** : identifiant, thème, horodatages, objectif de durée, et un enregistrement par item (règle, juste/faux, justifié, heure, niveau avant/après). C’est ce journal qui rend le récap calculable : temps par sujet, nombre de questions, progrès de la séance. Chaque séance close peut aussi porter `journal` (`recap`, `motivation`) pour le tableau lisible.

`journal-seances.md` — **tableau Markdown** (date, début, fin, durée, récap, analyse), régénéré par script à chaque clôture. Ne pas l’éditer à la main.

`preferences.json` porte la **personnalisation demandée par Ella** :

- `values` — réglages en vigueur (durée, ton, types d’exercices, thèmes des exemples…).
- `history` — chaque retour d’Ella, mot pour mot, horodaté, rattaché à sa séance, avec le changement obtenu et un statut `applique`, `note` ou `refuse`.

**Fichier écrit uniquement par script.** Ne pas l’éditer à la main (voir [`../CLAUDE.md`](../CLAUDE.md) §7) :

```bash
python3 scripts/coach.py session start --theme "homophones"   # ouvre le journal
python3 scripts/coach.py record 39 --incorrect                # enregistre un item, calcule le niveau
python3 scripts/coach.py session end --recap "…" --motivation tres  # clôture + chiffres + journal MD
python3 scripts/coach.py session journal --id … --recap "…" --motivation peu  # compléter après autoclose
python3 scripts/coach.py program                              # couverture des 59 règles
python3 scripts/coach.py next --count 3                       # règles à revoir en priorité
python3 scripts/coach.py report                               # chiffres du bilan par règle
python3 scripts/coach.py feedback "…" --set target_minutes=20 # souhait d’Ella + réglage
python3 scripts/coach.py prefs show                           # réglages actifs
```

Le niveau par règle suit la machine à états de `CLAUDE.md` §4 : départ en **N3**, descente à N2 après 2 erreurs consécutives, N1 après 3, remontée d’un niveau après 2 réussites justifiées.

## Conserver une séance

Ces fichiers sont versionnés : **une séance non commitée est une séance perdue** (l’espace de travail d’une session cloud disparaît à la fin).

```bash
git add progress/ && git commit -m "progress: séance du jour" && git push
```

Pour garder ces données hors du dépôt, ajouter `progress/ella.json` à `.gitignore` et travailler avec `--progress <chemin>`.
