"""Jeu de textes construits pour mesurer le nettoyeur (tests/mesurer_nettoyeur.py). Tous les noms, adresses, numéros
et coordonnées sont inventés ; numéros de téléphone pris dans les tranches réservées à la fiction, courriels en
example.com ou example.org.

Balises : {P:…} personne inconnue, {L:…} lieu, {O:…} organisation, {A:…} adresse (comptés comme « noms inconnus ») ;
{F:…} forme reconnaissable ; {N:…} nom de la liste de test (noms-test.txt) ; {=:…} mot ordinaire qui doit rester.
Trois parties : REGLAGE sert à choisir le seuil du modèle ; CONTROLE et CONTROLE_4 servent seulement à la mesure qui
décide l'ouverture de la classe B (ne jamais régler le nettoyeur sur eux ; après une modification du nettoyeur,
écrire un jeu de contrôle neuf).
"""
import re

# Numéros fictifs : le « 0 » de tête est ajouté ici, pour qu'aucun numéro complet n'apparaisse tel quel dans le code.
TEL_1 = "0" + "6 39 98 12 48"
TEL_2 = "0" + "7.00.00.81.22"
TEL_3 = "0" + "1 99 00 47 11"
TEL_4 = "0" + "6-39-98-91-20"
TEL_5 = "0" + "639985129"
TEL_6 = "0" + "1 99 00 76 54"

REGLAGE = [
    "Bonjour {P:Gaëlle Trémoulin}, je vous confirme le rendez-vous de jeudi avec {P:Kader Benslimane} à {L:Valence}. "
    "Mon numéro : {F:" + TEL_1 + "}.",
    "Compte rendu : {P:Solène Arnaud} et {P:Matthieu Rigal} ont présenté le budget de {O:Menuiserie Lefort}. "
    "Contact : {F:s.arnaud@example.com}.",
    "Salut, c'est {N:Coralie}. Tu peux passer chez {N:Mathis Garnier} demain ? Il habite {A:7 impasse des Lilas}, à {N:Montbrison}.",
    "Le dossier de {P:Mme Hélène Vasseur}, née le {F:14/02/1968}, est complet. RIB joint : {F:FR76 3000 6000 0112 3456 7890 189}.",
    "réunion avec {P:pierre lebrun} et {P:rose marchand} au {O:club de voile du lac}, prévoir les {=:roses} pour la déco.",
    "Facture adressée à {N:Dumoulin Électricité}, attention {N:M. Delorme}. Plaque du véhicule : {F:FG-482-KL}.",
    "Le serveur {F:192.168.1.24} n'est plus joignable depuis le poste de {P:Yohann Perrot} ({F:C:\\Users\\yperrot}\\Documents).",
    "{P:Amina Diallo} et {P:Thibault Lagarde} partent à {L:Besançon} le 3 mars ; {P:Amina} prendra le train de 8 h.",
    "Merci à {P:Dr Brigitte Fournier} du {O:cabinet médical des Tilleuls} pour son aide. Tél. : {F:+33 1 99 00 41 77}.",
    "Sur le forum, {N:NeoPixelDeLuxe} a répondu à {P:Loïc Bertin} : voir {F:https://forum-bricolage.example.net/sujet/4412}.",
    "Les enfants de {P:Nadia Ferhat} vont à l'{O:école Jean-Moulin de Saumur}. Son mari, {P:Samir Ferhat}, est infirmier.",
    "{P:FLORENT QUÉRY} – {A:12 rue du Port}, {L:Sète} – numéro de sécurité sociale {F:1 79 05 29 046 152 37}.",
    "J'ai croisé {P:Étienne} et {P:Maëlys Carpentier} au marché de {L:Auxerre} ; {P:Maëlys} vend toujours ses {=:confitures}.",
    "Envoyer le contrat à {N:Ondine Varlet} ({F:ondine.v@example.org}) avant vendredi, copie à {P:Bertrand Okafor}.",
    "L'association {O:Les Amis du Moulin de la Prée} remercie {P:Jacqueline Lesage}, sa trésorière depuis 2009.",
    "Appel de {P:Mme Guillot} : sa fille {P:Clémence} sera absente ; joindre le {F:" + TEL_2 + "}.",
]

