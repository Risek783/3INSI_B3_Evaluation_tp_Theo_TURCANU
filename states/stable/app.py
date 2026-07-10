"""Etat stable vivant, ouvert au changement.

Volume inchangé. Joignables : hypertrophie, atrophie.
C'est l'état de départ de la bactérie (volume 1 m3).
"""
from common import serve

STATE_NAME = "stable"
REACHABLE = ["hypertrophie", "atrophie"]


def transition(volume, last_ts, now):
    # L'état stable ne modifie pas le volume et ne touche pas au chrono.
    return volume, last_ts


if __name__ == "__main__":
    serve(STATE_NAME, REACHABLE, transition)
