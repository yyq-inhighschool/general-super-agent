# V1_CONTRACT — contrat d'ingénierie general-super-agent

> Ce document est la seule référence d'ingénierie pour l'implémentation et l'acceptation de V1. En cas de conflit avec le README, la dernière révision du contrat avant implémentation fait foi.
> Tous les seuils sont configurables ; les valeurs du texte sont des défauts/exemples, pas des conclusions vérifiées.
> **Frontière de version (2026-12-29)** : le corps de ce contrat couvre v1.0–v1.2 (hors ligne images/album). Les v1.3–v1.8 (résumé d'image / ensemble d'images / album / partitions par catégorie / archivage), les préréglages de fournisseur (`openai/anthropic`) et la portée du budget de sortie relèvent de `docs/THOUSAND_TURN_PROTOCOL.md` annexe A (A.13–A.16) et de la section images du `README.md` ; ce document n'a pas été réécrit en conséquence.

---

## 1. Positionnement, modèle de menace et frontière de permissions

- Positionnement : une coquille de session et une couche de gouvernance de sortie locales/côté client, au service d'une seule session continue.
- Frontière d'exécution : espace utilisateur pur d'abord ; sans dépendre de Root/Shizuku/accessibilité/proxy système/compte payant.
- Modèle de menace V1 :
  - protège contre nos propres bugs, erreurs de configuration et replis anormaux ;
  - ne protège pas contre les plugins malveillants / évasions de sous-processus, ni contre les attaques adversariales ;
  - une vraie passerelle dure / couche de permissions réseau est renvoyée à plus tard, sans exagération.
- Discipline des données :
  - pas de journaux retouchés, pas de mélange de modèles, pas de fenêtres choisies sur mesure ;
  - toute conclusion de performance/coût/taux de touche doit venir avec l'`usage` réel de l'API et des scripts reproductibles ;
  - une donnée manquante est marquée `MISSING`, le modèle n'a pas le droit de compléter un chiffre.

### 1.1 Non-goals (explicitement hors V1)

- ne pas inclure « la défense contre un contournement malveillant » dans le modèle de menace (voir ci-dessus) ;
- pas de multi-SA DAG, de cadre WAL/CAS, de bac à sable de capacités, de chaîne d'approbation, de base vectorielle lourde.

Pour l'instantané des implémentations voisines et la frontière de coexistence voir [RELATED_WORK.md](RELATED_WORK.fr.md).

---

## 2. Disposition de la requête et chronologie du cache

### 2.1 Ordre de sortie
```text
[A Canonical Stable Prefix]
  System Prompt + Canonical Tool Schema + prefix_manifest_hash

[B Committed Append-only History]
  séquence de messages légale des runs terminés uniquement

[D_N Current User Input]

[C_N Turn Context / State Card / Retrieved Tail]
  turn-ephemeral, volatil, placé en queue

[R_t Active Run Tool Tail]
  assistant(tool_call) ↔ tool(tool_result)
  run-ephemeral, conservé dans le run courant
```

### 2.2 Invariants

- Le segment A est figé à l'octet : outils triés par nom ; JSON canonique (clés triées, sans espace superflu, UTF-8 NFC, nombres/sauts de ligne fixes) ; interdiction d'écrire horodatages, numéros de tour, humeur, numéros de version ou autre contenu dynamique.
- prefix_manifest_hash = hash(system_prompt + canonical_tools + model_profile + adapter_version).
- Changement de System Prompt/modèle/adaptateur → nouvelle clé de préfixe, jamais mélangée avec l'ancien cache.
- C_N doit venir après D_N : quand C_N est retiré au tour suivant, A+B+D_N reste continu et cachable.
- Les appels et résultats d'outils R_t doivent être appariés, en ajout seul, dans l'ordre chronologique, et jamais réinsérés avant D_N.
- Le client ne voit pas le préfixe caché du fournisseur ; rawPromptTokens ne compte que la partie visible côté client.
- La frontière valide du cache est déclarée honnêtement jusqu'à D_N seulement (plus la partie ajoutée de A/B) ; jamais prétendre « toute la séquence touche ».

### 2.3 Cycle de vie et archivage

