# Spec — Ella Coach Français

> Statut : **brouillon v0.1** — à valider ensemble avant implémentation  
> Source de vérité pédagogique : [Mémento d’orthographe CO de la Veveyse (juin 2021)](https://coveveyse.ch/wp-content/uploads/2024/03/memento_2021.pdf)  
> Usage cible : projet local piloté avec **Claude Code** (et éventuellement Cursor)

---

## 1. Vision

Un coach d’orthographe et de grammaire pour Ella (élève de Cycle d’Orientation) qui :

1. **s’appuie strictement** sur le mémento CO Veveyse (règles, exemples, exceptions, trucs mnémotechniques) ;
2. **ne invente pas** de règles concurrentes (ni « français scolaire français », ni variantes hors mémento) ;
3. propose des **séances de coaching** (explication → exercice → feedback → suivi) ;
4. reste **utilisable quotidiennement** via Claude Code (conversation + fichiers du repo).

---

## 2. Principes non négociables

| # | Principe | Implication |
|---|----------|-------------|
| P1 | Mémento = seule autorité | Toute explication de règle doit citer une règle numérotée du mémento (1–59) ou la section « Mots à savoir ». |
| P2 | Pas d’invention | Si le mémento est silencieux / ambigu, le coach le dit et propose une formulation prudente, sans inventer une « règle ». |
| P3 | Pédagogie active | Le coach ne donne pas la réponse d’abord : question guidée → rappel de règle → correction. |
| P4 | Français suisse scolaire | Terminologie du mémento (CVD, CVI, etc.) préservée. |
| P5 | Traçabilité | Chaque item d’exercice référence `rule_id` + extrait / résumé issu du contenu structuré. |
| P6 | Citation systématique | Chaque réponse du coach cite le mémento **mot pour mot entre guillemets**, avec numéro de règle et page (`booklet_pages`). |
| P7 | Niveau examen | Difficulté calibrée 11e année par défaut, y compris sur les sujets réputés simples. |
| P8 | Déterminisme scripté | Toute action calculable (citation, page, niveau, progression, priorisation, tirage) est exécutée par un script, jamais par le LLM. |

---

## 3. Utilisateurs et scénarios

### 3.1 Personas

- **Ella** — élève de **11e année CO en préparation d’examens** ; utilise le coach pour s’entraîner (séances courtes, feedback clair, niveau examen).
- **Parent / tuteur** — configure le rythme, voit la progression, peut demander un bilan.

### 3.2 Scénarios prioritaires (MVP)

| ID | Scénario | Critère de succès |
|----|----------|-------------------|
| S1 | Séance libre | Ella dit « on travaille les homophones » → coach propose 1 règle, 5–10 items, feedback. |
| S2 | Séance ciblée | « Règle 7, participes passés » → explication fidèle + exercices. |
| S3 | Diagnostic | Texte d’Ella → erreurs mappées aux règles du mémento + plan de révision. |
| S4 | Révision espacée | Coach priorise les règles où Ella a encore des erreurs. |
| S5 | Quiz « mots à savoir » | Orthographe de listes issues de la section dédiée. |

### 3.3 Hors scope MVP (v2+)

- Interface web / app mobile dédiée
- Compte multi-élèves / salle de classe
- Génération vocale
- Correction automatique « magique » hors corpus structuré

---

## 4. Contenu pédagogique (source)

### 4.1 Catalogue des règles (memento)

| Bloc | Règles | Thème |
|------|--------|--------|
| Règles générales | 1–5 | Sujet/CVD/CVI, coupure, accents, mb/mm/mp, adverbes en -ment |
| Accords | 6–15 | Verbe/sujet, PP, pluriel/féminin noms & adjectifs, couleurs, numéraux |
| Débuts de mots | 16–20 | ac-, af-, ap-, at-, ir- |
| Terminaisons | 21–33 | -é/-er, -el/-elle, -eur, /i/, /o/, -oir/-oire, -té, -s… |
| Homophones | 34–59 | a/à, et/est, ce/se, leur(s), tout, etc. + part. présents |
| Lexique | — | « Mots à savoir » |
| Annexes | — | Trucs mnémotechniques |

### 4.2 Contenu extrait pour LLM (en place)

Le PDF local `content/source/memento_2021.pdf` est extrait en Markdown optimisé contexte :

```
content/
  source/memento_2021.pdf          # autorité
  memento/
    INDEX.md                       # navigation
    FULL.md                        # tout le mémento
    rules/NN-slug.md               # 59 fichiers (frontmatter YAML + corps)
    mots-a-savoir.md
    mnemoniques.md
```

Chaque règle :

```yaml
---
id: 07
slug: participes-passes
title: "Accord des participes passés"
section: accords
booklet_pages: [11, 12]
memento_ref: "Règle 7"
---
# Règle 7 — …
# corps fidèle extrait du PDF
```

**Usage Claude Code :** charger `rules/NN-*.md` pour une séance ciblée ; `FULL.md` seulement si besoin d’un panorama.

**Règle d’or :** le corps Markdown doit rester traçable au PDF. Reformulation pédagogique OK en séance ; ajout de cas hors mémento = interdit.

Script : `scripts/extract_memento.py`.

### 4.3 Exercices

Types MVP :

1. **Choix forcé** (homophones : a / à)
2. **Compléter / accorder** (genre, nombre, PP)
3. **Trouver et corriger** dans une phrase
4. **Expliquer** (« quelle règle ? ») — mode coaching fort
5. **Dictée courte** (mots à savoir + 1 règle)

Banque en place : `exercises/NN-slug.json`, un fichier par règle, tirage par `coach.py items` (D19). Couverture actuelle : **règles 34 à 39**, 6 items par règle (4 N3, 1 N2, 1 N1). **Aucun item improvisé en chat** : règle sans banque → rédaction dans `exercises/`, validation, commit, puis tirage (D29).

Chaque item : `id`, `level` (`N1` | `N2` | `N3`), `type`, `prompt`, `answer`, `rule_ids[]`, `traps[]`, `explanation`, et `cite` (`{rule, contains}`) — d’où le script tire la citation littérale et sa page. Détail du schéma : [`../exercises/README.md`](../exercises/README.md).

#### Niveaux de difficulté (D9)

| Niveau | Usage | Caractéristiques |
|--------|-------|------------------|
| N3 — Examen | **défaut** | 2–3 règles combinées, au moins un distracteur, justification exigée |
| N2 — Application | après 2 erreurs consécutives sur la même règle | phrase complète, une règle dominante, sans indice |
| N1 — Consolidation | après 3 erreurs, ou prérequis manquant | item isolé, une seule opération, exemple du mémento fourni |

La banque d’exercices doit être majoritairement **N3** : un item N1/N2 n’existe que comme filet de sécurité, pas comme point d’entrée. Détail des leviers de calibrage : [`../CLAUDE.md`](../CLAUDE.md) §3. La contrainte est **contrôlée** : `validate_content.py` refuse un item N3 sans règle combinée ni piège explicite, et exige 3 items N3 minimum par règle couverte.

---

## 5. Expérience coach (comportement Claude Code)

### 5.1 Fichier d’instructions agent

Le repo expose [`../CLAUDE.md`](../CLAUDE.md) (miroir Cursor : `.cursor/rules/ella-coach.mdc`) qui impose :

1. Charger / consulter `content/memento/rules/` avant d’expliquer.
2. Toujours nommer la règle (« Règle 39 — leur / leurs ») et la **citer mot pour mot avec sa page** :
   `> « … » — Mémento CO Veveyse (juin 2021), Règle 39, p. 29`
3. Calibrer les items au **niveau N3 (examen 11e)** par défaut, même sur un sujet simple.
4. Dérouler le **loop pédagogique** :
   - rappel bref de la règle (citation obligatoire) ;
   - 1 exemple du mémento ;
   - exercice(s) ;
   - feedback : correct / incorrect + *pourquoi* via la citation ;
   - 2 erreurs consécutives → N2 ; 3 erreurs → N1 + prérequis (ex. règle 1 avant 6/7) ; 2 réussites justifiées → remontée d’un niveau.
5. Ton : sobre et direct par défaut ; patience et découpage en cas de difficulté ; humour ciblé sur les passages difficiles (jamais sur Ella).
6. En fin de séance : 3 lignes de bilan + règles à revoir + niveau atteint.

### 5.2 Commandes / prompts utilisateur (conventions)

| Intention | Exemple de prompt |
|-----------|-------------------|
| Démarrer | `Séance 30 min — homophones faibles` |
| Cibler | `Règle 7, niveau examen, 8 items` |
| Diagnostiquer | `Corrige ce texte selon le mémento : …` |
| Bilan | `Où en suis-je sur les accords ?` |
| Parent | `Bilan parent de la semaine` |

### 5.3 Répartition LLM / script (P8, D12)

Le LLM n’est utilisé que pour ce qui demande du jugement. Tout le reste est du calcul, donc scripté et testable.

| Exécuté par script (`scripts/`) | Laissé au LLM |
|---------------------------------|---------------|
| Citation littérale + page (`coach.py cite`) | Rédaction des items au niveau visé |
| Vérification d’une réponse (`coach.py verify`) | Jugement de la réponse d’Ella |
| Composition de séance (`coach.py plan`) | Explication et reformulation pédagogique |
| Niveau et progression (`coach.py record`, `next`, `report`) | Ton, moment d’une touche d’humour |
| Journal de séance, chiffres de l’ouverture et du récap (`coach.py session`) | Formulation de l’encouragement d’ouverture et du récap ; jugement `--motivation` pour le journal MD |
| Tableau `progress/journal-seances.md` (régénéré) | Texte `--recap` passé à `session end` / `session journal` |
| Préférences et journal des retours (`coach.py feedback`, `prefs`) | Reformuler le souhait d’Ella et le traduire en réglage |
| Vue programme (`coach.py program`) | Choix du prochain thème avec Ella |
| Tirage de mots pour dictée (`coach.py words`) | Formulation du bilan |
| Extraction et validation du contenu (`extract_memento.py`, `validate_content.py`) | — |

Conséquence sur le contenu : `content/memento/citations.json` (généré) associe **chaque ligne citable à sa page du livret**, ce qui rend la page d’une citation calculable au lieu d’être devinée — y compris pour les règles à cheval sur deux pages (6, 7, 8, 9, 10, 21).

### 5.4 Suivi de progression

Fichier local versionnable (gitignored optionnel pour données perso), **écrit uniquement par les scripts** :

`progress/ella.json` — schéma :

```json
{
  "learner": "Ella",
  "grade": "11e CO",
  "default_level": "N3",
  "updated_at": "ISO-8601",
  "rules": {
    "07": { "attempts": 12, "correct": 7, "streak": 2, "error_streak": 0,
            "justified_streak": 1, "level": "N2", "last_seen": "…" }
  },
  "sessions": [
    {
      "id": "2026-08-01-1",
      "theme": "homophones",
      "section": "homophones",
      "started_at": "ISO-8601",
      "ended_at": "ISO-8601",
      "target_minutes": 30,
      "items": [
        { "rule": "39", "correct": false, "justified": false, "at": "ISO-8601",
          "level_before": "N3", "level_after": "N3" }
      ],
      "journal": { "recap": "…", "motivation": "tres" }
    }
  ]
}
```

`error_streak` et `justified_streak` portent la machine à états du §5.1 (descente / remontée de niveau) ; `level` est le niveau courant de la règle. `by_level` compte séparément les tentatives et réussites **par niveau d’item** (D26) : une règle n’est « acquise au niveau examen » qu’après au moins 3 items N3 réussis à 80 %, si bien qu’une série de questions faciles ne peut pas simuler une maîtrise. Chaque item du journal porte son `item_level` réel. Une séance close peut aussi porter `journal` (`recap`, `motivation`) pour le tableau Markdown parent.

Priorisation (`coach.py next`) : faiblesse (`1 - correct/attempts`) + pénalité de niveau + difficulté de la règle + récence.

### 5.5 Séances et programme longitudinal (D13, D14, D28)

Un item n’existe que dans une séance : `coach.py session start` ouvre le journal, `record` y rattache chaque item avec son horodatage et son niveau avant/après, `session end --recap --motivation` clôture, sort les chiffres du récap et régénère `progress/journal-seances.md` (D28).

Ce que le journal rend calculable, donc fiable :

| Donnée du récap | Calcul |
|-----------------|--------|
| Temps total | `ended_at - started_at` |
| Temps par sujet | somme des intervalles entre items, attribués à la règle de l’item, **écarts > 5 min ignorés** (pause, pas du travail) |
| Nombre de questions | items de la séance, dont justes et justifiées |
| Sujets traités | règles distinctes de la séance, avec le nombre d’items et le temps |
| Progrès | taux de réussite avant / après la séance par règle, changements de niveau, règles découvertes |
| Séries | meilleure suite de réponses justifiées, record personnel, jours consécutifs travaillés |
| Jalons | règles au niveau examen sur 59, paliers de questions, paliers de série |
| Objectif de durée | `target_minutes` de la séance (30 par défaut), atteint ou non, écart en minutes |
| Depuis le début | séances, temps cumulé, questions, séances ayant atteint les 30 min, règles vues et au niveau examen sur 59, blocs entamés, réussite des séances précédentes et de la première séance |
| Objectif suivant | `next_rules` (deux propositions à soumettre au choix d’Ella) |

**Journal Markdown (D28).** `progress/journal-seances.md` est un tableau lisible (date, début, fin, durée, récap, analyse), **régénéré** depuis `sessions[]` à chaque clôture — jamais édité à la main. Mode hybride : le script calcule les colonnes factuelles et compose l’analyse (durée + règles travaillées + libellé) ; le coach fournit `--recap` et `--motivation pas|peu|tres`. Après autoclose sans texte : `session journal --id …` complète la ligne.

`coach.py program` agrège les séances : nombre de séances, temps cumulé, couverture des 59 règles bloc par bloc, règles au niveau examen. C’est ce qui transforme des séances isolées en **programme de préparation d’examen** et sert de base au bilan parent.

**Fin non annoncée (D24).** Une séance s’interrompt souvent sans qu’Ella le dise. La fin est donc **détectée**, pas déclarée :

| Situation | Traitement |
|-----------|------------|
| Formule d’arrêt, deux relances sans réponse, changement de sujet durable | `session end` immédiat, puis récap et commit |
| Séance restée ouverte, inactive depuis plus de `stale_after_minutes` (20 par défaut, réglable) | `coach.py resume` ou `session start` la clôt d’office |
| Durée d’une séance close d’office | Fixée à l’heure de son **dernier item**, pas à l’instant de la clôture : la durée mesurée reste juste |
| Reprise après interruption | `coach.py resume` dit où Ella s’est arrêtée (dernière règle, niveau, réussite) et si son récap reste à livrer |

`coach.py resume` est le point d’entrée quand l’état est inconnu ; `session status` signale une inactivité de plus de 5 minutes et propose la clôture au-delà du seuil.

**Automatisation par hooks (D25).** `.claude/settings.json` câble la détection sur les événements de Claude Code, pour qu’elle ne dépende pas de la discipline du coach :

| Hook | Commande | Rôle |
|------|----------|------|
| `SessionStart` | `coach.py resume` | L’état d’Ella est injecté dans le contexte au démarrage (stdout d’un hook `SessionStart` est ajouté au contexte) |
| `UserPromptSubmit` | `coach.py session check` | À chaque message, clôt d’office une séance devenue inactive ; **aucune sortie** s’il n’y a rien à signaler |
| `SessionEnd` | `coach.py session autoclose --commit` | Clôture la séance en cours et enregistre `progress/` dans git ; `timeout` explicite, le budget par défaut de `SessionEnd` étant de 1,5 s |

Limite structurelle assumée : **aucun hook ne se déclenche pendant le silence**. Tant qu’Ella n’écrit rien et que la session reste ouverte, aucun code ne tourne. D’où l’antidatage de la clôture au dernier item : le journal devient identique à ce qu’il aurait été si la fermeture avait eu lieu au bon moment. `scripts/test_coach.py` vérifie que chaque commande de hook correspond à une sous-commande réelle et que `SessionEnd` dispose d’un délai suffisant.

**Persistance (D23) :** `progress/` fait partie du dépôt ; une séance doit être commitée pour exister. En session cloud l’espace de travail est éphémère, donc `session end` rappelle `git add progress/ && git commit && git push`, le contrat en fait la dernière étape obligatoire de la séance (§6.4 de `CLAUDE.md`), et `record` propose un checkpoint tous les 5 items — une séance abandonnée ne perd ainsi que ses derniers items.

Leviers de motivation retenus pour le récap (§6.1 de `CLAUDE.md`) : progression visible et finie (X/59), séries et records personnels, erreur reformulée en acquis, point fort nommé précisément, objectif court laissé au choix d’Ella. Écartés : note sur 20, moyenne globale, comparaison entre élèves, éloge systématique.

Le récap **commence** par un **mot de motivation de 2 à 4 phrases** (D15, D17), et les informations chiffrées viennent ensuite : Ella lit la première phrase, pas la dernière. Ce mot articule trois temps — ce qui a été fait aujourd’hui (dont la durée par rapport à l’objectif de 30 min), l’effet cumulé depuis le début (une séance de 30 min paraît peu, 2 h 30 et 12 règles se voient), et une raison concrète de revenir le lendemain. Ton enjoué et complice ; le script fournit les chiffres, le LLM la formulation — qui doit **changer à chaque séance**, un texte répété cessant d’être lu.

La séance s’**ouvre** aussi par un message (D18) : 2 à 3 phrases qui rappellent un acquis concret (dernière séance, élan, règles au niveau examen), annoncent le programme du jour, puis l’objectif de durée. `coach.py session start` en fournit les chiffres — dernière séance et son ancienneté, jours consécutifs, cumul, palier à portée, règles restées à consolider — et distingue trois cas : séance suivante, reprise après une pause (accueil sans reproche), toute première séance.

Attente de durée (D16) : **30 minutes minimum par séance**, annoncées à l’ouverture (« C’est parti pour la séance d’aujourd’hui ! On s’encourage : au moins 30 minutes, et plus si possible. »). `coach.py session status` donne le temps écoulé et le reste à courir pour relancer en cours de séance ; `session end` indique si l’objectif est atteint, et `program` le taux de séances qui l’ont atteint. Une séance plus courte n’est jamais reprochée : on nomme ce qui a été fait et on pose l’objectif suivant.

Le coach encadre donc chaque séance par deux messages calculés puis rédigés : **encouragement à l’ouverture**, **mot de motivation en tête du récap**.

### 5.6 Personnalisation par Ella (D21, D22)

Le système évolue selon ce qu’Ella exprime. Un souhait est **enregistré mot pour mot** puis appliqué durablement :

```bash
python3 scripts/coach.py feedback "Les séances de 30 min c'est long, je préfère 20 min" --set target_minutes=20
```

`progress/preferences.json` porte deux choses : `values` (les réglages en vigueur) et `history` (chaque retour d’Ella, horodaté, rattaché à sa séance, avec le changement obtenu et un statut `applique` / `note` / `refuse`). Le fichier est écrit **uniquement par script**, et `validate_content.py` refuse une valeur invalide ou une clé non réglable — un fichier édité à la main ne passe pas inaperçu.

| Ajustable | Bornes |
|-----------|--------|
| `target_minutes`, `items_per_session` | 10–60 min, 6–30 items |
| `tone`, `humour`, `emoji` | registre, fréquence d’humour, emojis (non par défaut) |
| `explanation_length`, `recap_length` | courte/détaillée, court/détaillé |
| `hint_after` | 1–3 tentatives avant l’indice |
| `preferred_types`, `avoid_types` | parmi les 6 types d’items |
| `example_topics` | 5 thèmes au maximum |
| `session_focus`, `dictation_words`, `celebrate_streaks` | bloc par défaut, 5–20 mots, oui/non |

Un réglage d’Ella **prime sur les valeurs par défaut du contrat** (ton du §5, durée du §6.0). Il est appliqué automatiquement par les scripts (`session start` prend `target_minutes`, `plan` prend `items_per_session`, `items` ordonne selon les types préférés, `words` prend `dictation_words`) et rappelé dans les sorties pour que le LLM applique le reste.

Sept demandes restent hors négociation : citation du mémento, source unique, niveau examen par défaut, essai avant la réponse, note sur 20, comparaison entre élèves, justification exigée. Le script les refuse, propose une **contrepartie** concrète, et journalise quand même la demande — un besoin refusé reste une information produit.

Enfin, le silence n’est pas un accord : après **3 séances sans retour**, `session end` invite à demander à Ella ce qu’elle voudrait changer.

---

## 6. Architecture technique

```
ella-coach-francais/
├── CLAUDE.md                 # contrat du coach (niveau, citations, ton, séance)
├── .claude/settings.json     # hooks : reprise, détection d’inactivité, clôture + sauvegarde
├── .cursor/rules/            # miroir du contrat pour Cursor
├── README.md                 # démarrage exécutable
├── docs/
│   ├── SPEC.md               # ce document
│   ├── DECISIONS.md          # décisions tranchées
│   └── EXEMPLE-SEANCE.md     # séance de référence, commande par commande
├── content/
│   ├── SOURCE.md             # lien + licence / usage du PDF
│   ├── source/memento_2021.pdf
│   └── memento/              # extraction générée (INDEX, FULL, rules/, citations.json)
├── exercises/                # banque d’items par règle (34–39) + schéma
├── progress/                 # état apprenant, journal JSON, journal-seances.md (écrit par script)
└── scripts/
    ├── extract_memento.py    # PDF → Markdown + index ligne/page
    ├── coach.py              # CLI : doctor, cite, rule, items, verify, plan, session, record, next, report, program, words
    ├── coach_lib.py          # logique déterministe partagée
    ├── validate_content.py   # contrôles du contenu et de la banque d’items
    └── test_coach.py         # tests de la logique déterministe
```

**Stack :** fichiers Markdown/JSON + CLI Python + instructions agent. Pas de backend.

**Contrainte d’exécution (D20) :** le coaching doit démarrer **sans installation**, y compris dans une session cloud. Tout ce qui sert pendant une séance (`coach.py`, `validate_content.py`, `test_coach.py`) n’utilise que la **bibliothèque standard** de Python 3.9+, et le contenu extrait est versionné. Seul `extract_memento.py` dépend de `pymupdf`, et uniquement pour ré-extraire le PDF ; il l’indique clairement s’il manque. Les commandes s’invoquent avec `python3`, `python` n’existant pas dans beaucoup d’environnements.

**Mise en route :** `python3 scripts/coach.py doctor` — vérifie la version de Python, la présence du PDF, l’extraction, l’index, la banque d’items et la progression, puis affiche les premières commandes.

**Évolution possible :** UI locale plus tard ; la CLI existe déjà pour les actions déterministes.

---

## 7. Conformité & qualité

| Contrôle | Automatisé par | Description |
|----------|----------------|-------------|
| Frontmatter + couverture 1–59 | `scripts/validate_content.py` | Champs obligatoires, id/slug/pages cohérents, 59 règles présentes |
| Index de citations | `scripts/validate_content.py` | `citations.json` synchronisé avec les fichiers, pages croissantes et incluses dans `booklet_pages` |
| INDEX / FULL / lexique | `scripts/validate_content.py` | Liens vivants, 59 titres dans `FULL.md`, mots à savoir en p. 40–48 |
| Banque d’items | `scripts/validate_content.py` | Schéma, identifiants uniques, règles citées existantes, `cite` résoluble, niveau N3 justifié, 3 items N3 minimum par règle |
| Préférences | `scripts/validate_content.py` | Clés connues et réglables, valeurs dans les bornes, retours complets |
| Citation d’une réponse | `scripts/coach.py verify` | Texte littéral + page justes ; échoue si aucune citation |
| Logique déterministe | `scripts/test_coach.py` | Machine à états des niveaux, priorisation, reproductibilité des tirages, citation vérifiable pour les 59 règles |
| Journal et récap | `scripts/test_coach.py` | Rattachement des items à la séance, chiffres du récap, deltas entre séances, temps hors pauses, couverture du programme, régénération de `journal-seances.md` |
| Fidélité au PDF | revue humaine | Spot-check vs PDF pour règles critiques (6, 7, 14, 58…) |
| Couverture d’exercices | `scripts/coach.py doctor` | Règles couvertes, volume d’items, alerte si moins de 3 items N3 |
| Installation | `scripts/coach.py doctor` | Version de Python, PDF, extraction, index, banque, progression inscriptible, séance restée ouverte |
| Zéro dépendance | `scripts/test_coach.py` | Les modules de séance n’importent que la stdlib ; seul `extract_memento.py` dépend de `pymupdf` ; contenu extrait versionné |
| Hooks | `scripts/test_coach.py` | Chaque commande de `.claude/settings.json` correspond à une sous-commande réelle ; cycle de vie couvert ; `SessionEnd` commite avec un délai suffisant |

Commande de contrôle complète : `python3 scripts/validate_content.py && python3 scripts/test_coach.py`.

---

## 8. Feuille de route

### Phase 0 — Spec
- [x] Personas, MVP, modèle de contenu, ton, suivi.

### Phase 1 — Fondation contenu
- [x] PDF local + extraction Markdown des règles 1–59 + mots à savoir + mnémotechniques.
- [x] `CLAUDE.md` v1 (niveau 11e, citations obligatoires, protocole difficulté, ton).
- [x] Outillage déterministe : index ligne→page, CLI `coach.py`, validation, tests.

### Phase 2 — Coaching opérationnel
- [x] Banque d’items pour le premier bloc (homophones 34–39, 36 items).
- [x] Banque socle reprise : règles 1, 6, 7, 9, 10 (accords / analyse) pour démarrer sans attente.
- [x] Journal de séance, niveaux, récap et vue programme dans `progress/ella.json`.
- [x] Journal Markdown parent (`progress/journal-seances.md`, D28).
- [x] Séance de référence documentée + `coach.py doctor` pour la mise en route.
- [ ] Étendre la banque aux homophones 40–46, puis au reste des accords 8, 11–15.
- [ ] Relecture spot-check fidélité vs PDF (règles critiques 6, 7, 14, 58…).

### Phase 3 — Diagnostic texte
- Pipeline « texte libre → erreurs → règles → plan ».

### Phase 4 — Renforcement
- Espacement, bilans parent, couverture des 59 règles en banque d’items.

---

## 9. Décisions

Toutes tranchées et consignées dans [`DECISIONS.md`](DECISIONS.md) : D1 premier bloc (homophones 34–39 outillés) · D2 Claude Code + CLI · D3 JSON local · D4 FR · D5 niveau 11e · D7 items rédigés puis validés mécaniquement · D8 nom produit · D9 difficulté N3 par défaut · D10 citation mot pour mot + page · D11 ton · D12 actions déterministes scriptées · D13 récap · D14 journalisation · D15 mot de motivation · D16 30 min · D17 ordre du récap · D18 encouragement d’ouverture · D19 format de la banque · D28 journal Markdown des séances · D29 pas d’improvisation — banque d’abord · D30 canal Ella (chat = exercices + attente) · D31 démarrage immédiat si banque prête.

Seule décision encore ouverte : **D6**, le diagnostic de texte libre, à reprendre une fois la banque d’items étendue.

---

## 10. Critères d’acceptation MVP

Le MVP est OK quand :

1. [x] Les 59 règles sont extraites et citables avec leur page (`content/memento/`).
2. [x] `CLAUDE.md` force la citation des règles du mémento (guillemets + règle + page).
3. [x] Un bloc d’items exploitable existe (homophones 34–39, 36 items) et se tire par script.
4. [x] Une séance de 30 min fonctionne de bout en bout : encouragement d’ouverture, items tracés, récap avec mot de motivation en premier — voir [`EXEMPLE-SEANCE.md`](EXEMPLE-SEANCE.md).
5. [x] Les séances sont journalisées et `coach.py program` renvoie la couverture du programme.
6. [x] Aucun item n’enseigne une règle absente du mémento : `cite` est résolu contre le contenu extrait.
7. [x] Les items sont au niveau N3 sauf filets N1/N2 explicitement marqués.
8. [x] Aucune action déterministe n’est faite à la main : `validate_content.py` et `test_coach.py` passent.
9. [x] Une séance démarre **sans installation**, y compris en session cloud (D20).

Reste à faire pour couvrir tout l’examen : étendre la banque d’items aux 53 autres règles. Le coach peut déjà les enseigner et les citer ; s’il manque la banque pour une règle du jour, il la rédige **avant** de poser des items (annonce courte à Ella, pas d’improvisation en chat — D29).

---

## 11. Risques

| Risque | Mitigation |
|--------|------------|
| LLM « invente » une règle | Contenu structuré + interdiction explicite dans CLAUDE.md + cite `rule_id` |
| Extraction PDF bruyante | Relecture humaine règle par règle ; champs `source.pages` |
| Surcharge / démotivation | Séances courtes, récap avec progrès visibles et jalons /59, choix du thème par Ella |
| Récap flatteur ou approximatif | Chiffres issus de `coach.py session end` uniquement ; ni note globale ni éloge générique |
| Ambiguïté mémento (ex. PP) | Décomposer en `statements` atomiques ; exercices unitaires |
| LLM pose un item improvisé | D29 + CLAUDE.md §3 : banque d’abord, tirage par `coach.py items` uniquement |
| Coulisses collées dans le chat | D30 + CLAUDE.md §5.1 : Ella ne voit que l’utile (exercices / attente) |
| Découragement face au niveau examen | Protocole de descente N3 → N2 → N1 annoncé, remontée dès 2 réussites, humour dans les passages ingrats |
| Citation inventée ou page fausse | Citation produite par `coach.py cite` (page issue de `citations.json`) et contrôlée par `coach.py verify` |
| Comptes de progression approximatifs | Progression et niveaux calculés par `coach.py record` ; fichier jamais édité à la main |

---

## 12. Prochaine étape de collab

Valider ou corriger les décisions restées ouvertes (**D1–D4, D6–D8**), puis :

1. compléter `docs/DECISIONS.md` ;
2. démarrer le parcours démo au niveau N3 sur le bloc choisi, en appliquant `CLAUDE.md`.
