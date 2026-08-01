# Séances archivées

Transcripts de séances menées **hors de ce dépôt**, conservés comme source.

| Dossier | Contenu |
|---------|---------|
| `notebooklm/` | Séances NotebookLM des 29 et 30 juillet 2026 (diagnostic fonctions, classes de mots) |

## Import dans le suivi

Ces séances ont été rejouées dans `progress/ella.json` pour que la progression commence là où Ella en était :

```bash
python3 scripts/import_notebooklm.py        # idempotent, --force pour recommencer
```

Le script est la trace auditable de l’extraction : il liste, item par item, la question posée et sa règle du mémento. Deux partis pris y sont explicités.

**Les items sont enregistrés en N1.** Restitution d’une définition ou identification dans une phrase courte, sans piège ni règle combinée. Ella a d’ailleurs jugé ces exercices « beaucoup trop simples » — retour consigné dans `progress/preferences.json`. Conséquence voulue : les 14 réponses justes n’établissent **aucune règle au niveau examen**, puisqu’il faut au moins 3 items N3 réussis pour cela (`CLAUDE.md` §4).

**Les questions sur les classes de mots ne sont pas des items.** Nature d’un mot (nom, adjectif, déterminant, préposition, verbe) : le mémento ne traite pas cette notion, et rien ne s’enseigne hors mémento. Elles figurent dans la note de séance, pas dans la progression.

Résultat obtenu :

| Séance | Items retenus | Règles | Fin |
|--------|---------------|--------|-----|
| `2026-07-29-1` | 10 (N1) | Règle 1 — sujet, CVD, CVI | annoncée par Ella |
| `2026-07-30-1` | 4 (N1) | Règles 1 et 35 | **close d’office** : le transcript s’arrête sur une question sans réponse |

La seconde séance illustre le cas prévu par `CLAUDE.md` §6.3 : une séance interrompue sans que la fin soit annoncée.