- turn-ephemeral (C_N) : valide pour le tour courant seulement, jamais réécrit dans B ; figé dans le run, non rafraîchi avec les étapes d'outil.
- run-ephemeral (R_t) : conservé dans la boucle d'outils multi-étapes pour éviter l'amnésie ; archivé/compacté à la fin du run ou après compaction.
- Fin de tour :
  - sans compaction : D_N + R_t ajoutés tels quels à B, en ajout seul ;
  - compaction/Compact : une reconstruction explicite du préfixe est permise ; le résultat est replié en carte d'état/résumé dans B, le coût de reconstruction comptabilisé à part.
- Règle unifiée de déclenchement de la compaction :
  ```text
  should_compact =
    [(window_usage >= soft_threshold_pct)
     OR (remaining_budget < reserved_output + reserved_tool_estimate)]
    AND [(H - L) * cache_discount * R_remaining > H * rebuild_coeff]
  ```
  - La première moitié est « la fenêtre est-elle pleine » ; la seconde est la **barrière économique**, selon le critère λ : `H` occupation au déclenchement, `L` occupation après compaction, `cache_discount` prix entrée en cache / prix entrée (0.1 par défaut), `R_remaining` tours estimés jusqu'à la prochaine reconstruction (estimés sur la moyenne des 50 derniers tours), `rebuild_coeff` 1.2–1.5.
  - Si la barrière économique n'est pas satisfaite, on ne compacte pas même si la fenêtre a dépassé le seuil ; le seuil de rentabilité est d'environ `10H/(H−L)` tours.
  - L'ancien « compacter le préfixe tous les 30 tours sur minuterie » est annulé.

- Unité atomique et exécutant de la compaction :
  - **Point de coupe** : la plus petite unité est « une paire tool-use complète / une phase », interdiction de couper une boucle d'outils en deux ; une sortie d'outil unique démesurée est traitée à part en « talon tête-queue + pointeur » (hors résumé).
  - **Exécutant** : extraction déterministe d'abord par défaut, un modèle bon marché ne fait que polir ; la compaction par le modèle principal est un mode optionnel, pas le défaut.
  - **Commit** : résumé + déclaration de plage d'archivage + pointeur + hash sont commités comme **un seul événement** ; écrits dans `B` seulement après passage de la Garde ; coût de reconstruction comptabilisé à part.

### 2.4 Frontière avec un compresseur de l'hôte (coexistence / exclusion)

- Le découpage de sortie n'affecte que la vue d'envoi courante (`C_N` / `R_t` et autres contenus turn/run-ephemeral) ; il ne réécrit pas l'historique commité du segment `B`.
- Le compresseur est enfichable : défaut de l'hôte, implémentation externe ou celle de GSA sont interchangeables ; en coexistence GSA s'occupe de la coquille de session / budget / audit à deux champs / export-restauration d'état.
- Faits d'exclusion : certaines implémentations de compaction sont exclusives ; d'autres cèdent automatiquement quand elles détectent une autre implémentation de compaction. Si GSA réécrivant la charge utile en sortie est reconnu comme proxy de compression et déclenche le retrait, traiter en « choisir l'un des deux modes », sans prétendre à la compatibilité.
- Tant que la coexistence n'est pas mesurée dans l'hôte cible, le README et les notes de version ne doivent pas écrire « compatible avec X ».

## 3. Continuité d'une session unique, liaison au modèle et migration

- Un seul `conversation_id` côté externe ; jamais de nouvelle fenêtre forcée.
- En interne, points de contrôle, compaction et bascule chaud/froid sont permis ; l'utilisateur ne perçoit aucune rupture générationnelle.
- Une session lie un seul modèle principal : deux modèles ne peuvent pas lire/écrire le même contexte principal en même temps.
- Changer de modèle/appareil exige une passation explicite :
  - geler l'ancien état ;
  - produire une carte d'état indépendante du modèle + pointeur de journal froid ;
  - lier le nouveau run au nouveau modèle ;
  - inter-appareils uniquement par export/import hors ligne, pas de synchronisation silencieuse par défaut.
- Frontière du contexte : un contexte = un appareil + un client + une session + un modèle principal courant.

## 4. Niveaux de mémoire, indexation et sécurité

### 4.1 L1 contexte chaud

- Préfixe stable + fenêtre récente + carte d'état + entrée courante + trace d'outils du run courant.
- La fenêtre est d'abord un budget de tokens/octets (référence : 10–20 derniers tours, plafond dur 50 tours configurable).
- Une sortie d'outil unique est tronquée durement (exemple 2k–4k tokens) ; une grande sortie ne garde que la troncature + pointeur + hash.

