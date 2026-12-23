import os
from Pose2Sim import Pose2Sim

print(f"Démarrage du pipeline Pose2Sim dans : {os.getcwd()}")

if not os.path.isfile("Config.toml"):
    raise FileNotFoundError(f"Config.toml introuvable dans {os.getcwd()}")

print("\n--- [1/6] Calibration des caméras ---")
# Pose2Sim.calibration()

print("\n--- [2/6] Détection de pose 2D ---")
Pose2Sim.poseEstimation()

print("\n--- [3/6] Synchronisation ---")
Pose2Sim.synchronization()

print("\n--- [4/6] Association & Triangulation ---")
# Pose2Sim.personAssociation()
# Pose2Sim.triangulation()

print("\n--- [5/6] Augmentation des marqueurs ---")
# Pose2Sim.markerAugmentation()

print("\n--- [6/6] Cinématique inverse ---")
# Pose2Sim.kinematics()