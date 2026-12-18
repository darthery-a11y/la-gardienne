# Mode d'emploi de `ia`, l'outil vers les IA gratuites

`ia` envoie une tâche à une IA gratuite en ligne (Google Gemini, Cloudflare Workers AI, Groq), choisit le service selon les quotas, passe au suivant en cas de refus ou de panne, et ne rend que le résultat court. Les données personnelles (classe B) sont masquées sur le PC avant l'envoi, puis rétablies dans la réponse. La classe C n'est jamais envoyée. `ia convertir` travaille seul, sur le PC.

Dans ce mode d'emploi, `<ATELIER>` est le dossier de la section atelier, et `~` le dossier personnel. L'outil s'installe dans `<ATELIER>/aiguilleur/`.

## 1. Services et comptes

| Service | Sert à | Classes admises | Compte |
|---|---|---|---|
| Google AI Studio (Gemini, Gemma) | texte, audio, vidéo, voix, contrôle d'image | A ; B après lecture de sa politique de données | compte Google, clé d'API gratuite |
| Cloudflare Workers AI | texte, transcription, image (FLUX.1 schnell) | A ; B après lecture de sa politique de données | compte Cloudflare, identifiant de compte et jeton d'API |
| Groq | texte, transcription rapide | A seulement | compte Groq, clé d'API gratuite |

Création des comptes et saisie des clés : outil d'accueil du squelette (`python accueil/accueil.py comptes`, puis `accueil.py cle <service>` et `accueil.py tester <service>`), qui guide pas à pas.

