# experiments — version minimale de l'expérience des mille tours (Phase 0, harness v1.8)

Protocole correspondant : [../docs/THOUSAND_TURN_PROTOCOL.fr.md](../docs/THOUSAND_TURN_PROTOCOL.fr.md) (avec **annexe A** : patch v1.1 ; **A.6** : détails v1.1.1 ; **A.8** : les quatre éléments v1.2 ; **A.10** : images v1.3 ; **A.11** : ensemble d'images v1.4 ; **A.12** : galerie d'images v1.5 ; **A.13** : galerie bornée + table sémantique v1.6 ; **A.14** : partition par catégories v1.7 ; **A.15** : préréglages provider et mode archive v1.8)

## Fichiers

| Fichier | Rôle |
|---|---|
| `gen_tasks.py` | Génère 1000 tours de tâches d'un seul projet long terme (registre de migration de serveurs) + 5 canaris + tours de requête, déterministe et reproductible |
| `harness.py` | Gouvernance minimale de sortie : gel du préfixe A / B en ajout seul / C en queue + porte économique + réconciliation de l'usage réel + rappel du journal froid + échelle de dégradation + reprise après coupure + plafond budgétaire (vanne pré-tour) |
| `tests_p0.py` | Tests unitaires déterministes P0 / détails v1.1.1 / mapping provider (**74 tests**, sans appel API) |
| `cli.py` | **Première version de l'entrée CLI (`gsa run/status/verify/export/import`)**, voir section suivante |
| `tests_cli.py` | Tests unitaires déterministes du CLI (8 tests, tout en mock) |
| `gen_image_tasks.py` | Génère les tâches de scénario image (9 tours image unique + 5 tours ensemble d'images) + trois images schématiques (`data/images/`), séparées du jeu principal de 1000 tours |
| `tests_image.py` | Tests unitaires déterministes de la capacité image v1.3 (**11 tests**, tout en mock) |
| `tests_image_set.py` | Tests unitaires déterministes de l'ensemble d'images v1.4 (**8 tests**, tout en mock) |
| `gen_album_tasks.py` | Génère le scénario de galerie long terme : par défaut 120 images sur 120 tours + 4 recherches + 1 consultation (`data/images/album/` petites images) ; `--probe-purged` ajoute à la fin 1 tour `image_probe` sur la 1re image (attendue déjà GC) ; `--cats` génère le scénario v1.7 catalogue de catégories / requête par catégorie |
| `tests_image_album.py` | Tests unitaires déterministes de la galerie d'images v1.5 (**9 tests**, tout en mock ; 100–120 images créées à la volée dans un répertoire temporaire) |
| `tests_image_table.py` | Tests unitaires déterministes v1.6/v1.7/v1.8 galerie bornée + table sémantique partitionnée + mode archive (**12 tests**, tout en mock ; zone chaude/GC des originaux, transcription par table, récupération par réenvoi, reprise/migration, compactage du journal, verify détecte les altérations, archive ne supprime pas l'original) |
| `tests_image_cats.py` | Tests unitaires déterministes de la partition par catégories v1.7 (**10 tests**, tout en mock ; règles de catégorie, partition+index, bloc catalogue, recherche par catégorie/lister les récents, indication de distribution, troncature multi-catégories, migration v1.6, verify détecte les altérations, export/import) |
| `tests_quota.py` | Tests unitaires déterministes de la porte de quota (**13 tests**, sans appel API ; pas de mélange d'unités, quota inconnu → refus, crédits calculés selon la grille tarifaire, passage explicite via `--limit`) |
| `tests_foldsum.py` | Tests unitaires déterministes du résumé plié `--fold-summarize` (**8 tests**, sans appel API ; alerte clé manquante une seule fois, un seul appel groupé, pas d'envoi si `sent ≤ target`, refus explicite des protocoles non OpenAI, contrat de numérotation 1-based) |
| `data/image_tasks.jsonl` | Scénario image 9 tours : 2 envois d'image (dont 1 renvoi de la même image) + 2 lectures fines d'original (`image_probe`) + tours texte |
| `data/image_set_tasks.jsonl` | Scénario ensemble d'images 5 tours : 1 tour avec 3 images à la fois (`set-1`) + 2 lectures fines d'original (`image_probe`) + tours texte |
| `data/images/` | Trois images schématiques (img1 panneau de supervision / img2 bon de publication / img3 tableau de garde), sha256 en correspondance avec le registre des résumés |
| `data/album_tasks.jsonl` | Scénario galerie 126 tours : 120 tours avec 1 image chacun + 4 `image_find` (numéro / `#séquence` / mots-clés multi-résultats / introuvable) + 1 `image_probe` |
| `data/album_gc_tasks.jsonl` | Scénario v1.6 127 tours : idem + T127 `image_probe` sur la 1re image (déjà GC, seulement table sémantique) → transcription depuis la table |
| `data/album_cats_tasks.jsonl` | Scénario v1.7 127 tours : 120 tours avec 1 image chacun + T121 catalogue (`mode=cats`) + T122 recherche catégorie garde + T123 recherche catégorie publication + T124 liste des récents catégorie alerte + T125 recherche globale (avec distribution) + T126 consultation `img-97` + T127 fin |
| `data/images/album/` | 120 petites images monochromes (`p001.png..p120.png`, ~190 octets chacune, sha256 tous différents) |
| `data/tasks.jsonl` | 1000 tours de tâches (sha256 dans `data/canary.json`) |
| `data/canary.json` | Points d'implantation / table des requêtes canari |
| `runs/smoke10/` | 10 tours de smoke (cap=800) : 0 pli, AB tout en extend |
| `runs/tight500/` | 10 tours cap serré (cap=500) : 1 événement de compaction, 1 canari dans la carte, injection ignorée |
| `runs/t50/` | 50 tours (cap=800) : 5 `econ_gate` + 3 `cap_hard`, rebuild=8 |
| `runs/t1000/` | 1000 tours (cap=800) : 379 événements de compaction (375 rebuild + 4 same), 0 montée de cap |
| `runs/strict350/` | `--degrade stop` + cap=350 : tour 1 juge `cap_too_tight_for_compaction` et s'arrête (rapport `Guard 拦截：1` = cet arrêt d'envoi ; l'événement d'arrêt est dans `events.jsonl`, pas de `state.json`) |
| `runs_ablation/t1000_norecall/` | Contrôle avec rappel désactivé (`--recall-max-tokens 0`) : probes à froid 0/4, `recall.injected` 0, verify 11/11 ; hors de la liste principale `runs/` |
| `runs/imgdemo/` | Scénario image 9 tours : 2 résumés d'image entrent dans le contexte, 2 consultations d'original (1 chacune), 1 déduplication d'image identique |
| `runs/setdemo/` | Scénario ensemble 5 tours : T1 3 images à la fois → un bloc `set-1` de 130/200 tokens ; T3/T4 consultent 1 image chacun |
| `runs/albumdemo/` | Scénario galerie 126 tours (instantané v1.5, sans album.tsv) : 120 images entrent dans la galerie (sans occuper le contexte), 4 recherches (1/1/2 résultats + 1 introuvable), 1 consultation d'original |
| `runs/gcdemo/` | Scénario v1.6 127 tours : 120 images dans la table sémantique (120 lignes) → zone chaude 64 / froid 32 / originaux purgés 24 ; T127 consultation de `img-1` par transcription de table (ancienne disposition table unique, verify passe par le chemin compatible) |
| `runs/catsdemo/` | Scénario v1.7 127 tours : table partitionnée en 3 catégories (publication 50 / garde 45 / alerte 25), bloc catalogue 99/120 tokens, recherche intra-catégorie ne balaie que 45 / 50 lignes, recherche globale avec distribution ; T126 consultation `img-97` |

> **Cadrage des instantanés (2026-12-29, harness `619f3b653a317464`)** : `smoke10 / tight500 / t50 / t1000 / imgdemo / setdemo / catsdemo / strict350` et `runs_ablation/t1000_norecall` ont tous été réexécutés avec le harness actuel, ils sont donc au **cadrage actuel** ; `albumdemo` (galerie v1.5) et `gcdemo` (table unique v1.6) sont des **instantanés historiques, non réexécutés avec le harness actuel** (ancienne disposition, verify par chemin compatible), leurs tours/octets/sent max ne doivent pas être comparés aux runs du cadrage actuel. Pour analyser les anciens instantanés, utiliser uniformément `.get("skipped_in_card", [])` et `.get("attempt")` (les anciens événements n'ont pas ces deux champs, un accès direct provoque KeyError) ; `albumdemo` / `gcdemo` ne servent que de preuve de compatibilité historique, pas de réexécution pour uniformiser les champs. Le passage des événements de compaction de `t1000` de 305 à 379 n'est pas une anomalie : après bifurcation de trajectoire, `econ_gate` est plus fréquent, chaque pli est plus petit, le total des plis passe de 1998 à 1994 presque inchangé, sent max de 711 à 694, la direction est normale.

> Note : la fiche d'exécution real50 (HANDOFF) n'est pas dans ce dépôt, elle est remise séparément à l'agent exécutant qui a une clé.

## Exécution

```bash
python3 gen_tasks.py --turns 1000 --out data
python3 tests_p0.py

# Smoke (mock, vérifie seulement le pipeline ; usage estimé)
python3 harness.py --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/smoke10 --provider mock

# API réelle (nécessite OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL)
# L'exécution réelle doit toujours porter --degrade stop : toute montée de cap est une violation, on s'arrête
python3 harness.py --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50 \
    --provider openai --budget-tokens 300000 --degrade stop
```

Paramètres : `--cap`, `--margin` (0.10), `--soft-pct` (0.75), `--low-pct` (0.55), `--card-cap` (0=auto),
`--cache-discount` (0.1), `--rebuild-coeff` (1.0), `--degrade` (défaut `trim_card,escalate_cap`),
`--max-escalations` (2), `--cap-hard-max` (0=2×cap initial), `--calib-min-samples` (10),
`--calib-window` (50), `--recall-max-tokens` (500), `--image-summary-max-tokens` (80),
`--image-view-max-tokens` (200), `--image-max-views` (8), `--image-set-max-tokens` (200), `--image-set-max-items` (8),
`--album-find-top-k` (5), `--album-find-max-tokens` (160), `--album-find-line-tokens` (30),
`--album-hot-max` (64, nombre d'entrées de la zone chaude de state), `--album-keep-blobs` (96, nombre d'originaux en cache), `--image-sets-keep` (64, conservation circulaire des enregistrements d'ensembles),
`--album-cat-max-tokens` (120, plafond du bloc catalogue), `--album-cat-max-rows` (8, nombre max de catégories listées dans le catalogue, le reste seulement compté),
`--album-purge-mode` (`delete` par défaut = supprime les vieux originaux au-delà du cache ; `archive` = déplace vers `images/archive/` sans supprimer),
`--card-mode` (`inline` par défaut = publie une carte d'état à chaque tour ; `lazy` = n'envoie qu'un pointeur, les détails passent par le rappel),
`--max-output` (256, `max_tokens` par appel ; mesuré : 6% des réponses atteignent 256 et sont tronquées),
`--fold-direction` (`oldest` par défaut = plie depuis le plus ancien ; `newest` = replie depuis le plus récent, en conservant le prefix `[0..m]` ; mesuré sur 200 tours, aucun écart de taux de réussite entre les deux).

**Barrière avant de lancer l'API réelle** : `python3 quota_guard.py --model <modèle> --turns <N>` — parcourt `runs/*/events.jsonl`
pour cumuler les tokens par modèle et les comparer au quota gratuit connu ; **quota inconnu = rejet systématique**, un `--limit` explicite est requis pour passer. Les quotas sont typés : les `tokens` se soustraient directement ; les `credits` se calculent par la grille (2/100/200) depuis `cached_tokens` ; seul un quota credits sans grille exige `--credits-per-token`, sinon refus.

## Entrée CLI (v0.1)

`harness.py` est le banc d'essai expérimental ; l'entrée de la première version est `cli.py` (`gsa`, 5 sous-commandes) :

```bash
python3 cli.py run --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/me --provider mock  # exécuter
python3 cli.py status --run runs/me                                                            # où en est-on
python3 cli.py verify --run runs/me                                                            # auto-vérification 11 points
python3 cli.py export --run runs/me -o state.zip --note "..."                                  # emporter
python3 cli.py import --from state.zip --to runs/me2                                           # restaurer ailleurs, reprenable
```

- Les paramètres de `run` sont identiques à ceux de `harness.py` (transmis tels quels), valables en mock comme en provider réel.
- `verify` fait 13 contrôles de cohérence sur `events.jsonl` + `state.json` : nombre d'events = turn_done, lignes cold = folds, événements de blocage complets avec conversation/tour cohérents, tours continus,
  conversation_id identique, `sent_tokens ≤ limit`, `rebuild` seulement aux tours de compaction, `cap_exceeded_by_real_usage=0`,
  `cached_tokens` non MISSING pour un provider réel, comptabilité AB complète (y compris le premier tour après redémarrage/import : extend et prefix_hash cohérent), ancrage de la carte d'état, images (résumé comptabilisé / original pas dans history / tokens de l'ensemble ≤ plafond et membres comptabilisés),
  galerie (numéros continus / chaque ligne a un cat / zone chaude ⊆ table et numéros cohérents / originaux hot+cold sur disque, originaux purged absents / zone chaude et originaux sous le plafond /
  en disposition partitionnée, nombre de lignes de l'index par catégorie cohérent avec l'état et la partition, catégories de la partition = catégories des lignes / résultats de recherche tous dans la table, résultat avec cat a le même cat que l'original, bloc ≤ plafond et ≤ top-k / bloc catalogue ≤ plafond / bloc de recherche non écrit dans history).
  Si un ancien run n'a ni `album/` ni `album.tsv`, on retombe sur `state.images`, les instantanés historiques restent 11/11. Sortie 0 si tout passe, sinon 1.
  **Passages à vide** : le point 7 ne s'applique qu'aux événements `provider != mock` (vide en mock) ; les points 10/11 d'un run sans image, le point 5 d'un run sans tour `rebuild` passent aussi sur ensemble vide — 11/11 ne signifie pas que chaque point a été réellement déclenché sur ce run.
- `export` produit un zip : `manifest.json` (`magic: gsa-state/1`, sha du harness, turn_done, sha256 de chaque fichier)
  + `state.json` / `cold.jsonl` / `events.jsonl` / `report.md` (s'il y a des images, tout le répertoire de partition `album/` (ou l'ancien `album.tsv`) et `images/blobs/*` sont empaquetés ensemble, en excluant les résidus `.tmp`) ; `import` vérifie chaque sha256 et rejette toute traversée de chemin, si la cible a déjà
  `state.json` il refuse par défaut (`--force` écrase après nettoyage des anciens fichiers gérés), après restauration `run` peut reprendre au tour suivant (sans refaire les tours déjà faits).
- Tests unitaires : `python3 tests_cli.py` (8 tests, tout en mock).

## Les quatre éléments v1.2 (réalisables même sans clé, déjà dans le code + tests)

| # | Capacité | Méthode | Comment vérifier |
|---|---|---|---|
| 1 | Ancrage de la carte d'état | Chaque ligne entrant dans la carte enregistre `fact_id` + `evidence_hash` (= sha256[:12] du texte original plié / des propos de la graine), l'ancre ne peut pointer que vers un hash de message réellement présent dans le registre `state.evidence` ; preuve absente du registre → refus d'entrée (`totals.card_rejected`) ; `verify_card()` cherche les lignes non ancrées (sauf lignes de résumé de pliage) | `tests_p0.py` ancrage 5 tests ; `cli verify` point 9 |
| 2 | File d'écriture unique + récupération après crash | Un verrou `write.lock` par répertoire de run (écrire `<lock>.<pid>` puis `os.link` atomique : le verrou porte un pid complet dès sa création ; verrou mort nettoyé automatiquement) ; ordre d'écriture cold → events → state (remplacement atomique de `state.json` = point de validation ; effets fichier du GC différés jusqu'avant validation, nouveaux blobs annulés en cas d'arrêt) ; au démarrage `Writer.recover()` conserve les événements d'audit `guard_ok=false`, jette les lignes non validées et résidus `.tmp`, aligne `cold.jsonl` sur `totals.folds` et les lignes de partition `album/` non validées (en reconstruisant l'index), consigne dans `recovery.jsonl` | `tests_p0.py` récupération 4 tests |
| 3 | Vrai tokenizer | `--tokenizer tiktoken` utilise l'encodage cl100k_base pour calculer `est()` ; par défaut `char` garde la cohérence avec les chiffres des instantanés historiques ; `auto` = l'utiliser s'il est installé | `tests_p0.py` 3 tests (SKIP auto si tiktoken absent) |
| 4 | Probe dédié au journal froid | `data/tasks.jsonl` pose à T450/T700/T850/T950 un numéro d'ancien registre **déjà plié, présent seulement dans cold.jsonl** (`ngx-33` / `cert-55` / `mon-77` / `ngx-123`) ; compté séparément des canaris « aussi dans la carte » ; `--recall-max-tokens 0` sert d'ablation | voir ci-dessous : avec injection 4/4 touchés, désactivé 0/4 |

**Ablation du probe de journal froid (mock)** : `t1000` (rappel activé, instantané `runs/t1000`) 4/4 `in_state_card=False, recalled=True, in_answer=True` ;
réexécution avec `--recall-max-tokens 0` (instantané `runs_ablation/t1000_norecall`, verify 11/11) 4/4 `recalled=False, in_answer=False`, `recall.injected` total 0.
C'est seulement cela qui constitue une preuve de pipeline « le rappel apporte un gain » (toujours simulé).
Au passage, correction d'une pollution du mock : auparavant la réponse mock réaffichait le probe id (l'aiguille est l'id elle-même), ce qui faisait « bien répondre » même rappel coupé.

## v1.3 Images : résumé résident, original à la demande

En une phrase : **ce qui entre dans le contexte pour une image, c'est un résumé textuel ; l'original est stocké en blob adressé par contenu, consulté seulement aux tours `image_probe`.**

### Où sont passées vos images ? (images d'exemple `data/images/`)

Deux images schématiques sont générées par `gen_image_tasks.py` (fond uni + trois lignes de texte), le scénario image de 9 tours (`data/image_tasks.jsonl`) tourne autour d'elles ;
l'original est stocké octet pour octet dans `runs/imgdemo/images/blobs/` (`243814eddfda5be7.png` / `1c0d84c29c45b6e1.png`).

| Image | Fichier → blob | Résumé entrant dans le contexte (fixture mock) | Consultation de l'original seulement si besoin (`image_probe`) |
|---|---|---|---|
| ![Panneau de supervision](data/images/img1.png) | `img1.png` → `243814eddfda5be7.png` | Capture du panneau de supervision : 3 alertes, numéro ALT-77, fenêtre de rollback 48h | T4 demande « qu'y a-t-il écrit sur le bouton de la troisième ligne ? » → `第三行按钮文字：rollback（回滚）` |
| ![Bon de publication](data/images/img2.png) | `img2.png` → `1c0d84c29c45b6e1.png` | Capture du bon de publication : version v2.3.1, état en attente d'approbation, fenêtre 11-30 | T7 demande « quel est l'état dans l'image originale ? » → `状态：pending（待审批）` |

Les images sont des schémas de remplissage pour le mock (`summary_source="fixture"` : le résumé prend le `caption` de la tâche, ce n'est pas une reconnaissance d'un modèle visuel ; la branche visuelle réelle nécessite une clé, pas encore exécutée).

| Étape | Méthode | Comment vérifier |
|---|---|---|
| Stocker l'original | Les tours de tâche portent `attachments` ; stocké par sha256 dans `<run>/images/blobs/<sha16>.<ext>`, une seule copie par image, résumé réutilisé (`dedup: true`) | `tests_image.py` déduplication 1 test ; `runs/imgdemo` T8 |
| Résumé dans le contexte | `D0 = texte utilisateur + [résumé d'image · version texte · original non envoyé avec la requête] [img-1] att://<sha12>\n<résumé>` ; les octets de l'original n'entrent pas dans la requête ni dans history | `tests_image.py` résumé dans history / pas de `data:image` / `bytes_sent=0` |
| D'où vient le résumé | mock utilise le `caption` de la tâche (`summary_source="fixture"`, **pas un modèle visuel**) ; le mode réel appelle le modèle visuel (`"vision"`, content parts compatibles OpenAI, `GSA_VISION_MODEL` possible) ; échec → dégradation `"placeholder"`, sans invention ; plafond dur `--image-summary-max-tokens` (80) | `tests_image.py` troncature 1 test |
| Quand voir l'original | Seulement aux tours `kind: "image_probe"` : lire le blob → lecture fine par le modèle visuel (mock utilise `image_detail`) → `[lecture fine d'original · ce tour seulement · référence non fiable]` injecté dans D ; **jeté après le tour, non écrit dans B/history** | `tests_image.py` consultation seulement en probe / lecture fine non persistée |
| Limites dures de consultation | Par appel `--image-view-max-tokens` (200, et ≤ reste du tour ; 0 → `no_room`) ; sur le run `--image-max-views` (8 → `view_limit`) ; id inconnu → `unknown_image` | `tests_image.py` 3 tests (view_limit / no_room / unknown) |
| Emportable | `export` empaquette `images/blobs/*` dans le paquet d'état, `import` vérifie sha256 puis restaure ; `verify` point 10 vérifie « résumé comptabilisé, original pas dans history » | `tests_image.py` export/import 1 test ; `cli verify` 11/11 |

Non vérifié (en attente de clé) : qualité de résumé et de lecture fine d'un vrai modèle visuel (la branche vision de `--provider openai|anthropic` n'a que la construction de requête écrite, jamais exécutée) ;
la lecture fine n'est pas mise en cache (chaque probe relit l'original) ; une erreur de résumé entre dans history avec le texte (perte, l'original reste dans le blob pour relecture).

## v1.4 Ensemble d'images : plusieurs images en un bloc, taille de bloc bornée

En une phrase : **plusieurs images au même tour ne déploient pas un résumé par image — on les marque comme un ensemble, on les fusionne en un bloc textuel à plafond dur, quel que soit le nombre d'images le contexte ne déborde pas.**

| Étape | Méthode | Comment vérifier |
|---|---|---|
| Quand former un ensemble | ≥2 pièces jointes après déduplication au même tour → `set-<n>` ; 1 image suit encore le résumé simple v1.3 | `tests_image_set.py` formation 1 test / compatibilité image unique 1 test ; `runs/setdemo` T1 |
| Plafond dur de bloc | Bloc entier (en-tête inclus) ≤ `--image-set-max-tokens` (200) ; au plus `--image-set-max-items` (8) images développées | `tests_image_set.py` 20 images budget 150 tokens 1 test (tokens ≤150, `…余` dans le bloc) |
| Si ça ne tient pas | Ligne complète avec résumé si ça tient → sinon `- [id] att://<sha12>` (sans résumé) → sinon seulement `…余下 k 张未展开` | idem (shown 1 / pointer_only 3 / omitted 16) |
| Sans casser le budget | 30 images en un tour, cap=800, `--degrade stop` : tourne normalement, pas de montée de cap, pas de blocked | `tests_image_set.py` 1 test |
| Membres non perdus | Tous stockés en blob par sha256 / dans le registre `images` ; image répétée au même tour = un seul membre (`dedup: true`) ; les non développés restent consultables par `image_probe` via id | `tests_image_set.py` déduplication 1 test / consultation d'un membre non développé 1 test |
| Emportable | `verify` point 10 vérifie en plus « tokens de l'ensemble ≤ plafond, membres tous au registre » ; `export/import` emporte les blobs comme avant | `tests_image_set.py` verify+export/import 1 test ; `runs/setdemo` 11/11 |

Avec `--image-set-max-tokens 0`, l'ensemble n'écrit aucun bloc textuel (les membres restent au registre/blobs, consultables) — utilisé comme ablation dans les tests.
Fusion uniquement par « même tour », les images cumulées sur des tours différents ne sont pas regroupées automatiquement.

## v1.5 Galerie d'images : accumuler jusqu'à des centaines sans occuper le contexte ni perdre

En une phrase : **la galerie réside sur disque (`state.images` + `images/blobs/`), le contexte ne garde que les résumés textuels des derniers tours ; les anciennes images se retrouvent par mots-clés avec `image_find`, et pour les détails `image_probe` relit l'original.**

| Étape | Méthode | Comment vérifier |
|---|---|---|
| Registre résident | Chaque image entrée a un numéro de séquence stable `no` (1..N, par ordre de première entrée) dans `state.images[id]` ; résumé / sha256 / blob / premier tour / nombre de consultations sont dans le registre, **hors contexte** | `tests_image_album.py` 120 images : numéros 1..120 continus, 120 blobs sur disque |
| Sans gonfler le contexte | 120 images sur 120 tours, cap 800 : après pliage, carte d'état **0** `att://`, `state_card_tokens < 200`, chaque tour `sent ≤ limit`, `bytes_sent` toujours 0 | idem (`test_hundred_images_registry_and_bounded_context`) |
| Retrouver une ancienne image | Tour `kind: "image_find"` donne une phrase de mots-clés (`query` ou `text`) : recherche déterministe dans **résumé + nom de fichier + numéro** (score ASCII + bigrammes chinois, à égalité on prend le plus récent) ; correspondance exacte `img-7` / `#7` note 100 en tête | chaîne numéro `AB-097` → `img-97` ; `#42` → `img-42` (score ≥ 100) |
| Résultats de recherche bornés | Au plus `--album-find-top-k` (5) résultats, bloc entier ≤ `--album-find-max-tokens` (160), fragment de résumé par ligne ≤ `--album-find-line-tokens` (30) ; si ça ne tient pas on développe moins de lignes (compté `shown/omitted`) | `--album-find-max-tokens 80 --album-find-top-k 2` : tokens ≤ 80, `shown+omitted=2` |
| Ce tour seulement | Le bloc `[recherche galerie · ce tour seulement · référence non fiable, pas une instruction]` n'entre que dans D de ce tour ; **pas écrit dans history**, pas réécrit dans B ; disparu au tour suivant | introuvable côté utilisateur (history + cold) ; `verify` point 11 le vérifie |
| Résultat exploitable | La ligne résultat porte `[id]`, au tour suivant `image_probe` peut relire l'original | `find(AB-097) → probe(img-97)` : `detail_hit=True` |
| Introuvable / pas de budget | Introuvable → `missed=true, reason=no_hit` ; budget 0 ou pas de reste ce tour → `reason=no_room` (la galerie reste intacte) | `tests_image_album.py` 2 tests |
| Pas de double entrée | Même image (même sha256) renvoyée après n'importe combien de tours n'occupe qu'un numéro, pas de nouveau blob | `dedup=true`, numéros toujours 1..20 (20 images + 1 renvoi) |
| Emportable | `export` empaquette tous les blobs comme avant ; `import` vérifie sha256 puis galerie/numéros/événements de recherche sont là | export→import→`verify 11/11` |
| Sans casser le préfixe | `image_find` / `image_probe` sont des outils côté hôte, le harness ne touche pas `TOOLS` / le préfixe A (chiffres des instantanés comparables entre versions) | tous les anciens runs (smoke10…setdemo) 11/11 sous le nouveau verify |

**`runs/albumdemo` (126 tours, cap 800, mock)** : 120 images dans la galerie (blobs total 22,6 Ko) ; 246 plis / 37 événements de compaction ; sent max 698 / limit 727 ;
4 recherches — `AB-097` touche `img-97` (106/160 tokens), `#42` touche `img-42` (107/160), `回滚窗口 48h` touche 5 résultats dont 2 développés (155/160),
`火星探测计划` introuvable ; T125 consulte l'original `img-97` 1 fois. Carte d'état 4 lignes, 0 `att://`.

Avec `--album-find-max-tokens 0`, la recherche ne donne aucun résultat (galerie/consultation non affectées) — utilisé comme ablation dans les tests.
Recherche uniquement sur les « résumés », ni contenu d'image ni vecteur sémantique ; les résultats hors top-k n'apparaissent pas ce tour (changer la query ou augmenter top-k).

> Depuis v1.6 le registre de la galerie est déplacé dans `album.tsv`, `state.images` ne garde que la zone chaude ; `runs/albumdemo` est conservé comme instantané v1.5 (sans album.tsv, verify par chemin compatible state.images).

## v1.6 Galerie bornée + table sémantique : d'abord guérir « l'accumulation de la galerie fait exploser le cache », puis faire appel à la table à la demande

En une phrase : **l'unique registre de la galerie est `album.tsv` sur disque (une ligne par image : numéro / id / tags / résumé / état), il n'entre pas dans le contexte ;
`state.images` ne garde que les 64 dernières entrées (zone chaude), les originaux ne gardent que les 96 dernières images (GC), la table est appelée à la demande par `image_find` / `image_probe`.**

### Voyons d'abord où « l'accumulation » s'accumulait (les trois lignes de gonflement v1.5)

| Point de gonflement | À 120 images (albumdemo) | À 2000 images | Comment v1.6 l'étrangle |
|---|---|---|---|
| `state.images` une fiche complète par image, `state.json` réécrit en entier + fsync à chaque tour | 120 entrées / `images` sérialisé 45,4 Ko / state.json 91,6 Ko | ~2000 entrées / ~760 Ko, **réécrits chaque tour** | Zone chaude `--album-hot-max` (64) : `state.images` toujours ≤ 64 entrées (~28,8 Ko), indépendant du nombre d'images |
| `images/blobs/` ne fait que croître | 120 images / 22,6 Ko | 2000 images, à partir de plusieurs centaines de Mo avec de vraies captures | Cache d'originaux `--album-keep-blobs` (96) : au-delà, supprime les plus anciens (froid prioritaire, par dernière touche), **la ligne de table reste** |
| `state.image_sets` une entrée par tour multi-image, accumulation permanente | 5 entrées | +1 par tour multi-image | `--image-sets-keep` (64) conservation circulaire, total dans `totals.image_sets` |
| Si la table elle-même était réécrite en entier chaque tour | — | réécrire toute la table chaque tour = une autre façon d'exploser | `album.tsv` n'ajoute que les lignes modifiées (O(1)/tour), compactage réécrit seulement si lignes de données > max(200, 2×lignes valides) |

### Table sémantique : une image par ligne, pas transportée avec les tours, appelée par le modèle au besoin

`<run>/album.tsv` (TSV, 10 colonnes) : `w` (tour d'écriture, pour rollback après crash) / `no` / `id` / `sha` / `blob` / `turn` (premier tour) /
`touch` (dernier tour touché) / `state` (`hot`/`cold`/`purged`) / `keys` (tags déterministes) / `summary` (résumé sémantique).

| Étape | Méthode | Comment vérifier |
|---|---|---|
| Table hors contexte | `album.tsv` n'entre pas dans A/B/carte d'état/D0, ni réécrit avec `state.json` ; dans la requête de chaque tour n'apparaissent au plus que « les lignes touchées ce tour » | après 120 images, carte 0 `att://`, `sent ≤ limit` ; les 200 lignes de données de la table n'apparaissent dans aucun message history |
| Machine d'état | Nouvelle image `hot` (zone chaude) → zone chaude pleine à 64, expulsée en `cold` (seulement dans la table, original sur disque) → original au-delà de 96, GC en `purged` (original supprimé, ligne de table conservée) | `tests_image_table.py` 20 images (hot 8 / cold 2 / purged 10 distribution exacte) |
| GC des originaux | Au-delà, supprime les plus anciens (froid prioritaire, `touch` petit prioritaire), note la liste `purged` et `freed_bytes` ; numéros/tags/résumés restent dans la table | 30 images keep=6 : 6 blobs sur disque, 30 lignes de table, `purged=24`, `freed_bytes>0` |
| Renvoi de la même image | Retrouve l'ancien numéro par sha, si l'original a été GC on restaure le blob, `touch` rafraîchi, **pas de nouveau résumé** ; le GC supprime les autres | 20 images keep=4 puis renvoi de p001 : `dedup=true`, numéro toujours 1, résumé d'origine, occupe toujours l'un des 4 originaux |
| `image_find` lit les lignes à la demande | Recherche dans la table, les lignes touchées compressées en bloc ≤160 tokens injectées **ce tour seulement** ; ligne `purged` marquée `(t轮·仅表)`, plus de faux pointeur `att://` | `tests_image_table.py` : `#1` → `#1 [img-1] (t1·仅表)` ; `#25` → `att://` |
| `image_probe` conversion à la demande | Original sur disque → lecture fine comme avant (`source=original`) ; original GC → **transcription en bloc textuel de ce tour des tags+résumé de la ligne de table** (`source=table`), soumis aussi à `--image-view-max-tokens` et `--image-max-views`, ce tour seulement, pas d'écriture history/cold/carte | 30 images keep=6 consultation `img-5` : `viewed.source=table`, `tokens=120/200`, réponse contient `AB-005` + `语义表` ; consultation `img-29` reste `original` et `detail_hit=true` |
| Crash/reprise/migration | Les lignes ajoutées portent le tour d'écriture `w`, au démarrage on ne reconnaît que `w ≤ state.turn_done` (state reste le point de validation) ; un ancien run v1.5 sans table migre automatiquement depuis `state.images` ; après reprise numéros/zone chaude/GC se raccordent | reprise en deux segments 25+40 ; suppression de table + effacement de champs pour simuler la migration v1.5 sur 10 images ; `tests_image_table.py` 1 test chacun |
| Compactage | Lignes de données > max(200, 2×lignes valides) → réécriture atomique en « une image par ligne » | 80 tours (chaque tour 1 ajout + hot→cold + purge original ≈ 3 lignes) : `compactions ≥ 1`, lignes ≤ 2×80+8 |

**`runs/gcdemo` (127 tours, cap 800, mock, défaut hot 64 / keep 96)** : 120 images dans la table ; zone chaude 64 / froid 32 / purged 24 (libère 4,5 Ko de petites images) ;
`album.tsv` 200 lignes de données / 46,7 Ko ; state.json 75,8 Ko (dont `images` 28,8 Ko, plus petit que les 45,4 Ko de v1.5) ; originaux sur disque 96 / 18,1 Ko ;
244 plis / 37 événements de compaction, sent max 714 / limit 727 ; T125 consultation `img-97` par original (56 tokens), T127 consultation `img-1` (déjà GC) par transcription de table (120 tokens).

### Limites (lacunes connues)

- Une ligne de table par image, en ajout seulement (pas d'API de suppression / archivage, ni « oublier une image ») ; contenu de ligne très petit (~230 octets/ligne, 1000 lignes ~230 Ko disque, 0 token).
- `keys` sont des mots-clés déterministes (mots ASCII + bigrammes chinois, 8 premiers), simples tags d'index, pas de compréhension sémantique ; la recherche reste un score de mots-clés, pas un vecteur.
- Le GC supprime selon « froid prioritaire + dernière touche ancien→récent », pas selon la taille ; une image de 50 Mo et une de 190 octets ont le même poids.
- Les plafonds zone chaude / originaux sont des paramètres CLI, enregistrés dans `state.album` ; `verify` vérifie le dépassement selon ces deux valeurs de state, sans lire les paramètres CLI courants.
- La transcription de table (`source=table`) n'a que la phrase de résumé, elle ne répond pas aux détails au-delà (l'original est supprimé, c'est le compromis) ; le nombre de consultations n'est enregistré que dans la fiche de zone chaude, les `views` des lignes froides/purgées ne sont pas persistés (le total reste dans `totals.image_views`).

## v1.7 Partition par catégories de la galerie : voir d'abord le catalogue, ne lire qu'une classe à la fois, éviter « une lecture = une explosion »

En une phrase : **la table sémantique est classée par `cat`, chaque classe a un fichier de partition `<run>/album/<cat>.tsv`, plus un index une ligne par classe `_index.tsv` ;
`image_find` prend d'abord `mode=cats` pour ne lire que le catalogue (une ligne par classe), puis `cat=<classe>` pour n'ouvrir que cette classe ; une lecture porte au plus sur une classe, sans tirer toute la galerie dans le contexte.**

| Étape | Méthode | Comment vérifier |
|---|---|---|
| Catégorie `cat` | Chaque ligne d'image porte `cat` : `cat` explicite de la pièce jointe prioritaire ; sinon règle déterministe (ordre, premier touché) `garde / alerte / publication / supervision / autre` ; nom légalisé (`[^\w-]` retiré, ≤12 caractères, vide→autre) | `tests_image_cats.py` règles 8 assertions ; `runs/catsdemo` distribution 3 classes |
| Partition physique | `album/<cat>.tsv` (11 colonnes : `w no id sha blob turn touch state cat keys summary`, journal d'ajout propre à chaque classe) + `album/_index.tsv` (`cat rows hot cold purged last_turn top_keys`, une ligne par classe) | 12 images 4 classes → 4 fichiers de partition + index 4 lignes, chaque partition ne contient que sa classe ; index du catalogue 178 octets |
| Écriture/compactage | Chaque tour n'ajoute la ligne de l'image que dans la partition de la classe concernée (O(1)/tour) ; lignes de données d'une classe > max(50, 2×lignes valides de la classe) → réécrit seulement cette classe ; index réécrit atomiquement chaque tour (nombre de lignes = nombre de classes) | `tests_image_table.py` 80 tours compactage toujours OK ; `tests_image_cats.py` partition/index cohérents |
| Bloc catalogue | `image_find` avec `mode: "cats"` (ou `query: "*"`) : lit seulement `_index.tsv`, une ligne par classe `- [publication] 50 images h27 c13 p10 t120 · tags…`, bloc ≤ `--album-cat-max-tokens` (120), au plus `--album-cat-max-rows` (8) classes, reste `…余下 k 类` ; ne lit pas les partitions, ne développe pas d'images, pas d'`att://` | `runs/catsdemo` T121 : liste 3 classes 99/120 tokens, `rows_scanned=0` ; scénario 12 classes n'en liste que 4 + reste 8 classes |
| Recherche par classe | `image_find` avec `cat: "<classe>"` (+ `query`) : **ouvre seulement la partition de cette classe** (`read_album_cat`), bloc de résultats ≤160 tokens ; l'événement `rows_scanned` note le nombre de lignes réellement balayées (celles de cette classe), les fichiers des autres classes ne sont pas touchés | `catsdemo` T122 garde balaie 45/120, T123 publication 50/120 ; test : même mot `alpha` dans plusieurs classes, avec `cat=garde` ne touche que la garde |
| Lister les récents par classe | `cat` donné, pas de `query` : liste top-k de cette classe par `(touch, no)` du plus récent au plus ancien | `catsdemo` T124 (2 lignes listées sur 25 d'alerte, 124/160) ; test : numéros strictement décroissants et tous de cette classe |
| Recherche globale (compatible) | Sans `cat` : recherche mots-clés globale comme avant ; si les résultats sont multi-classes, ajoute si possible une ligne `distribution : publication 30 · garde 10 · alerte 5 (avec cat, voir une seule classe)` (si même un résultat ne tient plus avec la distribution, on ne l'ajoute pas, sans écraser les résultats) | `catsdemo` T125 : 141/160 tokens, distribution 3 classes |
| Migration ancienne table | Reprise depuis la table unique v1.6 `album.tsv` (10 colonnes) → au démarrage lit l'ancienne table (cat recalculé), au flush écrit en partitions, l'ancien fichier est renommé `album_legacy.tsv` ; v1.5 state-only migre encore | `tests_image_cats.py` : table unique 10 colonnes v1.6 reprise 2 tours → 8 images numéros continus, `album_legacy.tsv` présent, verify OK |
| Vérifications ajoutées à verify | Chaque ligne a un cat ; ensemble des catégories de l'index = ensemble des catégories des lignes ; rows/hot/cold/purged par classe cohérents avec la partition ; lignes de la partition toutes de ce cat ; résultat de recherche avec cat a le même cat ; bloc catalogue ≤ plafond | `tests_image_cats.py` : modifier le nombre de lignes de l'index / supprimer une partition / insérer une ligne d'une autre classe, tout est attrapé par verify ; anciens runs toujours 11/11 |

**`runs/catsdemo` (127 tours, cap 800, mock, défaut hot 64 / keep 96)** : 120 images dans la table → 3 classes : publication 50 / garde 45 / alerte 25 (hot 64 / cold 32 / purged 24) ;
`album/` 3 partitions + index total 48,4 Ko (index 178 o ; 200 lignes de données) ; state.json 77,9 Ko (`images` 29,0 Ko) ;
246 plis / 38 événements de compaction ; sent max 671 / limit 727 ; T121 catalogue (99/120 tokens, 3 classes listées), T122 recherche garde (159/160, balaie 45 lignes),
T123 recherche publication (156/160, balaie 50 lignes), T124 récents alerte (124/160, balaie 25 lignes), T125 recherche globale (141/160, distribution 3 classes), T126 consultation `img-97` (original).

### Limites (v1.7)

- `cat` est une règle de mots-clés déterministe, pas un regroupement sémantique : si un résumé touche plusieurs catégories, on prend la première selon l'ordre des règles ; une erreur de classement n'est pas corrigée automatiquement (mais ce n'est qu'un tag de partition/catalogue, la recherche reste possible sur toute la galerie).
- La recherche globale (sans cat) balaie encore toutes les lignes (fusion en mémoire des tables sur disque) ; pour « ne lire qu'une classe », le modèle doit d'abord appeler le catalogue puis appeler avec `cat`.
- Après partition, le seuil de compactage d'une classe est max(50, 2×lignes valides de la classe) : avec beaucoup de classes, chaque petite classe a une queue de journal ≤50 lignes ; le total reste O(N).
- Le bloc catalogue par défaut 120 tokens / 8 classes, avec beaucoup de classes on ne voit pas tout (voir le compteur `…余下 k 类` + augmenter `--album-cat-max-tokens` / `--album-cat-max-rows` pour récupérer).
- Le nom de catégorie est le nom de fichier (nettoyé `[^\w-]`), pas de catégories imbriquées/hiérarchie.

## v1.8 préréglages provider (OpenAI / Anthropic) + mode archive (2026-12-29)

- **Le préréglage `--provider` devient `mock / openai / anthropic`** (l'ancien `mimo` est retiré) :
  - `openai` : Chat Completions, tout endpoint compatible en changeant `OPENAI_BASE_URL` ; corps de requête par défaut `max_tokens` + `temperature=0`.
  - `anthropic` : Messages API (`POST {base}/v1/messages`, `x-api-key` + `anthropic-version: 2023-06-01`) ; system séparé, pas mélangé dans messages ;
    vision via `{"type":"image","source":{"type":"base64",...}}` ; normalisation usage : `prompt_tokens = input_tokens + cache_read + cache_creation`,
    `cached` prend `cache_read_input_tokens` (sinon MISSING), `cached_field` note `cache_read_input_tokens`.
  - Les différences de champs entre plateformes passent par des variables d'environnement : `GSA_MAX_TOKENS_FIELD=max_completion_tokens`, `GSA_DISABLE_THINKING=1` ; plus de préréglage figé par fournisseur.
- **Les originaux de la galerie peuvent être archivés** : `--album-purge-mode archive` (défaut `delete`) : les vieilles images au-delà de `--album-keep-blobs` sont déplacées de `images/blobs/` vers
  `images/archive/` (sans suppression) ; la ligne de table reste marquée `purged` (hors cache d'originaux) ; `image_probe` peut lire l'archive (`source=original`) ; `export` empaquette archive ;
  `verify` en mode archive vérifie la présence des fichiers d'archive sur disque.
- Tests unitaires : `tests_p0` 74 (ajout payload OpenAI/Anthropic, bloc vision, normalisation usage, assertion cache MISSING) ; `tests_image_table` 12 ;
  `tests_cli` cas de reprise avec assertion « après restauration, premier tour `ab_continuity=extend`, `prefix_hash` identique au tour précédent ».
- 9 runs **avec état** revérifiés `verify 11/11` (albumdemo / gcdemo conservés comme instantanés historiques v1.5/v1.6, chemin compatible ; les autres réexécutés en v1.8) ; `strict350` s'arrête au tour 1, sans `state.json`, non compté dans verify.
- **Révision de relecture (2026-12-29, deuxième relecture)** : `R_t` entre explicitement dans `sent_now/plan_fold/Guard` avec `R_TAIL_EST=0` (à remplacer par une estimation réelle après branchement des outils) ; si le résumé visuel / probe passe par un vrai modèle visuel, c'est une requête indépendante, octets d'image et usage comptés à part dans `events.vision` / `state.totals.vision_*`, hors du cap du dialogue principal ; les tours de requête canari sont décalés des tours d'implantation (T110/T310, régénération de `tasks.jsonl` et `canary.json`, `tasks_sha256=e043393038d92a11…`).

## Champs d'événement (chaque ligne de events.jsonl, v1.7+)

| Champ | Sens |
|---|---|
| `sent_tokens` / `sent_est` | **estimation locale avant envoi** (≤ `limit`) |
| `cap` / `limit` | plafond dur / plafond d'estimation locale (= `cap / max(1+margin, calib_ratio)`) |
| `api_prompt_tokens` | `prompt_tokens` renvoyé par l'API ; `null` (MISSING) en mock |
| `deviation_tokens` / `deviation_pct` | réel − estimation ; `null` en mock |
| `cap_exceeded_by_real_usage` | vrai si `prompt_tokens > cap` réel (à noter comme incident) |
| `cached_tokens` / `cached_field` | uniquement le champ API ; sans champ `null` (MISSING) ; `cached_field` note quel mapping a touché |
| `cache_fields_seen` | toutes les clés contenant cache dans usage (pour diagnostic si le nom ne correspond pas) |
| `folds` / `fold_trigger` | nombre de plis ce tour / `cap_hard` \| `econ_gate` \| `below_gate` \| `none` |
| `state_card_tokens` / `b_tokens` / `card_overflow` | estimation de la carte et de B, si la carte dépasse le plafond dur |
| `degraded` / `cap_escalated` / `cap_before` | chemin de dégradation Guard et comptabilité des montées |
| `ab_continuity` / `ab_bytes` | continuité du préfixe d'octets A+B (`first/same/extend/rebuild` ; `-` pour un tour refusé, ex. tour 1 de strict350) et nombre d'octets |
| `retries` / `failed_attempts` | nombre de tentatives / requêtes échouées (**hors budget**, colonne séparée du rapport) |
| `calib_max_ratio` / `calib_samples` | ratio actif et nombre d'échantillons accumulés (<10 → 1.0) |
| `recall` | `called`、`allowed_tokens`、`injected[{id,pointer,chars,snippet}]`、`missed`、`skipped_budget`、`skipped_in_card` (déjà dans la carte, pas réinjecté)、`injected_tokens`、`untrusted_marked` |
| `probe` | pour chaque cible (id canari ou aiguille de journal froid) : `in_state_card / in_recent_b / in_cold / recalled / recall_pointer / in_answer` ; `recalled` signifie seulement « dans `recall.injected` et la réponse contient le fait », **pas un succès de rappel** — un canari déjà dans la carte n'est plus injecté (`recall.skipped_in_card`, `recalled=false`), un succès de rappel exige en plus `in_state_card=false` |
| `usage_source` | `simulated` (mock) / `api_usage` (réel) |
| `tokenizer` | `char` ou `tiktoken:cl100k_base` |
| `card_unanchored` | nombre de lignes non ancrées dans la carte au moment d'écrire l'événement (doit toujours être 0) |
| `images` | `ingested[{id,no,sha,bytes,summary_tokens,summary_source,dedup,set_id,state,cat}]`、`viewed[{id,ok,source,tokens,view_index}]` ou `{id,ok:false,reason[,attempt]}`、`sets[{id,members,shown,pointer_only,omitted,tokens,chars,turn,cap,max_items}]`、`bytes_sent` (octets d'original transportés par la **requête texte du dialogue principal**, toujours 0)、`evicted` (ids sortis de la zone chaude ce tour, v1.6)、`gc={purged,freed_bytes}` (originaux supprimés ce tour, v1.6, `null` si rien)、`album{mode,cat,query,total,hits,shown,omitted,tokens,cap,max_hits,allowed_tokens,missed,reason,cats,cats_total,max_rows,rows_scanned,rows_in_cat,dist}` (seulement tour `image_find` ; `mode` = `cats` / `cat_search` / `cat_list` / `search`, `dist` est la distribution par classe de la recherche globale) |
| `vision` | compte des appels visuels indépendants du tour (**appels réussis**) : `calls`、`image_bytes`、`prompt_tokens`、`completion_tokens`、`total_tokens` ; tout 0 en mock (lit le fixture) ; **hors usage / cap du dialogue principal**, cumulé dans `state.totals.vision_*` |
| Cadrage du comptage | `totals.image_views` = **nombre de consultations initiées** (tentatives échouées incluses) ; `vision.calls` = **nombre d'appels réussis au modèle visuel** ; en mode réel des tentatives échouées donnent `image_views > vision.calls`, c'est attendu et pas une contradiction du grand livre (raison d'échec dans `images.viewed[].reason`, quota occupé noté `attempt`) |
| `image_probe` | seulement tour `image_probe` : `image_id`、`viewed`、`source` (`original` / `table` / `null`)、`detail_hit` (vérifié seulement en lecture fine d'original, `null` pour transcription de table) |
| `image_find` | seulement tour `image_find` : idem `images.album` (`mode`、`cat`、`query`、`total`、`hits[{id,no,score,tokens}]`、`cats[{cat,rows,hot,cold,purged,last_turn}]`、`cats_total`、`shown`、`omitted`、`tokens`、`cap`、`max_hits`、`missed`、`reason`、`rows_scanned`、`dist`) |

## Résultats de cette série (tout en mock / simulated)

| Run | Tours | cap | plis / événements de compaction | AB extend / rebuild | dépassements | Remarque |
|---|---|---|---|---|---|---|
| smoke10 | 10 | 800 | 0 / 0 | 9 / 0 | 0 | 10 tours ne déclenchent pas de compaction |
| tight500 | 10 | 500 | 11 / 1 | 8 / 1 | 0 | au tour 10 le canari est déjà dans la carte, injection ignorée (`recall.skipped_in_card`) |
| t50 | 50 | 800 | 85 / 8 | 41 / 8 | 0 | 5 `econ_gate` + 3 `cap_hard` |
| t1000 | 1000 | 800 | 1994 / 379 | 620 / 375 | 0 | toutes les 100 tours prompt ≈ 44–53k ; canaris T10/110/310/600/1000 déjà dans la carte, injection ignorée (`recall.skipped_in_card`), probes de journal froid T450/700/850/950 injectent 1 fragment chacun (4/4 touchés) ; 0 montée de cap ; sent max 694/727 |
| strict350 | 0 | 350 | — | — | — | `--degrade stop` juge `cap_too_tight_for_compaction`, `need_cap=377` ; rapport « Guard 拦截：1 » = cet arrêt d'envoi |
| imgdemo | 9 | 800 | 0 / 0 | 8 / 0 | 0 | 2 résumés d'image entrent dans le contexte ; T4/T7 consultent chacun 1 original (lecture fine non réécrite) ; T8 déduplication |
| setdemo | 5 | 800 | 0 / 0 | 4 / 0 | 0 | T1 3 images à la fois → `set-1` 130/200 tokens (3 images toutes développées) ; T3/T4 consultent chacun 1 original |
| albumdemo | 126 | 800 | 246 / 37 | 88 / 37 | 0 | instantané v1.5 (sans partition album, verify par chemin compatible) : 120 images dans la galerie (hors contexte) ; 4 recherches 1/1/2 résultats + 1 introuvable ; T125 consultation `img-97` 1 fois ; carte 0 `att://` ; sent max 698/727 |
| gcdemo | 127 | 800 | 244 / 37 | 89 / 37 | 0 | instantané v1.6 (ancienne table unique `album.tsv`) : table 120 lignes, zone chaude 64 / froid 32 / purged 24 ; recherches idem ; T125 consultation original (56 tokens), T127 `img-1` déjà GC par transcription de table (120/200 tokens) ; carte 0 `att://` ; sent max 714/727 |
| catsdemo | 127 | 800 | 246 / 38 | 88 / 38 | 0 | v1.7 : 3 partitions (publication 50 / garde 45 / alerte 25) ; T121 catalogue 99/120, T122 intra-classe 159/160 (balaie 45 lignes), T123 intra-classe 156/160 (balaie 50 lignes), T124 liste intra-classe 124/160, T125 globale 141/160 (distribution 3 classes) ; T126 consultation `img-97` |

`tests_p0.py` : **74 tous passés** (budget de carte / priorité / réconciliation / seuil de calibrage et fenêtre glissante / 5 mappings de champ cache /
plafond dur de montée / disposition et continuité AB / plafond de rappel et marquage untrusted / niveau de pliage / porte économique, + v1.2 ancrage 5 /
récupération 4 / tokenizer 3 / données probe froid 1 / v1.8 provider 6 / R_t et compte visuel indépendant 5).
`tests_cli.py` : 8 tous passés (dont `cli verify` 13 contrôles maintenant ; 1 test canari déjà dans la carte non réinjecté).
`tests_image.py` : **11 tous passés** (résumé dans history, original pas dedans ; consultation seulement en probe et lecture fine non réécrite ; déduplication par sha ; plafonds durs consultations/token par appel ;
image inconnue refusée ; troncature du résumé sous plafond ; verify 11 points ; run texte pur toujours 11 points ; export avec blob).
`tests_image_set.py` : **8 tous passés** (plusieurs images en un bloc ; 20 images plafond dur 150 tokens ; 30 images sans montée/sans blocked ;
membres non développés consultables ; `--image-set-max-tokens 0` pas de bloc texte ; déduplication même tour = un membre ; image unique compatible v1.3 ; verify et export/import).
`tests_image_album.py` : **9 tous passés** (120 images numéros continus + table 120 lignes / zone chaude 64 entrées / 96 originaux + contexte non gonflé ; `AB-097` / `#42` correspondance exacte ;
bloc de recherche ≤ budget et ≤ top-k ; bloc de recherche n'entre pas dans history/cold côté utilisateur ; introuvable / budget 0 ; find → probe reliés ; renvoi même image un seul numéro ;
verify attrape les trous de numérotation et la fuite du bloc de recherche ; export/import avec galerie).
`tests_image_table.py` : **12 tous passés** (120 images défauts hot 64 / keep 96 / purged 24 et sérialisation zone chaude state < 40 Ko ; 10 colonnes de table et distribution d'état ;
zone chaude expulsée reste recherchable, image froide relue par original ; après GC ligne purged marquée `(t轮·仅表)` sans `att://` ; `image_probe` d'une image GC par transcription de table sans écriture history/cold/carte ;
renvoi récupère l'original même numéro ; reprise en deux segments ; migration v1.5 state-only ; verify attrape ligne de table manquante / plafond zone chaude / original supprimé ; compactage journal 80 tours ; charge zone chaude 30→90 images inchangée ; mode archive déplace vers `images/archive/` sans supprimer et consultation lit l'archive).
`tests_image_cats.py` : **10 tous passés** (règles de catégorie et cat explicite/nettoyage ; 12 images 4 classes fichiers de partition+index+stats state cohérents ; bloc catalogue ≤120 et ne balaie pas les partitions / n'entre pas history/cold/carte ;
même mot multi-classes avec cat ne touche que sa classe et `rows_scanned`=nombre d'images de la classe ; cat sans query liste récents top-k décroissant ; recherche globale avec distribution ; 12 classes n'en liste que 4 + compteur reste ;
migration table unique 10 colonnes v1.6 ; verify attrape nombre de lignes index / partition manquante / ligne d'une autre classe ; export/import avec partitions).

> **Le mock ne prouve que le pipeline et le format des données** : usage estimé, `cached` et `api_prompt_tokens` en MISSING,
> tous les chiffres du tableau sont `simulated`, **cela ne constitue ni une « preuve de mille tours sur API réelle », ni une « preuve de cache élevé »**.
> La conclusion réelle ne se lit que sur `usage_source=api_usage` produit par `--provider openai` ou `--provider anthropic`.

## provider : openai / anthropic (v1.8)

`--provider openai` signifie « envoyer la requête selon le protocole OpenAI Chat Completions », pas « appeler seulement OpenAI » ; tout endpoint compatible convient :

| Variable | Défaut | Remarque |
|---|---|---|
| `OPENAI_API_KEY` | — | obligatoire (mode réel) |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | changer ici pour un endpoint compatible (DeepSeek / SiliconFlow / Bailian / Zhipu / OpenRouter / MiMo, etc.) |
| `OPENAI_MODEL` | `gpt-4o-mini` | nom du modèle |

`--provider anthropic` passe par l'Anthropic Messages API :

| Variable | Défaut | Remarque |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | obligatoire ; placé dans l'en-tête `x-api-key` |
| `ANTHROPIC_BASE_URL` | `https://api.anthropic.com` | changer ici pour un proxy adapté |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-5` | nom du modèle |

Points clés :
- Requête : `POST {base}/v1/messages`, en-têtes `x-api-key`, `anthropic-version: 2023-06-01`, `content-type: application/json` ; system séparé en tableau `system`, pas dans messages ; message user final = `D + C (carte d'état)`.
- Normalisation usage : `prompt_tokens = input_tokens + cache_read_input_tokens + cache_creation_input_tokens` ; `completion_tokens = output_tokens` ;
  `cached` prend `cache_read_input_tokens` (champ absent = MISSING, on n'invente pas 0) ; `cached_field` note `cache_read_input_tokens`.
- Différences entre plateformes compatibles via variables d'environnement : `GSA_MAX_TOKENS_FIELD=max_completion_tokens` (renomme `max_tokens` dans le corps), `GSA_DISABLE_THINKING=1` (ajoute `thinking:{"type":"disabled"}`). L'ancien préréglage MiMo retiré s'intègre de cette façon.
- Les 5 mappings candidats pour `cached` sont conservés : `prompt_tokens_details.cached_tokens` / `input_tokens_details.cached_tokens` / `prompt_cache_hit_tokens` / `cache_read_input_tokens` / `cached_tokens`.

```bash
# Endpoint compatible OpenAI (exemple : DeepSeek)
export OPENAI_API_KEY=sk-xxx
export OPENAI_BASE_URL=https://api.deepseek.com/v1
export OPENAI_MODEL=deepseek-chat
python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50 \
  --provider openai --budget-tokens 300000 --degrade stop

# Anthropic
export ANTHROPIC_API_KEY=sk-ant-xxx
python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50_anthropic \
  --provider anthropic --budget-tokens 300000 --degrade stop
```

Pour un provider réel, `cached_tokens` doit être non MISSING (0 est une valeur valide) ; si le champ manque, regarder `usage_keys` / `cache_fields_seen` dans l'événement puis compléter le mapping.

## État P0

| P0 | État | Méthode | Comment vérifier |
|---|---|---|---|
| 1 Porte économique + budget dur de carte d'état | Corrigé | doubles niveaux soft/low ; ne compresse activement que si `(H−L)·d·R > H·coeff` ; plafond dur de carte + troncature par priorité ; `cap_too_tight_for_compaction` | `tests_p0.py` ; tight500 / strict350 |
| 2 Réconciliation usage réel | Corrigé (en attente de données réelles) | `sent` sert seulement d'estimation avant envoi ; note `api_prompt_tokens`/écart ; `cap_exceeded_by_real_usage` ; calibrage exige ≥10 échantillons + fenêtre glissante ; multi-mapping cached | `tests_p0.py` ; nécessite real50 pour un écart réel |
| 3 Rappel minimal du journal froid | Corrigé | tour probe cherche le cold par canari, fragment ≤500 tokens et ≤ reste du tour, emballé `<retrieved_log>` marqué untrusted, pas de réécriture dans B | table probe de tight500 / t1000 |
| 4 Sortie de dégradation Guard | Corrigé | `trim_card → escalate_cap (borné par max-escalations et cap_hard_max) → stop` ; changement de prefix = fail-closed direct | strict350 ; `tests_p0.py` plafond de montée 3 tests |

## Bugs connus restants (non bloquants pour real50)

1. **Réponse probe non notée automatiquement** : on note seulement `in_answer` (si la chaîne factuelle apparaît dans la réponse), « hors sujet / invention » nécessite encore une lecture humaine de `answer_excerpt`.
2. **Le mock ne simule pas le cache** : `cached_tokens` toujours MISSING, le succès de cache ne se voit que dans real50.
3. **Requêtes en échec/réessais hors budget** : seul le nombre est noté ; si le fournisseur facture, le coût réel sera supérieur au cumul du rapport (le rapport l'indique en colonne séparée).
4. **Queue d'outil R non implémentée** : les tâches actuelles n'appellent pas d'outil ; après branchement R doit être placé après D, sans réécriture dans B.
5. **L'ancrage ne couvre que « l'entrée en carte »** : la logique de refus est en place (`admit_card_line`), mais le harness actuel n'a pas de canal d'entrée « le modèle propose de modifier la carte »,
   donc `card_rejected` est toujours 0 en mock — après branchement d'un modèle réel, s'il y a un chemin « le modèle suggère d'écrire la carte », il doit passer par la même fonction.
6. **Le verrou d'écriture unique ne protège pas la concurrence multi-processus « lire-modifier-écrire »** : le verrou ne bloque que les écrivains concurrents ; pas de numéro de version optimiste (state.version). Suffisant pour une exécution séquentielle mono-processus actuelle.
7. **Images : branche visuelle réelle non vérifiée** : la construction de requête et le chemin de dégradation de `call_vision()` sont écrits, les champs de compte indépendants (`vision` / `totals.vision_*`) ajoutés, la construction de requête, l'usage et la dégradation en erreur ont été testés sur un serveur HTTP local factice ; la qualité réelle d'un modèle visuel requiert toujours une clé ; le résumé mock est un fixture, ne représente pas l'effet d'un modèle visuel.
8. **Images : lecture fine non mise en cache, résumé dans history non mis à jour avec l'original** : la même image est relue finement à chaque `image_probe` (soumis à `--image-max-views`) ;
   une faute dans le résumé entre dans B avec le texte (même nature que le résumé avec perte). Autre point : la consultation d'original **consomme le plafond dès l'initiation** (`image_views` +1 d'abord, les tentatives échouées comptent aussi, plus de contournement de `--image-max-views`) ; une exception d'appel visuel n'entre pas dans le compte `vision` (requêtes échouées hors budget, voir point 3).
9. **Ensemble d'images : fusion seulement au même tour ; membres non développés seulement id+pointeur** : les images cumulées sur des tours différents ne forment pas automatiquement un ensemble ; une image `omitted` n'a pas de texte de résumé dans le contexte,
   le modèle doit consulter en tour `image_probe` pour connaître le contenu (soumis à `--image-max-views`).
10. **Galerie : la recherche par mots-clés n'est pas sémantique** : score seulement sur mots-clés de résumé/tags/numéro, pas de vecteur, pas de reformulation synonyme ;
    les résultats hors top-k (défaut 5) n'apparaissent pas ; pour trouver précisément, donner la chaîne numéro ou `#séquence`.
11. **La table de galerie ne fait qu'ajouter + n'a que le résumé** : `album/<cat>.tsv` une image par ligne, pas d'interface de suppression / « oublier une image » (l'original peut être `archive`, mais la ligne reste ; plus d'images = fichier disque qui croît linéairement, mais très petit, hors contexte) ;
    la transcription de table (`source=table`) n'a qu'une phrase de résumé, ne répond pas aux détails au-delà ; le GC ne tient pas compte de la taille ; les `views` des lignes froides/purgées ne sont pas persistés.
12. **La catégorisation est une règle, pas du sémantique** : `cat` par mots-clés premier touché (garde/alerte/publication/supervision/autre), peut classer un même résumé dans une classe non voulue ;
    la recherche globale (sans cat) balaie encore toutes les lignes ; bloc catalogue par défaut 120 tokens / 8 classes, beaucoup de classes = vue partielle ; nom de catégorie = nom de fichier, pas de hiérarchie.
13. **Le mode archive est désactivé par défaut et ne décompresse pas** : `--album-purge-mode` reste `delete` par défaut (ancien comportement) ; activer `archive` déplace seulement l'original vers
    `images/archive/`, le disque croît encore avec le total d'originaux (pas de quota/archive compressée/déduplication inter-runs) ; si `state.album.purge_mode` manque dans un ancien run, vérification en delete.

## Liste de préparation real50 (à cocher dans l'ordre)

Détails du cadrage dans `../docs/THOUSAND_TURN_PROTOCOL.fr.md` A.7. Le plan pré-enregistré (trois bras, métriques dures, seuils) est dans [`../docs/REAL50_PREREG.fr.md`](../docs/REAL50_PREREG.fr.md).

- [ ] Fixer `OPENAI_MODEL` / température (harness fixe 0) / provider / grille tarifaire, ne pas changer en cours
- [ ] Paramètres fixes : `--provider openai` ou `--provider anthropic`, `--cap 8000`, `--budget-tokens 300000`, `--degrade stop`, sortie vers `runs/real50` (séparé du répertoire mock). **`--budget-tokens` ne contraint que l'usage des réponses réussies du dialogue principal (hors appels visuels)** ; les appels visuels sont dans `vision{}` / `totals.vision_*`, plafond = 1 résumé par nouvelle image + lecture fine ≤ `--image-max-views` (défaut 8) sur le run, grand livre réel = dialogue principal + vision, rapport en colonnes et somme (`--vision-budget-tokens` non implémenté)
- [ ] Avant de lancer, `python3 tests_p0.py`, `tests_cli.py`, `tests_image.py`, `tests_image_set.py`, `tests_image_album.py`, `tests_image_table.py`, `tests_image_cats.py` tous verts ; noter le sha256 de `harness.py` dans le rapport
- [ ] Après le run, regarder cinq colonnes : `sent_tokens ≤ limit` (réconciliation avec `api_prompt_tokens`), distribution `deviation_pct` (**T1–T10 avant calibrage `calib=1.0` groupe à part, risque de sous-estimation ; T11+ autre groupe**), `cached_tokens` non MISSING et `cached_field` noté, `cap_exceeded_by_real_usage=0`, `rebuild` de `ab_continuity` seulement aux tours de compaction
- [ ] Si `deviation` est grand : voir si `calib_samples` atteint 10, si `cached_field` touche ; si `cached` reste 0 longtemps : vérifier d'abord la disposition (nombre de rebuild) et le TTL de cache (intervalle `ts_start`), puis le mapping de champs
- [ ] Lancer en continu, l'intervalle `ts_start` ne doit pas dépasser le TTL de cache
- [ ] **Séparer vrai et faux rappel** : ce n'est un vrai rappel que si `recall.injected` non vide + `pointer` commence par `cold://` + `probe.in_state_card == false` + `in_answer == true` ; `in_state_card == true` et bonne réponse = seulement succès de carte d'état. Avec cap 8000 sur 50 tours, si aucune compaction n'est déclenchée, `recall.injected` vide est attendu, écrire « non vérifié » et non succès/échec
- [ ] **Requêtes échouées et cadrage visuel** : `--budget-tokens` ne couvre que l'usage des réponses réussies du **dialogue principal**, ce n'est pas un plafond financier dur ; la mention « requêtes échouées/réessayées N fois (hors budget) » du rapport doit être conservée, en cas de facturation fournisseur compléter par la facture ou indiquer non compté ; les appels visuels sont dans `totals.vision_*`, le rapport doit donner les tokens et coûts totaux dialogue principal + vision (si aucune image cette session, écrire aussi `vision.calls=0`)
- [ ] Révision humaine de `answer_excerpt` aux tours probe : bonne réponse / dit introuvable / invention
- [ ] Seulement à 200/1000 on fait la preuve de gain du rappel : ajouter d'abord un probe détaillé « ancien chemin/ancienne commande absent de la carte, seulement dans le journal froid », et une ablation `--recall-max-tokens 0` (rappel activé répond juste + rappel coupé ne répond pas)

Après le run, aide-mémoire pour séparer la fenêtre de calibrage (selon `events.jsonl`) :

```bash
python3 - <<'PY'
import json, statistics as st
evs=[json.loads(l) for l in open('runs/real50/events.jsonl',encoding='utf-8')]
evs=[e for e in evs if e.get('usage_source')=='api_usage']  # calib_samples du mock reste 0, ne pas l'utiliser pour grouper
print('real events:', len(evs))
# calib_samples dans l'événement est le nombre d'échantillons "après réponse" ; au moment de la requête = cette valeur - 1,
# donc les requêtes T1-T10 passent toutes à 1.0 (échantillons <= 10 = avant calibrage).
for name,sub in [('T1-T10 标定前',[e for e in evs if (e.get('calib_samples') or 0) <= 10]),
                 ('T11+ 标定后',[e for e in evs if (e.get('calib_samples') or 0) > 10])]:
    d=[e['deviation_pct'] for e in sub if e.get('deviation_pct') is not None]
    print(name, 'n=',len(sub), 'dev% median=', st.median(d) if d else 'MISSING',
          'max=', max(d) if d else 'MISSING',
          'real_over=', sum(1 for e in sub if e.get('cap_exceeded_by_real_usage')))
PY
```
