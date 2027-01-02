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

Côté utilisateur, il n'y a qu'une session continue ; en interne, chaque requête envoyée à l'API LLM passe par un découpage dur, une réservation de budget et un audit tour par tour. La mémoire est externalisée, en deux niveaux chaud/froid, et rappelée à la demande ; l'état et les journaux sont exportables, sauvegardables et migrables.

**Structure principale** : **coquille de session + état portable + sortie réconciliable + Garde minimale** ; le compresseur est enfichable — par défaut de l'hôte, implémentation externe, ou celle de GSA. Pour les implémentations voisines et les frontières de coexistence, voir [docs/RELATED_WORK.fr.md](docs/RELATED_WORK.fr.md) ; comparaison des mécanismes en §3.5.

![Status](https://img.shields.io/badge/status-design%20manifesto-orange)
![Stage](https://img.shields.io/badge/stage-pre--mvp-lightgrey)
![Claims](https://img.shields.io/badge/claims-none%20until%20verified-red)
![Scope](https://img.shields.io/badge/scope-local%20control%20plane-blue)

> **Status: Design Manifesto / WIP Placeholder.**
> Ce dépôt est au stade de convergence d'architecture, avant le MVP. Il n'existe pas encore de produit prêt pour la production (ce qui tourne est le harnais minimal dans `experiments/`), et aucun chiffre de performance, d'économie, de taux de cache ou de précision mémoire n'est revendiqué.
> Toute métrique future doit provenir de l'`usage` réel de l'API, de journaux bruts et de scripts reproductibles : pas de chiffres inventés, pas de fenêtres choisies sur mesure, pas de mélange de modèles, pas de journaux retouchés.

**Comment lire ce README**

| Si vous voulez savoir | Lisez |
|---|---|
| Idée générale, frontières, état actuel | ce fichier §1–§10 |
| Définition formelle de la sortie, des invariants, des niveaux de mémoire, du Fail-Closed | [docs/V1_CONTRACT.fr.md](docs/V1_CONTRACT.fr.md) |
| Comment l'expérience des mille tours est vérifiée, ce que chaque version a changé (annexe A.1–A.15) | [docs/THOUSAND_TURN_PROTOCOL.fr.md](docs/THOUSAND_TURN_PROTOCOL.fr.md) |
| Harnais exécutable, tests unitaires, runs de démonstration, paramètres | [experiments/](experiments/) |
| Adaptateurs de benchmark externe (LongMemEval, 1500 questions de référence face à billion-context) | [benchmarks/](benchmarks/) |
| **Guide contributeur (à faire / à éviter / comment lancer)** | [CONTRIBUTING.md](CONTRIBUTING.md) |
| La ligne images (résumé / ensemble d'images / album / partitions par catégorie) | la section « Où sont passées vos images ? » ci-dessous + protocole A.10–A.14 |
| Commentaires de relecture point par point et réponses (2026-12-29) | [docs/REVIEW-2026-12-29.fr.md](docs/REVIEW-2026-12-29.fr.md) |
| Plan de validation pré-enregistré real50 (cas externe, trois bras, seuils) | [docs/REAL50_PREREG.md](docs/REAL50_PREREG.fr.md) |
| Comment l'état est exporté, restauré et repris après un crash | La section « Export, restauration et reprise après crash : ce qu'on peut vraiment emporter » + [experiments/](experiments/) |

> Note : chaque document sous `docs/` a une traduction complète à côté de l'original chinois, obtenue en ajoutant un suffixe de langue avant `.md` (ex. `V1_CONTRACT.en.md`, `.zh-TW.md`, `.fr.md`, `.ja.md`, `.ko.md`) ; ce fichier pointe vers les versions `.fr.md`. Ce fichier est la traduction complète de `README.md` ; en cas de divergence, l'original chinois fait foi.

<details>
<summary>Sommaire</summary>

- [D'abord, quelques termes](#dabord-quelques-termes)
- [1. Pourquoi c'est nécessaire](#1-pourquoi-cest-nécessaire)
- [2. Pourquoi « General »](#2-pourquoi--general-)
- [3. Architecture centrale (en un coup d'œil)](#3-architecture-centrale-en-un-coup-dœil)
- [Export, restauration et reprise après crash : ce qu'on peut vraiment emporter](#export-restauration-et-reprise-après-crash--ce-quon-peut-vraiment-emporter)
- [4. Cinq principes fondamentaux](#4-cinq-principes-fondamentaux)
- [État des mesures actuelles (2026-01-01, tout en vrai API)](#état-des-mesures-actuelles-2026-01-01-tout-en-vrai-api)
- [5. Ce que ce n'est pas](#5-ce-que-ce-nest-pas)
- [6. Feuille de route](#6-feuille-de-route)
- [Où sont passées vos images ?](#où-sont-passées-vos-images-)
- [7. Frontières connues (déclaration honnête)](#7-frontières-connues-déclaration-honnête)
- [8. Manifeste de conception](#8-manifeste-de-conception)
- [9. Interrupteur explicite, GSA temporaire et messages d'erreur (conception, non implémenté)](#9-interrupteur-explicite-gsa-temporaire-et-messages-derreur-conception-non-implémenté)
- [10. FAQ](#10-faq)
- [License](#license)
- [En guise de conclusion](#en-guise-de-conclusion)

</details>

---

## D'abord, quelques termes

Ces termes reviennent sans cesse ; voici la version en langage clair :

- **sortie (egress)** : la requête unique que GSA envoie à l'API LLM (corps HTTP / messages). Ce n'est ni la sortie du modèle, ni un proxy réseau.
- **découpage de sortie** : avant l'envoi, réécrire la requête pour rester sous la limite dure : figer A, ajouter B, placer le contenu volatil en queue C du dernier tour D, replier les vieux tours dans la carte d'état et le journal froid si nécessaire. C'est une chaîne de fonctions synchrones (voir §3.2), pas un service à part.
- **A / B / D / C / R** : A = System + table d'outils figés ; B = historique validé (ajout seul) ; D = entrée utilisateur du tour ; C = carte d'état / extraits rappelés / blocs d'images (ce tour seulement, après D) ; R = appels et résultats d'outils du run courant.
- **carte d'état (state card)** : un petit bloc de faits structurés (conventions de canari, chemins, identifiants, blocages ouverts), chacun avec un `fact_id` et un hash de preuve ; c'est le « résumé » des vieux tours repliés, pas de la prose libre écrite par le modèle.
- **journal froid (cold.jsonl)** : le texte original replié, conservé uniquement sur le disque local ; le modèle ne peut le rappeler que par pointeur, avec des plafonds, et il n'est pas renvoyé à chaque tour.
- **Fail-Closed** : quand le système ne peut pas confirmer que « cet envoi respecte la limite et que le préfixe est cohérent », il **n'envoie pas** par défaut et consigne la raison, plutôt que de retomber sur l'envoi de l'historique complet. L'inverse est Fail-Open (envoyer quand même en cas d'erreur).
- **barrière économique** : avant de compacter de façon proactive, on calcule — on ne compacte que si « économie de cache × tours restants > coût unique de reconstruction du préfixe » ; sinon on attend le déclencheur dur `sent > limit` (§3.3).
- **tiktoken** : le tokenizer BPE open source d'OpenAI (p. ex. `cl100k_base`), qui encode le texte en séquences de tokens pour compter. GSA utilise par défaut un repli grossier `char` (**1 caractère ≈ 0,6 token n'est qu'une constante de repli, pas une conversion universelle — le chinois, l'anglais et le code diffèrent tous**), et ne l'active qu'avec `--tokenizer tiktoken` ; le mode réel doit calibrer `calib` sur l'`usage` de l'API ; `sent_tokens` n'est qu'une garde avant envoi.
- **nœud GSA / GSA temporaire** : usage prévu (non implémenté) : un GSA temporaire bifurque depuis un nœud mémoire du GSA principal, travaille, et ne réintègre pas sa mémoire temporaire à la fin (§9).

---

## 1. Pourquoi c'est nécessaire

Les agents à conversation longue finissent par heurter quatre murs :

1. **Explosion linéaire du contexte** : chaque tour renvoie l'historique ; le tour N transporte N−1 tours, pour un total en O(N²). Agrandir la fenêtre ne fait que retarder le choc, sans changer la courbe.
   - Ce que fait GSA : découper avant chaque envoi — préfixe stable + historique validé + entrée courante + carte d'état ; le texte original reste dans le journal froid local et n'est pas renvoyé.
   - Où cela atterrit : plafond dur de sortie `sent_tokens ≤ limit`, consigné chaque tour dans `events.jsonl`, vérifié par `cli verify`.
2. **Cache de préfixe cassé par du contenu volatil** : le cache exige un préfixe identique à l'octet près. Mettez un horodatage, un numéro de tour, une humeur ou l'état courant dans le System Prompt, ou glissez la carte d'état dans system, et le préfixe change à chaque tour — le Prefix/KV Cache est invalidé et le backend recalcule au prix plein.
   - Ce que fait GSA : le segment A (System + table d'outils) est figé à l'octet ; le contenu volatil comme la carte d'état et les extraits récupérés va toujours après D dans le dernier message utilisateur.
   - Où cela atterrit : `ab_continuity` (`first / same / extend / rebuild`) consigné chaque tour ; `rebuild` n'est autorisé que sur les tours de compaction.
3. **La mémoire se salit ou se perd** : une fois résumés, les chemins critiques, identifiants et codes de retour disparaissent en premier ; pour les retrouver on interroge, et les résultats s'écoulent dans le contexte tour après tour jusqu'à devenir de nouveaux déchets ; pire, le modèle invente avec assurance des chemins et des numéros inexistants.
   - Ce que fait GSA : la carte d'état n'accepte que des faits avec preuve (`fact_id` + `evidence_hash` ; refusés si la preuve n'est pas dans le registre) ; le journal froid est rappelé par pointeur, les extraits sont pour ce tour seulement et marqués non fiables.
   - Où cela atterrit : `verify_card()`, `card_rejected`, `cold.jsonl`, `--recall-max-tokens`.
4. **Pour éviter l'explosion, on ouvre sans cesse de nouvelles fenêtres** : l'utilisateur doit copier un résumé de passation et ouvrir une nouvelle session à la main ; « le même lui » disparaît, et la continuité de la relation et du projet se brise.
   - Ce que fait GSA : un seul `conversation_id` côté externe ; points de contrôle, compaction et bascules chaud/froid se font à l'intérieur, invisibles pour l'utilisateur.
   - Où cela atterrit : le harnais de 1000 tours garde le même `conversation_id` du début à la fin — pas de nouveau run, pas de passation manuelle.

> Dehors, une seule conversation jusqu'au bout ;
> dedans, chaque requête a une borne ;
> la mémoire est externe, rappelée à la demande ;
> cache, état et chemins d'échec sont tous auditables.

---

## 2. Pourquoi « General »

Pas « qui peut tout faire », mais une **coquille générique** : découpler la coquille de session, le budget, l'audit et la reprise de tout hôte, modèle ou application particuliers. Six dimensions ci-dessous, chacune disant « ce qu'elle fait » et « ce qu'elle ne promet pas » :

**① Multi-hôtes**
- Ce qu'elle fait : le contrat définit seulement « à quoi ressemble la sortie » — ordre des segments A/B/D/C/R, invariants, événements et registres ; les clients concrets s'y branchent par adaptateurs (contrat §11, prévu) ; le harnais ne dépend d'aucune interface d'hôte.
- Ce qu'elle ne promet pas : aucune revendication de compatibilité avant mesure de coexistence chez un hôte cible ; en cas de conflit, « choisir l'un des deux modes ».

**② Indépendant du modèle**
- Ce qu'elle fait : préréglages de fournisseur `mock / openai / anthropic` (depuis v1.8). OpenAI passe par Chat Completions (tout point compatible OpenAI via `OPENAI_BASE_URL`), Anthropic par l'API Messages (`x-api-key` + `anthropic-version`, system dans son propre champ, usage normalisé) ; le champ cached est comparé à cinq noms candidats dans l'ordre ; `prefix_manifest_hash` ne hache pour l'instant que `SYSTEM + canonical_tools` (`model_profile` / `adapter_version` sont des cibles du contrat, pas encore intégrées ; changer de modèle ne déclenche pas automatiquement `prefix_changed`).
- Ce qu'elle ne promet pas : un contexte lie exactement un modèle principal ; deux modèles ne peuvent pas le lire/écrire en même temps ; changer de modèle exige une passation explicite (geler l'ancien état → nouveau run lié au nouveau modèle).

**③ Compresseur enfichable**
- Ce qu'elle fait : GSA n'implémente pas d'algorithme de compression ; un compresseur (défaut de l'hôte / externe / intégré) ne peut s'attacher que comme un événement « résumé + déclaration de plage d'archivage + pointeur + hash » ; une fois attaché, GSA garde la main sur le budget, l'audit à deux champs et l'export/reprise.
- Ce qu'elle ne promet pas : certaines implémentations sont exclusives ou s'effacent à la détection d'une autre ; réécrire la charge utile de sortie peut être pris pour un proxy de compression → choisir l'un des deux modes (contrat §2.4), sans revendication de compatibilité.

**④ État portable**
- Ce qu'elle fait : un run s'exporte en zip : `manifest.json` (`magic: gsa-state/1`, `harness_sha`, `conversation_id`, `turn_done`, `cap`, `prefix_hash`, sha256+octets par fichier) + état / journal froid / événements / rapports / partitions d'album / blobs d'originaux (et archive) ; `import` vérifie le sha256 fichier par fichier, refuse par défaut si la cible a déjà un état (`--force` écrase), et après import le tour suivant reprend.
- Ce qu'elle ne promet pas : pas de synchronisation silencieuse par défaut ; entre appareils uniquement par export / import hors ligne ; les identifiants de modèle et clés API ne sont pas transportés.

**⑤ Règles séparées de l'implémentation**
- Ce qu'elle fait : les **règles** sont les invariants non négociables du contrat — préfixe figé, B en ajout seul, C après D, `sent ≤ limit` avant envoi, aucune ligne de carte sans preuve au registre, échec = arrêt par défaut. L'**implémentation** est la partie réglable du harnais — `cap`, `limit = cap / max(1+margin, calib_ratio)`, niveaux `soft/low`, `--tokenizer`, taille chaude et plafonds de cache de l'album, mode d'archivage, règles de catégorie. Changer d'implémentation (tokenizer, compresseur) ne doit pas violer les règles ; régler les paramètres ne change pas les règles, mais les paramètres du run doivent être consignés dans le rapport, sinon deux résultats ont des bases différentes et ne sont pas comparables.
- Ce qu'elle ne promet pas : des paramètres différents = des bases différentes ; les anciens runs ne sont pas corrigés rétroactivement ; le rapport doit indiquer les paramètres du run et le hash du harnais.

**⑥ Espace utilisateur local d'abord**
- Ce qu'elle fait : fonctionne entièrement en espace utilisateur, sans Root / Shizuku / accessibilité / proxy système / compte payant ; le modèle de menace ne couvre que nos propres bugs et erreurs de configuration.
- Ce qu'elle ne promet pas : pas de défense contre plugins malveillants, évasions de sous-processus ou attaques adversariales (voir §7).

**Extrait réel d'un manifeste d'export d'état** (export `runs/catsdemo`, sha256 tronqué) :

```json
{
  "magic": "gsa-state/1",
  "harness_sha": "619f3b653a317464",
  "conversation_id": "conv-b0be92e8298b",
  "turn_done": 127, "cap": 800, "prefix_hash": "c3b9c361fe6f9428",
  "files": {
    "state.json":       {"sha256": "da49063a…", "bytes": 77856},
    "events.jsonl":     {"sha256": "e36dfc0a…", "bytes": 220662},
    "album/_index.tsv": {"sha256": "180d7f40…", "bytes": 178}
  }
}
```

`import` vérifie chaque fichier de `files` ; toute divergence de sha256 est refusée net ; après restauration, on reprend au tour suivant sans refaire les tours terminés.

---

## 3. Architecture centrale (en un coup d'œil)

```text
[A préfixe stable]    System Prompt + table d'outils (octets figés, protège le cache de préfixe)
[B historique validé] séquence légale des tours/run terminés (ajout seul)
[D_N entrée courante] entrée utilisateur du tour courant
[C_N état du tour]    carte d'état / index de résumés / extraits rappelés (volatil, en queue)
[R_t outils courants] assistant(tool_call) ↔ tool(tool_result) (conservé dans le run courant)
```

### 3.1 Qui peut modifier chaque segment, et combien de temps il vit

**A préfixe stable**
- Contenu : System Prompt + table d'outils canonique (triée par nom, JSON canonique, UTF-8 NFC, sans horodatage / numéro de tour / humeur).
- Durée de vie : toute la session.
- Règles : seul un changement explicite de préfixe est permis, produisant un nouveau `prefix_manifest_hash`.
- Avec le cache : racine du cache ; seul un préfixe figé à l'octet peut toucher.

**B historique validé**
- Contenu : messages légaux des tours terminés.
- Durée de vie : ajout seul.
- Règles : pas de suppression, pas de modification ; la compaction peut faire une reconstruction explicite unique, dont le résultat se replie dans la carte d'état.
- Avec le cache : s'allonge d'un segment par tour ; le préfixe reste continu.

**D_N entrée courante**
- Contenu : entrée utilisateur du tour courant (résumés d'images inclus).
- Durée de vie : ce tour.
- Avec le cache : se place après A+B.

**C_N état du tour**
- Contenu : carte d'état, extraits de rappel / recherche, blocs d'ensembles d'images.
- Durée de vie : ce tour seulement (éphémère par tour).
- Règles : peut changer à chaque tour ; jamais réécrit dans B.
- Avec le cache : placé après D — le supprimer au tour suivant laisse A+B+D continus.

**R_t outils courants**
- Contenu : appels et résultats d'outils du run courant.
- Durée de vie : le run courant (éphémère par run).
- Règles : ajout seul dans le run, toujours par paires, ordre conservé.
- Avec le cache : après D ; archivé à la fin du run.
- Horodatage / chaîne de pensée : `R_t` est actuellement un talon, non implémenté ; les messages du harnais ne stockent que `role/text`, **ni horodatage ni chaîne de pensée**, donc il n'y a pas de « contexte temporel des appels d'outils » à relire. Par conception, quand des outils seront branchés, seuls le nom de l'outil + le texte du résultat entreront dans R_t (la chaîne de pensée va par défaut dans le journal froid / les événements, jamais dans B) ; si un hôte fournit une chaîne de pensée, suivre « la complétude d'abord » — le journal froid garde la version complète, seuls les résultats vérifiables entrent dans B.

Invariants (version complète : contrat §2.2) :

- `prefix_manifest_hash = hash(system_prompt + canonical_tools)` (implémentation actuelle ; la cible du contrat y ajoute `model_profile` et `adapter_version`, pas encore en place). SYSTEM ou la table d'outils change → nouvelle clé de préfixe, jamais mélangée avec l'ancien cache ; changer de modèle ne change pas la clé de préfixe aujourd'hui.
- C doit venir après D ; R doit venir après D, et tool_call / tool_result doivent être appariés et en ajout seul.
- La frontière valide du cache n'est déclarée que jusqu'à D (et la partie ajoutée de A/B) — jamais « toute la séquence touche ».
- Archivage en fin de tour : sans compaction, D est ajouté tel quel à B et C est jeté ; avec compaction, la carte d'état / le résumé et la déclaration de plage d'archivage sont validés comme un seul événement, le coût de reconstruction étant comptabilisé à part.

### 3.2 Le pipeline de découpage de sortie : ce que fait vraiment une requête

Dans le harnais, ce n'est pas un service HTTP mais une chaîne de fonctions synchrones exécutée avant chaque appel au modèle ; si elle est un jour emballée en adaptateur, l'interface équivalente est simplement « entrée → verdict + sortie » :

```text
entrée : A(system, tools) · B(history) · D0(entrée du tour + résumés d'images) · state_card · cap · politique(soft/low/margin/échelle de dégradation)
sortie : {send: true,  messages: [A..., B..., D+C], sent_tokens, folds, trigger, degraded}
       | {send: false, reason: cap_too_tight_for_compaction | prefix_changed | guard_blocked, record: ligne d'événement}
```

Un appel traverse 6 étapes dans l'ordre (boucle principale de `harness.py`) :

1. **Assembler les candidats** : `sent_now = est(A) + est(B) + est(state_card) + est(D_eff) + est(R_t)` ; `D_eff` est D0 plus les blocs temporaires du tour (rappel / recherche d'images / lecture d'original, chacun ≤ son propre plafond et ≤ la marge du tour). `raw_tokens` enregistre la quantité avant découpage. **Il n'y a pas encore d'outils et `R_t` est un talon (`R_TAIL_EST = 0`) ; une fois `R_t` implémenté, `est(R_t)` devra être compté dans `sent_now`, `plan_fold` et la Garde, sinon la queue d'outils échappe au budget.**
2. **Faisabilité** : `prefix + D0 + carte minimale (canari)` doit tenir dans `soft` en laissant 40 tokens à B (`B_RESERVE = 40`) ; sinon la configuration est infaisable (`cap_too_tight_for_compaction`) et ne tourne pas à vide ; avec une politique d'escalade, `escalate_cap` possible (borné par `--max-escalations` et un plafond dur `2×cap`), sinon arrêt.
3. **Faut-il compacter** (`cap_hard` / `econ_gate` / `below_gate`) :
   - `sent_now > limit` → **`cap_hard` : forcé**, sans regarder l'économie ; replier les plus vieux tours de B : texte original dans le journal froid, faits dans la carte d'état, d'un coup jusqu'à `low` (ou B vide) ;
   - `sent_now ≥ soft` → passer la barrière économique : seulement si `(H−L)·d·R_remaining > H·coeff` déclencher `econ_gate`, sinon `below_gate` tient bon.
4. **Garde** : recalculer `sent_est` après repliage ; toujours au-dessus de `limit` → `trim_card` (ne garder que le canari) → `escalate_cap` (si permis) → sinon `stop` (Fail-Closed, jamais de sur-envoi).
5. **Envoi** : appeler le fournisseur seulement si `prefix_hash` correspond et `sent_est ≤ limit` ; `build_messages` / `anthropic_payload` mettent A dans system, B dans l'ordre dans l'historique, D+C dans le dernier message utilisateur.
6. **Réconciliation** : après le retour de l'API, consigner `api_prompt_tokens / deviation_pct / cached_tokens` et mettre à jour la calibration sur le ratio réel ; `upgrade` ne s'applique qu'à l'usage réel.

Contrainte dure (tout échec d'étape = pas d'envoi) : `sent ≤ limit` est un plafond dur estimé localement avant envoi ; un usage réel au-dessus de `cap` est consigné comme `cap_exceeded_by_real_usage` et l'enregistrement n'est pas détruit.

**Portée du budget** : `--budget-tokens` est seulement le **budget de la conversation principale** (ne cumule que l'usage des réponses réussies de la conversation principale, hors appels vision) ; les appels vision sont listés à part dans `vision{}` / `totals.vision_*`, avec un plafond dur de 1 résumé par nouvelle image (dédupliqué, pas de réappel) + ≤ `--image-max-views` lectures d'original par run (défaut 8 ; un créneau est pris dès l'initiation). Total réel = conversation principale + vision ; le rapport doit lister les deux et les sommer, pas seulement regarder `--budget-tokens`. `--budget-tokens` est implémenté comme **barrière avant tour** (vérifier le cumul `prompt+completion` avant chaque envoi, arrêter si atteint), donc le dernier tour peut dépasser la ligne (d'au plus un tour d'usage) ; ce n'est pas un plafond dur au token près.

### 3.3 Quand compacter : on calcule, on ne compacte pas à l'échéance

```text
sent > limit                                → cap_hard    (obligatoire)
sent >= soft et (H−L)·d·R_remaining > H·coeff → econ_gate   (seulement si c'est rentable)
sinon                                        → below_gate  (pas de compaction)
```

- `limit = cap / max(1 + margin, calib.max_ratio)` (`margin` par défaut 0.10) ; `soft = 0.75·limit`, `low = 0.55·limit`.
- `H` est l'occupation au moment du déclenchement, `L` la cible après compaction, `d` la remise sur l'entrée en cache (0.1 par défaut), `R_remaining` le nombre de tours estimé jusqu'à la prochaine reconstruction, `coeff` le coefficient de reconstruction. Le seuil de rentabilité est d'environ `10H / (H−L)` tours.
- **La barrière économique en clair** : la compaction change le préfixe A+B, donc l'ancien cache est invalidé d'emblée et la requête suivante reconstruit au prix plein. On ne compacte donc de façon proactive que si « économie de cache × tours restants » dépasse « le coût d'une reconstruction ». Exemple : `H=600, L=400, d=0.1, coeff=1` ; avec 30 tours restants, économie `(600−400)×0.1×30=600` et coût de reconstruction `600×1=600` — pas rentable → on tient ; avec 50 tours restants, économie `1000 > 600` → on compacte.
- Une fois déclenchée, on compacte d'un coup jusqu'à `low` (ou B vide) — jamais « on retire un élément à la fois ». Si même le repli extrême (carte canari seule) ne tient pas dans `soft` — autrement dit si `cap_hard` se déclencherait à chaque tour — la configuration est jugée infaisable (`cap_too_tight_for_compaction`) et s'arrête au lieu de tourner à vide.
- **Pourquoi « lire seulement 50 tours + carte d'état » a-t-il encore besoin de compaction ?** GSA n'a pas de paramètre de « fenêtre de 50 tours » : B est l'ensemble des tours validés depuis le dernier rangement, et il s'allonge à chaque tour. 50 tours n'est que la taille de la validation real50 ; quand B atteint `limit`, il faut replier — replier ne jette pas les vieux tours mais les transforme en « quelques faits de la carte d'état + du texte de journal froid rappelable par pointeur », pour que la requête suivante ne porte vraiment qu'un court extrait récent. La compaction est « transformer un long historique en état court », pas un mécanisme de fenêtre supplémentaire.
- Plafond dur de la carte d'état : `min(cap·0.35, espace compactable / 2)`, plancher 80 tokens ; le canari n'est jamais tronqué ; le reste est rempli dans l'ordre de priorité `blocages ouverts > chemins/identifiants/nombres > changements récents > récit`.
- « Estimation avant envoi » et « vérité après envoi » sont séparées : `sent_tokens` est une estimation locale, et `api_prompt_tokens` plus l'écart de l'API sont consignés à part ; `calib.max_ratio` resserre `limit` de façon adaptative selon le ratio d'écart maximal de la fenêtre récente.

> État : la disposition, la compaction et la Garde ci-dessus sont implémentées dans `experiments/harness.py` et fixées par 156 tests unitaires (9 suites) et `verify 34 réussis sur 35 runs avec état` (le seul FAIL est le défaut T10 historique de `real200_lazy`, correctement attrapé par le contrôle) (`strict350` s'arrête au tour 1 sans `state.json` et n'est pas compté dans verify). La queue d'outils `R_t` est un talon dans le harnais minimal (aucun outil réel appelé) ; `src/` (adaptateurs, résumé en arrière-plan, sous-agents) n'a pas commencé — le contrat §11 est le plan.
### 3.4 La compaction intégrée n'est pas gratuite : GSA gère le pic de compaction

Traiter la compaction intégrée de l'hôte comme une troncature gratuite est faux. Une vraie compaction **envoie généralement 100k–200k tokens d'historique à un modèle en une fois pour produire un résumé** ; l'appel lui-même est coûteux et a trois coûts durs :

1. **Pic ponctuel** : un tour normal fait quelques milliers de tokens, mais le tour de compaction envoie soudain 100k–200k, souvent au prix plein sur un cache manqué.
2. **Rupture du cache** : le résumé remplace l'ancien préfixe, la requête suivante a un préfixe différent et le cache doit être reconstruit — cette facture tombe sur le premier tour après la compaction.
3. **Sortie et latence** : le résumé doit être généré ; si le modèle principal réfléchit aussi, les tokens de sortie et l'attente du tour de compaction sont encore amplifiés.

Donc « compaction intégrée + préfixe long et stable + double journal écrit à la main » économise le **coût moyen de long terme** (taux de cache élevé, sortie faible), pas le pic de compaction ; l'amnésie post-compaction est couverte par le journal humain. Si GSA attend simplement la compaction de l'hôte, il subit le même pic — pas mieux que « compaction intégrée + journal ».

GSA ne prétend pas être un compresseur et ne traite pas la compaction comme une troncature ; il encadre l'événement, le découpe en petits pas, le comptabilise à part et le rend récupérable :

| À faire | Dans GSA | État |
|---|---|---|
| Plier tôt en petits pas, pas un gros pliage à 200k | `soft = 0.75·limit` déclenche la porte économique ; `cap_hard` force au plus tard à `limit` | porte et plafond dur implémentés ; **aujourd'hui plie jusqu'à `low` d'un coup ; pliage par lots non implémenté** |
| La compaction respecte aussi un plafond dur / une réserve de budget | recalcul de `sent_est` après pliage ; si encore au-dessus → `trim_card → escalate_cap → stop` ; si même le pliage extrême ne tient pas → `cap_too_tight_for_compaction` | implémenté ; protège le **dépassement d'envoi**, le budget token de l'appel de compaction n'est pas encore compté à part |
| Dégrader l'appel de compaction | résumé par un modèle moins cher, réflexion coupée, sortie limitée, découpage | **non implémenté** (`src/` non commencé ; le pliage texte actuel est une extraction locale déterministe `fold_line()`, sans appel modèle) |
| Comptabilité séparée | appel de compaction sous `compact{}` / `totals.compact_*`, séparé du dialogue principal et de la vision ; `raw/sent` montrent pourquoi un tour coûte cher | vision déjà séparée ; **registre de compaction non implémenté** (le pliage actuel n'appelle pas de modèle) |
| Double journal / pointeur | `cold.jsonl` + `cold://t<tour>/<hash>` rappel borné | implémenté ; les détails perdus dans le résumé restent rappelables |

En une phrase : la compaction intégrée raccourcit les requêtes **suivantes**, mais l'action de compaction reste un événement coûteux de 100k tokens ; GSA ne doit pas écrire un autre compresseur — il doit garder ce pic dans le budget, le découper en petits pas supportables, le comptabiliser à part et garantir que les détails perdus restent rappelables. Sans ces quatre points, ce n'est que « compaction intégrée + journal ».

### 3.5 Face aux implémentations voisines : ce que GSA gère en plus

Placé à côté de la compaction intégrée, de billion-context, de live-compact et de weave, GSA précise d'abord ce qu'il ne fait pas : il n'écrit pas d'algorithme de compaction et ne traite pas la compaction comme une simple troncature. Il gère l'anneau extérieur de la compaction — enveloppe de session, budget de sortie, audit à deux champs, récupération et migration d'état, ainsi que la gestion à long terme des images. Le tableau ci-dessous ne liste que des mécanismes vérifiables dans la documentation publique, afin de situer les différences sans classer les projets.

| Dimension | Compaction intégrée | billion-context | live-compact | weave | GSA |
|---|---|---|---|---|---|
| Forme | Intégrée à l'hôte | Proxy, 20+ clients | Extension DSH | Moteur de compaction DSH | Enveloppe de session multi-hôtes (objectif de conception), compresseur enfichable |
| Intégration | Activée avec l'hôte | Connexion via le proxy baseURL ; configuration de certificat selon les cas | Conçue pour DSH, liée à une plage de versions | Conçue pour DSH, autour d'un seul moteur de compaction | Indépendante d'un hôte précis : défaut de l'hôte, compresseur externe ou intégré |
| Déclenchement | Seuil de l'hôte | Lorsque le modèle appelle `compress` | Règles locales d'abord ; L3 fait intervenir le modèle | Seuil + hystérésis ; le modèle rédige le résumé | Avant envoi : `sent > limit` force `cap_hard` ; le seuil `soft` passe le filtre économique |
| Échec et reprise | Géré par l'hôte | Le proxy gère la compaction et la restauration | Écriture forcée sur disque avant compaction ; refuse de basculer si la vérification échoue | Remplacement transactionnel + archive WAL + audit déterministe | Écrit dans l'ordre `cold → événements → images → state.json` ; le remplacement atomique est le point de validation ; `recover()` aligne au démarrage ; en cas d'échec : `trim_card → escalate_cap → stop` |
| Portabilité | Suit l'hôte | Résumés réversibles et consultables, dans le cadre du proxy | Fichiers d'ombre / archives locaux, dans DSH | Archive zstd WAL + recherche BM25F, dans DSH | `state`, journal froid et album via `export` / `import` ; transfert entre appareils et comptes ; premier tour importé vérifié par `verify` |
| Budget et comptabilité | Statistiques de l'hôte | Benchmarks publics et rapports d'auteur | Benchmarks publics et rapports d'auteur | Benchmarks publics et rapports d'auteur | Double champ `raw/sent` + rapprochement avec le `usage` réel du fournisseur ; `cached_tokens` absent marqué `MISSING`, jamais 0 |
| Images | Aucune information publique | Aucune information publique | Aucune information publique | Aucune information publique | Originaux stockés localement, 0 octet dans les requêtes de dialogue principales ; résumé ≤80 tokens par image, jeu d'images ≤200 tokens par tour, album classé, relecture à la demande, archivage des originaux possible |
| Taille de l'implémentation | Intégrée à l'hôte | Couche proxy | Quatre couches, trois niveaux | Cinq couches, 20+ options | Le harnais minimal fonctionne ; des compresseurs complexes peuvent être branchés |

Les informations sur les implémentations voisines proviennent de leur documentation publique et des chiffres rapportés par leurs auteurs ; les chiffres de performance renvoient à chaque source. Pour les images, aucune information publique n'est disponible pour les quatre.

**Ce qui distingue GSA**

1. **Stabilité orientée vers le pire cas** : un plantage ne perd que le tour courant non validé ; le remplacement atomique de `state.json` est le point de validation, et `recover()` aligne au démarrage les lignes non validées et les résidus `.tmp`. Sous le même préfixe, le premier tour après redémarrage reste `A+B+D+C`, sans reconstruction depuis zéro. À l'échelle de 50 tours, B reste petit : il n'est pas utile de bâtir un mécanisme complexe pour une perte de cache ; résumer avant un redémarrage prévu puis ne lire que la carte d'état au retour reste une option, non implémentée.
2. **Découplage de l'hôte** : le compresseur est enfichable et non lié à une version précise de l'hôte ; la limite dure avant envoi est appliquée à chaque tour, et le bénéfice ne dépend pas d'un appel spontané à `compress` par le modèle. Les adaptateurs multi-hôtes n'ont pas commencé (Phase 0).
3. **Images traitées comme des actifs** : les originaux restent en local et les requêtes de dialogue principale ne transportent 0 octet d'image ; résumé ≤80 tokens par image, jeu d'images ≤200 tokens par tour, album classé, relecture à la demande, anciens originaux archivables.
4. **Comptabilité vérifiable** : `raw/sent/limit` est enregistré à chaque tour, et seul le `usage` réel du fournisseur est retenu après envoi ; les champs manquants comme `cached_tokens` sont écrits `MISSING`, jamais 0.
5. **État portable** : état, journal froid et album sont empaquetables via `export` / `import` ; l'import vérifie le sha256 de chaque fichier et reprend au tour suivant après changement d'appareil ou de compte, le premier tour étant contrôlé par `verify`.

**Limites à énoncer**

- GSA est encore un harnais de Phase 0 (mock validé + 156 tests unitaires sur 9 suites), **`dsh-plugin/` existe et a été exécuté de bout en bout en vrai** ; les données d'API réelles sont dans « État des mesures actuelles » ; « stable, récupérable, portable » ci-dessus désigne des mécanismes existants et des objectifs de conception, pas des résultats en production.
- L'écriture forcée sur disque et le refus de basculer de live-compact, ainsi que le remplacement transactionnel et l'audit déterministe de weave, permettent eux aussi de récupérer l'état ; la différence de GSA tient à la gouvernance de l'anneau extérieur, non au fait d'être le seul à pouvoir récupérer.
- billion-context couvre également 20+ clients ; l'écart tient au mode de branchement et au déclenchement de la compaction, non à l'étendue de la couverture, et les adaptateurs multi-hôtes de GSA ne sont pas encore faits.
- Les images sont aujourd'hui le point de différenciation le plus clair, mais aucune information publique n'est disponible pour les trois autres ; on ne peut pas en déduire qu'ils n'ont rien de comparable.
- **Il existe des voisins encore plus proches (non implémentés dans ce dépôt)** : CMV (arXiv:2602.22402, DAG de snapshots JSONL immutables + Branch/Tree + élagage en trois phases, auto-mention de 76 sessions en −20% en moyenne), episodag (Git for AI Memory en SQLite+MCP), Memoria (snapshots copy-on-write sans copie chez MatrixOne). **« nœud de snapshot + branche temporaire » est en 2026 un motif commun, pas une conception propre à GSA** ; la valeur de ce dépôt est d'écrire clairement le contrat et les invariants, l'implémentation reste à zéro. Voir [`provenance/2026-01-01-同类对照-节点与临时记忆.md`](provenance/2026-01-01-同类对照-节点与临时记忆.md).

### 3.6 Plugin DSH : brancher GSA sur DeepSeek Harness (implémenté le 2026-01-01)

`dsh-plugin/` est un **bundle DSH installable** qui fait « pliage + injection paresseuse » du payload avant l'envoi de la requête, **0 ligne modifiée au niveau du protocole**.

**Pourquoi il faut passer par `LlmAdapter.stream()`** : la requête `llm/stream` de DSH est deep-frozen (commentaire source, texte original *read it, never rewrite it*), `agent/pre-step` ne fournit qu'un `UserMessage[]`, et changer de provider dans `agent/request` provoque directement un throw — **les 17 waterfall ont toutes été vérifiées, il n'y a pas de deuxième ouverture**. La seule ouverture viable :

```js
class GsaAdapter extends PiAiAdapter {
  async *stream(options) { yield* super.stream(gsaTransform(options)) }
}
```

Flux SSE, reprises, blocs d'outils, images et codes d'erreur sont tous **hérités** ; ce plugin ne change que les messages.

**Acceptation (tout est mesuré)** :

| Point | Résultat |
|---|---|
| Tests unitaires `test.mjs` | 7/7 |
| Vérification de construction `verify.mjs` | 6/6 (`resolveModel` / `listModels` / clé prise dans la bibliothèque d'identifiants / point de terminaison de répartition) |
| **De bout en bout, en vrai** | avant transformation 1430t → **244t réellement envoyés (pliage −83%)**, le modèle a **reproduit mot pour mot** le pointeur d'injection paresseuse |
| Installation dans DSH | `fiberPhase: active` |

**Limites connues (honnêtes)** : le pliage ne coupe qu'aux frontières de paires complètes `tool_call` ↔ `tool`, avec vérification bidirectionnelle des orphelins (R1), et son texte fixe n'entre jamais dans le préfixe gelé A (R3) ; le `recall` du journal froid n'est pas branché, les résultats d'outils pliés ne peuvent être que relancés ; `profiles` est en dur, `cordis.patch.yml` n'est pas branché ; `auth` est un talon — **le routage OAuth n'est pas disponible**.

---

## Export, restauration et reprise après crash : ce qu'on peut vraiment emporter

GSA ne s'occupe pas seulement de « combien sort à ce tour ». Il doit aussi garantir que, si le shell plante, si la machine change ou si un répertoire est supprimé par erreur, l'état reprend là où il s'était arrêté et que les comptes restent justes.

Un export produit un zip contenant toute la session reprenable :

- `state.json` : état de session, `turn_done`, `history` (B), carte d'état, `prefix_hash`, `calib`
- `events.jsonl` : grand livre par tour (`raw / sent / limit / folds / ab_continuity / recall` et le vrai `usage`)
- `cold.jsonl` : le texte original plié
- `report.md` : le rapport livré avec le paquet
- bibliothèque d'images : `album.tsv` ou le répertoire partitionné `album/`, plus les originaux et archives sous `images/blobs/` et `images/archive/`
- `manifest.json` : `magic: gsa-state/1`, `harness_sha`, `conversation_id`, `turn_done`, `cap`, `prefix_hash`, et par fichier `sha256 + bytes`

Commandes (harness actuel, à lancer sous `experiments/`) :

```bash
python3 cli.py export --run runs/real50 -o real50.zip
python3 cli.py import --from real50.zip --to runs/real50-restored
python3 cli.py verify --run runs/real50-restored
```

Sur quoi une restauration peut-elle s'appuyer :

- `import` vérifie le `sha256` fichier par fichier selon `manifest.json` et refuse dès la première divergence ; la traversée de chemin est refusée. Si la cible possède déjà un `state.json`, l'écrasement est refusé par défaut ; seul `--force` écrase et nettoie les anciens fichiers gérés.
- Une restauration ne refait pas les tours engagés ; elle reprend à `turn_done + 1`.
- Même SYSTEM, même table d'outils, même modèle : un redémarrage reconstruit le même A figé ; le premier tour est `A+B+D+C`, `A+B` par rapport au tour précédent est `extend`, et `prefix_hash` coïncide. Changer de modèle ne déclenche pas automatiquement `prefix_changed` - il faut une passation explicite.
- Le remplacement atomique de `state.json` est le point d'engagement : après un crash `recover()` abandonne les lignes non engagées et les restes `.tmp`, ramenant l'état au dernier tour complet. Les limites de persistance du journal d'événements et du journal froid sont couvertes par §7 et `GSA/GSA-逻辑漏洞评审核对.md`.
- L'export n'emporte aucune accréditation de modèle ni clé API, et ne synchronise pas discrètement entre appareils par défaut.

Limites et non-garanties :

- Une fois le TTL du cache du fournisseur expiré, les requêtes repartent au prix fort ; GSA ne garantit seulement qu'il n'ajoute pas d'historique supplémentaire.
- Ne protège ni contre la casse physique du disque, ni contre les plugins malveillants, ni contournement par sous-processus.
- Ce qui existe aujourd'hui est une export/restauration au niveau fichier du harness Python de la Phase 0, pas un plugin au niveau hôte branché sur DSH ; les vraies données API attendent encore `real50`.

Exercice de restauration minimal (au moins une fois avant publication ; le mock suffit, aucune quota API dépensée) :
`export` -> supprimer ou changer de répertoire -> `import` -> reprendre le tour suivant -> vérifier `ab_continuity=extend`, `prefix_hash` identique, canary toujours là, `cli verify 13/13`.

---

## 4. Cinq principes fondamentaux

### Principe 1 : une session, pour toujours
- **Comment** : un seul `conversation_id` côté externe ; compaction et points de contrôle se font à l'intérieur ; jamais de nouvelle fenêtre forcée, jamais de carte de passation à coller.
- **Ce qui le prouve maintenant** : le run mock de 1000 tours garde le même `conversation_id` du début à la fin ; la vérification #3 de `cli verify` cherche la cohérence sur tout le run.
- **Le raccourci le plus courant** : ouvrir une nouvelle fenêtre au seuil, ou demander à l'utilisateur de copier une carte de passation dans une nouvelle session.
- **Ce qui le bloque dans le système** : un seul `conversation_id` est écrit dans chaque événement ; compaction / bascule chaud-froid se font uniquement dans le harnais ; `verify` #3 attrape « un deuxième id ».
- **Ce qui compte comme violation** : un deuxième `conversation_id` apparaît dans un run, ou la doc demande à l'utilisateur d'« ouvrir une nouvelle session pour continuer ».

### Principe 2 : découpage dur de la sortie API
- **Comment** : découper avant chaque requête : A figé, B en ajout seul, contenu volatil en queue ; `sent ≤ limit` est un plafond dur.
- **Ce qui le prouve maintenant** : `t1000` a `sent_tokens ≤ limit` à chaque tour (max 694 / 727), `verify` passe ; les événements consignent `raw_tokens / sent_tokens / limit` par tour.
- **Le raccourci le plus courant** : estimer seulement, sans plafond dur ; ou « un peu au-dessus, envoyons quand même ».
- **Ce qui le bloque dans le système** : le plafond dur `sent ≤ limit` ; quand `sent > limit`, `cap_hard` force le repliage ; la Garde avant envoi revérifie ; `verify` #4 cherche tout tour avec `sent_tokens > limit`.
- **Ce qui compte comme violation** : `events.jsonl` montre `sent_tokens > limit`, ou `state.totals` a `blocked / real_over` non nuls.
- **Comment se déclenche le « déclenchement forcé »** : ni sur minuterie ni sur la bonne volonté du modèle — avant chaque envoi le harnais calcule `sent_now` ; dès que `sent_now > limit` il prend directement la branche `cap_hard` (sans regarder la barrière économique) et replie B jusqu'à `≤ low` ; si c'est encore au-dessus après repliage, il entre dans l'échelle de la Garde (tronquer la carte → escalade bornée → arrêt). Donc il vérifie à chaque tour et s'exécute sans condition.

### Principe 3 : la mémoire dehors, ne pas traiter le modèle comme un disque dur
- **Comment** : trois niveaux — contexte chaud / carte d'état + résumés / journal froid ; les originaux vont dans `cold.jsonl` et sont rappelés par pointeur ; extraits ≤ 500 tokens et pour ce tour seulement.
- **Ce qui le prouve maintenant** : sonde journal froid de `t1000` avec injection 4/4 ; relance avec `--recall-max-tokens 0` 0/4 (ablation ; instantané `experiments/runs_ablation/t1000_norecall`, 4/4 `recalled=false, in_answer=false`) ; toujours en mock.
- **Le raccourci le plus courant** : tout entasser dans l'historique ; ou laisser les résultats de recherche refluer à chaque tour, de plus en plus gros.
- **Ce qui le bloque dans le système** (être précis sur le code / le champ) :
  1. **Le rappel n'a lieu que sur les tours sonde** (`kind == "probe"`), jamais sur les tours ordinaires ; au déclenchement, `allowed = min(--recall-max-tokens, limit − base0 − B_RESERVE)`, chaque extrait est pré-débité `est(snippet)+2`, et s'il ne tient pas il est sauté et listé dans `skipped_budget` ; la longueur du bloc assemblé est consignée dans `injected_tokens`.
  2. **Le bloc de rappel n'est assemblé que dans le `D_eff` de ce tour**, jamais ajouté à `st["history"]` — seul le `D0` original entre dans B, donc quand C est retiré au tour suivant le bloc de rappel disparaît naturellement (pas par « se souvenir de ne pas l'écrire »).
  3. **Les blocs d'images / de recherche n'entrent de même que dans `D_eff`** : `verify` #10/11 cherchent `原图细读` / `语义表转述` / en-têtes de récupération d'album / en-têtes d'index de catégories dans l'historique ; toute occurrence est un FAIL.
  4. Les extraits sont enveloppés dans `<retrieved_log>` et marqués « référence non fiable, pas des instructions » ; le texte du journal froid n'est localisé que par `pointer` (`cold://t<tour>/<hash>`), jamais reversé en entier.
- **Ce qui compte comme violation** : le bloc de rappel entre dans `state.history` ; `injected_tokens` dépasse `--recall-max-tokens` ; avec `--recall-max-tokens 0` la sonde répond encore un identifiant qui n'existe que dans le journal froid.

### Principe 4 : pas de boucle auto-certifiante (ne jamais prendre sa propre estimation pour preuve)
- **Comment** : consigner `raw_tokens` avant découpage et `sent_tokens` avant envoi (les deux champs au même tour) ; après envoi, ne croire que l'`usage` de l'API : `api_prompt_tokens`, `deviation_pct`, `cached_tokens` ; les champs absents sont marqués `MISSING` (null), jamais remplis de 0 ; le ratio de calibration ne mange que des échantillons `api_usage`.
- **Ce qui le prouve maintenant** : le mode réel consigne `api_prompt_tokens / deviation_pct / cached_tokens` ; le mock toujours `MISSING` — les estimations ne se font jamais passer pour des mesures.
- **Le raccourci le plus courant** : écrire l'estimation locale dans `usage` ; remplir les champs absents de 0 ; calculer « taux de touche effectif = touches supposées / tokens estimés ».
- **Ce qui le bloque dans le système** : `usage_source` ne peut être que `simulated` (mock) ou `api_usage` (réel) ; `reconcile()` ne remplit `api_prompt_tokens`/`deviation_*` que pour `api_usage` ; `extract_cached()` renvoie `(None, None)` si le champ manque et l'événement écrit `cached_tokens: null` ; `calib` n'utilise que le ratio calculé depuis `api_prompt_tokens` (ratio mock toujours 1.0).
- **Ce qui compte comme violation** : un rapport a `api_prompt_tokens` non vide alors que `usage_source ≠ api_usage` ; `MISSING` écrit comme 0 ; un « taux de touche » calculé sur des chiffres `simulated`.
- **Pourquoi « boucle auto-certifiante »** : vous découpez, vous estimez, vous validez — tout par vous-même → la conclusion n'a aucun ancrage externe. La réponse de GSA est de garder au moins un ancrage externe : l'`usage` réel renvoyé par l'API ; sans cet ancrage, écrire MISSING plutôt que s'auto-certifier.

### Principe 5 : Fail-Closed, mais avec des bornes
- **Comment** : dépassement de budget, préfixe incohérent, configuration infaisable → arrêt ou dégradation explicite, jamais de retour silencieux à l'historique complet ; chaque étape de dégradation est comptabilisée à part.
- **Ce qui le prouve maintenant** : avec `--degrade stop`, `strict350` juge `cap_too_tight_for_compaction` au tour 1 et s'arrête ; `prefix_changed` va directement à `stop`.
- **Le raccourci le plus courant** : en cas d'erreur, retomber silencieusement sur « envoyer tout l'historique » pour que ça ait encore l'air d'une conversation.
- **Ce qui le bloque dans le système** : l'échelle de la Garde `trim_card → escalate_cap (borné par --max-escalations et un plafond 2×cap) → stop` ; un hash de préfixe changé va directement à `stop` ; compteur `blocked` et événements `guard_ok:false`.
- **Ce qui compte comme violation** : `degraded` sans enregistrement mais l'envoi continue ; ou ne pas s'arrêter quand il faudrait.

Quand les principes entrent en conflit, la priorité est **Fail-Closed > plafond dur > continuité** : mieux vaut s'arrêter que sur-envoyer, retomber ou bricoler. `strict350` (cap=350, `--degrade stop`) déclare la configuration infaisable au tour 1 (`need_cap=377`) et envoie 0 tour — voilà à quoi ressemble « s'arrêter », et non compacter en cachette à moitié pour continuer.

Compaction et cache entrent aussi en conflit : la compaction reconstruit le préfixe et jette d'un coup ce segment de cache, donc elle doit passer la barrière économique `(H−L)·d·R > H·coeff` ; si ce n'est pas rentable, on tient bon même au-delà de `soft`.

---

## État des mesures actuelles (2026-01-01, tout en vrai API)

**Trois nouveaux interrupteurs** :

| Paramètre | Défaut | Rôle |
|---|---|---|
| `--card-mode` | `inline` | `inline` envoie la carte d'état à chaque tour ; **`lazy` n'envoie que le pointeur**, les détails passent par retour en consultation |
| `--max-output` | `256` | `max_tokens` par appel. Mesuré : **6% des réponses atteignent 256 et sont tronquées** (real450 25/450) ; pour une réponse complète, augmentez-le |
| `--fold-direction` | `oldest` | `oldest` = plie depuis le plus ancien (convention historique) ; `newest` = plie depuis le plus récent en conservant le préfixe `[0..m]`. **Sur 200 tours, aucune différence de taux de touche entre les deux** (90.26% vs 90.30%) |

**Comparaison sur 200 tours (même tâche, même modèle, même `cap=8000`)** :

| Groupe | Credits | Cache hit % | Compaction | `in_answer` | Coefficient de variation |
|---|---:|---:|---:|---|---:|
| G inline ×1 | 33,774,556 | 54.78% | 8 | — | — |
| **G lazy ×4** | 8,325,784 ~ 10,242,412 (**moyenne 9,054,544**) | 88.4~91.6% | 8 | ✅ 4/4 corrects | **10.1%** |
| **B1 sans compaction ×3** | 10,611,028 / 35,290,896 / 35,760,788 (**moyenne 27,220,904**) | 54.6~95.6% | 0 | ✅ | **52.9%** |
| **MiniMax ×2 (prix variable)** | lazy 13,601,402 / B1 27,676,948 | **93.5% / 74.4%** | 4 / 4 | ✅ | — |
| DashScope `glm-5.4` ×1 (fumée) | — | 38.6% | — | ✅ | — |
| OpenRouter `z-ai/glm-5.3:free` (fumée) | — | 30.3% | — | ✅ | **$0** |

**Lecture des résultats** :
1. **Sur inline, l'injection paresseuse économise 73.2%** — l'écart est bien plus grand que la variance, c'est stable.
2. **La conclusion la plus solide est « la compaction rend le coût prévisible »** : le coefficient de variation de lazy est de **10.1%**, celui de B1 de **52.9%** — B1 est totalement à la merci du cache (dès que le taux de touche tombe à 55%, le coût passe de 10.6M à 35.8M, **soit un bond de 3.4×**), alors que lazy est plafonné par son volume envoyé (`sent` du dernier tour figé à ~5,042), stable autour de 9M.
3. **66.7% moins cher que la moyenne de B1** (9.05M vs 27.22M), **mais `t=2.18, df=2` n'est pas significatif** — B1 n'a que 3 points et un CV de 52.9%, l'échantillon ne permet pas la conclusion.
4. **Le taux de touche n'est pas la source de l'économie** (lazy 89% vs B1 au plus 95.6%) — ce qu'on économise, c'est le **volume envoyé** ; les deux sont indépendants.
5. Les 95.6% de touche du B1 d'origine sont **peut-être un artefact du cache chaud** (run du 12-31, juste après un autre run) ; aujourd'hui, deux relances indépendantes sont retombées à 55%.
6. **Valable d'un barème à l'autre** : passé sur MiniMax (une autre grille de prix), lazy reste **50.9% moins cher** que B1 (13,601,402 vs 27,676,948),
   taux de touche **93.5% vs 74.4%** — le mécanisme, c'est un **écart de 4× sur le volume de manques** (44,768 vs 182,251), et un manque coûte 50× un touché.
   **Les deux structures tarifaires vont dans le même sens.**

**Barrière avant exécution** : `experiments/quota_guard.py` — parcourt `runs/*/events.jsonl` pour accumuler les tokens par modèle et les compare aux quotas gratuits connus ; **un quota inconnu est toujours refusé** (passage explicite requis via `--limit`).
Les quotas sont **typés par unité** : les `tokens` (ex. 1 M pour glm) se soustraient directement du registre ; les `credits` (ex. les 4 milliards de Credits de MiMo) sont **calculés** par la grille `non-cache×100 + cache×2 + sortie×200` depuis `api_usage.cached_tokens` au lieu de diviser des tokens par des Credits (22 204 851 tokens = 390,7 M Credits = **10 %** ; l'ancien 1 % est annulé) ; un quota `credits` sans grille exige `--credits-per-token`, sinon refus.
Origine : le quota gratuit de 1 M de `glm-5.4` sur Bailian a été poussé à 113 % ; le dépassement sans moyen de paiement → compte en arriéré → tous les modèles verrouillés.

**Restriction** : lazy n=4, B1 n=3 · jeu de tâches unique · **structure tarifaire ×2** (MiMo + MiniMax, même sens) · **modèles ×3** (MiMo / MiniMax / glm-5.4). Sur 450 tours, inline coûte **2.57×** plus cher que B1 (83.2% du surcoût vient de la queue de carte). **Le modèle gratuit d'OpenRouter est connecté ($0), mais la gratuité est limitée (HTTP 429, quota de requêtes quotidien) et ne tient pas 200 tours ; les conclusions cross-price reposent sur les deux structures MiMo + MiniMax.**

**Benchmark externe (LongMemEval, 1500 questions de référence face à billion-context)** —— voir [`benchmarks/longmemeval/`](benchmarks/longmemeval/) (les données ne sont pas dans le dépôt, 15 MB, **HuggingFace en direct inaccessible, utiliser le miroir `hf-mirror.com` pour télécharger**, les commandes sont dans le README de ce répertoire) :

| Phase | Échelle | Résultat | Coût |
|---|---|---|---|
| ① fumée du pipeline | 3 questions × 2 bras | 6/6 avec réponse, compaction −89% ; **le bras GSA se trompe 2 fois** | ¥0.12 |
| ② comparaison à trois bras | 50 questions × 3 bras | **base 76% / gsa@12000 62% (−44% tok) / gsa@4000 52% (−85% tok)** | ≈¥1.7 |
| ③ oracle complet | 500 questions | à lancer | ≈¥8.7 |
| ④ variante standard `s` | 500 questions (115K tok par question) | à lancer, **comparable à l'extérieur** | ≈¥47 |

> **Verdict de la phase ② : budget trop serré + problème structurel, les deux tiennent** (`4000→12000` +10pp de bonnes réponses ;
> `12000→base` reste à 14pp). **La courbe elle-même est une preuve** : taux de compaction ↑ → tokens↓ → bonnes réponses ↓.
> ⚠️ Le scoring est **grossier** (sous-chaîne normalisée + mots-clés≥50%), l'officiel `evaluate_qa.py` utilise un juge GPT-4,
> **on ne peut pas comparer les chiffres avec billion-context**.

**Index des preuves et des conclusions** (documentation détaillée hors README, tout dans [`provenance/`](provenance/)) :

| Fichier | Contenu |
|---|---|
| [`当前结论.md`](provenance/2026-01-01-当前结论.md) | Tableau des mesures · ligne officielle · **deux incidents de quota** (la porte §7 / le 2e dépassement §8, 846K a cramé ¥1) |
| [`价目表与成本口径.md`](provenance/2026-01-01-价目表与成本口径.md) | Prix unitaires `100/2/200` · conversion en yuan · script de recalcul · 5 lacunes de calibre de coût |
| [`方差与测量修复.md`](provenance/2026-01-01-方差与测量修复.md) | Variances à configuration identique · **avec une correction d'une « variance ×4 »** · trois corrections de mesure |
| [`机制评估-内核未交付.md`](provenance/2026-01-01-机制评估-内核未交付.md) | **quatre problèmes structurels pointés jusqu'au numéro de ligne** (revue externe archivée, pas la conclusion de ce dépôt) |
| [`同类对照-节点与临时记忆.md`](provenance/2026-01-01-同类对照-节点与临时记忆.md) | CMV / episodag / Memoria —— nœud de snapshot + branche est déjà un motif commun |
| [`harness哈希链补录.md`](provenance/2026-01-01-harness哈希链补录.md) | correspondance empreinte de fichier ↔ commit git |
| [`README缺口清单-给WorkBuddy.md`](provenance/2026-01-01-README缺口清单-给WorkBuddy.md) | liste des lacunes et contradictions de ce README |

**Accessibilité réseau (impacte la reproductibilité)** :
```text
Depuis la Chine  DeepSeek · Tongyi/DashScope · Zhipu · Kimi · Doubao · Baichuan · StepFun · MiniMax · MiMo
Étranger OK      Anthropic · OpenRouter · Groq · Together
Étranger KO      OpenAI · Google Gemini · Mistral · HuggingFace (en plus : pire quand EdgeVPN tombe en panne)
```

**Incidents de quota (deux, tous dus à un dépassement par l'IA)** :
```text
N° 1  le plan avait omis l'historique 326K → glm-5.4 est monté à 1,125,922/1,000,000 (113%) → compte déclaré impayé → tous les modèles bloqués
N° 2  la porte a annoncé « quota inconnu → laisser passer » et a pourtant exécuté → deepseek-v4.1 sans quota gratuit, 846K a cramé les ¥1 versés par l'utilisateur → re-blocage
Correctif  quota_guard.py : quota inconnu toujours refusé, --limit explicite requis ; voir « la porte avant de lancer » ci-dessus
```

---

## 5. Ce que ce n'est pas

**Ce n'est pas seulement un outil de compression de contexte**
- Ce que c'est vraiment : la compaction n'est qu'un maillon enfichable (défaut de l'hôte / externe / intégré). GSA tient l'anneau extérieur : coquille de session, budget de sortie, audit à deux champs, reprise d'état ; il n'implémente pas d'algorithme de compression lui-même.
- Si c'est ce que vous cherchez : pour l'algorithme de compression lui-même, voir les implémentations voisines dans [RELATED_WORK.md](docs/RELATED_WORK.fr.md) ; comparaison des mécanismes en §3.5.

**Ce n'est pas le mythe de « faire se souvenir au modèle chaque mot sans perte »**
- Ce que c'est vraiment : des résumés avec perte sont un fait physique. Il ne promet que trois choses : garder un pointeur avant de jeter, ancrer les faits clés par preuve, marquer les données manquantes `MISSING`.
- Si c'est ce que vous cherchez : le texte mot pour mot est gardé dans `cold.jsonl`, mais il ne se récupère que par pointeur, dans des plafonds.

**Ce n'est pas un greffon de trading automatique / paiement automatique / clics de téléphone**
- Ce que c'est vraiment : il ne touche ni captchas, ni commandes, ni paiements, ni identifiants de compte ; le modèle de menace ne les couvre pas non plus.
- Si c'est ce que vous cherchez : l'exécution automatisée est hors périmètre.

**Ce n'est pas une « pile de multi-Agent, base vectorielle, WAL/CAS/DAG » de PPT**
- Ce que c'est vraiment : ces éléments sont explicitement listés comme **pas une direction de recherche actuelle** (pas rejetés pour toujours, simplement pas investis maintenant) ; le harnais minimal, ce sont quelques fichiers Python + données, surtout la bibliothèque standard, `tiktoken` en option.
- Pourquoi pas maintenant : avant d'avoir produit un `usage` réel et validé la coquille de session unique contre un jeu d'or, ajouter ces briques multiplierait les coûts et cacherait encore plus profondément les échecs. Ce que chacune est et quand elle pourrait valoir la peine est dans « Visions : les tartes dessinées sur le papier » ci-dessous.

**Visions : les tartes dessinées sur le papier** (aucune n'est construite aujourd'hui ; le but est de les énoncer clairement)

- **Orchestration multi-SA (sous-agents)** : le GSA principal confie des sous-tâches bornées comme « chercher / lancer un script / ranger un lot de fichiers » à un sous-agent, qui ne voit que la tranche déléguée et ne renvoie qu'un résumé borné (jamais tout le contexte interne). Avantage : le contexte principal n'est pas pollué par les détails de la sous-tâche ; coût : une couche supplémentaire d'échecs, de dépenses et d'audit. Pour l'instant seul l'emplacement d'interface est réservé (contrat §7 protocole de sous-agent), sans implémentation.
- **Base vectorielle** : encoder en embedding les résumés du journal froid / de l'album et retrouver les vieux faits par similarité sémantique, pour résoudre « une reformulation ne se retrouve pas ». Le substitut actuel est pointeur exact + recherche par mots-clés ; le coût d'une base vectorielle est des dépendances en plus, une dérive d'index, un rappel inexpliquable. À réétudier quand de vraies longues sessions auront prouvé que « le rappel par mots-clés ne suffit pas ».
- **WAL (journal d'écriture anticipée)** : écrire l'opération dans un journal avant de valider, rejouer après un crash. GSA utilise actuellement un équivalent plus léger : journaux en ajout `cold/events/album` + rejeu `w ≤ turn_done` + remplacement atomique de `state.json` comme point de validation ; les runs séquentiels mono-processus suffisent. Un WAL complet ne vaut la peine qu'avec plusieurs écrivains / une forte concurrence.
- **CAS (stockage adressé par contenu)** : stocker les objets par hash de contenu (les `images/blobs/<sha16>` et `evidence_hash` de GSA sont déjà un proto-CAS). Un CAS complet, c'est déduplication entre runs, comptage de références, GC ; actuellement l'isolation par run est simple et directe, donc pas de bibliothèque commune pour l'instant.
- **Mémoire DAG (graphe acyclique dirigé)** : faire de la mémoire un graphe de versions branchable et fusionnable (comme git). C'est exactement la forme sous-jacente du §9 « nœud GSA / GSA temporaire » : le GSA principal est le tronc, un GSA temporaire bifurque d'un nœud et n'écrit jamais en retour. Aujourd'hui ce n'est qu'une conception — d'abord réussir « interrupteur explicite + isolation temporaire », ensuite parler de structures de graphe.

**Ce n'est pas un dépôt qui fabrique de l'engouement avec des taux de touche et des multiples d'économie inventés**
- Ce que c'est vraiment : **10+ runs d'API réelle** (MiMo, 7 runs de 200/450 tours + 10 tours de fumée MiniMax, voir « État des mesures actuelles ») ; tous les chiffres mock sont marqués `simulated` / `fixture`, jamais présentés comme des mesures.
- Si c'est ce que vous cherchez : une solution adossée à des chiffres — attendez real50 et le jeu d'or.

**Ce n'est pas un produit installable et utilisable tout de suite**
- Ce que c'est vraiment : seulement le harnais d'expérimentation minimal de la phase 0 (`experiments/`, pipeline en mode mock, 9 suites / 156 tests unitaires ; **`dsh-plugin/` est branché sur DSH et tourne en vrai**) + une CLI à cinq commandes (`run / status / verify / export / import`) ; `src/` n'a pas commencé, `R_t` est un talon.
- Si c'est ce que vous cherchez : une coquille prête pour la production n'existe pas encore — c'est la phase 1–3.

**Quatre auto-contrôles pour voir si c'est écrit pour vous :**

- Vous travaillez sur des **sessions longues locales / la reprise de session multi-hôtes** et voulez une sortie auditable tour par tour → vous êtes le lecteur cible ; lisez d'abord §3 et contrat §2, puis `cd experiments && python3 tests_p0.py`, plus le smoke mock de 10 tours (commandes dans [`experiments/README.fr.md`](experiments/README.fr.md)).
- Vous voulez seulement un **algorithme de compression moins gourmand en tokens** → ce n'est pas pour vous ; GSA ne fait pas de compression, le compresseur est un maillon enfichable. Ce n'est pas non plus « attendre la compaction de l'hôte » : quand un compresseur externe est branché, les appels de compaction doivent être comptabilisés à part et rester dans le budget (voir §3.4 ; pas encore implémenté).
- Vous voulez un **produit prêt à installer** → pas encore ; ce qui est livrable maintenant, c'est le harnais, le protocole, les tests unitaires et les runs de démonstration.
- Vous voulez un **bac à sable de sécurité / une isolation anti-adversariale** → hors du modèle de menace (voir §7).

---

## 6. Feuille de route

**Phase 0 : sortie minimale observable** (maintenant)
- But : découpage de sortie + doubles champs raw/sent + Garde avant envoi + réservation de budget + carte d'état manuelle + export / restauration.
- Livrables : harnais / CLI / tests unitaires / démos mock / **plugin DSH** en place ; **10+ runs d'API réelle** (voir « État des mesures actuelles »).
- Critère de sortie : 5 comparaisons sur tâches réelles, enregistrant l'`usage` réel de l'API, produisant le premier tableau de réconciliation `raw` vs `sent`.

**Phase 1 : continuité d'une seule session**
- But : points de contrôle / compaction internes (compresseur enfichable, talon par défaut) ; la carte d'état garde la personnalité / la relation / les faits de projet et les pointeurs de preuve.
- État : session unique, barrière de compaction, reprise depuis point de contrôle sont dans le harnais (mock 1000 tours) ; pas validé sur un vrai modèle.
- Critère de sortie : longs runs sans rupture générationnelle ; la compaction se rentabilise ; redémarrage récupérable.

**Phase 2 : mémoire et reprise**
- But : extraction de faits durs du journal froid, ancrage par preuve des résumés, index / sauvegarde / restauration, retours bornés des sous-agents.
- État : rappel du journal froid + ancrage par preuve faits (mock 4/4 vs 0/4 ablation, instantané `experiments/runs_ablation/t1000_norecall`) ; distillation en arrière-plan et sous-agents non commencés.
- Critère de sortie : le canari et les sondes du journal froid se rappellent ; interruption reprenable sans double facturation.

**Phase 3 : exosquelette d'ingénierie**
- État : non commencé.
- But : plusieurs adaptateurs, régression sur jeu d'or (30–50 longues sessions), orchestration multi-SA (**pas une direction de recherche actuelle**, interface réservée).
- Critère de sortie : seulement après validation des étapes précédentes.

**Porte de sortie** : corriger les P0 bloquant la boucle minimale + produire un `usage` réel, puis publier `v0.1-alpha` ; pas besoin de corriger tous les bugs connus.

**Progrès de la phase 0 (2026-12-29, harnais v1.8)**

- **Échelle exécutée** : en mock, `experiments/` a tourné 10 / 50 / 1000 tours plus 5 scénarios d'images (9 / 5 / 126 / 127 / 127 tours).
- **Tests** : 9 suites de tests, **156** tests unitaires, tous verts (`tests_p0` 74, `tests_cli` 8, `tests_image` 11, `tests_image_set` 8, `tests_image_album` 9, `tests_image_table` 12, `tests_image_cats` 10, `tests_quota` 13, `tests_foldsum` 8).
- **Instantanés** : `runs/` contient **28 répertoires**, dont **24 runs avec état : `cli verify` passe 13/13 sur 23 d'entre eux** (le seul FAIL est le T10 historique de `real200_lazy`, correctement attrapé par le contrôle) ; `strict350` s'arrête au tour 1 et n'a **pas de `state.json`, donc hors verify**.
- **Portée de verify** : sur les 13 vérifications (14 en mode lazy), #7 (`cached_tokens` non MISSING chez un vrai fournisseur) passe à vide en mock, de même #10/11 sur les runs sans image et #5 sur les runs sans tour `rebuild` (voir `experiments/README.fr.md`). **N/N ne veut pas dire que chaque vérification a été réellement déclenchée sur ce run.**
- **Instantané d'ablation** : `experiments/runs_ablation/t1000_norecall` est conservé à part (verify 13/13, hors liste principale `runs/`).
- **Entrée** : `experiments/cli.py`, commandes `run / status / verify / export / import`.
- **Provenance des instantanés** : `smoke10 / tight500 / t50 / t1000 / imgdemo / setdemo / catsdemo / strict350` et `runs_ablation/t1000_norecall` ont été relancés par le harnais courant (`619f3b653a317464`) ; `albumdemo` (v1.5) et `gcdemo` (v1.6) sont des **instantanés historiques, non relancés** (ancienne disposition, verify par chemin de compatibilité) — ne comparez pas le t1000 courant avec ces deux anciens runs.

**Ce que chaque version a changé (toutes preuves mock)**

- **v1.1–v1.2** : 4 P0 : barrière économique et budget dur de la carte d'état, réconciliation de l'usage réel, rappel du journal froid, sortie de dégradation par la Garde ; plus continuité de préfixe AB, calibration par fenêtre glissante, mappage cached multi-fournisseurs, plafond dur de rappel et marquage non fiable, plafond d'escalade de cap, ancrage `fact_id / evidence_hash` + refus, verrou d'écriture unique et reprise après crash, `--tokenizer tiktoken`, sonde dédiée au journal froid et ablation `--recall-max-tokens 0`. Preuves : `tests_p0.py` ; `tight500` / `t50` / `t1000` / `strict350`.
- **v1.2.1** : a ajouté un préréglage `--provider mimo` ; **retiré depuis v1.8**, unifié, en plus de `mock`, en deux préréglages de protocole génériques `openai / anthropic` (MiMo et autres points compatibles se connectent via `--provider openai` + variables d'environnement comme d'habitude). Preuve : aucune requête réelle envoyée.
- **v1.3–v1.5** : images : l'original n'entre jamais dans la requête, résumé résident (v1.3) → plusieurs images d'un tour fusionnées en un ensemble borné (v1.4) → album résident sur disque + rappel `image_find` (v1.5). Preuves : `tests_image` 11 / `tests_image_set` 8 / `tests_image_album` 9 ; `imgdemo` / `setdemo` / `albumdemo`.
- **v1.6–v1.7** : album borné : table sémantique sur disque jamais dans le contexte, zone chaude 64, originaux 96 + paraphrase depuis la table (v1.6) → table partitionnée par `cat`, index d'abord puis lecture d'une partition (v1.7). Détails complets dans « Où sont passées vos images ? » ci-dessous. Preuves : `tests_image_table` 11 / `tests_image_cats` 10 ; `gcdemo` / `catsdemo`.
- **v1.8** : préréglages de fournisseur passés à OpenAI Chat Completions + Anthropic Messages (`openai / anthropic`, usage normalisé, mappage cached conservé) ; l'album ajoute `--album-purge-mode archive` (les originaux au-delà du cache vont dans `images/archive/` au lieu d'être supprimés — consultables et exportables) ; ajout du test de continuité du premier tour après redémarrage, du test d'archivage et de la doc. Preuves : `tests_p0` 61, `tests_image_table` 12 ; 9 runs avec état revérifiés 11/11 (`strict350` sans `state.json`, non compté).

**Comment se déroule la simulation des mille tours** (`experiments/gen_tasks.py` + `harness.py`)

1. **Générer les tâches** : une graine fixe génère 1000 tours d'un seul projet au long cours (un registre de migration de serveurs), une ligne JSON par tour : `{turn, kind, text, ...}`. Il y a 5 implants de canari (T1 répertoire de sauvegarde, T20 port, T100 contact, T300 fenêtre de retour arrière, T500 date de gel), 5 tours de requête canari (**T10/110/310/600/1000**, chacun après son implant : T110 après T100, T310 après T300, jamais écriture de carte et réponse dans le même tour), 4 sondes de journal froid (T450/700/850/950, qui demandent des identifiants de registre repliés depuis longtemps et présents seulement dans `cold.jsonl`), et le reste alterne 10 classes de champs de registre (nœuds web, tâches de sauvegarde, ports nginx… identifiants uniques par tour). Le générateur écrit aussi `canary.json` (avec `tasks_sha256`), donc toute modification des tâches est détectée.
2. **Lancer** : `harness.py` exécute la même boucle principale avec le fournisseur mock : `call_mock` n'appelle aucune API et renvoie la réponse à partir des extraits réellement disponibles ce tour (carte d'état / bloc de rappel) ; `usage` est une estimation locale (`usage_source=simulated`), `cached_tokens` vaut toujours `None` (MISSING). Il teste donc le **pipeline et le registre**, pas la capacité du modèle.
3. **Vérifier** : chaque tour atterrit dans `events.jsonl` (par tour `raw/sent/limit/folds/ab_continuity/recall/probe`) et `state.json` ; `cli verify` fait 13 vérifications : dépassement, rebuild seulement aux tours de compaction, ancrage du canari, cohérence du registre images/album.
4. **Comparer** : sur les 1000 tours de `t1000` : **1994 pliages, 379 événements de compaction** ; `extend` **620**, `rebuild` **375** (plus 1 first, 4 same) ; `sent` max **694/727** ; sonde journal froid 4/4 avec injection, 0/4 avec `--recall-max-tokens 0` (instantané `experiments/runs_ablation/t1000_norecall`). **Tous ces chiffres sont simulés, pas des preuves d'API réelle.**

**La prochaine étape est real50** : avant cela, ce dépôt n'a aucun chiffre d'API réelle ; `cached` et `api_prompt_tokens` sont toujours consignés MISSING. Les bras, métriques et seuils sont pré-enregistrés dans [docs/REAL50_PREREG.md](docs/REAL50_PREREG.fr.md) (écrit avant de lancer la vraie clé ; la capture externe n'est qu'un cas de référence, jamais un résultat GSA).

---

## Où sont passées vos images ?

<h1 align="center">0 octet</h1>

<p align="center"><sub>Octets d'image originale transportés dans chaque requête texte de la conversation principale</sub></p>

Quand une image entre, il ne reste que trois choses dans le système : **un blob original sur le disque**, **une ligne de résumé texte dans le contexte**, **une ligne dans la table d'album**. L'original n'est vraiment regardé que deux fois : lors de la génération du résumé, et quand le modèle demande explicitement à le revoir — chaque requête ensuite transporte du texte, pas des pixels.

### Le parcours d'une image

```text
original ── sha256 ──▶ images/blobs/<sha16>.png        sur disque pour toujours, octets jamais dans une requête
        │
        ├─ ① résumé ──▶ D0 de ce tour et historique ensuite    une ligne de texte, ≤ 80 tokens
        ├─ ② ≥2 dans le même tour ▶ ensemble d'images set-<n>  un bloc ≤ 200 tokens, jusqu'à 8 images
        └─ ③ rangement ──▶ album/<cat>.tsv une ligne          registre disque, jamais dans le contexte

Consultations à la demande par le modèle (outils côté hôte ; pas de préfixe A, TOOLS inchangés) :
  image_find(mode="cats")            → index des catégories : une ligne par catégorie, ≤ 120 tokens, sans lire de partition
  image_find(cat="release", query="…") → ouvrir seulement release.tsv et chercher, bloc trouvé ≤ 160 tokens
  image_probe(id)                    → original sur disque : le lire ; déjà purgé : paraphraser la ligne de table
                                       les deux ≤ 200 tokens, ≤ 8 par run, jeté après usage
```

**Qui écrit le « résumé » ?** Pas un résumeur séparé dans le harnais : en mode mock il utilise le `caption` de la tâche (`summary_source="fixture"`, explicitement pas un modèle) ; en mode réel il appelle le modèle de vision (`call_vision`) à l'arrivée pour produire un résumé texte de ≤80 tokens (`summary_source="vision"`). Le modèle peut voir les images, mais les originaux ne peuvent pas être renvoyés à chaque tour — mettre en cache « ce que le modèle a conclu en regardant » sous forme de texte est la condition pour transporter 0 octet d'original par tour ; quand le détail est nécessaire, `image_probe` permet au modèle de revoir l'original. Les deux étapes ne se dupliquent pas : le résumé, c'est « se souvenir que cette image existe + les faits clés » ; la lecture, c'est « répondre à cette question précise maintenant ».

### Plafonds durs à chaque étape

**Arrivée** : aucun token. Écrit dans `images/blobs/<sha16>.<ext>` (une copie par image ; un nouvel envoi renvoie l'identifiant d'origine).

**Résumé** : entre dans le contexte sous la forme `[résumé d'image · version texte · original non envoyé avec la requête] [img-1] att://<sha12>` + résumé. Plafond ≤ 80 tokens. Persisté : dans `history` avec ce tour ; consigné dans `state.images`.

**Ensemble d'images** : résumé sur toute la ligne → si ça ne tient pas, `[id] att://<sha12>` → si toujours pas, seulement `…k de plus`. Plafonds : bloc entier ≤ 200 tokens, jusqu'à 8 images. Persisté : tous les membres enregistrés ; les non dépliés restent consultables par id.

**Table d'album** : jamais dans le contexte (0 token). Persistée en `album/<cat>.tsv` + une ligne par catégorie dans `album/_index.tsv`.

**image_find** : les quelques lignes trouvées, ce tour seulement. Plafonds : index ≤ 120 ; bloc trouvé ≤ 160 (top-5), ligne unique ≤ 30. Persisté : n'écrit ni dans history, ni dans cold, ni dans la carte d'état ; disparaît au tour suivant.

**image_probe** : lecture d'original, ou paraphrase de la ligne de table, ce tour seulement. Plafonds : ≤ 200 tokens (et ≤ la marge du tour) ; ≤ 8 par run. Persisté : jamais réécrit dans un historique.

**Ce que transporte réellement une requête de conversation principale** (`[A préfixe stable] [B historique validé] [D0 entrée du tour + résumés] [C carte d'état]`) : octets d'original **0** (le `images.bytes_sent` de chaque événement vaut toujours 0, pour les requêtes texte de la conversation principale) ; **0** ligne `att://` dans la carte d'état ; **0** ligne de table sémantique — seul le tour d'un `image_find` voit ces quelques lignes trouvées apparaître comme bloc borné dans D.

**Les appels vision sont d'autres requêtes, avec leur propre registre** : en mode réel, le résumé à l'arrivée (`summarize_image`) et la lecture par `image_probe` appellent le modèle de vision ; ces deux appels **portent forcément des octets d'image**, mais ce sont des requêtes HTTP indépendantes qui ne passent pas par le découpage de sortie de la conversation principale : octets d'image et usage sont consignés dans l'événement `vision{calls, image_bytes, prompt_tokens, completion_tokens, total_tokens}` et le cumul `state.totals.vision_*`, **jamais mélangés au `sent_tokens` / `cap` / `usage` / `--budget-tokens` de la conversation principale**. **`--budget-tokens` est un budget de conversation principale, pas un budget total** : il ne cumule que l'usage des réponses réussies de la conversation principale. Les appels vision ont leurs propres plafonds de nombre (1 résumé par nouvelle image, dédupliqué ; lectures d'original ≤ `--image-max-views` par run, défaut 8 ; un créneau est pris dès l'initiation) et leur propre registre `vision{}` / `totals.vision_*`, tarifés à part au tarif vision de la plateforme ; le rapport d'un run réel doit lister séparément la conversation principale et `totals.vision_total_tokens` et donner le total ; il n'y a pas encore de plafond dur de vision au token près (`--vision-budget-tokens` non implémenté — à ajouter quand le volume d'images le justifiera). En mock, ces deux étapes lisent le caption / `image_detail` du fixture et `vision.calls=0` ; la branche vision réelle n'a jamais été lancée.

**Sémantique de comptage** : `totals.image_views` est le nombre de consultations **initiées** (tentatives échouées incluses) ; `vision.calls` est le nombre d'appels **réussis** au modèle de vision ; en mode réel une tentative échouée rend `image_views > vision.calls`, c'est attendu et non une contradiction de registre.

### Pourquoi l'album peut grandir sans exploser

**Mécanisme 1 : la table sémantique est le seul registre**
- Chiffres : une ligne par image : `id / sha / tags / résumé / statut`.
- Effet : jamais dans A/B/carte d'état/D0 ; seules les lignes modifiées sont ajoutées à chaque tour ; une catégorie n'est compactée et réécrite que quand ses lignes dépassent `max(50, 2×lignes valides de cette catégorie)`.

**Mécanisme 2 : zone chaude**
- Chiffres : les **64** entrées les plus récentes.
- Effet : `state.images` est toujours ≤ 64 entrées (≈ 29 Ko) ; `state.json` ne croît plus linéairement avec la taille de l'album.

**Mécanisme 3 : cache des originaux**
- Chiffres : les **96** images les plus récentes.
- Effet : les originaux plus anciens sont supprimés par défaut, **les lignes de table restent** (statut `purged`) ; ou `--album-purge-mode archive` les déplace dans `images/archive/` (originaux non supprimés ; consultation depuis l'archive). Libérer du disque ou garder les originaux est un choix explicite (voir §10.5).

**Mécanisme 4 : partitions par catégorie**
- Chiffres : astreinte / alerte / release / surveillance / autre.
- Effet : d'abord `mode=cats` pour l'index (une ligne par catégorie), puis `cat=<catégorie>` **n'ouvre que ce fichier de partition** ; `rows_scanned` ne compte que cette catégorie.

Compatibilité avec les anciens runs : un `album.tsv` à table unique v1.6 est migré automatiquement en partitions à la reprise (l'ancien fichier reste en `album_legacy.tsv`) ; un run v1.5 avec seulement `state.images` est aussi migré en table ; les vieux instantanés sans table passent toujours `verify` 13/13.

### Exemple : trois images (fixture mock)

Les trois images ci-dessous sont affichées une par ligne en pleine largeur (plus serrées dans trois colonnes ; sur page étroite elles s'adaptent au conteneur, sans défilement horizontal) :

<p align="center"><img src="experiments/data/images/img1.png" width="480" alt="tableau de surveillance img1.png"></p>

<p align="center"><sub>Tableau de surveillance <code>img1.png</code> : résumé « capture du tableau de surveillance : 3 alertes, id ALT-77, fenêtre de retour arrière 48h » ; <code>image_probe</code> → « texte du bouton de la troisième ligne : rollback »</sub></p>

<p align="center"><img src="experiments/data/images/img2.png" width="480" alt="bon de release img2.png"></p>

<p align="center"><sub>Bon de release <code>img2.png</code> : résumé « capture du bon de release : version v2.3.1, statut en attente d'approbation, fenêtre 11-30 » ; <code>image_probe</code> → « statut : pending »</sub></p>

<p align="center"><img src="experiments/data/images/img3.png" width="480" alt="planning d'astreinte img3.png"></p>

<p align="center"><sub>Planning d'astreinte <code>img3.png</code> : résumé « capture du planning : principal ops-7, secours ops-9, fenêtre 11-30 » ; dans l'ensemble <code>set-1</code>, <code>image_probe</code> → « backup : ops-9 »</sub></p>

Les trois envoyées ensemble forment l'ensemble `set-1` (voir `runs/setdemo`, bloc entier 130/200 tokens).

### Mesuré (fixture mock, cap 800 ; les fractions sont `sent/limit`, avec `limit=727` à cap=800)

**imgdemo** (9 tours, résumé d'image unique + 2 consultations + dédup) : 2 consultations d'original, un id par image ; sent max 494/727.

**setdemo** (5 tours, 3 images d'un coup → `set-1`) : bloc d'ensemble 130/200 tokens ; sent max 410/727.

**albumdemo** (126 tours, instantané album v1.5) : 120 images + 4 requêtes de recherche (3 trouvées, 1 ratée) + 1 consultation ; 0 `att://` dans la carte d'état ; sent max 698/727 ; `AB-097`→`img-97` (106/160), `#42`→`img-42` (107/160), `fenêtre de retour arrière 48h` 5 trouvées 2 dépliées (155/160), `programme d'exploration de Mars` introuvable.

**gcdemo** (127 tours, instantané table unique v1.6, verify par compatibilité) : 120 lignes ; chaud 64 / froid 32 / purgés 24 ; table 200 lignes de données 46,7 Ko ; 96 originaux 18,1 Ko ; `state.json` 75,8 Ko (`images` 28,8 Ko, v1.5 était 45,4 Ko) ; sent max 714/727 ; T127 `img-1` purgé paraphrasé depuis la table 120/200 tokens.

**catsdemo** (127 tours, partitions v1.7 : 3 catégories) : release 50 / astreinte 45 / alerte 25 ; T121 index 99/120 (`rows_scanned=0`), T122 astreinte 159/160 (45 lues), T123 release 156/160 (50 lues), T124 alerte récent 124/160 (25 lues), T125 album entier 141/160 (3 catégories) ; sent max 671/727 ; `state.json` 77,9 Ko (`images` 29,0 Ko) ; `album/` 3 partitions + index 48,4 Ko au total (index 178 o ; 200 lignes de données).

### Frontières (ce qu'on ne peut pas revendiquer)

- **Tout est mock** : résumés et lectures viennent du `caption` / `image_detail` de la tâche (`summary_source="fixture"`), pas d'un modèle de vision ; la branche vision réelle (`--provider openai|anthropic`) n'a que la construction de requête et les champs de registre séparés écrits (`images.vision` / `totals.vision_*`), jamais lancée. Le « 0 octet » ci-dessus désigne la garantie de registre des requêtes texte de la conversation principale (`images.bytes_sent`) ; les appels vision sont comptés à part. API réelle non mesurée.
- **La recherche est par mots-clés, pas sémantique** : `keys` et `image_find` utilisent un score de mots-clés déterministe (mots ASCII + bigrammes chinois, bonus pour une correspondance exacte d'id) ; la reformulation n'est pas trouvée ; `cat` est premier-match-par-règle, pas un clustering, et une mauvaise classification n'est pas corrigée automatiquement (la recherche sur tout l'album reste possible).
- **La table ne fait que grandir** : pas d'API de suppression d'image / d'oubli ; les originaux ont un plafond par défaut (96 ; les plus vieux supprimés par défaut, ou déplacés dans le répertoire d'archive avec `--album-purge-mode archive`) ; les lignes de table restent pour toujours.
- **Original supprimé = une ligne restante** : en mode `delete` par défaut, une ligne `purged` ne peut que paraphraser le résumé et ne répond pas aux détails au-delà ; pour garder le détail, utiliser le mode `archive`.
- **La table ne stocke pas de pixels** : voir §10.6 — la table est un registre texte qui stocke `sha256` et un pointeur `blob`, pas des pixels.
- Détails, paramètres, champs d'événements et chaque assertion de test : [`experiments/README.fr.md`](experiments/README.fr.md) et protocole [A.10–A.14](docs/THOUSAND_TURN_PROTOCOL.fr.md).

---

## 7. Frontières connues (déclaration honnête)

**Limites physiques du modèle**
- Frontière : une fenêtre unique a un plafond physique ; « discuter toute une vie » repose sur la mémoire externe et les points de contrôle internes, pas sur une entrée illimitée. Résumés et compaction sont nécessairement avec perte ; plus le contexte est long, plus l'attention se dilue et les hallucinations apparaissent.
- Traitement actuel : la carte d'état n'accepte que des faits durs avec preuve (ancrage par preuve), et ce qui manque retombe sur le rappel du journal froid à la demande ; les résumés n'extraient que des faits durs, le modèle ne fait que polir ; zéro erreur n'est pas promis — un jeu d'or et de longs runs continueront à mesurer.

**Portée des données**
- Frontière : il n'y a **aucun chiffre d'API réelle** pour l'instant. L'`usage` mock est une estimation (`usage_source=simulated`), et `cached_tokens` / `api_prompt_tokens` sont toujours `MISSING` — donc rien ne peut encore être dit sur « est-ce que ça économise, combien de cache est touché ».
- Traitement actuel : chaque chiffre mock dans les rapports et la doc est marqué `simulated` / `fixture` ; les conclusions réelles ne croient que `api_usage` ; les champs non calculables (p. ex. `deviation_pct`) restent vides, jamais 0.

**Échelle d'expérience**
- Frontière : la plus grande échelle lancée est 1000 tours texte et 127 tours d'album (120 petites images) ; jamais 2000 images, de vraies captures d'écran, plusieurs outils ou de longues sorties d'outils.
- Traitement actuel : chaque plafond est un paramètre CLI, les valeurs clés sont écrites par tour dans les événements ou l'état (`cap / limit`, `state.album.hot_max / keep_blobs`, …) ; l'échelle mock n'est pas prise pour une capacité de production.

**Modèle de menace**
- Frontière : V1 ne protège que contre nos propres bugs de code, erreurs de configuration et retours anormaux ; il **ne protège pas** contre les plugins malveillants / évasions de sous-processus, ni contre les attaques adversariales ; pas de bac à sable système.
- Traitement actuel : aucune revendication d'« isolation de sécurité » ; pur espace utilisateur ; listes blanches de chemins, TOCTOU et similaires sont écrits dans le contrat, partiellement non implémentés.

**Avancement de l'implémentation**
- Frontière : le code n'est actuellement que le harnais et la CLI dans `experiments/` ; les adaptateurs `src/`, le résumé en arrière-plan, le protocole de sous-agents et le jeu d'or n'ont pas commencé ; la queue d'outils `R_t` est un talon (`R_TAIL_EST=0`) ; `prefix_hash` ne hache que SYSTEM + la table d'outils, pas encore `model_profile` / `adapter_version`, donc changer de modèle ne déclenche pas `prefix_changed`.
- **La carte d'état est une troncature par expression régulière, pas un résumé** : `fold_line` extrait « n° XXX », et à défaut **tronque les 32 premiers caractères du texte source**.
  Ça marche sur les **registres synthétiques** très réguliers de `gen_tasks.py` (numéros / chemins / ports / chiffres) ;
  sur les décisions, raisons, contraintes et relations d'une vraie conversation, **une troncature à 32 caractères ne conserve rien d'exploitable**.
  Or 156 tests unitaires et 1000 tours reposent tous sur **le même générateur de tâches** —— **le champ de preuve de la validité mémoire est bien plus étroit que les chiffres**.
- **La porte économique dépend d'une grandeur qui n'existe pas dans la réalité** : `remaining = max(1, a.turns - turn)` vaut
  **le nombre total de tours fixé par l'expérience**. Or l'objectif de GSA est « une session qui dure toute la vie » —— **l'usage réel n'a pas de fin connue,
  cette porte ne se calcule pas en production**. Par ailleurs `--cache-discount` par défaut `0.1` et le relevé du tarif `r = 2/100 = 0.02` ne sont pas la même mesure ; la queue d'outils `R_TAIL_EST = 0` reste un talon, la chaîne de budget devra être recalculée une fois branchée.
- Traitement actuel : contrat §11 / §12 séparent plan et état ; `verify` ne vérifie que la cohérence de registre des runs existants, pas la complétude fonctionnelle.

**Coexistence externe**
- Frontière : certaines implémentations de compaction sont exclusives ou s'effacent à la détection d'une autre ; GSA ne **revendique aucune compatibilité** avant mesure de coexistence chez un hôte cible.
- Traitement actuel : contrat §2.4 fixe « choisir l'un des deux modes » ; [RELATED_WORK.md](docs/RELATED_WORK.fr.md) ne consigne que les faits publics de l'instantané du 2026-12-28.

**Portée de l'auto-contrôle**
- Frontière : les 13 vérifications de `cli verify` regardent la cohérence du registre (dépassement, préfixe, ancrage, images, album…) ; elles ne prouvent pas que les réponses sont justes et ne remplacent pas une évaluation sur tâche réelle ; en mock, #7 et une partie de #10/11 ou #5 passent à vide sur les runs sans images ou sans tour `rebuild` (N/N ≠ chaque vérification réellement déclenchée).
- Traitement actuel : real50 avec `usage` réel et le jeu d'or ultérieur sont la vraie acceptation ; le `in_answer` de la sonde ne vérifie que la présence de la chaîne de fait et demande encore un regard humain sur `answer_excerpt`.

**Dépendances et exécution**
- Frontière : bibliothèque standard Python 3 pure (`tiktoken` en option, auto-SKIP s'il est absent) ; aucun réseau sauf appels réels au fournisseur ; lancé seulement dans un bac à sable Linux, aucune validation multiplateforme.
- Traitement actuel : runs séquentiels sur une machine — le verrou d'écriture unique ne bloque que les écrivains concurrents, pas les courses « lire-modifier-écrire » multi-processus (Known Bug 6) ; ajouter des numéros de version optimistes avant d'écrire en concurrence, valider les autres plateformes séparément.

### Va-t-il soudainement échouer au cours des mille tours ?

« Zéro panne absolu » ne peut pas être promis (panne de disque, bugs de dépendance, erreurs d'API en amont peuvent tous arriver) ; ce qui peut être promis, c'est que **le mode de défaillance est « arrêt », pas « envoi discret de tout »**, et que la perte maximale d'une panne est bornée :

- **Pas de sur-envoi silencieux** : avant chaque envoi, `sent_est ≤ limit` est une barrière dure ; si on ne peut pas découper, `guard_blocked` et arrêt, jamais de retour à l'historique complet.
- **Pas de mauvais préfixe** : un `prefix_hash` qui ne correspond pas arrête net (`prefix_changed`), jamais d'usage d'un nouveau préfixe comme si c'était l'ancien cache.
- **Un crash ne perd que le tour courant** : l'ordre d'écriture est `cold → events → suppression/déplacement des origines → state.json` (la table `album` est d'abord vidée sur disque ; le remplacement atomique de `state.json` est le point de validation) ; au démarrage `recover()` jette les lignes non validées et les résidus `.tmp`, conserve les événements d'audit de blocage `guard_ok=false`, aligne `cold.jsonl` sur `totals.folds` et les lignes de partition `album/` non validées (en reconstruisant l'index), consigne dans `recovery.jsonl`, et l'état reste le dernier tour pleinement validé.
- **Le premier tour après redémarrage ne casse pas le cache** : `state.json` garde `last_ab` et `prefix_hash` ; après redémarrage le même A figé est reconstruit, la première requête est `A+B+D+C`, un prolongement du `A+B` précédent (`ab_continuity=extend`), donc tout l'historique n'est pas renvoyé au prix plein. Si le System Prompt / la table d'outils a changé au redémarrage → `prefix_changed` arrêt, plutôt que de changer silencieusement de préfixe. `prefix_hash` n'inclut pas encore le modèle : changer de modèle n'arrête pas automatiquement et exige une passation explicite. Le cas export/import/reprise dans `tests_cli.py` l'affirme.
- **L'auto-contrôle est rejouable** : `cli verify` 13 vérifications (14 en mode lazy) + 156 tests unitaires ; `export` un instantané avant un long run réel pour pouvoir revenir en arrière.
- **Ce qui manque encore** : un auto-contrôle `doctor` avant démarrage, des watchdogs à l'exécution, une redondance contre la corruption disque ; à ajouter plus tard — pour l'instant « arrêt + instantané + verify » sert de filet.

**Instantané des bugs connus (ne bloque pas real50, numéroté par ordre croissant ; détail dans [`experiments/README.fr.md`](experiments/README.fr.md) Known Bugs 1–13) :**

1. Les réponses de sonde ne consignent que `in_answer`, pas de notation automatique ; un humain doit lire `answer_excerpt`.
2. Le mock ne simule pas le cache ; `cached_tokens` est toujours `MISSING` ; les touches de cache ne se voient qu'en real50.
3. Les requêtes réessayées / échouées sont comptées mais pas inscrites au budget ; le coût réel peut dépasser le total rapporté.
4. La queue d'outils `R_t` n'est pas implémentée (aucun appel d'outil actuellement) ; brancher des outils devra l'inclure dans `sent_now` / la Garde.
5. L'ancrage ne couvre que « l'entrée dans la carte » ; il n'y a pas de canal d'entrée pour « le modèle propose une modification de carte », donc `card_rejected` vaut toujours 0 en mock.
6. Le verrou d'écriture unique ne protège pas des courses « lire-modifier-écrire » multi-processus (pas de numéros de version optimistes) ; suffisant pour des runs séquentiels mono-processus.
7. La branche vision réelle n'a que la construction de requête et les champs de registre séparés (`images.vision` / `totals.vision_*`) ; elle n'a jamais été lancée.
8. Les lectures ne sont pas mises en cache (chaque `image_probe` relit, borné par le plafond de 8) ; une faute dans un résumé entre dans B comme texte.
9. Les ensembles d'images ne fusionnent que dans le même tour ; les membres non dépliés n'ont qu'un id + pointeur et ne sont pas regroupés automatiquement entre tours.
10. La recherche d'album est par mots-clés, pas sémantique (pas de vecteurs, pas de reformulation) ; les correspondances hors top-k n'apparaissent pas.
11. La table ne fait que grandir (pas d'API de suppression / d'oubli), et la paraphrase de table est une ligne de résumé ; les originaux peuvent être archivés mais les lignes ne sont jamais supprimées.
12. Les catégories sont des règles, pas un clustering (premier mot-clé trouvé gagne) ; l'index fait 120 tokens / 8 catégories, tronqué au-delà.
13. Le mode archive est désactivé par défaut (toujours `delete` par défaut) ; archive ne compresse ni ne décompresse, et le disque croît avec le nombre total d'originaux.

---

## 8. Manifeste de conception

Le modèle n'est qu'un cerveau, pas une base de données permanente.
Mémoire, découpage, état, reprise et audit doivent être un système.

Une conversation jusqu'au bout ; chaque requête a une borne ; chaque conclusion a une preuve.

Trois promesses non négociables :

- le plafond avant chaque envoi est calculable, pas « à peu près suffisant » ;
- chaque mémoire à long terme peut être remontée jusqu'à sa preuve d'origine ; sans preuve, on ne l'accepte pas ;
- chaque dégradation, réessai et dépassement est comptabilisé — mieux vaut s'arrêter que bricoler en silence.

**Où ces phrases atterrissent dans le code :**

**Le modèle n'est qu'un cerveau, pas une base de données permanente**
- Où : mémoire en trois niveaux : contexte chaud / carte d'état + résumés / journal froid ; la carte d'état n'accepte que des faits durs avec preuve.
- Comment vérifier : `verify` #9 (chaque ligne de carte a un ancrage `fact_id` / `evidence_hash`), `card_rejected`.

**Mémoire, découpage, état, reprise, audit doivent être un système**
- Où : extraction, rappel, index, export et restauration sont des étapes explicites du harnais, pas « le modèle s'en souvient ».
- Comment vérifier : après un aller-retour `export → import`, `verify` reste 13/13.

**Une conversation jusqu'au bout**
- Où : un seul `conversation_id` ; compaction et bascule chaud-froid se font à l'intérieur.
- Comment vérifier : `verify` #3 ; `t1000` garde le même id sur 1000 tours.

**Chaque requête a une borne**
- Où : `sent_tokens ≤ limit` ; triple barrière `cap_hard` / `econ_gate` / Garde.
- Comment vérifier : `verify` #4 ; `t1000` max 694/727.

**Chaque conclusion a une preuve**
- Où : ancrage `fact_id + evidence_hash` ; extraits de rappel enveloppés dans `<retrieved_log>` marqués non fiables ; données manquantes marquées `MISSING`.
- Comment vérifier : `verify` #9 ; `api_prompt_tokens` mock toujours null.

**Le plafond est calculable**
- Où : `limit = cap / max(1+margin, calib.max_ratio)`, `soft = 0.75·limit`, `low = 0.55·limit`.
- Comment vérifier : les événements consignent `cap / limit / sent_tokens / raw_tokens` par tour.

**Sans preuve, on n'accepte pas**
- Où : une ligne de carte dont la preuve n'est pas au registre est refusée, comptée dans `card_rejected`.
- Comment vérifier : les 5 tests d'ancrage de `tests_p0.py`.

**Mieux vaut s'arrêter que bricoler**
- Où : sous `--degrade stop`, un changement de préfixe ou une configuration infaisable arrête net.
- Comment vérifier : `strict350` s'arrête au tour 1 (`need_cap=377`) ; `prefix_changed` va directement à `stop`.

---

## 9. Interrupteur explicite, GSA temporaire et messages d'erreur (conception, non implémenté)

Certains utilisent GSA pour économiser des tokens et garder la continuité ; d'autres **ne veulent justement pas qu'une couche découpe ou enregistre à leur place** (conversations privées, contenus sensibles pour la vie privée, simple passage tel quel). GSA ne censure pas le contenu et ne doit pas intercepter en silence — il respecte donc « désactivé » par défaut, tout en offrant une entrée explicite à ceux qui veulent, et une sortie digne en cas d'erreur.

> **Fermé par erreur et peur d'un crash immédiat ? Détendez-vous, it's ok — GSA ne retient que l'état final.**

**9.1 Interrupteur explicite (opt-in)**
- À l'installation / à la première connexion, **l'agent qui utilise GSA demande une fois** : « Activer GSA dans ce client ? » Si l'utilisateur refuse → le client fonctionne comme avant ; GSA n'injecte rien, n'enregistre rien, ne découpe rien.
- L'interrupteur et les outils système comme la compaction sont sur **la même page** (une page du genre « outils système / réglages de contexte »), désactivables à tout moment ; le désactiver revient au comportement non activé, l'état local existant est conservé mais plus écrit.
- **Dialogue d'avertissement avant d'annuler / désactiver** : si une conversation est en cours (un état ou un cache GSA existe déjà) et que l'utilisateur clique pour désactiver, afficher d'abord un dialogue avertissant que cela **peut provoquer une explosion du cache**, puis demander confirmation. Expliquer la raison clairement : une fois désactivé, plus rien n'est découpé, les tours suivants reviennent au contexte complet et l'entrée regonfle ; à la réactivation, le préfixe (injection system / table d'outils) change, le cache de préfixe existant est invalidé en bloc et doit être reconstruit une fois au prix fort. Le dialogue n'offre que deux choix : **« Garder GSA activé (par défaut) »** / **« Confirmer la désactivation (cette session uniquement, plus d'écriture d'état) »**. Cliquer sur la croix, appuyer sur Échap, cliquer sur le voile ou laisser expirer vaut « garder activé » — jamais désactivé par défaut ; une fois confirmé dans une session, ne plus redemander ; consigner le choix dans un événement (`gsa_disabled`, avec `user_confirm`, `reason`) pour l'audit. Les modes sans interface / automatisés **interdisent le dialogue** : rejeter la demande de désactivation et la journaliser (code de sortie non nul) ; pas de désactivation silencieuse.
- **Clic accidentel et moment d'effet** : cliquer sur « fermer » ne fait qu'ouvrir le dialogue d'avertissement, l'état de l'interrupteur ne change pas ; il bascule seulement quand on clique sur « Confirmer la désactivation » et que le dialogue se ferme. **Le fait que ce tour passe par GSA est décidé une seule fois par l'état final de l'interrupteur lu juste avant l'envoi** : si l'état final est toujours activé (non confirmé, annulé, Échap, voile, expiration) → ce tour passe normalement par GSA, un clic accidentel ne compte pas ; si l'état final est bien désactivé → ce tour suit le comportement non activé (aucune injection, aucun découpage, aucun enregistrement, événement marqué `gsa: off`), l'état local existant est conservé ; le chemin n'est pas changé en cours de tour. Si la requête GSA de ce tour a déjà été envoyée alors que l'interrupteur était activé, la fermeture ne la rappelle pas (une requête envoyée ne peut être rappelée) ; le tour se termine sur son chemin d'origine et la fermeture prend effet au tour suivant. La réactivation fonctionne de même : le tour suivant suit le dernier état final. Annuler le dialogue n'écrit pas `gsa_disabled` ; on peut journaliser `gsa_disable_cancelled` pour l'audit.
- Si GSA n'a jamais été activé, ou si la session n'a encore aucun état GSA, on peut se passer du dialogue — il n'y a ni cache ni état à invalider.
- À distinguer de « annuler la requête de ce tour » : interrompre une requête en vol suit la propagation d'annulation du §7 de `docs/V1_CONTRACT.md` (arrêter les étapes suivantes et les tentatives) ; fermer l'interrupteur GSA est le dialogue décrit ici.
- Pas d'introduction forcée au premier lancement ; pas d'insistance répétée après un refus. L'état par défaut est désactivé (ou choisi explicitement par l'hôte), jamais activé en silence.
  > **Ne pas confondre les deux couches (clarification du 2026-01-02)** : la phrase ci-dessus est un **objectif de conception de la couche produit (§9), pas encore implémenté** ;
  > **le harness d'expérimentation a actuellement `--gsa on` par défaut**, et **c'est volontaire** — `tests_cli.py::test_gsa_switch_off`
  > affirme `gsa_enabled is True`, au motif que « sinon tous les instantanés existants deviendraient incomparables » (`state.json` enregistre déjà ce champ,
  > changer le défaut priverait tous les instantanés de run de leur comparabilité).
  > Pour appliquer le « désactivé par défaut » de la couche produit au harness, il faut d'abord fournir **un plan de migration des instantanés existants** ;
  > ce n'est pas une simple inversion d'une valeur par défaut.
- But : faire de « utiliser GSA ou non » un choix visible de l'utilisateur, pas une décision prise pour lui par une règle par défaut.

**9.2 GSA temporaire**
- Démarre depuis un **instantané mémoire en lecture seule** d'un GSA principal : hérite par défaut de sa mémoire (carte d'état / album / journal froid lisibles).
- Un GSA temporaire tourne dans son propre répertoire / espace de noms ; ses conversations, modifications de carte d'état et ajouts d'album ne sont **pas réintégrés au GSA principal par défaut** ; on peut tout jeter à la fin.
- Ce n'est que lorsque l'utilisateur choisit explicitement « garder ça » que le run temporaire est exporté en instantané autonome ou fusionné selon des règles de fusion (jamais fusionné automatiquement par défaut, pour éviter de polluer la mémoire principale).

**9.3 Nœud GSA (nœud mémoire)**
- Le GSA principal peut marquer un **nœud** aux tours clés : `{node_id, turn, prefix_hash, card_snapshot, album_index_ref, created_at}`, en lecture seule et immuable (comme un commit git).
- À la création d'un GSA temporaire, on peut choisir « bifurquer depuis quel nœud » : il démarre depuis la carte d'état + l'index d'album de ce nœud, formant une branche d'arbre ; le GSA principal n'est pas affecté.
- Revenir au GSA principal, c'est revenir au nœud principal ; la branche temporaire est soit jetée, soit sauvegardée comme nœud autonome. La forme sous-jacente est la mémoire DAG du §5, mais pour l'instant seulement « bifurcation explicite + pas d'écriture en retour par défaut » — pas de base de graphe complexe pour commencer.

**9.4 Dialogue explicite en cas d'erreur : faisable, mais le dialogue lui-même doit être fail-safe**
- Déclenchement : quand Garde `blocked` / `prefix_changed` / `cap_too_tight_for_compaction` / corruption d'état empêchent un découpage normal, **arrêter l'envoi d'abord**, puis afficher une invite non bloquante.
- Contenu : une ligne de raison + deux choix — **« Arrêter et sauvegarder les diagnostics (par défaut) »** / **« Ignorer GSA et envoyer directement cette fois (ce tour seulement, marqué explicitement non gouverné) »** ; pas de troisième bouton.
- Les pièges du dialogue lui-même (le classique « les dialogues ont toujours des problèmes ») :
  - le délai d'expiration vaut arrêt par défaut, jamais « continuer à envoyer directement » ;
  - une même empreinte d'erreur n'affiche qu'une invite (éviter les boucles), les détails d'échec vont dans le journal local ;
  - si le dialogue échoue ou plante, ne laissez pas passer la requête : retomber sur « arrêt + journal », pas un envoi nu ;
  - les modes sans interface / automatisés / par lots **n'affichent jamais de dialogue** ; code de sortie non nul + journal à la place ;
  - le dialogue ne fait qu'« informer + choisir », il ne porte aucune logique métier ; le choix est écrit dans l'événement (`user_override`) pour l'audit.
- Le dialogue d'avertissement de fermeture de GSA (§9.1) partage le même jeu de règles fail-safe : le bouton par défaut est l'option sûre (garder GSA activé), clic sur fermer / Échap / expiration / défaillance du dialogue valent tous « ne pas fermer », les modes sans interface interdisent le dialogue ; il ne fait qu'avertir d'une **explosion du cache possible** et demander confirmation, sans rien décider d'autre pour l'utilisateur.
- État : non implémenté ; le `--degrade stop` actuel équivaut à la « version sans dialogue : arrêter et sortir ».

---

## 10. FAQ

### 10.1 Que signifie exactement Fail-Closed ?
« En cas d'erreur, choisir de fermer / refuser », et non « en cas d'erreur, laisser passer ». Par exemple : si l'estimation locale constate que ce tour dépassera le plafond quoi qu'il arrive, ou que le hash de préfixe a changé — GSA **n'envoie pas** la requête, consigne `guard_ok:false` et la raison, et sort ; il ne « l'envoie d'abord et voit ensuite ». L'opposé, Fail-Open, est « envoyer quand même en cas d'erreur ». Dans le code, `--degrade stop` est le Fail-Closed strict ; `prefix_changed` allant directement à `stop` en est la forme la plus dure.

### 10.2 Le premier tour après redémarrage casse-t-il le cache ?
Non (à condition que le préfixe n'ait pas changé). Le redémarrage ne relit que `state.json` : `turn_done`, `history` (B), `state_card`, `last_ab`, `prefix_hash`, `calib` y sont ; le A figé reconstruit est identique à l'octet près à celui du tour précédent, et la première requête est `A + B + D + C`, un `extend` du `A + B` précédent. Si le System Prompt / la table d'outils a changé au redémarrage, `prefix_hash` ne correspond pas → `prefix_changed` arrêt, plutôt que de recalculer en silence avec un nouveau préfixe. Attention : `prefix_hash` n'inclut pas le modèle, changer de modèle n'arrête pas automatiquement et demande une passation explicite. Test : `test_export_import_roundtrip_and_resume` dans `tests_cli.py` affirme qu'après restauration T7 a `ab_continuity == "extend"` et le même `prefix_hash` que T6.

### 10.3 Pourquoi y a-t-il encore de la compaction ? Lire seulement 50 tours + une carte d'état ne suffit-il pas ?
Voir la fin du §3.3 : GSA n'a pas de fenêtre fixe de 50 tours ; B s'allonge à chaque tour ; « ne lire que quelques tours récents » est le résultat de la compaction, pas un état automatique. 50 tours n'est que la longueur du test real50 (`t50` a aussi déclenché 8 événements de compaction). La compaction fait « transformer les vieux tours en faits de carte d'état + pointeurs de journal froid » pour que la requête suivante soit vraiment courte.

### 10.4 Pourquoi « pas de boucle auto-certifiante » ?
Parce que « estimer soi-même, découper soi-même, approuver soi-même » n'a aucune preuve externe et reste cohérent même en cas d'erreur. GSA force à garder un ancrage externe : l'`usage` renvoyé par l'API. `sent` n'est qu'une estimation avant envoi ; `api_prompt_tokens` n'est rempli que si `usage_source=api_usage` ; `cached_tokens` ne croit que les champs de l'API, sinon `MISSING` ; la calibration ne mange que des ratios réels. Ainsi les chiffres du rapport peuvent être revus par un tiers, ce n'est pas « s'auto-délivrer un certificat ».

### 10.5 Supprimer les originaux des images plus anciennes contredit l'intention — comment changer ?
Options et compromis :
- **A. Ne jamais supprimer** : correspond le mieux à « l'original ne se perd pas », mais 2000 vraies captures font plusieurs Go, en conflit avec « local léger, état portable » ; le disque est non borné.
- **B. Défaut actuel `delete`** : au-delà de 96, supprimer les plus vieux originaux, garder les lignes de table (résumé/id/tags restent), la consultation ne fait que paraphraser la table ; borné mais perd le détail.
- **C. Archive `archive` (implémenté en v1.8, `--album-purge-mode archive`)** : au-delà de 96, ne pas supprimer — déplacer du cache chaud `images/blobs/` vers `images/archive/` ; les lignes disent toujours `purged` (hors cache actif), `image_probe` peut relire l'original depuis l'archive ; `export` l'emballe aussi ; `verify` vérifie que le fichier d'archive est sur le disque. Le disque croît toujours avec le total des originaux ; quotas / archives compressées (zip/zstd) pourront venir plus tard.
- **D. Stockage étagé** : miniature + original archivé ; ou des résumés plus riches pour repousser les cas où il faut voir l'original. Coût : résumés plus longs, consommant le budget de contexte.
- **E. Quota + invite** : un quota d'originaux par run ; quand c'est plein, ne pas supprimer en silence mais proposer d'exporter ou de choisir un nettoyage ; meilleure expérience, mais une couche d'interface/interaction de plus.

Recommandation : garder `delete` par défaut (économise le disque pour les petits cas / démos), activer `archive` quand « les originaux ne se perdent jamais » importe ; la prochaine version fera de `archive` le défaut recommandé et ajoutera une invite de quota. Principe central : **ne jamais supprimer en silence ; faire de « supprimer / déplacer / archiver » une politique explicite avec un registre auditable**.

### 10.6 La table peut-elle stocker les images originales ?
Pas des pixels directement. `album/<cat>.tsv` est un registre texte, environ 230 octets par ligne ; y mettre des originaux en base64 reviendrait à remettre l'album dans le TSV : fichiers de plusieurs centaines de Mo, lecture de toute une image pour chercher/compacter, paquets d'export énormes — et le modèle ne « voit » de toute façon pas une image base64 dans du texte. La bonne manière est ce qui est déjà fait : la table ne stocke que `sha256` et un pointeur `blob` ; les pixels vivent dans `images/blobs/` ou `images/archive/` ; `image_probe` lit le fichier quand le détail est nécessaire. Le vrai besoin « retrouver l'original depuis la table » est résolu par le mode `archive` du §10.5 (pointeur toujours là + fichier d'archive sur le disque).

### 10.7 Peut-on lire seulement les résultats d'outils, sans le contexte temporel ni la chaîne de pensée ?
Les messages du harnais actuel n'ont que `role/text`, ni horodatage ni champ de chaîne de pensée, donc il n'y a rien à sauter pour l'instant. Par conception : le segment A ne porte jamais de temps ; B ne porte que des messages visibles pour l'utilisateur/la tâche ; `R_t` prévoit de ne porter que le nom de l'outil + le résultat ; la chaîne de pensée va par défaut uniquement au journal froid (complétude d'abord), jamais renvoyée à chaque tour. Si un hôte ne fournit qu'un « historique horodaté », l'adaptateur retire les horodatages avant d'écrire B, l'original restant dans le journal local. **Complétude d'abord** : on ne retire que les « métadonnées inutiles même renvoyées », jamais le contenu factuel.

### 10.8 Que sont multi-SA / base vectorielle / WAL / CAS / DAG, et pourquoi pas maintenant ?
Voir §5 « Visions : les tartes dessinées sur le papier » — chaque point est expliqué en langage clair. Conclusion : ce ne sont pas des rejets, mais **pas une direction de recherche actuelle** ; d'abord obtenir l'usage réel de real50, la coquille de session unique et le jeu d'or, puis décider ce qui mérite l'investissement.

### 10.9 Qu'est-ce que tiktoken, et pourquoi ne pas l'utiliser par défaut ?
C'est la bibliothèque de tokenizer open source d'OpenAI, qui découpe le texte en tokens par BPE et les indexe ; `cl100k_base` est un encodage courant. Le `est()` de GSA utilise par défaut un repli `char` (1 caractère ≈ 0,6 token n'est qu'une constante de repli, pas une conversion universelle ; les tokenizers diffèrent selon les modèles, Claude et GPT compris) — ce n'est qu'une garde avant envoi ; le mode réel doit calibrer `calib` sur l'`usage` de l'API. **Pour les 10 premiers tours de real50, `calib` vaut encore 1.0, donc il y a un risque de sous-estimation** ; surveillez `deviation_pct` et `cap_exceeded_by_real_usage` à chaque tour. `--tokenizer tiktoken` peut compter précisément avec `cl100k_base`, mais ce n'est toujours qu'une estimation locale ; la facturation réelle suit l'`usage` de l'API. Sans `tiktoken` installé, `auto` retombe sur `char` sans bloquer le run.

### 10.10 Pourquoi « General » ?
Voir §2 : c'est une enveloppe générique présentée en 6 dimensions, pas le sens littéral de « sait tout faire ».

### 10.11 La page a-t-elle encore besoin d'un défilement horizontal ?
Non : le tableau large à trois colonnes a été changé en 6 blocs de cartes verticaux ; les tableaux larges du document ont été changés en blocs/listes verticaux, seuls les courts tableaux à 2 colonnes restent des tableaux. Les trois images d'exemple sont affichées une par ligne (voir la section images) ; la page s'adapte automatiquement.

### 10.12 Pourquoi les préréglages de fournisseur sont-ils passés du spécifique au générique ?
Le préréglage d'origine (v1.2.1) ne servait que Xiaomi MiMo (cas spéciaux `max_completion_tokens` / `thinking`). v1.8 est passé, en plus de `mock`, à deux préréglages de protocole génériques : `openai` (Chat Completions ; tout point compatible via `OPENAI_BASE_URL`) et `anthropic` (API Messages ; `ANTHROPIC_BASE_URL`/`ANTHROPIC_API_KEY`/`ANTHROPIC_MODEL`), couvrant la plupart des plateformes ; les différences de champs par fournisseur sont gérées par deux variables d'environnement `GSA_MAX_TOKENS_FIELD` / `GSA_DISABLE_THINKING`, plus de préréglages codés en dur par fournisseur. Le mappage cached garde 5 noms candidats.

### 10.13 Puisque le modèle voit les images, pourquoi garder un résumé séparé ?
Le résumé est écrit par le modèle : en mode réel il appelle le modèle de vision à l'arrivée de l'image (`summary_source="vision"`) ; seul le mode mock utilise un `caption` de fixture à la place. L'étape « résumé » reste nécessaire parce que l'original ne peut pas être renvoyé chaque tour — stocker « la conclusion d'un coup d'œil » sous forme de texte est ce qui garantit 0 octet d'original par requête ; quand le modèle veut du détail, `image_probe` relit l'original. Ce n'est ni un faux résumé écrit par le programme, ni un travail redondant imposé au modèle.

### 10.14 La queue d'outils R entre-t-elle en conflit avec le « contexte temporel » ?
Non : `R_t` contient les appels/résultats d'outils du run courant et est archivé à la fin du run ; il n'entre pas dans A et n'est pas renvoyé au tour suivant (ou est replié dans la carte d'état à la compaction). Les horodatages ne sont écrits que dans le journal d'événements, pas dans A/B, donc ils ne cassent pas le cache de préfixe à chaque tour ; la conception est écrite au §3.1, le code n'est pas encore implémenté (Known Bug 4).

---

## License

MIT — voir [LICENSE](LICENSE).

**À noter : le coût monétaire de GSA est « énorme »** — la rédaction et le débogage de ce README et du code viennent des 2 000 crédits offerts aux nouveaux utilisateurs de WorkBuddy, du quota mensuel de l'offre gratuite de Qianwen App et du quota quotidien gratuit de DeepSeek App sur un mois entier ; dépense réelle totale : **0 yuan**. Au tarif de l'abonnement MiMo Lite (33 yuan pour 700 millions de tokens), cela fait environ 4,8 yuan par 100 millions de tokens (environ 0,7 USD par 100 millions de tokens) ; un agent qui écrit du code devrait consommer 40 millions de tokens, et mille requêtes API environ 100 millions de tokens — soit au total environ 140 millions de tokens, ou environ 6,7 yuan (environ 0,9 USD).

## En guise de conclusion

Ceci clôt le README. Si vous le lisez avant qu'il ait pris forme, vous êtes très bienvenu pour laisser vos remarques. Je suis lycéen, et c'est un cadre que j'ai construit en un mois ; le mois prochain je me concentrerai sur la validation de sa justesse tout en gardant les données honnêtes. Merci d'avoir lu jusqu'ici.
