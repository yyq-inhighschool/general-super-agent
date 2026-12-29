# Plan de validation pré-enregistré real50 (2026-12-29)

> **Statut : pré-enregistré, écrit avant tout appel API réel.** Ce dépôt ne contient toujours aucune donnée API réelle (`cached_tokens` / `api_prompt_tokens` valent tous `MISSING`).
> Ce document fige les bras de comparaison, les métriques et les seuils avant de lancer la vraie clé ; après le run, on juge uniquement selon les règles écrites ici, sans choisir les métriques après coup.
> Associés : [`docs/THOUSAND_TURN_PROTOCOL.md`](THOUSAND_TURN_PROTOCOL.fr.md) (protocole A.14 / A.15) et la liste de préparation real50 dans [`experiments/README.md`](../experiments/README.fr.md).

## 1. Cas de référence externe (pas un résultat GSA)

Une capture d'écran du 2026-12-29 d'un poste de travail DSH externe (DeepSeek-V4.1-Flash High, 1829 tours / 21116 étapes) montrait :

| Élément | Valeur |
|---|---|
| Total | 9285M tokens |
| Prix total | ¥356.77 (environ 0,0384 yuan par million de tokens) |
| Entrée | 44,5M non cachés + 9221M d'accès au cache (taux de succès 99,52 %) |
| Sortie | 16,6M (0,18 % des tokens) |
| Moyennes | environ 5,08M par tour, 0,44M par étape ; 2M sur un tour ≈ ¥0.0794 dans la capture |

Cette image ne montre qu'une chose : **un taux d'accès au cache élevé + un tarif de niveau Flash + une part de sortie faible** peuvent écraser le coût unitaire de très longues sessions.
Elle **ne prouve pas GSA** et ne doit pas être citée comme un résultat de GSA ; on ne peut l'écrire que comme « cas de référence externe (non mesuré dans ce dépôt) ».

Deux points doivent être dits ensemble :

