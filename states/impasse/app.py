"""Etat stable dans une impasse : sans perspective d'évolution.

Volume inchangé, aucun état joignable (état terminal).
"""
from common import serve

STATE_NAME = "impasse"
REACHABLE = []  # état terminal


def transition(volume, last_ts, now):
    return volume, last_ts


if __name__ == "__main__":
    serve(STATE_NAME, REACHABLE, transition)
