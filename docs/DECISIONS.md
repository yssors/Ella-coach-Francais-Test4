# Décisions produit — Ella Coach Français

> Les items **ouverts** attendent validation. Une fois tranchés, on les verrouille ici.

| ID | Décision | Statut | Choix | Date |
|----|----------|--------|-------|------|
| D1 | Premier bloc d’entraînement | Ouvert | Proposition : Homophones (34–59) | — |
| D2 | Interface MVP | Ouvert | Proposition : Claude Code only | — |
| D3 | Stockage progression | Ouvert | Proposition : JSON local | — |
| D4 | Langue | Ouvert | Proposition : FR | — |
| D5 | Niveau / année CO d’Ella | **Verrouillé** | **11e année, en préparation d’examens** | 2026-08-01 |
| D6 | Diagnostic texte libre | Ouvert | Proposition : Phase 3 | — |
| D7 | Génération d’exercices LLM | Ouvert | Proposition : générés puis validés | — |
| D8 | Nom produit | Ouvert | Proposition : Ella Coach Français | — |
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

Contrat d’exécution : [`../CLAUDE.md`](../CLAUDE.md) (§2 citations, §3 niveau, §4 difficulté, §5 ton, §6.1 récap, §6.2 programme, §7 actions déterministes).

Source pédagogique verrouillée :

- Mémento d’orthographe CO de la Veveyse, juin 2021  
  https://coveveyse.ch/wp-content/uploads/2024/03/memento_2021.pdf
