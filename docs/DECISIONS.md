# Décisions produit — Ella Coach Français

> Les items **ouverts** attendent validation. Une fois tranchés, on les verrouille ici.

| ID | Décision | Statut | Choix | Date |
|----|----------|--------|-------|------|
| D1 | Premier bloc d’entraînement | **Verrouillé** | **Homophones — banque livrée pour les règles 34 à 39 (`exercises/`), 6 items par règle dont 4 N3** | 2026-08-01 |
| D2 | Interface MVP | **Verrouillé** | **Claude Code + CLI `scripts/coach.py` pour les actions déterministes ; pas de backend ni d’UI** | 2026-08-01 |
| D3 | Stockage progression | **Verrouillé** | **JSON local (`progress/ella.json`), écrit uniquement par script** | 2026-08-01 |
| D4 | Langue | **Verrouillé** | **FR** | 2026-08-01 |
| D5 | Niveau / année CO d’Ella | **Verrouillé** | **11e année, en préparation d’examens** | 2026-08-01 |
| D6 | Diagnostic texte libre | Ouvert | Proposition : après extension de la banque d’items | — |
| D7 | Génération d’exercices LLM | **Verrouillé** | **Items rédigés puis validés mécaniquement : `validate_content.py` contrôle le schéma, les règles citées, la résolution de `cite` et le niveau (N3 = 2 règles combinées ou piège explicite)** | 2026-08-01 |
| D8 | Nom produit | **Verrouillé** | **Ella Coach Français** | 2026-08-01 |
| D9 | Calibrage de difficulté | **Verrouillé** | **N3 (examen) par défaut, y compris sur les sujets simples ; N2/N1 seulement en réaction à une difficulté observée** | 2026-08-01 |
| D10 | Citation de la source | **Verrouillé** | **Chaque réponse cite le mémento mot pour mot entre guillemets + numéro de règle + page** | 2026-08-01 |
| D11 | Ton du coach | **Verrouillé** | **Sobre et direct par défaut ; patience et découpage en cas de difficulté ; humour ciblé sur les passages difficiles, jamais sur Ella** | 2026-08-01 |
| D12 | Répartition LLM / script | **Verrouillé** | **Toute action déterministe est exécutée par un script (`scripts/coach.py`), jamais par le LLM : citation et page, niveau, progression, priorisation, tirage de mots, validation du contenu** | 2026-08-01 |
| D13 | Récap de fin de séance | **Verrouillé** | **Obligatoire, adressé à Ella, à partir des chiffres de `coach.py session end` : temps passé (total et par sujet), nombre de questions, sujets traités, progrès — plus point fort nommé, erreur devenue acquis, jalon /59, séries, objectif au choix. Ni note sur 20, ni comparaison entre élèves** | 2026-08-01 |
| D14 | Journalisation des séances | **Verrouillé** | **Chaque séance est enregistrée (`progress/ella.json` : id, thème, horodatages, un enregistrement par item) ; `coach.py program` en donne la vue longitudinale sur les 59 règles** | 2026-08-01 |
| D15 | Mot de motivation | **Verrouillé** | **2 à 4 phrases : ce qui a été fait aujourd’hui, l’effet cumulé depuis le début (chiffres du bloc « depuis le début »), et une raison concrète de revenir le lendemain. Ton enjoué et complice, formulation renouvelée à chaque séance** | 2026-08-01 |
| D16 | Durée attendue d’une séance | **Verrouillé** | **Au moins 30 minutes, annoncées à l’ouverture (« on s’encourage : au moins 30 minutes, et plus si possible ») ; suivi par `coach.py session status`, objectif reporté dans le récap et dans `program`. Une séance plus courte n’est jamais reprochée** | 2026-08-01 |
| D17 | Ordre du récap | **Verrouillé** | **Le mot de motivation vient en premier, les informations chiffrées ensuite** | 2026-08-01 |
| D18 | Encouragement d’ouverture | **Verrouillé** | **Toute séance s’ouvre par 2 à 3 phrases : rappel encourageant d’un acquis concret (dernière séance, élan, règles au niveau examen), programme du jour, puis objectif de 30 min. Chiffres fournis par `coach.py session start` ; reprise après une pause accueillie sans reproche** | 2026-08-01 |
| D19 | Format de la banque d’items | **Verrouillé** | **Un JSON par règle (`exercises/NN-slug.json`) : `id`, `level`, `type`, `prompt`, `answer`, `rule_ids`, `traps`, `explanation`, `cite`. Le champ `cite` relie l’item au mémento et sa résolution est contrôlée par `validate_content.py` ; tirage par `coach.py items`** | 2026-08-01 |
| D20 | Zéro installation pour coacher | **Verrouillé** | **Une séance doit démarrer sans rien installer, y compris en session cloud : `coach.py`, `validate_content.py` et `test_coach.py` n’utilisent que la bibliothèque standard (Python 3.9+), le contenu extrait est versionné, et les commandes s’invoquent avec `python3`. `pymupdf` ne sert qu’à `extract_memento.py`. Garanti par des tests** | 2026-08-01 |
| D21 | Personnalisation par Ella | **Verrouillé** | **Les souhaits d’Ella sont enregistrés mot pour mot (`coach.py feedback`) et appliqués durablement via `progress/preferences.json` : durée, volume, ton, humour, emojis, longueur des explications et du récap, moment de l’indice, types d’exercices, thèmes des exemples, bloc travaillé, dictée, séries. Un réglage d’Ella prime sur les valeurs par défaut du contrat** | 2026-08-01 |
| D22 | Limites de la personnalisation | **Verrouillé** | **Restent hors négociation : citation du mémento, source unique, niveau examen par défaut, essai avant la réponse, absence de note sur 20, absence de comparaison entre élèves, justification exigée. Le script refuse ces demandes, propose une contrepartie et les journalise avec le statut `refuse`** | 2026-08-01 |
| D23 | Persistance de la progression | **Verrouillé** | **`progress/` est versionné : la dernière étape de toute séance est `git add progress/ && git commit && git push`, sans quoi la progression et les préférences sont perdues (espace de travail éphémère en session cloud). Rappelé par `session end` et, tous les 5 items, par `record`** | 2026-08-01 |
| D24 | Fin de séance non annoncée | **Verrouillé** | **Ella n’a pas à déclarer la fin : le coach la détecte (formule d’arrêt, deux relances sans réponse, changement de sujet durable) et clôture. Une séance inactive depuis plus de `stale_after_minutes` (20 par défaut) est close d’office par `coach.py resume` ou `session start`, avec une fin fixée à l’heure de son dernier item pour que la durée reste juste ; son récap est dû à la reprise** | 2026-08-01 |
| D25 | Détection automatisée par hooks | **Verrouillé** | **`.claude/settings.json` câble trois hooks Claude Code : `SessionStart` → `coach.py resume` (état injecté dans le contexte), `UserPromptSubmit` → `session check` (clôture d’office une séance devenue inactive, silencieux sinon), `SessionEnd` → `session autoclose --commit` (clôture + enregistrement de `progress/` dans git, avec un `timeout` suffisant, le budget par défaut étant de 1,5 s). Les hooks complètent le §6.3, ils ne le remplacent pas** | 2026-08-01 |
| D26 | Niveau réel des items enregistré | **Verrouillé** | **`record --level` conserve le niveau effectif de l’item. Une réussite en dessous du niveau visé ne fait pas remonter le niveau et ne compte pas comme preuve : une règle n’est « acquise au niveau examen » qu’après 3 items N3 réussis à 80 % (`by_level` par règle). Empêche une série de questions faciles de simuler une maîtrise** | 2026-08-01 |
| D27 | Reprise de l’historique NotebookLM | **Verrouillé** | **Les séances des 29 et 30 juillet 2026 sont dans `progress/` (items en N1, questions sur les classes de mots exclues car hors mémento, seconde séance close d’office) ; le retour « beaucoup trop simples » est dans l’historique des préférences. L’import one-shot est clos : plus de script ni de transcript dans le dépôt** | 2026-08-01 |
| D28 | Journal Markdown des séances | **Verrouillé** | **`progress/journal-seances.md` : tableau régénéré par script à chaque clôture (date, début, fin, durée, récap, analyse). Mode hybride : le script calcule les colonnes factuelles et compose l’analyse (durée + règles + libellé) ; le coach passe `--recap` et `--motivation pas|peu|tres` via `session end` ou `session journal`. Fichier jamais édité à la main** | 2026-08-01 |
| D29 | Pas d’improvisation d’items | **Verrouillé** | **Aucun item posé hors banque. Si la règle du jour n’a pas de fichier `exercises/`, le coach annonce brièvement (« Juste un instant, je prépare la suite ! ») sans demander, rédige la banque (N3 majoritaire), valide (`validate_content.py`), committe `exercises/`, puis tire via `coach.py items`** | 2026-08-02 |

Contrat d’exécution : [`../CLAUDE.md`](../CLAUDE.md) (§2 citations, §3 niveau et banque d’items — dont D29, §4 difficulté, §5 ton, §6.0 ouverture, §6.1 récap, §6.2 programme, §7 actions déterministes).

Séance de référence : [`EXEMPLE-SEANCE.md`](EXEMPLE-SEANCE.md).

Source pédagogique verrouillée :

- Mémento d’orthographe CO de la Veveyse, juin 2021  
  https://coveveyse.ch/wp-content/uploads/2024/03/memento_2021.pdf
