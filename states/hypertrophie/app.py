"""Etat hypertrophie : +10% du volume toutes les 10 secondes.

Depuis hypertrophie, on ne peut aller que vers stable.
"""
from common import serve, STEP_SECONDS

STATE_NAME = "hypertrophie"
REACHABLE = ["stable"]


def transition(volume, last_ts, now):
    # Premiere entree dans l'etat : on arme le chronometre sans grossir.
    if last_ts <= 0:
        return volume, now
    # Le +10% n'est applique que si 10s se sont ecoulees.
    if now - last_ts >= STEP_SECONDS:
        return volume * 1.10, now
    return volume, last_ts


if __name__ == "__main__":
    serve(STATE_NAME, REACHABLE, transition)
