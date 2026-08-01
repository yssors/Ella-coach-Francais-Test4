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

Chaque item : `prompt`, `answer(s)`, `rule_ids[]`, `explanation_key` (pointe vers `statements`), `level` (`N1` | `N2` | `N3`).

#### Niveaux de difficulté (D9)

| Niveau | Usage | Caractéristiques |
|--------|-------|------------------|
| N3 — Examen | **défaut** | 2–3 règles combinées, au moins un distracteur, justification exigée |
| N2 — Application | après 2 erreurs consécutives sur la même règle | phrase complète, une règle dominante, sans indice |
| N1 — Consolidation | après 3 erreurs, ou prérequis manquant | item isolé, une seule opération, exemple du mémento fourni |

La banque d’exercices doit être majoritairement **N3** : un item N1/N2 n’existe que comme filet de sécurité, pas comme point d’entrée. Détail des leviers de calibrage : [`../CLAUDE.md`](../CLAUDE.md) §3.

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
| Journal de séance, chiffres de l’ouverture et du récap (`coach.py session`) | Formulation de l’encouragement d’ouverture et du récap |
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
      ]
    }
  ]
}
```

`error_streak` et `justified_streak` portent la machine à états du §5.1 (descente / remontée de niveau) ; `level` est le niveau courant de la règle.

Priorisation (`coach.py next`) : faiblesse (`1 - correct/attempts`) + pénalité de niveau + difficulté de la règle + récence.

### 5.5 Séances et programme longitudinal (D13, D14)

Un item n’existe que dans une séance : `coach.py session start` ouvre le journal, `record` y rattache chaque item avec son horodatage et son niveau avant/après, `session end` clôture et sort les chiffres du récap.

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

`coach.py program` agrège les séances : nombre de séances, temps cumulé, couverture des 59 règles bloc par bloc, règles au niveau examen. C’est ce qui transforme des séances isolées en **programme de préparation d’examen** et sert de base au bilan parent.

Leviers de motivation retenus pour le récap (§6.1 de `CLAUDE.md`) : progression visible et finie (X/59), séries et records personnels, erreur reformulée en acquis, point fort nommé précisément, objectif court laissé au choix d’Ella. Écartés : note sur 20, moyenne globale, comparaison entre élèves, éloge systématique.

Le récap **commence** par un **mot de motivation de 2 à 4 phrases** (D15, D17), et les informations chiffrées viennent ensuite : Ella lit la première phrase, pas la dernière. Ce mot articule trois temps — ce qui a été fait aujourd’hui (dont la durée par rapport à l’objectif de 30 min), l’effet cumulé depuis le début (une séance de 30 min paraît peu, 2 h 30 et 12 règles se voient), et une raison concrète de revenir le lendemain. Ton enjoué et complice ; le script fournit les chiffres, le LLM la formulation — qui doit **changer à chaque séance**, un texte répété cessant d’être lu.

La séance s’**ouvre** aussi par un message (D18) : 2 à 3 phrases qui rappellent un acquis concret (dernière séance, élan, règles au niveau examen), annoncent le programme du jour, puis l’objectif de durée. `coach.py session start` en fournit les chiffres — dernière séance et son ancienneté, jours consécutifs, cumul, palier à portée, règles restées à consolider — et distingue trois cas : séance suivante, reprise après une pause (accueil sans reproche), toute première séance.

Attente de durée (D16) : **30 minutes minimum par séance**, annoncées à l’ouverture (« C’est parti pour la séance d’aujourd’hui ! On s’encourage : au moins 30 minutes, et plus si possible. »). `coach.py session status` donne le temps écoulé et le reste à courir pour relancer en cours de séance ; `session end` indique si l’objectif est atteint, et `program` le taux de séances qui l’ont atteint. Une séance plus courte n’est jamais reprochée : on nomme ce qui a été fait et on pose l’objectif suivant.

Le coach encadre donc chaque séance par deux messages calculés puis rédigés : **encouragement à l’ouverture**, **mot de motivation en tête du récap**.

---

## 6. Architecture technique (proposition MVP)

```
ella-coach-francais/
├── CLAUDE.md                 # contrat du coach (niveau, citations, ton)
├── .cursor/rules/            # miroir du contrat pour Cursor
├── README.md
├── docs/
│   ├── SPEC.md               # ce document
│   └── DECISIONS.md          # décisions tranchées
├── content/
│   ├── SOURCE.md             # lien + licence / usage du PDF
│   ├── source/memento_2021.pdf
│   └── memento/              # extraction générée (INDEX, FULL, rules/, citations.json)
├── exercises/                # banques d’items par règle
├── progress/                 # état apprenant (écrit par script uniquement)
└── scripts/
    ├── extract_memento.py    # PDF → Markdown + index ligne/page
    ├── coach.py              # CLI : cite, rule, verify, plan, record, next, report, words
    ├── coach_lib.py          # logique déterministe partagée
    ├── validate_content.py   # contrôles de conformité du contenu
    └── test_coach.py         # tests de la logique déterministe
