"""Clés : lues dans le Gestionnaire d'identifiants de Windows, jamais affichées.

Toute sortie de l'outil passe par `filtrer`, qui remplace chaque clé lue pendant l'exécution.
"""
SERVICE = "ia-gratuites"
_lues: set[str] = set()


def cle(nom: str) -> str:
    if not nom:
        return ""
    import keyring

    valeur = keyring.get_password(SERVICE, nom)
    if not valeur:
        raise RuntimeError(f"clé « {nom} » absente du Gestionnaire d'identifiants (service {SERVICE})")
    _lues.add(valeur)
    return valeur


def filtrer(texte) -> str:
    texte = str(texte)
    for v in _lues:
        if v and v in texte:
            texte = texte.replace(v, "[clé masquée]")
    return texte
