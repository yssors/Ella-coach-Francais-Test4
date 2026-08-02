# Ella Coach Français

Coach d’orthographe et de grammaire pour Ella, **11e année du CO en préparation d’examens**, fondé **strictement** sur le Mémento d’orthographe du CO de la Veveyse (2021).

Conçu pour être utilisé au quotidien avec **Claude Code**.

Contrat du coach : [`CLAUDE.md`](CLAUDE.md) — niveau examen par défaut, citation du mémento (guillemets + règle + page) à chaque réponse, descente de niveau progressive en cas de difficulté.

## Démarrage

**Aucune installation nécessaire pour coacher.** Le contenu du mémento est déjà dans le dépôt et `scripts/coach.py` n’utilise que la bibliothèque standard de Python 3.9+ : le projet démarre tel quel dans une session Claude, locale ou cloud.

```bash
python3 scripts/coach.py doctor     # vérifie l’état du dépôt et affiche les 1res commandes
```

`pymupdf` (`scripts/requirements.txt`) sert **uniquement** à ré-extraire le PDF via `scripts/extract_memento.py`, ce qui n’est utile que si le mémento change.

Puis, dans Claude Code (le contrat `CLAUDE.md` s’applique automatiquement) :

> Séance 30 min — homophones

Déroulé d’une séance de 30 minutes, tel que le coach l’exécute :

```bash
python3 scripts/coach.py resume                       # où en est-on ?
python3 scripts/coach.py session start --theme "leur / leurs" --section homophones
python3 scripts/coach.py plan --items 14 --rules 4 --covered
python3 scripts/coach.py rule 39
python3 scripts/coach.py cite 39 --contains "devant un verbe"
python3 scripts/coach.py items 39 --level N3 --count 4
python3 scripts/coach.py record 39 --justified        # après chaque item
python3 scripts/coach.py session status               # à mi-séance
python3 scripts/coach.py session end                  # récap
git add progress/ && git commit -m "progress: séance du jour" && git push
```

Le dernier pas compte : `progress/` contient la progression et les préférences d’Ella. **Une séance non commitée est une séance perdue** — indispensable en session cloud, où l’espace de travail disparaît à la fin. `record` propose un checkpoint tous les 5 items, au cas où la séance s’arrête sans prévenir.

Ella n’a pas besoin d’annoncer qu’elle arrête : le coach détecte la fin (formule d’arrêt, relances sans réponse, changement de sujet). Une séance laissée ouverte et inactive plus de 20 minutes est clôturée d’office, avec une fin fixée à son dernier item pour que la durée reste juste — et `resume` dit où reprendre.

Trois **hooks Claude Code** (`.claude/settings.json`) automatisent cet enchaînement : `coach.py resume` au démarrage d’une session, `session check` à chaque message d’Ella (silencieux s’il n’y a rien à signaler), et `session autoclose --commit` à la fermeture de la session, qui clôture la séance et enregistre `progress/` dans git.

Séance complète, commande par commande et message par message : [`docs/EXEMPLE-SEANCE.md`](docs/EXEMPLE-SEANCE.md).

## Comment ça marche

Les items sont calibrés **niveau examen 11e (N3)** par défaut, y compris sur les sujets réputés simples ; le coach ne descend en difficulté qu’en réaction à une difficulté observée, et remonte dès deux réussites justifiées.

Chaque séance est encadrée par deux messages : un **encouragement d’ouverture** (un acquis concret rappelé, le programme du jour, l’objectif d’**au moins 30 minutes**) et un récap final qui **commence par un mot de motivation** (aujourd’hui, l’effet cumulé depuis le début, une raison de revenir demain), suivi des informations : temps passé et objectif, nombre de questions, sujets traités, progrès, jalons, objectif suivant. Tout est **journalisé** dans `progress/ella.json`, et `coach.py program` situe ces séances dans le programme complet des 59 règles.

Le LLM rédige, explique et juge les réponses ; **tout ce qui est calculable passe par un script** (voir [`CLAUDE.md`](CLAUDE.md) §7) : citations et pages, niveaux, progression, priorisation, tirages.

## Le système s’adapte à Ella

Ella peut demander que le coaching change — durée, ton, types d’exercices, longueur des explications, thèmes des exemples. Le souhait est **enregistré avec ses mots** et appliqué durablement :

```bash
python3 scripts/coach.py feedback "Les séances de 30 min c'est long, je préfère 20 min" --set target_minutes=20
python3 scripts/coach.py prefs show      # réglages actifs et liste des ajustables
```

Les réglages actifs sont rappelés à chaque `session start`, `plan` et `session end`, pour qu’Ella n’ait jamais à répéter une demande. Après trois séances sans retour, le coach lui demande ce qu’elle voudrait changer.

Sont ajustables : durée et volume de la séance, registre et humour, emojis, longueur des explications et du récap, moment de l’indice, types d’exercices privilégiés ou évités, thèmes des exemples, bloc travaillé, nombre de mots de dictée, mise en avant des séries.