Les clés et l'identifiant de compte ne sont **jamais dans un fichier** : ils sont dans le coffre d'identifiants du système (sous Windows, le Gestionnaire d'identifiants), service `ia-gratuites`, sous les noms `gemini`, `groq`, `cloudflare-jeton` et `cloudflare-compte`. Saisie à la main, sans affichage (remplacer `groq` par le nom voulu) :

```powershell
& "<ATELIER>/aiguilleur/.venv/Scripts/python.exe" -c "import keyring, getpass; keyring.set_password('ia-gratuites', 'groq', getpass.getpass('Valeur : '))"
```

## 2. Installation

Deux choix :

| Installation | Contenu | Taille sur le disque (environ) |
|---|---|---|
| Légère | classe A et `convertir` : `requirements.txt` | 0,4 Go |
| Complète | en plus, classe B (modèle de détection des noms) : PyTorch + `requirements-classe-b.txt` | 1,9 Go, plus 1,2 Go pour le modèle, téléchargé au premier usage de la classe B dans le cache de Hugging Face (`~/.cache/huggingface/hub`) |

Tailles relevées dossier par dossier sur un environnement complet existant ; une installation neuve peut varier un peu.

```powershell
cd "<ATELIER>/aiguilleur"
python -m venv .venv
# installation légère
.\.venv\Scripts\python -m pip install -r requirements.txt
# installation complète : en plus
.\.venv\Scripts\python -m pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python -m pip install -r requirements-classe-b.txt
```

- Python 3.10 ou plus récent ; versions testées avec Python 3.13.
- **PyTorch** : rester sur la version testée (2.7.1, version processeur). Une version plus récente peut être bloquée par le contrôle d'applications de Windows (Smart App Control : « Une stratégie de contrôle d'application a bloqué ce fichier ») ; la tester avant de monter.
- En installation légère, un appel en classe B est refusé (code 3, rien n'est envoyé) avec un message qui renvoie à l'installation complète.
- **ffmpeg** (facultatif) : nécessaire pour `transcrire` sur une vidéo ou un gros fichier, et pour `sous-titres` sur une vidéo. À installer à part et à mettre dans le chemin des commandes.
- **`yt-dlp`** (installé avec la base) : récupère une vidéo publique sans compte ni cookie, pour `regarder` ou `transcrire` un fichier local (procédure `procedures/video-savoir.md`).
- **Dossier privé** : `~/.ia-prive/` (réglage `dossier_prive`). Il contient le journal (`journal.jsonl`), les compteurs (`compteurs.sqlite`), la liste personnelle (`noms.txt`), le cache de `--liste` (`pieces.json`) et les résultats longs (`sorties/`).
- **Liste personnelle** : `~/.ia-prive/noms.txt`, une entrée par ligne au format `Nom | TYPE` (types : `PERSONNE`, `ORGANISATION`, `LIEU`, `PSEUDO`), par exemple `Jeanne Exemple | PERSONNE`. C'est à l'utilisateur de la remplir avec les noms qui doivent toujours être masqués ; seul le nettoyeur la lit, sur le PC.

## 3. Lancement

```powershell
& "<ATELIER>/aiguilleur/ia.cmd" etat
```

`ia.cmd` lance l'outil avec son environnement depuis n'importe quel dossier. Tant que son dossier n'est pas dans le chemin des commandes, il faut donner son chemin complet ; la décision de l'y ajouter revient à la gardienne. Hors Windows : `PYTHONPATH=<ATELIER>/aiguilleur <ATELIER>/aiguilleur/.venv/bin/python -m ia etat`.

## 4. Classes de données (obligatoire : `--classe`)

| Classe | Contenu | Ce que fait `ia` |
|---|---|---|
| A | Public : question générale, page web, vidéo publique | Envoi direct |
| B | Personnel mais masquable : noms, adresses, courriels, détails de projets | Masquage sur le PC, seconde vérification, envoi aux seuls services admis en B (politique de données lue depuis moins de 90 jours ; jamais Groq), puis rétablissement |
| C | Sensible : santé, représentation du personnel, messages de tiers, voix, visages, mots de passe | Toujours refusé |

En cas de doute entre A et B : B. Entre B et C : C. La classe d'un appel ne dépasse jamais celle de la section qui appelle (bloc `ia.md` de la gardienne).

## 5. Commandes

| Commande | Exemple | Classes | Résultat |
|---|---|---|---|
| `demander` | `ia demander --classe A --consigne "Explique…" [--entree f.txt \| --texte "…"] [--difficile]` | A, B | La réponse. `--difficile` : modèles plus forts (environ 20 appels par jour) |
| `contredire` (**expérimental**) | `ia contredire --classe B --entree plan.md [--consigne "…"]` | A, B | Objections de deux modèles de familles différentes ; celles communes aux deux en tête. Utilité en cours d'évaluation |
| `lire-page` (**expérimental**) | `ia lire-page --classe A --url https://… --question "…"` | A | La réponse, les citations retrouvées mot pour mot dans la page, la part de citations validées. Page d'erreur, de blocage ou vide : code 6, sans appel au modèle. Utilité en cours d'évaluation |
| `classer` | `ia classer --classe A --consigne "positif, negatif ou neutre" --entree lignes.txt [--lot 25]` | A, B | Un fichier `lignes.classe.tsv`, le taux de lignes classées, un échantillon de 7 % à contrôler (`lignes.classe.echantillon.tsv`) |
| `transcrire` | `ia transcrire --classe A --entree son.mp3 [--langue fr]` | A | Le chemin de la transcription horodatée (`son.transcription.txt`) et la durée |
| `regarder` | `ia regarder --classe A --entree video.mp4 --consigne "…" [--double]` | A | La description demandée. `--entree` accepte aussi un lien YouTube public. Au-delà de 14 Mo, la vidéo passe par l'API Files de Google, envoyée une fois, puis supprimée après usage, même en cas d'échec |
| `convertir` | `ia convertir --entree rapport.docx [--sortie rapport.md]` | toutes (facultatif) | Le texte du document (Word, PDF, Excel, PowerPoint, HTML), converti sur le PC. Rien ne part au réseau |
| `image` | `ia image --classe A --consigne "…" [--format 9:16\|16:9\|1:1\|4:5] [--agrandir] [--pas 1-8] --sortie i.png` | A | Un PNG au format demandé, produit par FLUX.1 schnell sur Cloudflare (`--agrandir` : 1080 × 1920, agrandi par calcul, sans détail ajouté). Consigne en anglais de préférence, 2 048 caractères au plus. Coût : 172,8 unités Cloudflare à 4 pas, 96 à 2 pas, sur 10 000 par jour communes à tous les modèles Cloudflare. Deux appels donnent deux images différentes |
| `image --controle` | `ia image --classe A --consigne "…" --controle [--essais 1-5] [--garder-essais] [--simple] [--liste] --sortie i.png` | A | Génère l'image, la fait inspecter (mains, texte, pièces manquantes ou en trop, physique impossible), la refait tant qu'un défaut grave reste (3 essais par défaut), garde la meilleure, avec `i.controle.json`. Par défaut, double contrôle par deux modèles ; `--simple` : un seul avis |
| `controle-image` | `ia controle-image --classe A --entree i.png --consigne "consigne d'origine" [--simple] [--liste]` | A | Verdict JSON d'une image existante : défauts (grave, moyen, mineur), résumé, modèles consultés |
| `voix` | `ia voix --classe A --texte "…" \| --entree f.txt [--voix Charon] [--style "calme"] --sortie v.wav` | A | Un WAV (24 kHz, mono) et sa durée, par Gemini TTS ; 4 modèles en bascule, environ 10 appels par jour chacun. `--liste` : voix disponibles |
| `sous-titres` | `ia sous-titres --classe A --entree voix.wav [--script texte.txt] [--mots 4] [--caracteres 24] [--duree 2.5] [--sortie st.srt]` | A | `.srt`, `.ass` (1080 × 1920) et `.mots.tsv` (heure de chaque mot). Avec `--script`, le texte vient du script et les heures de l'audio |
| `controle-voix` | `ia controle-voix --classe A --audio voix.wav --script texte.txt` | A | Les écarts entre la voix et son script, avec l'heure : mot différent, manquant ou ajouté |
| `etat` | `ia etat` | — | Appels du jour et quota par modèle, pauses en cours, état du verrou de la classe B |
| `bilan` | `ia bilan --depuis 30j` | — | Appels, réussites, bascules, durées et utilité, par tâche et par modèle |
| `noter` | `ia noter <id> utile` | — | Rien : la note (`utile`, `partiel` ou `inutile`) va au journal |

Options communes aux tâches :
- `--sortie fichier` : écrire le résultat dans ce fichier.
- `--modele nom` : imposer un modèle de `services.toml`, sans bascule (pour un essai). Un modèle retiré est refusé avec la raison du retrait.
- `--consigne-fichier c.txt` (UTF-8) remplace `--consigne` (ou `--question` pour `lire-page`) : obligatoire pour une consigne sur plusieurs lignes. `ia.cmd` coupe un argument au premier saut de ligne : l'appel est alors refusé (code 6, rien n'est envoyé).

