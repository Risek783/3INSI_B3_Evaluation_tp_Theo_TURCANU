"""Etat atrophie : -5% du volume toutes les 10 secondes.

Depuis atrophie, on peut repasser en stable, ou aller en impasse
si le volume est <= 0 (interprété via le seuil de viabilité).
La transition vers impasse est arbitrée par le frontend ; ici on se
contente d'appliquer le -5% et de plancher a 0 sous le seuil.
"""
from common import serve, STEP_SECONDS, VIABILITY_THRESHOLD

STATE_NAME = "atrophie"
REACHABLE = ["stable", "impasse"]


def transition(volume, last_ts, now):
    if last_ts <= 0:
        return volume, now
    if now - last_ts >= STEP_SECONDS:
        new_volume = volume * 0.95
        # Sous le seuil de viabilité, la bactérie est considérée à 0.
        if new_volume <= VIABILITY_THRESHOLD:
            new_volume = 0.0
        return new_volume, now
    return volume, last_ts


if __name__ == "__main__":
    serve(STATE_NAME, REACHABLE, transition)
