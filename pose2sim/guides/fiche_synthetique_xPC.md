# Fiche Mémo Pose2Sim : Dispositif Multi-PC (1 PC par caméra)

## 1. Installation rapide sur le PC de calcul (Windows 11 / Python 3.11)

Dans un terminal VSCode ouvert dans le dossier `pose2sim` de ton projet (sans accents dans le chemin) :

```powershell
# 1. Créer et activer l'environnement virtuel Python 3.11
py -3.11 -m venv .venv311
.\.venv311\Scripts\Activate.ps1

# 2. Installer les paquets (OpenCV 4.10, OpenSim 4.6, Pose2Sim + GPU)
python -m pip install --upgrade pip
python -m pip install pose2sim opensim opencv-python==4.10.0.84 opencv-contrib-python==4.10.0.84 onnxruntime-gpu

# 3. Vérifier l'installation
python -c "import cv2, opensim, Pose2Sim; print('OK -> CV2:', cv2.__version__, '| OpenSim:', opensim.GetVersion())"
```

*(Note : Seul le PC principal qui exécute les calculs a besoin de Python et Pose2Sim ; les autres PC n'ont besoin que d'OBS Studio).*

## 2. Préparation et initialisation du projet (`pose2sim_studio.py`)

Sur le PC de calcul :
1. Lancez `python pose2sim_studio.py`.
2. Renseignez le répertoire parent, le nom du projet (ex. `DEMO3`), le **nombre de webcams**, et sélectionnez **`1 PC / caméra`** dans *Répartition des postes* (cela règle automatiquement `approx_time_max_sync = 20.0` s et génère le mémo de rapatriement).
3. Choisissez le suivi multi-personnes, la taille sujet et la précision RTMPose (`Précis` recommandé).
4. Cliquez sur **« Générer le projet »** pour créer automatiquement `Config.toml` et l'arborescence suivante :

```text
DEMO3/
├── Config.toml
├── README_CAPTURE_MULTI_PC.txt
├── calibration/
│   ├── intrinsics/   # cam01/, cam02/, cam03/...
│   └── extrinsics/   # cam01/, cam02/, cam03/...
└── videos/           # cam01.mp4, cam02.mp4, cam03.mp4...
```

## 3. Capture vidéo sur chaque PC avec OBS Studio (natif)

### Configuration initiale sur chaque PC (à faire une seule fois)

1. **Matériel & Verrouillage caméra** : Branchez une seule webcam par PC. Dans OBS, ajoutez la source (`Périphérique de capture vidéo` avec la **même fréquence fixe** sur tous les PC : `30` ou `60 FPS`), puis cliquez sur **Configurer la vidéo** :
   * *Contrôle de la caméra* : Décochez **Auto** sur **Exposition** (ex. `-6`) et verrouillez **Concentration** (focus fixe).
   * *Amp proc vidéo* : Décochez **Auto** sur **Balance des blancs** (ex. `4600` K), laissez les réglages neutres et fixez **Fréquence du courant** sur **`50 Hz`**.
2. **Sortie d'enregistrement standard (sans plugin Source Record)** : Dans **Fichier > Paramètres > Sortie > Enregistrement**, réglez le format sur **`mp4`** et utilisez l'encodeur matériel (`NVENC, H.264` ou `QuickSync`) pour enregistrer directement en cliquant sur **Démarrer l'enregistrement**.

### Protocole de tournage et rapatriement

1. **Intrinsèques (sur chaque PC séparément)** : Filmez le damier A3 fourni en mouvement sous tous les angles (centre, bords, inclinaisons) pendant 15–20 s devant chaque caméra. Renommez les fichiers `cam01.mp4`, `cam02.mp4`, `cam03.mp4` et copiez-les sur le PC de calcul dans `calibration/intrinsics/camXX/`.
2. **Extrinsèques (les** $N$ **PC en chevauchement)** : Posez le damier A3 à plat au centre de la scène, visible par toutes les caméras. Lancez l'enregistrement sur chaque PC, attendez 3–5 s que tous tournent simultanément, puis coupez. **Ne bougez plus les caméras ensuite.** Copiez chaque vidéo renommée dans `calibration/extrinsics/camXX/`.
3. **Capture de l'action** : Démarrez l'enregistrement OBS sur chaque PC, demandez aux sujets d'effectuer un **saut vertical franc** dès le début de la prise (repère de synchronisation logicielle), puis jouez la scène. Copiez les fichiers renommés dans `videos/` (`cam01.mp4`, `cam02.mp4`, `cam03.mp4`...).

## 4. Exécution du pipeline (`run_pipeline.py`)

Sur le PC de calcul, placez-vous impérativement dans le dossier du projet contenant `Config.toml` avant de lancer le script :

```powershell
cd DEMO3
python ..\run_pipeline.py
```

*(Si vous utilisez la calibration de test sans mire, commentez `# Pose2Sim.calibration()` dans `run_pipeline.py` avant de lancer).*

### Contrôle qualité des sorties

* **Calibration (`calibration/Calib_board.toml`)** : Erreur de reprojection idéale **< 1.5 pixels**.
* **Synchronisation** : Ajustez visuellement le décalage d'images dans la fenêtre graphique si nécessaire (fenêtre de recherche élargie à `20.0` s).
* **Résultats finaux** :
  * `pose-3d/*.trc` : Trajectoires 3D métriques des marqueurs.
  * `kinematics/*.osim` et `*.mot` : Squelette mis à l'échelle et animation articulaire (erreur RMS attendue **< 2–3 cm**), visualisables dans **OpenSim 4.6** ou importables dans **Blender**.