Entrées : `--entree -` lit le texte au clavier ou par un tube. Un PDF ou un document Word est converti en texte avant l'envoi : seul le texte part, jamais le fichier ni ses données cachées.

Chaque réponse se termine par une ligne `— modèle ; id … ; bascule depuis modèle (motif)`. L'identifiant sert à `ia noter`. Un résultat de plus de 2 000 caractères est écrit dans `~/.ia-prive/sorties/<id>.txt`, et seul son chemin est affiché.

**`regarder --double`** : deux modèles vidéo différents (2 appels) ; leurs valeurs décisives sont comparées, unités et nombres en lettres ramenés à une écriture ; rendu « Concordantes » puis « À confirmer ». Seconde lecture impossible : tout « à confirmer ».

Procédures types : `procedures/video-savoir.md` (vidéo vers savoir), `procedures/lecture-web.md` (lecture web condensée).

## 6. Codes de sortie

| Code | Sens | Que faire |
|---|---|---|
| 0 | Réussi | — |
| 1 | Erreur inattendue, ou attente de plus de 15 min d'une place en classe B (voir 8) | Lire le message (les clés y sont toujours masquées) |
| 2 | Commande mal formée | Corriger la commande |
| 3 | Classe refusée : classe C, classe B pour une tâche réservée au public, classe B fermée ou non installée, plafond de la section dépassé | Faire la tâche soi-même (Claude) ou en local |
| 4 | Plus aucun service disponible (quotas épuisés, pannes) ; pour `classer`, aucune ligne classée | Faire la tâche soi-même. Le message et le journal (champ `refus`) donnent la raison pour chaque service |
| 5 | Envoi bloqué : la seconde passe du nettoyeur trouve encore un nom ou une forme reconnaissable ; rien n'est parti | Ajouter le nom à la liste personnelle, ou faire la tâche soi-même |
| 6 | Entrée invalide : fichier absent, illisible, vide ; pour `lire-page`, page d'erreur, bloquée ou vide | Corriger l'entrée ; pour une page bloquée, la lire autrement |

## 7. Réglages : `services.toml`

