# Carte mentale de la mémoire GSA (section « GSA Memory » de la page détail du plugin)

> But : mettre sur la page détail du plugin une section **GSA Memory** en lecture seule, montrant par une carte mentale la structure en couches de la mémoire actuelle du GSA principal ;
> un GSA temporaire **hérite en lecture seule** de cet instantané au démarrage, ses écritures vont dans son propre répertoire de run, rien n'est réécrit dans le GSA principal par défaut.
> Légende : ✅ = implémenté dans le harnais (`experiments/`) ; ◌ = conception, pas encore implémenté (voir `README.md` §9).
> Ce schéma est une **carte de structure mémoire**, pas une preuve d'effet ; les conclusions ne croient toujours que real50 et l'`usage` réel ultérieur.

## 1. Carte mentale

```mermaid
mindmap
  root((Mémoire du GSA principal<br/>instantané lecture seule))
    Carte d'état ✅
      Faits durs (ancre de preuve att://)
      Champs d'ancrage card_anchors
      Carte résidente canari
    Album ✅
      Lignes de table (résumé + pointeur blob)
      Chaud / froid / archive
      Partitions et index par catégorie
      Recherche par mots-clés (non sémantique)
    Journal froid ✅
      Texte brut par tour cold://
      Injection de rappel recall
    Coquille de session ✅
      prefix_hash / last_ab
      cap / limit / budget
    Audit ✅
      events.jsonl
      verify 11 contrôles
      cumul totals
    Nœuds et branches ◌
      Nœud lecture seule node_id
      Héritage lecture seule du GSA temporaire
      Pas de réécriture par défaut / sauvegarde seulement sur conservation explicite
```

## 2. Ce que lit chaque branche, et qui peut la modifier

| Branche | Où sont les données | GSA principal | GSA temporaire | Statut |
|---|---|---|---|---|
| Carte d'état | `state_card` / `card_anchors` dans `state.json` | lecture/écriture | lecture seule | ✅ |
| Album | `album` dans `state.json` + partitions `album/` | lecture/écriture | lecture seule | ✅ |
| Journal froid | `cold.jsonl` (pointeur `cold://`) | écriture | lecture seule | ✅ |
| Coquille de session | niveau supérieur de `state.json` : `turn_done` / `prefix_hash` / `last_ab` | lecture/écriture | copie indépendante | ✅ |
| Audit | `events.jsonl`, `cli verify` | ajout seul | lecture seule | ✅ |
| Nœuds / branches | `node_id` à l'étude (`README.md` §9.3) | ajout seul | bifurcation depuis un nœud | ◌ |

## 3. La section « GSA Memory » de la page détail du plugin (spécification de placement)

- **Position** : une carte séparée au-dessus du corps de la page détail du plugin, titre `GSA Memory`, badge en haut à droite `instantané lecture seule`.
- **Contenu de la carte (de haut en bas)** :
  1. En-tête d'instantané : `turn_done` / 8 premiers caractères de `prefix_hash` / heure de génération ; « instantané en direct » quand il n'y a pas de nœud, `node_id` quand il y en a.
  2. La carte mentale du §1 (rendu statique, branches repliables).
  3. Une ligne d'explication : un GSA temporaire hérite en lecture seule de cet instantané et ne réécrit pas dans la mémoire principale.
- **Rafraîchissement** : mis à jour quand le GSA principal marque un nœud (◌) ou exporte un instantané ; la page détail ne fait pas de polling.
- **Dégradation en cas d'échec** : si l'instantané est illisible, afficher « instantané mémoire indisponible » + chemin de diagnostic ; ne pas retomber sur un ancien instantané, ne pas afficher de données partielles.
- **Non fait** : pas d'édition ni de suppression de mémoire ici, pas de texte brut de conversation, pas de bouton « réécrire dans le GSA principal ».

## 4. Comment un GSA temporaire utilise cette partie

1. Ouvrir un GSA temporaire → lire l'instantané en lecture seule ici (carte d'état / album / index du journal froid).
2. Avec un nœud (◌), bifurquer depuis le nœud choisi : `card_snapshot + album_index_ref`.
3. Les écritures d'exécution vont dans un répertoire de run indépendant ; jeté en bloc à la fin, ou sauvegardé séparément seulement quand l'utilisateur choisit explicitement « conserver cette partie ».
4. En aucun cas fusionné automatiquement dans le GSA principal.

## 5. Source des données et exemple

- L'en-tête d'instantané vient du niveau supérieur de `state.json` : `turn_done`, `prefix_hash` (8 premiers caractères affichés), `state_card`, `card_anchors`, `album`, `totals`.
- L'index du journal froid vient des pointeurs `cold://` de `cold.jsonl` ; le texte brut **n'est pas** déplacé dans la page détail.
- Exemple (`experiments/runs/t1000`) : `turn_done=1000`, `prefix_hash=c3b9c361…`, carte d'état 14 lignes (dont 1 ligne de remplacement repliée et la ligne résidente canari).
- Page de visualisation : `docs/GSA_MEMORY_MINDMAP.fr.html` (bloc statique embarquable directement dans la page détail).
