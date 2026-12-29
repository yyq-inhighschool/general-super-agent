# RELATED_WORK — projets voisins et frontière de coexistence

> Instantané 2026-12-28. Versions tirées de npm / GitHub ; mécanismes et chiffres issus de la documentation publique de chaque dépôt, **tous les chiffres de performance sont auto-déclarés par leurs auteurs**.
> Ce document fait deux choses : ① consigner l'instantané des faits publics des implémentations voisines ; ② fixer la frontière d'interface en cas de coexistence dans le même hôte.

---

## 1. Implémentations voisines (faits publics)

| | billion-context | dsh-live-compact | dsh-compaction-weave |
|---|---|---|---|
| Dépôt | `ranxianglei/billion-context` | `Tranquillitatis-Lab/dsh-live-compact` | `NightFrost42/dsh-compaction-weave` |
| Version | 0.1.219 | 1.3.4 | 0.9.1 |
| Licence | MIT + clause d'attribution (GitHub rapporte NOASSERTION) | MIT | MIT |
| Hôte | 20+ clients (plugin natif / lanceur / préfixe URL) | DSH seulement (plage de versions étroite) | DSH seulement (Node 24.9+) |
| Forme | proxy, réécrit requête/réponse en flux | plugin, réécrit les messages de session | remplace le moteur officiel `compaction-basic` |
| Qui décide de compacter | le modèle appelle `compress` | règles locales, le modèle n'intervient qu'à L3 | seuil + hystérésis, le modèle écrit le résumé + le moteur audite |
| Exclusif ? | coexiste avec la plupart, mais pas avec des extensions autonomes | cède automatiquement à la détection d'un autre | exclusif, mélange interdit |
| Bon pour | multi-hôtes, récupération réversible voulue | économiser sur DSH, stabilité | longues tâches DSH, peur de perdre des contraintes dans les résumés |

### 1.1 billion-context

- **En une phrase** : pointer le baseURL de l'agent vers le proxy, le modèle appelle lui-même des outils pour replier d'anciennes plages de messages en blocs de résumé restaurables.
- **Mécanisme** : injecte quatre outils `compress` / `decompress` / `search_context` / `acp_status` ; les anciennes plages ne sont pas supprimées mais désactivées, remplacées par des blocs de résumé au rendu ; les blocs de résumé sont re-compactables récursivement (tier-1→2→3) ; déclenchement par pas d'environ 50K tokens, les ~50K les plus récents restent en clair ; seule la plage de suffixe est désactivée, rien avant le point de coupe ne change.
- **Auto-déclaré** : 4,5 mois / 4 843 sessions / 174 327 appels / 18,76 Md de tokens d'entrée cumulés / fenêtre de 204 800 sans débordement ; charge lourde 900K tokens → résumé ~13K (~70×) ; sessions saines 94–96% de cache hit.
- **Faiblesses** : aucun gain si le modèle n'appelle pas `compress` (pas de porte dure côté proxy) ; certaines intégrations passent par cert-MITM ; licence avec clause d'attribution ; chiffres auto-déclarés.

### 1.2 dsh-live-compact

- **En une phrase** : plugin DSH qui compacte en travaillant, ne touchant pas un mot avant le point de coupe, et n'appelant jamais un modèle quand c'est faisable localement.
- **Quatre couches** : L1 archive entrante (la sortie d'outil atterrit d'abord sur disque en shadow, remplacée par une carte d'aperçu selon τ×q) → L2 petites coupes déterministes (repli entre étapes d'outils complètes, `text:null` réversible, dernière carte comme plancher) → L3 repli de phase (seule couche qui appelle un modèle ; critère « économie de cache attendue × λ > coût de réécriture ») → L4 frein de fenêtre.
- **Chemin d'échec** : écriture disque forcée avant compaction, refus de couper si sauvegarde ou vérification échoue ; depuis 1.3.2 le crash Windows Huorong AMSI passe par `icacls.exe` + SDDL sans AMSI.
- **Faiblesses** : verrouillé à une plage de versions DSH ; quatre couches × trois paliers × dizaines de variables d'env ; cède aux autres ; benchmark auto-déclaré.

### 1.3 dsh-compaction-weave

- **En une phrase** : remplace le compresseur officiel de DSH — masquage sans modèle d'abord, puis point de contrôle avec audit d'exigence de déterminisme, puis remplacement transactionnel après archivage.
- **Cinq étapes** : Stage-1 masquage sans modèle (aperçu tête-queue + pointeur `history_read` ; persisted-output ne modifie que les nœuds non envoyés) → déclenchement à hystérésis (80% déclenche / 20% compaction minimale / ≥90% préchauffage fin d'étape jit / fenêtre de verrouillage de routage) → point de contrôle v2 en quatre sections (la quatrième est remplie par le moteur avec les mots récents de l'utilisateur) → audit déterministe A1 (isolation de canal + vérifications booléen/scalaire/polarité/source, supporte `auditBlockOnLoss`) → archive zstd WAL + remplacement transactionnel + recherche BM25F trois pièces.
- **Faiblesses** : très lourd (314 fichiers source, cinq couches, 20+ interrupteurs, définitions d'outils résidentes ~674 tokens) ; benchmark maintenu par le banc du même auteur ; l'audit est des règles lexicales bornées ; itère très vite.

---

## 2. Positionnement de GSA

> Coquille de session générale multi-hôtes (session unique à vie, pas de changement de fenêtre forcé) + compresseur enfichable + export/restauration état/journal froid + audit de sortie à deux champs + Garde Fail-Closed minimale.

Cinq points d'entrée :

1. **Coquille de session multi-hôtes, indépendante du modèle** : toujours un `conversation_id` côté externe ; compresseur enfichable.
2. **État et ancres de relation exportables / migrables / restaurables** : state / journal froid exportables, vérifiables, importables, exercices de reprise possibles.
3. **Registre d'usage réel à deux champs** : `rawPromptTokens` / `sentPromptTokens` réconciliés avec l'`usage` du fournisseur, sans auto-déclaration, sans mélange de références.
4. **Carte d'état / journal froid / liaison modèle d'une seule session** : un contexte un appareil un modèle principal ; changer de modèle = passation explicite.
5. **Gouvernance de sortie minimale** : seulement Garde avant envoi, réservation de budget, ordre de cache, Fail-Closed (protège de nos propres bugs, ne prétend pas bloquer les contournements).

---

## 3. Règles de coexistence / exclusion (écrites dans le contrat)

- weave : **exclusif**, mélange avec tout plugin/proxy de compaction interdit.
- live-compact : **cède automatiquement** quand il détecte `penro-loop` / `billion-context` / `dsh-lcm` / `weave` en cours.
- Si GSA ne modifie que la charge utile au niveau de la sortie, il peut être vu comme un « proxy de compression » et déclencher le retrait. Donc :

1. le découpage de sortie de GSA **n'affecte que la vue d'envoi courante** (turn/run-ephemeral), ne réécrit jamais l'historique commité du segment `B` ;
2. le compresseur est **enfichable** : défaut de l'hôte, implémentation externe ou celle de GSA ; en coexistence GSA s'occupe de la coquille de session / budget / audit / récupération ;
3. si la coexistence est impossible sous un hôte, dire explicitement « choisir l'un des deux modes » (coquille GSA + compression par défaut de l'hôte / l'autre seulement), **ne pas prétendre à la compatibilité**.