- `[general]` : `classe_B_ouverte` (verrou de la classe B), `sortie_max`, `dossier_prive` (`~` développé), `fraicheur_jours` (90), `seuil_detection` (0,3), `classe_B_simultanes` (3, voir 8).
- `[plafond]` : `actif` (contrôle du plafond par section), `sections_refusees` (sections qui n'envoient jamais rien).
- `[fournisseurs.x]` : adresse (`{compte}` y est remplacé à l'appel par la valeur du coffre nommée par `compte`), format d'appel (`openai` ou `gemini`), nom de la clé, fuseau de remise à zéro des quotas, classes admises, `politique_verifiee`.
- `[modeles."nom"]` : identifiant chez le service, famille, capacités (`texte`, `audio`, `video`, `image`, `voix`), contexte, quotas (`par_minute`, `par_jour`, `tokens_minute` ; 0 = non compté localement), `taille_max_mo`.
- `[retires]` : modèles retirés, avec la raison. Un nom retiré resté dans un ordre de tâche est écarté avec le motif « retiré ».
- `[taches]` : l'ordre de choix pour chaque tâche.

Ajouter un service au format OpenAI = une entrée `[fournisseurs]`, une entrée `[modeles]`, et son nom dans l'ordre d'une tâche. Un nom de modèle qui contient un point s'écrit entre guillemets. Les quotas des offres gratuites changent souvent : les relire dans chaque compte.

### État à la livraison
- `classe_B_ouverte = false` ; `politique_verifiee = ""` pour chaque service ; `[plafond] actif = false` et `sections_refusees = []`.
- Tant que ces réglages restent ainsi, seule la classe A est envoyée.

### Ouvrir la classe B (installation complète)
1. **Mesurer le nettoyeur** sur ce poste : `.\.venv\Scripts\python tests\mesurer_nettoyeur.py --jeu controle`, puis `--jeu controle4`. Seuils : formes et liste 100 %, noms inconnus 95 % au moins (`_seuils_atteints: true`). Le jeu de contrôle ne sert jamais à régler ; après toute modification de `ia/nettoyeur.py`, écrire un jeu de contrôle neuf et refaire la mesure.
2. **Lire la politique de données** de chaque service à admettre en classe B (conservation, entraînement sur les données, relecture humaine, selon le pays du compte). L'utilisateur la lit lui-même ; puis `politique_verifiee = "AAAA-MM-JJ"` (date de lecture) pour ce service. Un service dont la politique n'est pas lue reste fermé en B.
3. Seulement alors : `classe_B_ouverte = true`.

### Plafond par section
- Source unique : la ligne `Clients : section-a (A), Better Claude (B)` du bloc `<GARDIENNE>/modele/blocs/ia.md`, lue à chaque appel (aucune copie ici). Les emplacements de la racine des sections et de la gardienne sont lus dans `~/.la-gardienne/installation.json` (clés `racine`, `gardienne`), écrit par l'outil d'accueil ; la variable `LA_GARDIENNE_CONFIG` désigne un autre fichier (tests).
- `ia` prend le dossier d'où il est lancé et le rapproche d'une section `<racine>/<section>/` (sous-dossiers compris, casse ignorée).
- Allumé (`actif = true`), refus code 3 : classe au-delà du plafond ; section de `sections_refusees` ; dossier hors des sections clientes ; dossier temporaire ; fichier d'installation absent ; bloc absent ou ligne mal formée.
- Section dont le plafond est B : un appel déclaré A passe aussi par la seconde passe du nettoyeur, bloquante (code 5).
- Éteint (livraison) : rien n'est bloqué, le journal note ce que le contrôle aurait décidé (champ `plafond`). La gardienne l'allume après avoir rempli la ligne `Clients :` ; retour arrière : `actif = false`, puis prévenir la gardienne.
- Pour une section : lancer `ia` depuis son propre dossier.

### Échéances
- **Politiques de données** : à relire tous les 90 jours (`fraicheur_jours`) ; au-delà, la classe B se referme pour ce service jusqu'à la nouvelle date dans `politique_verifiee`.
- **Jeton Cloudflare** : il a une durée de validité choisie à sa création ; le renouveler avant la fin, puis le remplacer dans le coffre (`cloudflare-jeton`). Jeton expiré : Cloudflare refuse, `ia` bascule vers un autre service ou rend le code 4.
- **Quotas et modèles** : les offres gratuites changent ; un modèle disparu se retire dans `[retires]`.

## 8. Usage par plusieurs sessions

- **Classe B : 3 appels à la fois au plus** (`classe_B_simultanes`). Chaque appel en classe B charge le modèle de détection, soit environ 2,9 Go de mémoire. À baisser sur un poste qui a peu de mémoire.
- **File d'attente** : l'appel en classe B suivant attend qu'une place se libère, 15 min au plus ; au-delà, code 1, sans rien envoyer. Une place se libère aussi si le processus qui la tenait s'arrête brutalement. La classe A et `convertir` n'attendent pas.
- **Quotas** : les compteurs (`compteurs.sqlite`) sont partagés ; vérification et décompte en une seule opération.
- **Journal** : chaque ligne est écrite entière, sous verrou ; identifiants distincts même dans la même seconde.
- **Fichiers** : un résultat long ou un fichier de `classer` / `transcrire` sans `--sortie` va dans un fichier neuf, jamais écrasé. Avec `--sortie`, le fichier donné est remplacé : à chaque session son chemin.
- La table de correspondance du masquage (classe B) reste en mémoire, propre à chaque appel : jamais partagée ni écrite.

## 9. Journal

`~/.ia-prive/journal.jsonl`, une ligne par appel, **jamais de contenu** (ni texte envoyé, ni réponse, ni message d'erreur d'un service) : tâche, classe, modèle, durée, tailles, tokens, statut, code, nombre d'éléments masqués, fichiers envoyés et supprimés, plafond, et :
- `bascules` : pour chaque service tenté puis abandonné, « modèle : catégorie code » ;
- `refus` (code 4) : la même chose pour chaque service écarté ou refusé quand plus aucun ne répond.

`ia bilan` en fait la synthèse.

## 10. Limites connues

- **Masquage** : un nom commun en début de phrase (« Vaccin de … ») ou séparé du nom par un autre mot (« banque avec Mme … ») peut être masqué avec le nom ; l'IA voit alors moins de contexte. La protection des noms n'en est pas diminuée.
- **Services surchargés** : Google répond parfois 503 ; `ia` fait une reprise puis bascule. Avec `--modele`, pas de bascule : code 4.
- **Accents dans PowerShell** : `ia` écrit toujours en UTF-8. Dans cmd, affichage, tube et fichier sont justes ; dans PowerShell 5 et 7, le tube et la sortie d'erreur redirigée (et, dans PowerShell 5, le fichier) ont les accents cassés tant que la console n'est pas en UTF-8. Remède, côté appelant : `[Console]::OutputEncoding = [Text.UTF8Encoding]::new()` avant d'appeler `ia` ; relire un fichier en UTF-8.
- **`regarder --double`** : ne repère pas une contradiction à l'intérieur d'une même lecture, ni entre deux lectures qui nomment le même objet différemment (les valeurs ne sont alors pas rapprochées).
- **Quota de `regarder`** : modèles vidéo limités à environ 20 appels par jour.
- **`transcrire`** : sur un son sans parole, Whisper peut inventer un texte.
- **`sous-titres` et `controle-voix`** : classe A seulement (l'enregistrement d'une vraie voix est de classe C) ; essayés sur des voix de synthèse courtes. Sous-titres à relire avant publication.
- **Contrôle d'image** : aide partielle, pas une garantie : sur une image d'essai à 3 défauts, un modèle seul en trouvait 1, les deux réunis 2 ; des défauts mineurs peuvent être signalés à tort. Le second avis compte sur un quota d'environ 20 appels par jour ; épuisé, l'image n'a qu'un avis (champ `second_avis`). Regarder soi-même l'image avant publication.
- **`--liste`** (liste des pièces attendues avant l'analyse) : non retenue par défaut, car elle n'a pas trouvé plus de défauts et en a signalé davantage à tort.
- **`contredire` et `lire-page`** : expérimentaux, utilité en cours d'évaluation.

## 11. Tests

```powershell
cd "<ATELIER>/aiguilleur"
.\.venv\Scripts\python -m pytest -q -p no:cacheprovider
.\.venv\Scripts\python tests\mesurer_nettoyeur.py --jeu controle --detail
```

- `pytest` : tests sans appel réel (routage et bascules simulés, ligne de commande, nettoyeur, tâches, usage simultané par plusieurs processus sur un faux service local, `convertir`, vidéos, images et voix, sous-titres, contrôle d'image, pages d'erreur de `lire-page`, plafond, installation légère, réglages génériques). Le coffre d'identifiants n'est jamais lu (valeurs factices) et rien n'est écrit dans le vrai dossier privé. Les tests marqués `modele` chargent le modèle de détection (installation complète) ; les tests marqués `reel` (appel à un vrai service, quota consommé) ne sont jamais lancés par défaut.
- En installation légère, lancer `pytest -m "not modele and not reel"`.
- `mesurer_nettoyeur.py` : mesure du nettoyeur sur les textes inventés de `tests/jeu_nettoyeur.py` (`--jeu reglage`, `controle`, `controle4`).

## 12. Retirer l'outil

1. Supprimer le dossier `<ATELIER>/aiguilleur/` (code, réglages, environnement Python).
2. Supprimer le modèle de détection : `~/.cache/huggingface/hub/models--fastino--gliner2-privacy-filter-PII-multi` (environ 1,2 Go).
3. Supprimer `~/.ia-prive/` : journal, compteurs, résultats longs et liste personnelle. Garder d'abord la liste si elle doit resservir.
4. Facultatif : effacer les clés du coffre d'identifiants (service `ia-gratuites`), et vider le cache de pip (`pip cache purge`), qui garde les téléchargements de PyTorch.

Rien d'autre n'est modifié sur le PC : ni réglage, ni chemin des commandes, ni tâche planifiée.
