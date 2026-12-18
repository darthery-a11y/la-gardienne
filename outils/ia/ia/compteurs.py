"""Compteurs d'appels et pauses, dans une petite base SQLite (aucun contenu, seulement des nombres).

Plusieurs sessions s'en servent en même temps : mode WAL (lectures et écriture simultanées), attente de 30 s
si la base est prise, et réservation d'une place en une transaction exclusive (`reserver`), pour que deux
processus ne prennent jamais la dernière place du quota à la fois."""
import contextlib
import datetime as dt
import sqlite3
import time
from pathlib import Path
from zoneinfo import ZoneInfo


def jour_du_service(fuseau: str, maintenant: float | None = None) -> str:
    t = dt.datetime.fromtimestamp(maintenant or time.time(), ZoneInfo(fuseau or "UTC"))
    return t.date().isoformat()


def prochaine_remise(fuseau: str, maintenant: float | None = None) -> float:
    """Horodatage de la prochaine remise à zéro (minuit dans le fuseau du service)."""
    z = ZoneInfo(fuseau or "UTC")
    t = dt.datetime.fromtimestamp(maintenant or time.time(), z)
    demain = dt.datetime.combine(t.date() + dt.timedelta(days=1), dt.time(0, 0), z)
    return demain.timestamp()


class Compteurs:
    def __init__(self, chemin: Path | str):
        if str(chemin) != ":memory:":
            Path(chemin).parent.mkdir(parents=True, exist_ok=True)
        # isolation_level=None : chaque ordre est validé aussitôt ; les transactions sont ouvertes à la main.
        self.db = sqlite3.connect(str(chemin), timeout=30, isolation_level=None)
        self.db.execute("PRAGMA busy_timeout = 30000")
        if str(chemin) != ":memory:":
            self._mode_wal()
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS jour (modele TEXT, jour TEXT, n INTEGER, PRIMARY KEY (modele, jour));
            CREATE TABLE IF NOT EXISTS minute (modele TEXT, t REAL);
            CREATE TABLE IF NOT EXISTS pause (modele TEXT PRIMARY KEY, jusqua REAL, motif TEXT);
            """
        )

    def _mode_wal(self, delai: float = 30.0):
        """Passe la base en mode WAL. Ce changement de mode n'attend pas les autres processus
        (SQLite rend « database is locked » aussitôt) : on ne le tente que s'il est nécessaire,
        et on réessaie jusqu'au délai quand plusieurs appels démarrent ensemble."""
        fin = time.monotonic() + delai
        attente = 0.02
        while True:
            try:
                if self.db.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal":
                    return
                self.db.execute("PRAGMA journal_mode = WAL")
                return
            except sqlite3.OperationalError as e:
                if "locked" not in str(e) and "busy" not in str(e):
                    raise
                if time.monotonic() >= fin:
                    raise
                time.sleep(attente)
                attente = min(attente * 2, 0.5)

    @contextlib.contextmanager
    def _transaction(self):
        """Transaction exclusive en écriture (BEGIN IMMEDIATE) : les autres processus attendent leur tour."""
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    def compte_jour(self, modele: str, jour: str) -> int:
        r = self.db.execute("SELECT n FROM jour WHERE modele=? AND jour=?", (modele, jour)).fetchone()
        return r[0] if r else 0

    def compte_minute(self, modele: str, maintenant: float | None = None) -> int:
        t = maintenant or time.time()
        self.db.execute("DELETE FROM minute WHERE t < ?", (t - 3600,))
        return self.db.execute("SELECT COUNT(*) FROM minute WHERE modele=? AND t >= ?", (modele, t - 60)).fetchone()[0]

    def attente_minute(self, modele: str, maintenant: float | None = None) -> float:
        """Secondes avant qu'une place se libère dans la fenêtre d'une minute."""
        t = maintenant or time.time()
        r = self.db.execute("SELECT MIN(t) FROM minute WHERE modele=? AND t >= ?", (modele, t - 60)).fetchone()
        return max(0.0, (r[0] + 60 - t)) if r and r[0] else 0.0

    def _noter(self, modele, jour, t):
        self.db.execute(
            "INSERT INTO jour VALUES (?,?,1) ON CONFLICT(modele, jour) DO UPDATE SET n = n + 1", (modele, jour)
        )
        self.db.execute("INSERT INTO minute VALUES (?,?)", (modele, t))

    def noter_appel(self, modele: str, jour: str, maintenant: float | None = None):
        """Compte un appel sans vérifier les limites (reprise après erreur serveur)."""
        with self._transaction():
            self._noter(modele, jour, maintenant or time.time())

    def reserver(self, modele: str, jour: str, par_jour: int = 0, par_minute: int = 0,
                 maintenant: float | None = None) -> str | None:
        """Vérifie les limites et compte l'appel dans la même transaction exclusive.
        Rend None si la place est prise, sinon « jour » ou « minute » (limite atteinte, rien n'est compté)."""
        t = maintenant or time.time()
        with self._transaction():
            if par_jour and self.compte_jour(modele, jour) >= par_jour:
                return "jour"
            if par_minute and self.compte_minute(modele, t) >= par_minute:
                return "minute"
            self._noter(modele, jour, t)
        return None

    def mettre_en_pause(self, modele: str, jusqua: float, motif: str):
        self.db.execute("INSERT OR REPLACE INTO pause VALUES (?,?,?)", (modele, jusqua, motif))

    def pause(self, modele: str, maintenant: float | None = None) -> float | None:
        r = self.db.execute("SELECT jusqua FROM pause WHERE modele=?", (modele,)).fetchone()
        if r and r[0] > (maintenant or time.time()):
            return r[0]
        return None
