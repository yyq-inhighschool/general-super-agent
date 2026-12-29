# general-super-agent

<p align="center">
  <a href="README.md">🇨🇳 简体中文</a> |
  <a href="README.zh-TW.md">🇨🇳 繁體中文（Taïwan, Chine）</a> |
  <a href="README.en.md">🇬🇧 English</a> |
  <a href="README.fr.md">🇫🇷 Français</a> |
  <a href="README.ja.md">🇯🇵 日本語</a> |
  <a href="README.ko.md">🇰🇷 한국어</a>
</p>

> **Faire durer une conversation toute une vie : pas de nouvelle fenêtre, pas de perte de continuité, une sortie API toujours bornée, un cache jamais cassé.**

Une **coquille de session multi-hôtes + couche de gouvernance de sortie** pour agents locaux.

Côté utilisateur, il n'y a qu'une session continue ; en interne, chaque requête envoyée à l'API LLM passe par un découpage dur, une réservation de budget et des sondes auditables. La mémoire est externalisée, en deux niveaux chaud/froid, et rappelée à la demande ; l'état et les journaux sont exportables, sauvegardables et migrables.

**Structure principale** : **coquille de session + état portable + sortie réconciliable + Garde minimale** ; le compresseur est enfichable — par défaut de l'hôte, implémentation externe, ou celle de GSA. Pour les implémentations voisines et les frontières de coexistence, voir [docs/RELATED_WORK.md](docs/RELATED_WORK.md).

> **Status: Design Manifesto / WIP Placeholder.**
> Ce dépôt est au stade de convergence d'architecture, avant le MVP. Il n'existe pas encore de produit exécutable, et aucun chiffre de performance, d'économie, de taux de cache ou de précision mémoire n'est revendiqué.
> Toute métrique future doit provenir de l'`usage` réel de l'API, de journaux bruts et de scripts reproductibles : pas de chiffres inventés, pas de fenêtres choisies sur mesure, pas de mélange de modèles, pas de journaux retouchés.

> Ce fichier est un **résumé**. Le texte complet est dans [README.md](README.md) (chinois) et [README.en.md](README.en.md) (anglais). Les documents de `docs/` sont uniquement en chinois.

---

## 1. Pourquoi c'est nécessaire

Les agents à conversation longue finissent par heurter quatre murs :

1. **Explosion linéaire du contexte** : chaque tour renvoie l'historique ; le tour N transporte N−1 tours, pour un total en O(N²). Agrandir la fenêtre ne fait que retarder le choc, sans changer la courbe.
2. **Cache de préfixe cassé par du contenu volatil** : le cache exige un préfixe identique à l'octet près. Mettez un horodatage, un numéro de tour, une humeur ou l'état courant dans le System Prompt, ou glissez la carte d'état dans system, et le préfixe change à chaque tour — le Prefix/KV Cache est invalidé et le backend recalcule au prix plein.
3. **La mémoire se salit ou se perd** : une fois résumés, les chemins critiques, identifiants et codes de retour disparaissent en premier ; pour les retrouver on interroge, et les résultats s'écoulent dans le contexte tour après tour jusqu'à devenir de nouveaux déchets ; pire, le modèle invente avec assurance des chemins et des numéros inexistants.
4. **Pour éviter l'explosion, on ouvre sans cesse de nouvelles fenêtres** : l'utilisateur doit copier un résumé de passation et ouvrir une nouvelle session à la main ; « le même lui » disparaît, et la continuité de la relation et du projet se brise.

> Dehors, une seule conversation jusqu'au bout ;
> dedans, chaque requête a une borne ;
> la mémoire est externe, rappelée à la demande ;
> cache, état et chemins d'échec sont tous auditables.

---

## 2. Architecture centrale (en un coup d'œil)

```text
[A préfixe stable]    System Prompt + table d'outils (octets figés, protège le cache de préfixe)
[B historique validé] séquence légale des tours/run terminés (ajout seul)
[D_N entrée courante] entrée utilisateur du tour courant
[C_N état du tour]    carte d'état / index de résumés / extraits rappelés (volatil, en queue)
[R_t outils courants] assistant(tool_call) ↔ tool(tool_result) (conservé dans le run courant)
```

