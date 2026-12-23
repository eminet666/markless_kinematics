# Fiche Mémo Pose2Sim : De l'installation au squelette 3D

## 1. Installation rapide (Windows 11 / Python 3.11)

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

## 2. Préparation et initialisation du projet (`pose2sim_studio.py`)

1. Lancez `python pose2sim_studio.py`.
2. Renseignez le dossier parent, le nom du projet (ex. `DEMO`), le nombre de caméras, la taille d'une case du damier fourni (`50.0` mm), le suivi multi-personnes et le mode RTMPose (`Précis` recommandé).
   * *Option test :* Cochez **« Injecter une calibration de test »** si vous souhaitez tester la 3D avant d'avoir filmé votre mire.
3. Cliquez sur **« Générer le projet »** pour créer automatiquement `Config.toml` et l'arborescence suivante :

```text
DEMO/
├── Config.toml
├── calibration/
│   ├── intrinsics/   # cam01/, cam02/, cam03/...
│   └── extrinsics/   # cam01/, cam02/, cam03/...
└── videos/           # cam01.mp4, cam02.mp4, cam03.mp4...
```

## 3. Capture multi-caméras avec OBS Studio (`Record Mode : Recording`)

### Configuration initiale (à faire une seule fois)

1. **Matériel & Verrouillage caméra** : Branchez les webcams sur des **contrôleurs USB distincts** (ports arrière carte mère, façade, USB-C). Dans OBS, ajoutez chaque webcam (`Périphérique de capture vidéo` à `30` ou `60 FPS` fixes), puis cliquez sur **Configurer la vidéo** :
   * *Contrôle de la caméra* : Décochez **Auto** sur **Exposition** (ex. `-6`) et verrouillez **Concentration** (focus fixe).
   * *Amp proc vidéo* : Décochez **Auto** sur **Balance des blancs** (ex. `4600` K), laissez les réglages neutres et fixez **Fréquence du courant** sur **`50 Hz`**.
2. **Filtre `Source Record` sur chaque source caméra** (**Clic droit** $\rightarrow$ **Filtres** $\rightarrow$ **`+`** $\rightarrow$ **Source Record**) :
   * **Record Mode** : `Recording` *(l'enregistrement de chaque caméra démarre et s'arrête en même temps que le bouton « Démarrer l'enregistrement » d'OBS)*
   * **Path** : Dossier cible (`videos/` ou `calibration/extrinsics/camXX/`)
   * **Filename Formatting** : `cam01` *(unique par source : `cam02`, `cam03`...)*
   * **Format** : `mp4`
   * **Video Encoder** : `Hardware (NVENC, H.264)` (pré-réglage `P1` ou `P3`, `Passe unique`)
3. **Astuce anti-doublon (ne pas enregistrer la mosaïque principale)** : Dans **Fichier > Paramètres > Sortie > Enregistrement**, réglez l'encodeur principal sur `x264` (`ultrafast`) avec une résolution minimale ou un chemin temporaire, car les vrais flux HD séparés sont enregistrés par `Source Record` dès que vous cliquez sur **Démarrer l'enregistrement** dans OBS.

### Protocole de tournage

1. **Intrinsèques (1 caméra à la fois)** : Filmez le damier en mouvement sous tous les angles (centre, bords, inclinaisons) pendant 15–20 s devant chaque caméra. Placez chaque vidéo dans `calibration/intrinsics/camXX/`.
2. **Extrinsèques (toutes les caméras ensemble)** : Posez le damier à plat au centre de la scène, visible par toutes les caméras, et enregistrez 3 s. **Ne bougez plus les caméras ensuite.** Placez chaque fichier dans `calibration/extrinsics/camXX/`.

## 4. Exécution du pipeline (`run_pipeline.py`)

Placez-vous impérativement dans le dossier du projet contenant `Config.toml` avant de lancer le script :

```powershell
cd DEMO
python ..\run_pipeline.py
```

*(Si vous utilisez la calibration de test sans mire, commentez `# Pose2Sim.calibration()` dans `run_pipeline.py` avant de lancer).*

### Contrôle qualité des sorties

* **Calibration (`calibration/Calib_board.toml`)** : Erreur de reprojection idéale **< 1.5 pixels**.
* **Synchronisation** : Ajustez visuellement le décalage d'images dans la fenêtre graphique si nécessaire.
* **Résultats finaux** :
  * `pose-3d/*.trc` : Trajectoires 3D métriques des marqueurs.
  * `kinematics/*.osim` et `*.mot` : Squelette mis à l'échelle et animation articulaire (erreur RMS attendue **< 2–3 cm**), visualisables dans **OpenSim 4.6** ou importables dans **Blender**.