"""Aiguilleur `ia` : envoie une tâche vers une IA gratuite, avec bascule, nettoyeur et journal sans contenu."""

# Codes de sortie
OK = 0
ERREUR = 1            # erreur inattendue
USAGE = 2             # commande mal formée
CLASSE_REFUSEE = 3    # classe C, ou classe B alors que le verrou est fermé
AUCUN_SERVICE = 4     # plus aucun service disponible : Claude fait la tâche lui-même
ENVOI_BLOQUE = 5      # le nettoyeur a trouvé un reste après la seconde passe : rien n'est parti
ENTREE_INVALIDE = 6   # fichier absent, illisible ou trop gros


class ErreurIA(Exception):
    code = ERREUR


class RefusClasse(ErreurIA):
    code = CLASSE_REFUSEE


class AucunService(ErreurIA):
    code = AUCUN_SERVICE

    def __init__(self, message="", trajets=None):
        super().__init__(message)
        self.trajets = list(trajets or [])   # ce qui a été écarté ou tenté : motifs gardés au journal


class EnvoiBloque(ErreurIA):
    code = ENVOI_BLOQUE


class EntreeInvalide(ErreurIA):
    code = ENTREE_INVALIDE


# Erreurs renvoyées par un service, utilisées par le routage
class Quota(Exception):
    """Refus pour quota (429). attente : secondes indiquées par le service, ou None."""

    def __init__(self, message="", attente=None):
        super().__init__(message)
        self.attente = attente


class ErreurServeur(Exception):
    """Erreur 5xx ou coupure réseau : une reprise, puis bascule."""


class DelaiDepasse(ErreurServeur):
    """Appel sans réponse complète dans le délai maximum : bascule directe, sans reprise."""


class ErreurRequete(Exception):
    """Erreur 4xx autre que 429 (modèle absent, requête refusée) : bascule directe."""