### 4.2 L2 résumé/carte d'état

- Asynchrone en arrière-plan, généré par un modèle bon marché, réflexion coupée par défaut.
- À conserver obligatoirement : plage de tours/temps, faits confirmés, questions ouvertes/blocages, variables/chemins/commandes/codes de retour/ID/chaînes d'erreur clés, pointeurs de journal froid, déclaration de plage d'archivage.
- Exemple de budget par élément 3k–8k, plafond dur 10k ; priorité de suppression en cas de dépassement :
  blocages ouverts > chemins et ID clés > changements récents > récit.
- Ancrage de preuve par entrée : fact_id + evidence_pointer + evidence_hash + version/time + confidence.
- Le modèle ne fait que polir et ne doit pas changer les nombres/chemins/ID clés ; un fait non ancrable dans le journal brut est refusé à l'index.
- Porte d'auto-contrôle du résumé : à la génération, produire la liste chemins/commandes/ID, refuser l'écriture en cas de manque ; échantillonner 1 sur 10 pour un diff double modèle, les anomalies vont au journal.

### 4.3 L3 journal froid et GC

- Archive brute en ajout seul, non injectée par défaut, consultée via raw_pointer.
- Archive à niveaux auditable : les fragments chauds sont complets, les fragments froids peuvent être compressés/fusionnés mais gardent manifest/hash/ancres de faits.
- GC par comptage de références/TTL/rotation de fragments ; un pointeur invalide renvoie POINTER_EXPIRED et retombe sur l'ancre de fait.
- Index : stockage fragmenté, ne charger que les N dernières entrées, écriture atomique (fichier temporaire + rename), ne jamais admettre de données sales non vérifiées dans l'index.

### 4.4 Chemins et TOCTOU

- Liste blanche raw_pointer/artifact_pointer limitée sous memory/, vérification realpath/resolve contre ../ et la traversée de symlink.
- Anti-TOCTOU : vérifier le hash / lecture instantané après ouverture du descripteur de fichier.
- Le contenu web/outil externe est marqué untrusted ; V1 fait au mieux une extraction structurée avec listes blanches de schéma, le texte brut n'entre pas dans le contrôle principal ; ne jamais prétendre « une étiquette c'est une isolation ».

---

## 5. Anti-boule-de-neige de la recherche et anti-hallucination confiante

- Les résultats de recherche sont éphémères par défaut, pas réécrits dans B, jetés au tour suivant.
- Condition de fixation : la sortie du modèle cite explicitement une entité de résumé (chemin/ID/nombre/chaîne d'erreur/[ref: sum_x]), et la recherche/journal froid a un hit unique ce tour avec vérification de hash de source réussie — alors seulement le pointeur est fixé dans la carte d'état.
- Non cité ou vérification échouée : refuser la fixation, mieux vaut re-chercher au tour suivant.
- La carte d'état doit porter une déclaration de plage archivée (quels tours/fichiers sont archivés, appeler time_context d'abord, ne jamais fabriquer de mémoire).
- Test anti-hallucination : quand on demande un fait archivé, vérifier si l'outil est appelé d'abord plutôt que d'inventer.

## 6. Distillation hors ligne au démarrage à froid (passation)

