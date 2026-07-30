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

---

## 3. Utilisateurs et scénarios

### 3.1 Personas

- **Ella** — élève, utilise le coach pour s’entraîner (séances courtes, feedback clair, encouragement).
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

### 4.2 Modèle de données (contenu structuré)

Chaque règle devient un fichier (ou entrée) versionné, par ex. `content/rules/07-participes-passes.yaml` :

```yaml
id: "07"
slug: "participes-passes"
title: "Accord des participes passés"
section: "accords"
source:
  pdf: "https://coveveyse.ch/wp-content/uploads/2024/03/memento_2021.pdf"
  pages: [11]          # indicatif ; à affiner après extraction propre
  memento_ref: "Règle 7"
summary: |
  # Résumé fidèle, reformulé sans ajouter de règle
statements:
  - id: "07.base.sans-aux"
    text: "Sans auxiliaire, le PP s'accorde comme un adjectif…"
  - id: "07.etre"
    text: "Avec être, le PP s'accorde avec le sujet…"
  # …
exceptions: []
examples:
  - text: "Recouverte de neige, la campagne dormait."
    tags: ["sans-auxiliaire"]
mnemonics: []
difficulty: 3          # 1–5, heuristique pour le coach
prerequisites: ["01", "06"]
exercise_hints:
  focus: ["CVD avant/après", "pronominaux", "fait/laissé + infinitif"]
```

**Règle d’or d’extraction :** le champ `statements` doit être traçable au PDF. Reformulation OK ; ajout de cas hors mémento = interdit.

### 4.3 Exercices

Types MVP :

1. **Choix forcé** (homophones : a / à)
2. **Compléter / accorder** (genre, nombre, PP)
3. **Trouver et corriger** dans une phrase
4. **Expliquer** (« quelle règle ? ») — mode coaching fort
5. **Dictée courte** (mots à savoir + 1 règle)

Chaque item : `prompt`, `answer(s)`, `rule_ids[]`, `explanation_key` (pointe vers `statements`).

---

## 5. Expérience coach (comportement Claude Code)

### 5.1 Fichier d’instructions agent

Le repo expose `CLAUDE.md` (et éventuellement `.cursor/rules/`) qui impose :

1. Charger / consulter `content/rules/` avant d’expliquer.
2. Toujours nommer la règle (« Règle 39 — leur / leurs »).
3. Dérouler le **loop pédagogique** :
   - rappel bref de la règle (citations du contenu) ;
   - 1 exemple du mémento ;
   - exercice(s) ;
   - feedback : correct / incorrect + *pourquoi* via la règle ;
   - si échec répété → redescendre au prérequis (ex. règle 1 avant 6/7).
4. Ton : encourageant, clair, adolescent-friendly, sans infantiliser.
5. En fin de séance : 3 lignes de bilan + règles à revoir.

### 5.2 Commandes / prompts utilisateur (conventions)

| Intention | Exemple de prompt |
|-----------|-------------------|
| Démarrer | `Séance 15 min — homophones faibles` |
| Cibler | `Règle 7, niveau moyen, 8 items` |
| Diagnostiquer | `Corrige ce texte selon le mémento : …` |
| Bilan | `Où en suis-je sur les accords ?` |
| Parent | `Bilan parent de la semaine` |

### 5.3 Suivi de progression

Fichier local versionnable (gitignored optionnel pour données perso) :

`progress/ella.json` — schéma proposé :

```json
{
  "learner": "Ella",
  "updated_at": "ISO-8601",
  "rules": {
    "07": { "attempts": 12, "correct": 7, "streak": 2, "last_seen": "…" },
    "39": { "attempts": 5, "correct": 5, "streak": 5, "last_seen": "…" }
  },
  "sessions": []
}
```

Priorisation : score de maîtrise = `correct/attempts` + récence + difficulté.

---

## 6. Architecture technique (proposition MVP)

```
ella-coach-francais/
├── CLAUDE.md                 # contrat du coach pour Claude Code
├── README.md
├── docs/
│   ├── SPEC.md               # ce document
│   └── DECISIONS.md          # décisions tranchées
├── content/
│   ├── SOURCE.md             # lien + licence / usage du PDF
│   ├── rules/                # 59 règles structurées
│   ├── mots-a-savoir/        # listes découpées
│   └── mnemonics/
├── exercises/                # banques d’items par règle
├── progress/                 # état apprenant (local)
└── scripts/                  # validation schéma, stats
```

**Stack MVP :** fichiers Markdown/YAML + JSON + instructions agent. Pas de backend obligatoire.

**Évolution possible :** petite CLI (`coach start`, `coach quiz 07`) ou UI locale plus tard.

---

## 7. Conformité & qualité

| Contrôle | Description |
|----------|-------------|
| Schéma YAML | Validation CI locale (`scripts/validate-content`) |
| Couverture | Checklist 1–59 : chaque règle a au moins summary + 3 exercices |
| Fidélité | Revue manuelle spot-check vs PDF pour règles critiques (6, 7, 14, 58…) |
| Régression coach | Jeux de prompts « golden » : le coach doit citer la bonne règle |

---

## 8. Feuille de route proposée

### Phase 0 — Spec (en cours)
- Valider personas, MVP, modèle de contenu, ton, suivi.

### Phase 1 — Fondation contenu
- Extraire / structurer règles 1–59 + mots à savoir + mnémotechniques.
- `CLAUDE.md` v1 + 1 parcours démo (ex. homophones 34–37).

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
| D5 | Niveau cible | 9e / 10e / 11e CO | **À confirmer** (âge / année d’Ella) |
| D6 | Correction de textes libres | MVP ou Phase 3 | **Phase 3** (après contenu + quiz) |
| D7 | Génération d’exercices par LLM | Oui libre / Oui mais validés / Non | **Générés puis validés** contre `statements` |
| D8 | Nom produit | Ella Coach / OrthoCoach / autre | **Ella Coach Français** (aligné README) |

---

## 10. Critères d’acceptation MVP

Le MVP est OK quand :

1. Au moins **un bloc complet** de règles structurées (ex. Homophones 34–46) est dans `content/`.
2. `CLAUDE.md` force la citation des règles du mémento.
3. Une séance type (15 min) fonctionne de bout en bout avec feedback traçable.
4. La progression d’au moins 5 règles est enregistrée.
5. Aucun exercice du pack MVP n’enseigne une règle absente du mémento.

---

## 11. Risques

| Risque | Mitigation |
|--------|------------|
| LLM « invente » une règle | Contenu structuré + interdiction explicite dans CLAUDE.md + cite `rule_id` |
| Extraction PDF bruyante | Relecture humaine règle par règle ; champs `source.pages` |
| Surcharge / démotivation | Séances courtes, streak, choix du thème par Ella |
| Ambiguïté mémento (ex. PP) | Décomposer en `statements` atomiques ; exercices unitaires |

---

## 12. Prochaine étape de collab

Valider ou corriger les décisions **D1–D8**, puis :

1. figer `docs/DECISIONS.md` ;
2. démarrer Phase 1 sur le bloc choisi (extraction structurée + `CLAUDE.md`).
