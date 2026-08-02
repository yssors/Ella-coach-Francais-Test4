# Exemple de séance (30 min, homophones)

Déroulé complet d’une séance conforme à [`../CLAUDE.md`](../CLAUDE.md). À gauche les commandes du coach (**coulisses**, jamais collées dans le chat — D30), à droite ce qu’Ella lit. Toutes les citations de cet exemple passent `python3 scripts/coach.py verify docs/EXEMPLE-SEANCE.md`.

---

## 1. Ouverture

```bash
python3 scripts/coach.py resume
python3 scripts/coach.py session start --theme "leur / leurs et l’a / là" --section homophones
python3 scripts/coach.py plan --items 14 --rules 4 --covered
```

`resume` dit où Ella s’est arrêtée et clôt une séance restée ouverte la fois précédente. S’il annonce une séance close d’office, en livrer le récap avant de démarrer. S’il affiche **banque prête / démarrage immédiat**, le premier message à Ella est l’encouragement ci-dessous — **pas** « Juste un instant… ».

Le script sort les chiffres de l’encouragement (dernière séance, élan, cumul, palier à portée) et le programme du jour. Le coach en tire :

> Hier tu as tenu 34 minutes et bouclé les `ce / se` à 80 % — on garde ce rythme. Aujourd’hui : `leur / leurs`, puis `la / l’a / là`, deux classiques d’examen. C’est parti pour au moins 30 minutes, et plus si tu as de l’élan.

## 2. Rappel de règle

```bash
python3 scripts/coach.py rule 39
python3 scripts/coach.py cite 39 --contains "devant un verbe"
```

> On commence par `leur / leurs`. Le mémento donne un test simple : mettre la phrase au singulier.
>
> > « Si « leur » est placé devant un verbe, il est invariable. » — Mémento CO Veveyse (juin 2021), Règle 39, p. 29
>
> Et quand il est devant un groupe nominal :
>
> > « Si « leur » est devant un GN, « leur » est un déterminant qui s’accorde avec le nom. (Attention: leur peut se mettre au pluriel, mais n’a pas de féminin !) » — Mémento CO Veveyse (juin 2021), Règle 39, p. 29
>
> Exemple du mémento : « Je leur donne à manger. » / « Leurs amis vont arriver. »

## 3. Items

```bash
python3 scripts/coach.py items 39 --level N3 --count 4 --seed 20260801
```

**Item 1 — `39-n3-01`**

> Corrige, et justifie chaque forme : « Leurs parents leurs ont dit de ranger leur chambre et de rendre les leur. »

Réponse d’Ella : *« Leurs parents leur ont dit de ranger leurs chambres et de rendre les leurs. »*

```bash
python3 scripts/coach.py record 39 --justified
```

> Le `leur` devant le verbe, tu l’as vu tout de suite — c’est le piège principal de la phrase, et il est derrière toi.
>
> > « Si « leur » est placé devant un verbe, il est invariable. » — Mémento CO Veveyse (juin 2021), Règle 39, p. 29
>
> Une nuance sur `leur chambre` : le singulier était correct aussi, il dit qu’elles partagent une chambre. Ta version en dit deux chambres. Les deux se défendent, il faut juste savoir ce qu’on raconte.

**Item 2 — `39-n3-02`**

> Corrige : « Je leurs ai rendu les livres qu’ils m’avaient prêté. »

Réponse d’Ella : *« Je leur ai rendu les livres qu’ils m’avaient prêté. »*

```bash
python3 scripts/coach.py record 39 --incorrect
```

> Le `leur` est juste. Il reste une chose : `prêté`. Pose-toi la question du mémento — ils avaient prêté **quoi** ? Et où est ce complément dans la phrase, avant ou après le verbe ?
>
> > « s’accorde avec le CVD placé avant. » — Mémento CO Veveyse (juin 2021), Règle 7, p. 11

Ella se corrige : *« qu’ils m’avaient prêtés »*.

```bash
python3 scripts/coach.py record 39 --justified
```

> Voilà. Le CVD `qu’` reprend « les livres », il est placé avant, donc accord : `prêtés`.

## 3 bis. Ella demande un changement

Ella : *« Ces phrases à corriger, j’aime bien. Mais les questions où il faut tout expliquer, ça me saoule. »*

```bash
python3 scripts/coach.py feedback "Les phrases à corriger j'aime bien, mais les questions où il faut tout expliquer ça me saoule" \
  --set preferred_types=corriger,transformer
```

> Noté, on part sur des phrases à corriger et des transformations. Je garderai quand même une question de justification de temps en temps — c’est ce que l’examen demande —, mais courte.

