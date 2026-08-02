# Banque d’exercices

Un fichier par règle : `NN-slug.json`, calé sur `content/memento/rules/NN-slug.md`.

Tirage par script (jamais à la main) :

```bash
python3 scripts/coach.py items 38 --level N3 --count 4 --seed 20260801
```

Le script attache à chaque item la **citation littérale du mémento avec sa page**, calculée depuis `cite`.

## Schéma

```json
{
  "rule": "38",
  "ref": "Règle 38",
  "title": "la / l’a / l’as / là / las",
  "items": [
    {
      "id": "38-n3-02",
      "level": "N3",
      "type": "corriger",
      "prompt": "Corrige : « … »",
      "answer": "…",
      "rule_ids": ["38", "07"],
      "traps": ["trait d’union de « ce jour-là »"],
      "explanation": "…",
      "cite": { "rule": "38", "contains": "Ne pas oublier le trait" }
    }
  ]
}
```

| Champ | Rôle |
|-------|------|
| `id` | Unique dans toute la banque, préfixé par le numéro de règle |
| `level` | `N3` (examen, défaut), `N2` (application), `N1` (consolidation) |
| `type` | `choix`, `completer`, `corriger`, `expliquer`, `transformer`, `dictee` |
| `prompt` | Énoncé tel qu’il sera posé à Ella |
| `answer` | Réponse attendue — **ne jamais l’afficher avant sa tentative** |
| `rule_ids` | Toutes les règles mobilisées, la règle du fichier comprise |
| `traps` | Pièges volontaires : ce qui fait le niveau examen |
| `explanation` | Correction courte, hors citation |
| `cite` | `{rule, contains}` : le script en produit la citation + la page |

## Règles de rédaction

1. **Niveau N3 par défaut** : au moins 2 règles combinées **ou** un piège explicite (`traps`). C’est contrôlé par `scripts/validate_content.py`.
2. **3 items N3 minimum par règle** (critère de `docs/SPEC.md` §7), plus un filet N2 et N1.
3. Rien qui n’existe pas dans le mémento : `cite.contains` doit se retrouver mot pour mot dans la règle, sinon la validation échoue.
4. Quand une phrase pourrait s’écrire de deux façons (`ces` / `ses`), **lever l’ambiguïté** dans l’énoncé — par exemple `(les siennes)`.

## Contrôle

```bash
python3 scripts/validate_content.py
```

Vérifie le schéma, l’unicité des identifiants, l’existence des règles citées, la résolution de chaque `cite`, le niveau des items et la couverture minimale.

## Couverture actuelle

- Homophones (D1) : règles **34 à 39**, 6 items par règle (4 N3, 1 N2, 1 N1).
- Socle prochaine séance : règles **1, 6, 7, 9, 10** (même volume) — reprise immédiate sans rédaction à chaud.

**Extension (D29)** : si une règle n’a pas encore de fichier, le coach la rédige ici **avant** toute séance sur cette règle — Ella ne voit que l’attente (D30), validation et commit en coulisses — jamais d’item improvisé en chat.
