"""Choix du service : filtrer, écarter, appeler, basculer."""
import time
from dataclasses import dataclass, field

from . import AucunService, DelaiDepasse, ErreurRequete, ErreurServeur, Quota
from .compteurs import Compteurs, jour_du_service, prochaine_remise
from .reglages import Reglages

PAUSE_COURTE_MAX = 120  # un 429 qui annonce moins de 2 min est une limite par minute, pas un quota du jour


@dataclass
class Trajet:
    """Ce qui s'est passé pendant le choix : sert au journal."""
    ecartes: list = field(default_factory=list)   # (modèle, motif) sans appel
    bascules: list = field(default_factory=list)  # (modèle, motif) appel tenté puis abandonné
    modele: str = ""


def candidats(reg: Reglages, ordre, classe, capacite="texte", tokens=0, octets=0, trajet=None):
    """Étape 1 : classe, capacité, taille."""
    garde = []
    for nom in ordre:
        m = reg.modeles.get(nom)
        motif = None
        if m is None:
            motif = "retiré" if nom in reg.retires else "absent des réglages"
        elif not reg.admet(nom, classe):
            motif = f"classe {classe} non admise"
        elif capacite not in m.get("capacites", []):
            motif = f"pas de capacité {capacite}"
        elif tokens and m.get("tokens_minute") and tokens > m["tokens_minute"]:
            motif = "entrée trop longue pour la limite par minute"
        elif tokens and m.get("contexte") and tokens > 0.9 * m["contexte"]:
            motif = "entrée trop longue pour le contexte"
        elif octets and m.get("taille_max_mo") and octets > m["taille_max_mo"] * 1_000_000:
            motif = "fichier trop gros pour ce service"
        if motif:
            if trajet is not None:
                trajet.ecartes.append((nom, motif))
        else:
            garde.append(nom)
    return garde


def executer(reg: Reglages, cpt: Compteurs, ordre, classe, appel, *, capacite="texte", tokens=0, octets=0,
             attendre_minute=False, horloge=time.time, dormir=time.sleep, trajet: Trajet | None = None):
    """Appelle `appel(modele_cfg)` sur le premier service disponible. Rend (résultat, trajet)."""
    trajet = trajet or Trajet()
    for nom in candidats(reg, ordre, classe, capacite, tokens, octets, trajet):
        m = reg.modele(nom)
        fuseau = m["f"].get("remise_a_zero", "UTC")
        maintenant = horloge()
        # Étape 2 : pauses et compteurs locaux
        if cpt.pause(nom, maintenant):
            trajet.ecartes.append((nom, "en pause (quota)"))
            continue
        # Vérification et décompte en une seule transaction : deux sessions ne prennent pas la même dernière place.
        par_jour, par_minute = m.get("par_jour") or 0, m.get("par_minute") or 0
        refus = cpt.reserver(nom, jour_du_service(fuseau, maintenant), par_jour, par_minute, maintenant)
        if refus == "minute" and attendre_minute:
            for _ in range(3):   # d'autres sessions peuvent reprendre la place libérée : quelques essais
                attente = cpt.attente_minute(nom, horloge())
                if attente > 65:
                    break
                dormir(attente + 0.5)
                t = horloge()
                refus = cpt.reserver(nom, jour_du_service(fuseau, t), par_jour, par_minute, t)
                if refus != "minute":
                    break
        if refus == "jour":
            trajet.ecartes.append((nom, "quota du jour atteint (compteur local)"))
            continue
        if refus == "minute":
            trajet.ecartes.append((nom, "limite par minute atteinte"))
            continue
        # Étape 3 : appel, une reprise sur erreur serveur (la reprise est comptée, sans nouvelle vérification)
        for essai in (1, 2):
            if essai == 2:
                cpt.noter_appel(nom, jour_du_service(fuseau, horloge()), horloge())
            try:
                resultat = appel(m)
                trajet.modele = nom
                return resultat, trajet
            except Quota as e:
                if e.attente is not None:
                    # délai annoncé par le service (Groq : quota glissant, une demande rendue toutes les ~15 min)
                    motif = "429 (limite courte)" if e.attente <= PAUSE_COURTE_MAX else "429 (délai annoncé)"
                    jusqua = horloge() + e.attente
                else:
                    jusqua, motif = prochaine_remise(fuseau, horloge()), "429 (quota du jour)"
                cpt.mettre_en_pause(nom, jusqua, motif)
                trajet.bascules.append((nom, motif))
                break
            except DelaiDepasse as e:   # pas de reprise : elle doublerait l'attente
                trajet.bascules.append((nom, str(e)[:120]))
                break
            except ErreurServeur as e:
                if essai == 1:
                    dormir(2)
                    continue
                trajet.bascules.append((nom, f"erreur serveur : {str(e)[:120]}"))
            except ErreurRequete as e:
                trajet.bascules.append((nom, f"requête refusée : {str(e)[:160]}"))
                break
    raise AucunService(_resume(trajet), [trajet])


def _resume(trajet: Trajet) -> str:
    lignes = ["plus aucun service disponible ; à faire par Claude."]
    for nom, motif in trajet.ecartes + trajet.bascules:
        lignes.append(f"  {nom} : {motif}")
    return "\n".join(lignes)