Le réglage est enregistré et s’appliquera aux séances suivantes sans qu’elle ait à le redemander : `items` fait passer ces types devant, et `session start` rappelle les adaptations actives.

Si la demande avait touché au contrat (« ne me cite plus le mémento »), le script l’aurait refusée en fournissant la contrepartie à proposer, tout en journalisant la demande.

## 4. Point de mi-séance

```bash
python3 scripts/coach.py session status
```

> On est à 16 minutes, 6 questions. Encore un quart d’heure et l’objectif est dans la poche — on enchaîne sur `la / l’a / là` ?

## 5. Contrôle avant envoi

```bash
python3 scripts/coach.py verify brouillon-recap.md
```

Le script vérifie que chaque citation est littérale et que la page est juste. Il échoue si une réponse ne cite pas le mémento.

## 6. Clôture et récap

```bash
python3 scripts/coach.py session end \
  --recap "Leur devant verbe réglé ; la/l’a/là abordé ; 10/12 justes." \
  --motivation tres
```

Le script imprime d’abord le brief de motivation, puis les chiffres, et régénère [`../progress/journal-seances.md`](../progress/journal-seances.md). Le coach écrit, **motivation en premier** :

> Objectif de 30 minutes dépassé : 34 minutes au compteur, 12 questions, 10 justes. Le `leur` devant un verbe est réglé, et tu as rattrapé toute seule l’accord de `prêtés` — c’est exactement ce qui se joue à l’examen. En trois séances tu totalises 1 h 27 et 5 règles d’homophones sur les 59 du mémento : encore une règle solide et tu décroches le palier des 5 au niveau examen. Demain, 30 minutes sur `ces / ses` ou sur `on / ont`, à toi de choisir — et la série passe à 4 jours.
>
> **Ce qu’on a fait**
> - 34 min (objectif de 30 min atteint), 12 questions, 10 justes, 9 justifiées
> - Règle 39 — leur / leurs : 7 questions, 18 min, réussite 60 % → 86 %
> - Règle 38 — la / l’a / là : 5 questions, 14 min, première fois, 80 %
>
> **Progrès**
> - Règle 39 : niveau N2 → N3
> - meilleure série : 5 réponses justifiées d’affilée (record)
> - point fort : tu as identifié le CVD antéposé sans aide
> - ce qui a changé : en début de séance tu écrivais `leurs ont dit`, à la fin tu ne le faisais plus
>
> **Où on en est**
> - 4 règles au niveau examen sur 59 (prochain palier : 5)
> - 3 jours consécutifs
> - à revoir la prochaine fois : Règle 38 (80 %)

## 6 bis. Si Ella part sans rien dire

Aucun message d’arrêt : elle ne répond plus après le huitième item. Le coach ne laisse pas la séance en suspens — deux relances sans réponse suffisent à la considérer terminée :

```bash
python3 scripts/coach.py session end
# puis, une fois le message à Ella rédigé :
python3 scripts/coach.py session journal --id 2026-08-01-1 \
  --recap "Séance interrompue après 8 items sur leur/leurs." \
  --motivation peu
```

> Séance close à l’heure de son dernier item : 34 min d’inactivité, la durée mesurée reste donc juste.

Le récap est produit normalement et livré au début de la prochaine conversation. Et si personne n’a clôturé, la reprise le fait :

```bash
$ python3 scripts/coach.py resume
Reprise — où Ella s’est arrêtée
  séance close   : 2026-08-01-1 — inactive depuis 47 min, clôturée d’office
                   fin fixée à son dernier item : 28 min de travail, 7 questions
  à faire        : livrer son récap — python3 scripts/coach.py session recap --id 2026-08-01-1
  arrêtée sur    : Règle 39 — leur / leurs
                   niveau N3, réussite 100%, 2 question(s) sur cette règle
  suite          : cette règle est acquise — passer à la suivante
```

## 7. Conserver la séance

```bash
git add progress/ && git commit -m "progress: séance 2026-08-01-1" && git push
```

Sans cela, la progression et les préférences d’Ella disparaissent : le prochain récap repartirait de zéro.

---

## Ce que le coach n’a pas fait à la main

Aucune citation recopiée, aucune page devinée, aucune durée estimée, aucun pourcentage calculé de tête, aucun choix de règle « au feeling », aucune préférence retenue « de mémoire » : tout vient de `scripts/coach.py` (voir `CLAUDE.md` §7). Le LLM a écrit les phrases, jugé les réponses d’Ella, choisi le ton — et rien d’autre.