- Flux :
  1. script déterministe extrait les faits durs (regex/JSON/code de retour/existence de chemin/horodatage/tool_call_id/changement de fichier/chaîne d'erreur) ;
  2. un modèle bon marché avec réflexion coupée fait un polissage de récit par map-reduce en blocs ;
  3. produire la carte d'état + l'index ;
  4. échec/timeout/non ancrable → dégrader en « liste de faits durs + raw_pointer », ne jamais fabriquer.
- Plafonds durs par exécution : octets lus max / nombre de blocs / tokens de sortie / timeout.
- Distillation incrémentale : ne traiter que les journaux ajoutés après le dernier checkpoint ; les anciens journaux restent archivés tels quels.
- Résultats d'outils run-ephemeral entrant en L2 : seulement changements d'état/codes de retour clés/chemins/ID/pointeurs froids ; les grandes sorties brutes ne sont pas données au modèle de polissage.
- Priorité : distillation hors ligne du journal froid > déclenchement par ajout en queue pendant que le vieux cache est chaud ; au pire accepter une reconstruction, jamais répéter.

## 7. Protocole de sous-agent et coupe-circuit

- Retourne seulement : status + result_summary(≤2000 tokens) + raw_log_pointer.
- En échec joindre : error_code + last_error_summary(≤300 tokens) + evidence_pointer.
- Paliers max_tokens_per_task : light=4000 / standard=20000 / heavy=plafond dur d'approbation du budget global, distinct de result_summary≤2000.
- Seconde récupération d'artifact : expand_artifact(pointer, section, limit), max_expand_calls=2, limite par appel 2000, compté dans le budget total.
- Coupe-circuit : max_steps, timeout, plafond total de tokens ; en échec renvoyer seulement statut et pointeur.
- Propagation d'annulation : timeout/interruption du contrôleur principal en cascade vers un jeton d'annulation, arrêt des étapes suivantes et des réessais ; admettre qu'une requête LLM unique déjà émise ne peut pas être rappelée, ne jamais prétendre « annuler = facturation arrêtée ».
- Ne jamais renvoyer de journaux bruts en déversement dans le contexte principal.
## 8. Sonde à deux champs, budget et registre

- Position de la sonde : à l'endroit de l'adaptateur/sortie où la charge utile finale est assemblée.
- rawPromptTokens avant découpage (y compris l'estimation schéma d'outils/préfixe caché) ; sentPromptTokens après découpage.
- Enregistré par requête, agrégé par tour ; réessais/interruptions de flux listés à part.
- Source primaire de réconciliation : l'usage réel de l'API ; la déviation du tokenizer local n'est qu'un indice d'anomalie, pas de fausse alerte dure à 5%.
- Mappage explicite des champs cached (OpenAI cached_tokens, Anthropic cache read/creation, etc.) ; sans le champ, rapporter seulement la quantité découpée, ne pas la faire passer pour un taux de touche.
- Réservation de budget avant envoi : entrée + sortie max + estimation outils + budget sous-agents, débiter le registre avant d'envoyer.
- Journaux de sonde expurgés, pas de clés/PII, période de rétention fixée.

---

## 9. Acceptation, jeu d'or et référence

- Jeu d'or de 30–50 tâches de longues sessions, annotées avec entités/chemins/décisions/points ouverts clés ; porte de régression, pas une conclusion de significativité statistique.
- Conditions fixées : version du modèle, température, mock d'outils/latence réseau, cache chaud/froid, ordre croisé A/B.
- Portes dures déterministes :
  - taux de passage sentPromptTokens > cap : 100% ;
  - taux de rappel d'entités archivées ≥95% (énoncer clairement le dénominateur et la couverture de version) ;
  - coût/appels d'outils dupliqués ne se dégradent pas au-delà de la ligne de garde ;
  - taux de passage de l'auto-contrôle de résumé et taux d'anomalie du diff échantillonné.
- Indicateurs de tâche à surveiller : taux de succès de tâche, exactitude des réponses, taux de reprise humaine, taux de fausse dégradation, nombre d'appels d'outils dupliqués, latence P50/P95, coût par cent tours.
- Références : session unique avec tout l'historique / fenêtre glissante fixe / résumé roulant simple / RAG pur sans carte d'état / cette approche.
- Les benchmarks publics sont une référence seulement ; les longues sessions privées reposent sur des expériences reproductibles maison.
- Détail des coûts inclut chaîne principale, sous-agents, résumé en arrière-plan, distillation froide, réessais ; reconstruction de compaction comptabilisée à part.

## 10. Fail-Closed, reprise et file d'écriture unique

- Garde avant envoi :
  sentPromptTokens <= hardCap, manifest de préfixe correspond, version de déclaration carte d'état/archive légale, sortie d'outil tronquée, crop_active=true, réservation de budget passée.
  Tout échec est bloqué localement.
- Dégradation anormale : arrêter ce tour, garder le journal froid, utiliser la carte d'état/la distillation froide pour ouvrir un petit contexte ou une dégradation en lecture seule ; jamais retomber silencieusement sur l'historique complet.
  Échelle d'implémentation (voir THOUSAND_TURN_PROTOCOL annexe A.4) : `trim_card → escalate_cap (comptabilisé à part) → stop` ; un changement de hash de préfixe ne dégrade pas, il va directement en fail-closed.
- Auto-contrôle au redémarrage : vérification manifest/CRC/SHA256 ; JSONL cassé/résumés à moitié écrits/temp orphelins isolés dans quarantine/ ; reconstruction d'index en arrière-plan + repli lecture seule.
- Sorties de récupération en mode lecture seule : rebuild index / export state / start new run.
- File d'écriture unique :
  - P0 avant-plan (entrée utilisateur/boucle d'outils/écriture critique carte d'état/Garde) ne doit pas être bloqué par l'arrière-plan ;
  - P1 arrière-plan (résumé/distillation froide/reconstruction d'index) basse priorité, interruptible, dégradable ;
  - file pleine : abandonner/retarder P1, jamais bloquer P0.
- Atomicité en cas de crash : fichier temporaire + fsync + rename par fichier ; gros fichiers en morceaux + version de manifest ; scan de reprise au démarrage + clé d'idempotence.
- cp.active maintenu par l'auto-contrôle au démarrage + la Garde à chaque requête ; s'il n'est pas true, tâches automatiques interdites, seuls les petits sessions manuelles/dégradation lecture seule autorisés.

## 11. Arborescence (prévue)

```text
general-super-agent/
├── docs/
│   ├── V1_CONTRACT.md
│   └── RELATED_WORK.md
├── src/
│   ├── adapters/
│   ├── core/
│   ├── memory/
│   └── probes/
├── scripts/
├── tests/
├── runtime/
│   ├── memory/
│   ├── logs/
│   ├── artifacts/
│   ├── quarantine/
│   └── tmp/
├── config/
│   ├── config.example.json
│   └── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

- runtime/, vrai .env, journaux bruts et gros artifacts n'entrent pas dans Git et doivent être sauvegardés.

---

## 12. Ordre d'implémentation V1 et non-goals explicites

### Phase 0 (à faire d'abord, et la seule chose qui doit être terminée d'abord)

1. répertoire indépendant + scripts de sauvegarde/export/vérification (exercice minimal de reprise : export → effacer → restaurer → vérification passe) ;
2. découpage de sortie + doubles champs raw/sent + Garde avant envoi + réservation de budget ;
3. carte d'état manuelle (avec pointeurs de journal froid) + déclencheur `/compact`, laisser un talon pour l'interface de compresseur enfichable ;
4. 5 comparaisons sur tâches réelles, enregistrer l'usage réel de l'API, produire le premier tableau de réconciliation `raw` vs `sent` et `usage` ;
5. porte de version : exige seulement « corriger les P0 bloquant la boucle minimale + produire un usage réel », pas tous les bugs connus ; passer → livrer `v0.1-alpha`.

### Portée de vérification de la phase 0

- Pré-enregistré selon [THOUSAND_TURN_PROTOCOL.md](THOUSAND_TURN_PROTOCOL.fr.md) : smoke 10 tours → 50 → 200 → 1000 ; le mock ne valide que le pipeline, les conclusions réelles ne croient que l'`usage` réel de l'API.
- Paramètres de sortie (niveaux soft/low, barrière économique, budget dur de carte d'état, calibrage `--margin` et `calib.max_ratio`, réconciliation d'usage réel, injection de rappel de journal froid) selon le protocole **annexe A (v1.1 / A.6 / A.8)** ; le harnais minimal et les tests unitaires sont dans [experiments/](../experiments/).
- Depuis v1.2 : les entrées de carte d'état doivent porter les ancres `fact_id/evidence_hash` (lignes sans preuve refusées), verrou d'écriture unique + reprise après crash, `--tokenizer tiktoken`, sonde dédiée au journal froid (enregistrée séparément du canari non coupé).

### Phase 1–2

- Extraction de faits durs du journal froid, ancrage de preuve des résumés, index/récupération, limites de longueur et coupe-circuit des sous-agents.

### Phase 3+

- Multiples adaptateurs, régression sur jeu d'or, orchestration multi-SA (seulement après validation des étapes précédentes).

### Explicitement hors V1

- **implémentation d'algorithme de compression / construire un moteur de compaction / remplacer le compresseur de l'hôte** (c'est le rôle des projets voisins, voir RELATED_WORK.md) ;
- multi-SA DAG, WAL/CAS, bac à sable de capacités, chaîne d'approbation, base vectorielle lourde ;
- paiement automatique/captcha/commande automatique ;
- revendications de chiffres non mesurés.