```

**Stack MVP :** fichiers Markdown/JSON + CLI Python (stdlib ; `pymupdf` seulement pour l’extraction) + instructions agent. Pas de backend.

**Évolution possible :** UI locale plus tard ; la CLI existe déjà pour les actions déterministes.

---

## 7. Conformité & qualité

| Contrôle | Automatisé par | Description |
|----------|----------------|-------------|
| Frontmatter + couverture 1–59 | `scripts/validate_content.py` | Champs obligatoires, id/slug/pages cohérents, 59 règles présentes |
| Index de citations | `scripts/validate_content.py` | `citations.json` synchronisé avec les fichiers, pages croissantes et incluses dans `booklet_pages` |
| INDEX / FULL / lexique | `scripts/validate_content.py` | Liens vivants, 59 titres dans `FULL.md`, mots à savoir en p. 40–48 |
| Citation d’une réponse | `scripts/coach.py verify` | Texte littéral + page justes ; échoue si aucune citation |
| Logique déterministe | `scripts/test_coach.py` | Machine à états des niveaux, priorisation, reproductibilité des tirages, citation vérifiable pour les 59 règles |
| Journal et récap | `scripts/test_coach.py` | Rattachement des items à la séance, chiffres du récap, deltas entre séances, temps hors pauses, couverture du programme |
| Fidélité au PDF | revue humaine | Spot-check vs PDF pour règles critiques (6, 7, 14, 58…) |
| Couverture d’exercices | à venir | Chaque règle a ≥ 3 items, dont une majorité N3 |
| Niveau | revue humaine | Échantillon d’items : ≥ 80 % en N3, chacun avec ≥ 2 `rule_ids` ou un distracteur explicite |

Commande de contrôle complète : `python scripts/validate_content.py && python scripts/test_coach.py`.

---

## 8. Feuille de route proposée

### Phase 0 — Spec (en cours)
- Valider personas, MVP, modèle de contenu, ton, suivi.

### Phase 1 — Fondation contenu
- [x] PDF local + extraction Markdown des règles 1–59 + mots à savoir + mnémotechniques.
- [x] `CLAUDE.md` v1 (niveau 11e, citations obligatoires, protocole difficulté, ton).
- [x] Outillage déterministe : index ligne→page, CLI `coach.py`, validation, tests.
- [ ] 1 parcours démo (ex. homophones 34–37) au niveau N3.
- [ ] Relecture spot-check fidélité vs PDF (règles critiques 6, 7, 14, 58…).

### Phase 2 — Coaching opérationnel
- Banque d’exercices pour un premier bloc (Homophones **ou** Accords — à trancher).
- Progression `progress/ella.json` + prompts de séance.

### Phase 3 — Diagnostic texte
- Pipeline « texte libre → erreurs → règles → plan ».

### Phase 4 — Renforcement
- Espacement, bilans parent, plus de couverture d’exercices.

---

## 9. Décisions à trancher ensemble

| # | Question | Options | Proposition |
|---|----------|---------|-------------|
| D1 | Premier bloc d’entraînement | Homophones (34–59) / Accords (6–15) / Mix | **Homophones** (gains rapides, exercices faciles à générer) |
| D2 | Interface MVP | Claude Code only / + petite CLI | **Claude Code only** d’abord |
| D3 | Stockage progression | JSON local / Notion / rien | **JSON local** |
| D4 | Langue UI/docs | FR uniquement | **FR** |
| D6 | Correction de textes libres | MVP ou Phase 3 | **Phase 3** (après contenu + quiz) |
| D7 | Génération d’exercices par LLM | Oui libre / Oui mais validés / Non | **Générés puis validés** contre `statements` |
| D8 | Nom produit | Ella Coach / OrthoCoach / autre | **Ella Coach Français** (aligné README) |

Tranchées (voir [`DECISIONS.md`](DECISIONS.md)) : **D5** niveau 11e en préparation d’examens · **D9** difficulté N3 par défaut · **D10** citation mot pour mot + page · **D11** ton sobre, patient en difficulté, humour ciblé · **D12** actions déterministes exécutées par script.

---

## 10. Critères d’acceptation MVP

Le MVP est OK quand :

1. Au moins **un bloc complet** de règles structurées (ex. Homophones 34–46) est dans `content/`.
2. `CLAUDE.md` force la citation des règles du mémento (guillemets + règle + page).
3. Une séance type (30 min) fonctionne de bout en bout avec feedback traçable, s’ouvre sur l’objectif de durée et se clôt par le récap du §6.1 (mot de motivation en premier).
4. La progression d’au moins 5 règles est enregistrée, et les séances sont journalisées (`coach.py program` renvoie une couverture non vide).
5. Aucun exercice du pack MVP n’enseigne une règle absente du mémento.
6. Les items du pack MVP sont au niveau N3 (examen 11e) sauf filets de sécurité explicitement marqués.
7. Aucune action déterministe n’est faite à la main : `validate_content.py` et `test_coach.py` passent.

---

## 11. Risques

| Risque | Mitigation |
|--------|------------|
| LLM « invente » une règle | Contenu structuré + interdiction explicite dans CLAUDE.md + cite `rule_id` |
| Extraction PDF bruyante | Relecture humaine règle par règle ; champs `source.pages` |
| Surcharge / démotivation | Séances courtes, récap avec progrès visibles et jalons /59, choix du thème par Ella |
| Récap flatteur ou approximatif | Chiffres issus de `coach.py session end` uniquement ; ni note globale ni éloge générique |
| Ambiguïté mémento (ex. PP) | Décomposer en `statements` atomiques ; exercices unitaires |
| Exercices trop faciles pour une 11e | N3 par défaut + leviers de calibrage (`CLAUDE.md` §3) ; contrôle qualité « ≥ 80 % N3 » |
| Découragement face au niveau examen | Protocole de descente N3 → N2 → N1 annoncé, remontée dès 2 réussites, humour dans les passages ingrats |
| Citation inventée ou page fausse | Citation produite par `coach.py cite` (page issue de `citations.json`) et contrôlée par `coach.py verify` |
| Comptes de progression approximatifs | Progression et niveaux calculés par `coach.py record` ; fichier jamais édité à la main |

---

## 12. Prochaine étape de collab

Valider ou corriger les décisions restées ouvertes (**D1–D4, D6–D8**), puis :

1. compléter `docs/DECISIONS.md` ;
2. démarrer le parcours démo au niveau N3 sur le bloc choisi, en appliquant `CLAUDE.md`.
