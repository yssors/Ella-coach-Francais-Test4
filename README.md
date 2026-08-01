# Ella Coach Français

Coach d’orthographe et de grammaire pour Ella, **11e année du CO en préparation d’examens**, fondé **strictement** sur le Mémento d’orthographe du CO de la Veveyse (2021).

Conçu pour être utilisé au quotidien avec **Claude Code**.

Contrat du coach : [`CLAUDE.md`](CLAUDE.md) — niveau examen par défaut, citation du mémento (guillemets + règle + page) à chaque réponse, descente de niveau progressive en cas de difficulté.

## Démarrage

```bash
pip install -r scripts/requirements.txt     # une seule fois (pymupdf, pour l’extraction)
python scripts/coach.py doctor              # vérifie l’installation et affiche les 1res commandes
```

Puis, dans Claude Code (le contrat `CLAUDE.md` s’applique automatiquement) :

> Séance 30 min — homophones

Déroulé d’une séance de 30 minutes, tel que le coach l’exécute :

```bash
python scripts/coach.py session start --theme "leur / leurs" --section homophones
python scripts/coach.py plan --items 14 --rules 4 --covered
python scripts/coach.py rule 39
python scripts/coach.py cite 39 --contains "devant un verbe"
python scripts/coach.py items 39 --level N3 --count 4
python scripts/coach.py record 39 --justified        # après chaque item
python scripts/coach.py session status               # à mi-séance
python scripts/coach.py session end                  # récap
```

Séance complète, commande par commande et message par message : [`docs/EXEMPLE-SEANCE.md`](docs/EXEMPLE-SEANCE.md).

## Comment ça marche

Les items sont calibrés **niveau examen 11e (N3)** par défaut, y compris sur les sujets réputés simples ; le coach ne descend en difficulté qu’en réaction à une difficulté observée, et remonte dès deux réussites justifiées.

Chaque séance est encadrée par deux messages : un **encouragement d’ouverture** (un acquis concret rappelé, le programme du jour, l’objectif d’**au moins 30 minutes**) et un récap final qui **commence par un mot de motivation** (aujourd’hui, l’effet cumulé depuis le début, une raison de revenir demain), suivi des informations : temps passé et objectif, nombre de questions, sujets traités, progrès, jalons, objectif suivant. Tout est **journalisé** dans `progress/ella.json`, et `coach.py program` situe ces séances dans le programme complet des 59 règles.

Le LLM rédige, explique et juge les réponses ; **tout ce qui est calculable passe par un script** (voir [`CLAUDE.md`](CLAUDE.md) §7) : citations et pages, niveaux, progression, priorisation, tirages.

## Contenu

| Chemin | Description |
|--------|-------------|
| [`content/source/memento_2021.pdf`](content/source/memento_2021.pdf) | PDF original (autorité) |
| [`content/memento/INDEX.md`](content/memento/INDEX.md) | Index des 59 règles |
| [`content/memento/FULL.md`](content/memento/FULL.md) | Mémento complet en Markdown |
| [`content/memento/rules/`](content/memento/rules/) | Une règle = un fichier Markdown |
| [`content/memento/citations.json`](content/memento/citations.json) | Index généré : ligne → page du livret |
| [`exercises/`](exercises/) | Banque d’items par règle (règles 34–39 pour l’instant) |
| [`progress/`](progress/) | État d’apprentissage et journal des séances |

Régénérer l’extraction : `python scripts/extract_memento.py`

## Scripts

| Commande | Rôle |
|----------|------|
| `python scripts/coach.py doctor` | Vérifie l’installation et affiche les premières commandes |
| `python scripts/coach.py cite 39 --contains "devant un verbe"` | Citation littérale + page (jamais recopiée à la main) |
| `python scripts/coach.py rule 7` | Règle avec ses lignes citables et leur page |
| `python scripts/coach.py items 39 --level N3 --count 4` | Tire des items de la banque, citation attachée |
| `python scripts/coach.py verify brouillon.md` | Vérifie qu’une réponse cite le mémento, littéralement et à la bonne page |
| `python scripts/coach.py plan --items 14 --section homophones --covered` | Compose une séance (règles, niveaux, nombre d’items) |
| `python scripts/coach.py session start --theme "homophones"` | Ouvre le journal, fixe l’objectif de 30 min, sort les chiffres de l’encouragement |
| `python scripts/coach.py session status` | Temps écoulé et reste à courir avant les 30 min |
| `python scripts/coach.py record 39 --incorrect` | Enregistre un item, calcule le niveau et la consigne |
| `python scripts/coach.py session end` | Clôture et sort les chiffres du récap (motivation d’abord) |
| `python scripts/coach.py program` | Vue programme : couverture des 59 règles, temps cumulé, séries |
| `python scripts/coach.py next --count 3` | Règles à revoir en priorité |
| `python scripts/coach.py report` | Chiffres du bilan par règle |
| `python scripts/coach.py words --count 10 --seed 20260801` | Tirage reproductible de mots à savoir (dictée) |
| `python scripts/extract_memento.py` | Régénère `content/memento/` depuis le PDF |
| `python scripts/validate_content.py` | Contrôle les 59 règles, l’index de citations, INDEX/FULL, le lexique et la banque d’items |
| `python scripts/test_coach.py` | Tests de la logique déterministe |

## État actuel

Utilisable pour le bloc **homophones 34–39** (36 items). Le reste des 59 règles est extrait et citable, mais sans items en banque : le coach doit alors les rédiger au niveau N3.

Spec et décisions : [`docs/SPEC.md`](docs/SPEC.md), [`docs/DECISIONS.md`](docs/DECISIONS.md).
