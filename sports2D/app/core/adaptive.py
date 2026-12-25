"""Lissage adaptatif : fort à l'arrêt, léger dans les gestes. Entrées en pixels."""
import numpy as np
import pandas as pd

SLOW_HZ, FAST_HZ = 2, 6  # fréquences de coupure (entières : Pose2Sim les tronque)
STILL, MOVING = 40, 150  # vitesses en px/s pour une vidéo de 1080 px de haut


def wrap(butterworth, height=1080):
    """Remplace le Butterworth de Pose2Sim quand les réglages demandent le mode adaptatif."""
    scale = height / 1080

    def filtered(config_dict, frame_rate, col):
        settings = config_dict["filtering"]["butterworth"]

        def at(cutoff):
            changed = {**settings, "cut_off_frequency": cutoff}
            return butterworth({**config_dict, "filtering": {**config_dict["filtering"], "butterworth": changed}},
                               frame_rate, col)

        slow, fast = at(SLOW_HZ), at(FAST_HZ)
        speed = pd.Series(np.abs(np.gradient(slow.to_numpy(dtype=float))) * frame_rate, index=col.index)
        # Fenêtre glissante : la vitesse s'annule à chaque demi-tour d'un geste
        speed = speed.rolling(9, center=True, min_periods=1).max()
        weight = ((speed - STILL * scale) / ((MOVING - STILL) * scale)).clip(0, 1).fillna(1)
        return (1 - weight) * slow + weight * fast

    return filtered
