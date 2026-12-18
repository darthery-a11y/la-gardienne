# Origine des règles

Toutes les règles livrées dans ce dépôt portent la mention **« d'origine »**. Cette mention figure dans le `suivi.md` de chaque module (`comportement-general/suivi.md`, `clearprob/suivi.md`) ; pour le fichier commun et les blocs, dans `commun/suivi.md`.

## Ce que « d'origine » veut dire
- Ce sont les règles de déploiement d'une gardienne vierge : le point de départ, pas une vérité établie chez vous.
- Elles sont issues d'un usage réel, mais leur histoire (dates, incidents, validations) n'est pas publiée : elle était personnelle.
- Elles sont à contrôler au fil de l'usage : observations (`observations.md`), relevé (`releve_observations.py`), et, pour le global, jeu de questions (`tests-comportement/`).
- Une règle d'origine qui gêne ou ne sert jamais chez vous peut être reformulée ou retirée selon `PROTOCOLE.md` (« Changer une règle »). Son origine étant « d'origine » et non un incident écrit, demandez-vous d'abord quel risque elle couvrait.

## Règle ajoutée ou modifiée ensuite
Elle reçoit sa propre origine, en une ligne, dans le `suivi.md` de son module : date, ce qui l'a fait naître (incident, demande, mesure), décision. Format : voir l'en-tête de chaque `suivi.md`.

## Valeurs mesurées
Même principe pour les valeurs chiffrées : le coefficient k de la formule d'estimation (1,5 pour tout modèle, partie Estimation de `comportement-general/regles-a-la-demande.md` et `K_MODELE` d'`estimer.py`) et les autres nombres de cette partie (coût de rechargement d'une session neuve, coût d'une question de test, seuil de 150 000 tokens) sont des **valeurs d'origine** : des choix de départ, pas vos mesures. La gardienne recalcule k à partir des lignes de `estimations.md` (méthode en tête de ce fichier, `recalcul_k.py`), puis le propose à l'utilisateur ; dès 5 mesures d'un type de tâche, `estimer.py` utilise le k de ce type.

## Parties expérimentales
La méthode d'estimation (partie Estimation, `estimer.py`, `estimations.md`, `couts-en-cours.md`, `recalcul_k.py`) est marquée « expérimental » : elle changeait encore dans la gardienne d'origine. Le réel est mesuré par `mesurer.py`, qui ne lit que les compteurs de tokens des historiques de sessions (jamais le texte) et que `verifier_mesurer.py` contrôle chaque jour (README, « Estimation des coûts ») ; le calcul à la main reste le secours (méthode en tête d'`estimations.md`).

## Ce qui n'est pas une règle
L'accueil (`accueil/`), l'installateur et l'outil `ia` (`outils/ia/`) sont des outils, écrits pour ce dépôt et testés (`README.md`, « Tests ») ; ils ne portent pas la mention « d'origine ». L'outil `ia` est facultatif (atelier), et ses commandes `contredire` et `lire-page` sont expérimentales. Les étapes d'inscription aux IA gratuites (`accueil/comptes.toml`) sont des hypothèses à relire sur les pages réelles, qui changent.

## Règles liées à des outils précis
Les parties marquées « exemple facultatif » (Context7, Installation, outils réservés) visent des outils ou un poste que vous n'avez peut-être pas. Gardez-les si vous avez ces outils, adaptez-les aux vôtres ou retirez-les.