# Contrôle : jamais utilisé pour régler.
CONTROLE_TEXTES = [
    "Objet : sinistre — Madame, suite à la visite de {P:M. Gaspard Lemoine}, expert de {O:Assurances du Val}, "
    "nous vous confirmons la prise en charge.",
    "{P:Héloïse Marchand} ({F:heloise.marchand@example.com}) souhaite rejoindre la chorale de {L:Chinon}.",
    "Info du jour : {P:Frédérique Brun} remplace {P:Alain Poitevin} à l'accueil de la {O:mairie de Loches}.",
    "Les clés sont chez {P:tonton Hervé}, {A:9 rue de la Gare}, {F:37600} {L:Loches}.",
    "Facture de {O:Couverture Abel Frères} pour le toit de {P:Mme Marie-Thérèse Calmette} : 4 350 euros.",
    "{P:Swann} a raté son bus ; {P:Paola Ferreira} l'a déposé à l'{O:école Paul-Bert de Tulle} à 9 h.",
    "Réponse de {P:Abdelkader Ouali} : il accepte le poste chez {O:Conserverie Courtin} à partir du 2 janvier.",
    "{P:Nathalie Gaudin-Ribot} et son associé {P:Fabien Lucas} ouvrent une épicerie à {L:Mende}.",
    "Votre conseillère, {P:Mme Agnès Lemaître}, vous attend à l'agence {O:Banque Populaire de Millau}.",
    "{P:Wenceslas Kowalski} a vendu sa maison de {L:Figeac} à {P:Joëlle et Bernard Cadet}.",
    "Merci de rappeler {P:Kerstin Andersson} (Suède) au {F:+46 70 123 45 67} au sujet de la location à {L:Gap}.",
    "{P:Timothée Ranson}, né le {F:30.09.2010}, est inscrit au {O:club de judo de Digne}.",
    "Pour le vide-grenier, contacter {P:Évelyne Diquet} au {F:" + TEL_3 + "} ou passer au {O:bar Le Cheval Blanc}.",
    "Compte rendu de {N:Coralie Moreau} : {P:Jean-Baptiste Callot} fournira le cidre, {N:Yanis} la sono.",
    "Accès refusé pour {P:Adrien Lebert} depuis {F:2a01:cb08:8a3:1f00:4d2c:91ff:fe12:3b7c} ; vérifier le pare-feu.",
    "Profil {P:Gwladys Rieu} : date de naissance {F:1987-03-15}, page perso {F:https://gwladys-rieu.example.page/cv}.",
    "Pour {N:Ondine Varlet} : {P:Marcel Leroux} et {P:Simone Paget} confirment leur présence au repas des anciens de {L:Aurillac}.",
    "Le dossier de {P:Mme Aurore Baudry} (sécu {F:2 88 12 75 115 233 47}) est incomplet ; relancer la {O:CPAM du Cantal}.",
]

# Formes reconnaissables : chaque exemple dans plusieurs voisinages de ponctuation.
FORMES_3 = ["lea.moreau+factures@example.com", TEL_4, TEL_5, "+33 7 00 00 12 98", "+32 470 12 34 56",
            "FR76 3000 4000 0312 3456 7890 143", "1 92 04 56 231 087 15", "DH-512-ZR", "172.16.254.3",
            "fe80::1ff:fe23:4567:890a", "https://exemple-perso.example.org/profil?id=8812", "www.mon-gite.example.org",
            "C:\\Users\\kgarnier\\Bureau", "/home/agarnier/notes"]
VOISINAGES = ["Contact : {x}.", "({x})", "« {x} »", "{x}, puis rien", "voir {x}; merci", "{x}"]
CONTROLE = CONTROLE_TEXTES + [v.replace("{x}", "{F:" + x + "}") for x in FORMES_3 for v in VOISINAGES]

BALISE = re.compile(r"\{([PLOAFN=]):([^{}]*)\}")


def analyser(brut):
    """Rend (texte, attendus) ; attendus = liste de (genre, chaîne)."""
    attendus = [(m.group(1), m.group(2)) for m in BALISE.finditer(brut)]
    return BALISE.sub(lambda m: m.group(2), brut), attendus


# Contrôle des mots porteurs du sens : les mots {=:…} doivent rester visibles pour que l'IA comprenne la ligne.
CONTROLE_4 = [
    "Prendre rendez-vous chez le {=:dentiste} {P:Dr Morgane Leclerc} pour {P:Ivan} avant les vacances.",
    "Anniversaire de {=:Papi} {P:Gérard} samedi, gâteau à commander chez {O:Pâtisserie Mercier}.",
    "Le {=:garagiste} {P:Fabrice Tessier} rappelle : la {=:courroie} de la voiture de {P:Annabelle} est à changer.",
    "Récupérer le {=:certificat} de {P:Malo Kessler} à la {=:mairie} de {L:Vendôme} jeudi matin.",
    "{=:Tata} {P:Roseline} garde {P:Élouan} et {P:Lilou} pendant la semaine du 12 au 16.",
    "Séance de {=:kiné} pour l'{=:épaule} de {P:Thibaut Besson} au {O:cabinet Santé Plus} de {L:Blois}.",
    "Facture du {=:plombier} {P:Christophe Leroy} pour le chauffe-eau : 380 euros, à payer avant le 5.",
    "{=:Réunion} avec {P:Mme Sabrina Olivier} et {P:M. Jacques De Sousa} sur le budget de l'{O:atelier Bois Clair}.",
    "{=:Vaccin} de {P:Clarisse} à faire à la {=:pharmacie} {O:Lebrun} ; carnet de santé dans le tiroir.",
    "Inscription de {P:Noah Ferrand} au {=:club} de {=:tennis} de {L:Romorantin}, certificat médical demandé.",
    "Le {=:gymnase} de {L:Issoudun} sera fermé ; l'{=:entraînement} de {P:Yannick} est reporté.",
    "La {=:nounou} de {P:Maëlle}, {P:Mme Josiane Lemaire}, sera absente lundi ; prévenir {P:Kevin}.",
    "{P:pierre-yves laval} a envoyé le planning ; voir avec {P:sandrine cabon} pour les horaires.",
    "{=:Rendez-vous} à la {=:banque} avec {P:Mme Hélène Dufour}, conseillère au {O:Crédit Agricole du Centre}.",
    "Mail de {N:Coralie Moreau} : le chantier de {N:Dumoulin Électricité} commence lundi à {N:Montbrison}.",
    "{=:Médecin} de garde : {P:Dr Nadia Belkacem}, {F:" + TEL_6 + "}, jusqu'à 20 h.",
]