- Le prix bas vient presque entièrement du taux d'accès de 99,5 %, pas d'un modèle gratuit ; si le taux tombe à 90 %, le coût remonte de plusieurs fois.
- La sortie ne fait que 0,18 % des tokens, mais son prix unitaire est élevé (environ deux ordres de grandeur au-dessus d'un accès au cache) ; en argent, elle représente grossièrement **9 %–15 %** de la facture et n'est pas négligeable.

## 2. Trois bras (même modèle, même grille tarifaire, mêmes tâches, mêmes paramètres)

| Bras | Méthode | Rôle |
|---|---|---|
| B0 base naïve | Mettre l'heure/le numéro de tour dynamique dans System à chaque tour, ou changer souvent la table d'outils ; aucune protection de préfixe | Montre le coût d'un préfixe instable |
| B1 préfixe stable, historique complet | Préfixe fixe, historique en ajout seul, aucun découpage | Référence haute du taux de succès ; la cible que GSA doit affronter |
| G GSA | A/B fixes en ajout seul ; C/R dynamiques en queue ; `sent ≤ limit` ; compaction au dépassement ; carte d'état + rappel du journal froid ; arrêt Guard | Vérifie que préfixe et borne tiennent sous compaction/redémarrage/dégradation |

À noter : le bras G fait un `rebuild` lors des compactions, donc **son taux de succès n'est pas forcément supérieur à B1** ; l'acceptation compare « coût à tâche égale + session longue bornée + récupérabilité + Fail-Closed », pas le seul taux de succès. B1 finit forcément par heurter la borne ou déraper en coût, et c'est précisément ce qu'il faut mesurer.

## 3. Métriques dures et source du verdict

| Métrique | Champ / source | Verdict |
|---|---|---|
| Taux de succès cache réel | `cached_tokens / prompt_tokens` (`usage` API) | Rapport seulement, pas de seuil de victoire ; champ absent = `MISSING`, jamais 0 |
| Écart de l'estimation locale | `api_prompt_tokens` vs `sent_tokens` → `deviation_pct` | Rapporter la distribution ; les 10 premiers tours ont `calib=1.0` et peuvent sous-estimer, à surveiller |
| Borne de sortie | `sent_tokens ≤ limit` | Doit tenir à chaque tour (vérification n° 4) |
| Dépassement réel | `cap_exceeded_by_real_usage` | Doit valoir 0 (vérification n° 6) |
| Reconstruction de compaction | `ab_continuity=rebuild` avec `folds>0` | rebuild autorisé uniquement sur les tours de compaction (vérification n° 5) |
| Premier tour après redémarrage / import | `run_epoch` augmente ; premier tour d'une nouvelle époque = `ab_continuity=extend` (rebuild seulement si ce tour compacte), `prefix_hash` égal à l'état | Vérification n° 8 |
| Champ cache visible | `cached_tokens` non `MISSING` (fournisseur réel) | Vérification n° 7 |
| Rappel canari / anciens faits | Ancrage de la carte d'état, `recall`, sonde froide | Ancrage = vérification n° 9 ; le rappel froid n'est pas couvert par real50 (première sonde à T450), laissé à 450+ |
| Coût | `usage` API par tour / cumulé × grille publique | Rapporter en trois colonnes — entrée non cachée / cache / sortie — même base que le cas externe |
| Taux de réussite tâche | Humain ou grille fixe | À rapporter, pour éviter « économiser des tokens en ruinant le travail » |

## 4. Seuils de passage (pré-enregistrés)

**Seuils durs (un échec suffit, pas de repondération)**

1. `cli verify` 11/11 passe, et les points 4 / 5 / 6 / 7 / 8 sont réellement déclenchés sur données réelles, pas à vide.
2. `sent_tokens ≤ limit` à tous les tours, `cap_exceeded_by_real_usage = 0`.
3. `cached_tokens` du fournisseur réel non `MISSING` (le champ existe bien et a été consigné).
4. `rebuild` n'apparaît que sur les tours de compaction.
5. Le premier tour après chaque redémarrage / import a `ab_continuity=extend`, `prefix_hash` égal à l'état, et `run_epoch` incrémenté.
6. Aucun arrêt `prefix_changed` non prévu ; tout arrêt Guard est un motif prévu avec un événement d'audit complet.

**Observations (rapport seulement, pas de « doit gagner »)**

- Taux de succès, coût par tour / cumulé, centiles de `deviation_pct`, nombre de compactions / reconstructions, taux de réussite tâche.

**Les échecs sont archivés aussi** : en cas d'échec, écrire un fichier de résultat avec le tour d'arrêt, le motif et l'usage réel ; ne pas changer de métriques et relancer. Pour modifier ce plan, modifier ce fichier et changer de version d'abord.

## 5. Échelle et ordre

1. **real50** : 50 tours, `--cap 8000`, `--budget-tokens 300000`, `--degrade stop` → `runs/real50`.
2. S'il passe, **200 tours** pour voir le taux de succès et le coût après compaction.
3. Puis **450+ tours**, là où le rappel du journal froid et les succès après compaction sont couverts.
4. Ne pas viser 9 milliards de tokens d'abord ; obtenir d'abord à petite échelle de vrais `usage` et champs cache.

Frontière de couverture de real50 : ne couvre pas le rappel du journal froid (première sonde froide à T450) ni les images / l'album (sauf bras images séparé). `recall.injected` à 0 sur 50 tours ne signifie pas que le rappel est cassé.

## 6. Commandes de reproduction

```bash
OPENAI_API_KEY=sk-xxx python3 cli.py run --tasks data/tasks.jsonl --turns 50 \
  --cap 8000 --out runs/real50 --provider openai --budget-tokens 300000 --degrade stop
python3 cli.py verify --run runs/real50
```

(`--provider anthropic` fonctionne de même ; `OPENAI_BASE_URL / OPENAI_MODEL` peuvent pointer vers tout point de terminaison compatible.)

## 7. Discipline de citation

- La capture externe ne peut être citée que comme « cas de référence externe (non mesuré par GSA) » ; ne pas la présenter comme la nôtre ni la mélanger avec les chiffres du dépôt.
- Tant que la vraie clé n'a pas été lancée, les chiffres `mock` sont marqués `simulated`, et `cached_tokens` / `api_prompt_tokens` sont marqués `MISSING`.
- Ne promettre ni taux d'économie ni taux de succès supérieur à la base préfixe stable ; rapporter mesuré uniquement.

---

> Version : v1 (2026-12-29). Toute modification de ce fichier doit mettre à jour les six versions (zh / en / zh-TW / fr / ja / ko) et l'index des documents du README.