- **A** : figé à l'octet. Seul un changement explicite de préfixe est permis (nouveau `prefix_manifest_hash`).
- **B** : ajout seul. Aucune suppression, aucune modification. La compaction autorise une seule reconstruction explicite, dont le résultat est replié dans la carte d'état.
- **D_N** : entrée du tour (résumés d'images inclus).
- **C_N** : carte d'état, extraits de rappel/recherche, blocs d'ensembles d'images. Présent pour ce tour seulement, jamais réécrit dans B. Placé après D : le supprimer au tour suivant laisse A+B+D continus.
- **R_t** : appels et résultats d'outils du run courant. Ajout seul dans le run, par paires. Actuellement un talon (`R_TAIL_EST = 0`).

Invariants (version complète : contrat §2.2) :

- `prefix_manifest_hash = hash(system_prompt + canonical_tools + model_profile + adapter_version)` ; changer un élément → nouvelle clé de préfixe.
- C après D ; R après D ; tool_call / tool_result par paires et en ajout seul.
- La frontière valide du cache est déclarée honnêtement jusqu'à D (et la partie ajoutée de A/B), jamais « toute la séquence touche ».
- Archivage en fin de tour : sans compaction, D est ajouté tel quel à B et C est jeté ; avec compaction, la carte d'état / le résumé et la déclaration de plage d'archivage sont validés comme un seul événement, le coût de reconstruction étant comptabilisé à part.

### Quand compacter : on calcule, on ne compacte pas à l'échéance

```text
sent > limit                                 → cap_hard    (obligatoire)
sent >= soft et (H−L)·d·R_remaining > H·coeff → econ_gate   (seulement si c'est rentable)
sinon                                        → below_gate  (pas de compaction)
```

- `limit = cap / max(1 + margin, calib.max_ratio)` (`margin` par défaut 0.10) ; `soft = 0.75·limit`, `low = 0.55·limit`.
- La compaction modifie le préfixe A+B : l'ancien cache est invalidé et la requête suivante reconstruit au prix plein. On ne compacte donc de façon proactive que si « économie de cache × tours restants > coût d'une reconstruction ».
- Une fois déclenchée, on compacte d'un coup jusqu'à `low` (ou B vide) ; si `cap_hard` se déclenche à chaque tour, la configuration est jugée infaisable (`cap_too_tight_for_compaction`) et s'arrête au lieu de tourner à vide.
- Plafond de la carte d'état : `min(cap·0.35, espace compactable / 2)`, plancher 80 tokens ; le canari n'est jamais tronqué.

### Portée du budget

`--budget-tokens` est le **budget de la conversation principale** (il ne cumule que l'usage des réponses réussies de la conversation principale, hors appels vision). Les appels vision sont comptés à part dans `vision{}` / `totals.vision_*`, avec des plafonds de nombre (1 résumé par nouvelle image, dédupliqué ; lectures d'original ≤ `--image-max-views` par run, défaut 8 ; **le créneau est pris dès l'initiation**). Total réel = conversation principale + vision ; le rapport doit les lister séparément et donner la somme. `--budget-tokens` est une **barrière avant tour** (on vérifie le cumul `prompt+completion` avant d'envoyer, on s'arrête si atteint) : le dernier tour peut dépasser la ligne d'au plus un tour d'usage. Ce n'est pas un plafond dur au token près.

---

## 3. Cinq principes

1. **Session unique et perpétuelle** : un seul `conversation_id` côté externe ; compaction et points de contrôle se font à l'intérieur, sans forcer de nouvelle fenêtre.
2. **Découpage dur de la sortie API** : `sent ≤ limit` est un plafond dur ; triple barrière `cap_hard` / `econ_gate` / Garde ; en cas de dépassement, Fail-Closed et arrêt.
3. **Mémoire externe, le modèle n'est pas un disque dur** : trois niveaux — contexte chaud / carte d'état + résumés / journal froid. Les originaux vont dans `cold.jsonl`, rappelés par pointeur, extraits ≤ 500 tokens et pour ce tour seulement.
4. **Pas de boucle auto-certifiante** : on sépare l'estimation avant envoi (`sent_tokens`) de l'`usage` réel renvoyé par l'API (`api_prompt_tokens` / `deviation_pct` / `cached_tokens`) ; un champ absent vaut `MISSING` (null), jamais 0.
5. **Fail-Closed, mais avec des bornes** : dépassement de budget, préfixe incohérent, configuration infaisable → arrêt ou dégradation explicite ; jamais de retour silencieux à l'historique complet.

En cas de conflit : **Fail-Closed > plafond dur > continuité**.

---

## 4. Preuves actuelles (toutes en mock)

- 7 suites, **118** tests unitaires, tous verts (`tests_p0` 61, `tests_cli` 7, `tests_image` 11, `tests_image_set` 8, `tests_image_album` 9, `tests_image_table` 12, `tests_image_cats` 10).
- `runs/` : 10 répertoires ; **9 runs avec état passent `cli verify` 11/11** ; `strict350` s'arrête au tour 1, sans `state.json`, hors verify.
- Ablation rappel coupé `runs_ablation/t1000_norecall` (verify 11/11, hors liste principale) : sonde journal froid 4/4 avec injection, 0/4 avec `--recall-max-tokens 0`.
- `t1000` : 1994 pliages / **379** événements de compaction, `extend` 620 / `rebuild` 375, `sent` max **694/727**.
- **Tous ces chiffres sont simulés** : aucune preuve d'API réelle. `cached_tokens` et `api_prompt_tokens` restent `MISSING`.

---

## 5. Lancer

```bash
cd experiments

python3 tests_p0.py

python3 harness.py --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/smoke10 --provider mock

python3 cli.py run    --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/me --provider mock
python3 cli.py status --run runs/me
python3 cli.py verify --run runs/me
python3 cli.py export --run runs/me -o state.zip --note "..."
python3 cli.py import --from state.zip --to runs/me2
```

Avec une vraie API (pas encore exécuté) :

```bash
python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50 \
  --provider openai --budget-tokens 300000 --degrade stop
```

---

## 6. Frontières (déclaration honnête)

- **0 donnée d'API réelle** ; tous les chiffres mock sont marqués `simulated` / `fixture`, jamais présentés comme des mesures.
- **La recherche est par mots-clés, pas sémantique** (pas de vecteurs, sensible à la reformulation).
- **Les images ne renvoient jamais l'original** (0 octet) ; résumé ≤ 80 tokens, table d'album hors contexte (0 token).
- **`src/` non commencé** : adaptateurs, résumé en arrière-plan, sous-agents absents ; `R_t` est un talon.
- **Branche vision réelle non vérifiée**, `--vision-budget-tokens` non implémenté.
- **Modèle de menace** : bugs internes et mauvaise configuration uniquement ; plugins malveillants et attaques adversariales hors périmètre.
- **Aucune revendication de compatibilité** avant mesure de coexistence chez un hôte cible.
- Prochaine étape : real50 (50 tours, usage réel). D'ici là, aucun chiffre d'API réelle n'existe.

---

## 7. Documentation

| Contenu | Où |
|---|---|
| README complet (chinois) | [README.md](README.md) |
| README complet (anglais) | [README.en.md](README.en.md) |
| Définition formelle de la sortie, des invariants, du Fail-Closed | [docs/V1_CONTRACT.md](docs/V1_CONTRACT.md) |
| Méthode de vérification des mille tours, changements par version (annexe A.1–A.17) | [docs/THOUSAND_TURN_PROTOCOL.md](docs/THOUSAND_TURN_PROTOCOL.md) |
| Harnais exécutable, tests unitaires, runs de démonstration, paramètres | [experiments/](experiments/) |
| Implémentations voisines et frontières de coexistence | [docs/RELATED_WORK.md](docs/RELATED_WORK.md) |

## License

MIT — voir [LICENSE](LICENSE).
