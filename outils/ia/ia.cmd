@echo off
rem Lance l'aiguilleur ia depuis n'importe quel dossier, avec son environnement Python separe.
rem Ligne de commande complete transmise a Python (IA_LIGNE_CMD) : cmd.exe coupe un argument au premier saut
rem de ligne ; Python refuse alors l'appel au lieu d'envoyer une consigne tronquee. Expansion retardee activee
rem seulement le temps de la copie, pour ne pas manger les ! des arguments.
setlocal EnableDelayedExpansion
set "IA_LIGNE_CMD=!CMDCMDLINE!"
setlocal DisableDelayedExpansion
set "PYTHONPATH=%~dp0"
rem Modele de detection deja sur le disque : aucun appel reseau (doit etre fixe avant le demarrage de Python)
set "HF_HUB_OFFLINE=1"
"%~dp0.venv\Scripts\python.exe" -m ia %*
exit /b %ERRORLEVEL%