Ne le sont pas, et le script le refuse en proposant une contrepartie : supprimer les citations du mémento, enseigner hors mémento, renoncer au niveau examen, donner la réponse sans essai, mettre une note sur 20, comparer Ella à d’autres élèves, ou dispenser de justification. Détail : [`CLAUDE.md`](CLAUDE.md) §8.

## Contenu

| Chemin | Description |
|--------|-------------|
| [`content/source/memento_2021.pdf`](content/source/memento_2021.pdf) | PDF original (autorité) |
| [`content/memento/INDEX.md`](content/memento/INDEX.md) | Index des 59 règles |
| [`content/memento/FULL.md`](content/memento/FULL.md) | Mémento complet en Markdown |
| [`content/memento/rules/`](content/memento/rules/) | Une règle = un fichier Markdown |
| [`content/memento/citations.json`](content/memento/citations.json) | Index généré : ligne → page du livret |
| [`exercises/`](exercises/) | Banque d’items par règle (règles 34–39 pour l’instant) |
| [`progress/`](progress/) | État d’apprentissage, journal des séances et préférences d’Ella |
| [`.claude/settings.json`](.claude/settings.json) | Hooks : reprise au démarrage, détection d’inactivité, clôture et sauvegarde |

Régénérer l’extraction (seule commande à dépendance externe) :

```bash
python3 -m pip install -r scripts/requirements.txt
python3 scripts/extract_memento.py
```

## Scripts

| Commande | Rôle |
|----------|------|
| `python3 scripts/coach.py doctor` | Vérifie l’installation et affiche les premières commandes |
| `python3 scripts/coach.py cite 39 --contains "devant un verbe"` | Citation littérale + page (jamais recopiée à la main) |
| `python3 scripts/coach.py rule 7` | Règle avec ses lignes citables et leur page |
| `python3 scripts/coach.py items 39 --level N3 --count 4` | Tire des items de la banque, citation attachée |
| `python3 scripts/coach.py verify brouillon.md` | Vérifie qu’une réponse cite le mémento, littéralement et à la bonne page |
| `python3 scripts/coach.py plan --items 14 --section homophones --covered` | Compose une séance (règles, niveaux, nombre d’items) |
| `python3 scripts/coach.py session start --theme "homophones"` | Ouvre le journal, fixe l’objectif de 30 min, sort les chiffres de l’encouragement |
| `python3 scripts/coach.py resume` | Où Ella s’est arrêtée ; clôt d’office une séance abandonnée |
| `python3 scripts/coach.py session status` | Temps écoulé, reste à courir, inactivité |
| `python3 scripts/coach.py record 39 --incorrect` | Enregistre un item, calcule le niveau et la consigne |
| `python3 scripts/coach.py session end` | Clôture et sort les chiffres du récap (motivation d’abord) |
| `python3 scripts/coach.py program` | Vue programme : couverture des 59 règles, temps cumulé, séries |
| `python3 scripts/coach.py feedback "…" --set tone=enjoue` | Enregistre un souhait d’Ella et le réglage qui en découle |
| `python3 scripts/coach.py prefs show` | Réglages actifs, ajustables, et ce qui n’est pas négociable |
| `python3 scripts/coach.py next --count 3` | Règles à revoir en priorité |
| `python3 scripts/coach.py report` | Chiffres du bilan par règle |
| `python3 scripts/coach.py words --count 10 --seed 20260801` | Tirage reproductible de mots à savoir (dictée) |
| `python3 scripts/extract_memento.py` | Régénère `content/memento/` depuis le PDF (seule commande nécessitant `pymupdf`) |
| `python3 scripts/validate_content.py` | Contrôle les 59 règles, l’index de citations, INDEX/FULL, le lexique et la banque d’items |
| `python3 scripts/test_coach.py` | Tests de la logique déterministe |

## État actuel

Utilisable pour les **homophones 34–39** et le **socle accords / analyse 1, 6, 7, 9, 10** (66 items). Le reste des 59 règles est extrait et citable, mais sans items en banque : le coach prépare alors `exercises/` en coulisses (Ella ne voit que « Juste un instant, je prépare la suite ! »), valide, committe, puis tire les items — **jamais d’improvisation en chat** (D29, D30).

Prochaine séance d’Ella : banque déjà prête pour reprendre la **Règle 1** en N3, puis enchaîner sur **6 / 7** (ou 9 / 10) sans attente.

Les deux séances des 29 et 30 juillet 2026 sont dans le suivi : 14 questions, aucune erreur, mais **aucune règle au niveau examen** — items N1, et Ella les a jugés « beaucoup trop simples ».

Spec et décisions : [`docs/SPEC.md`](docs/SPEC.md), [`docs/DECISIONS.md`](docs/DECISIONS.md).
