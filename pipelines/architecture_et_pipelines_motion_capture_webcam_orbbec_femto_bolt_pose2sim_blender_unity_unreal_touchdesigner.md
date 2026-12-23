# Architecture & Pipelines de Capture de Mouvement (Webcam & Orbbec Femto Bolt)

Ce guide synthétise l'ensemble des pipelines permettant de passer de la capture vidéo ou RGB-D (**Webcam**, **Orbbec Femto Bolt**, en simple ou multi-caméras) jusqu'à l'animation 3D et le temps réel dans **Blender**, **Unity**, **Unreal Engine** et **TouchDesigner**.

> **Astuce VS Code :** Appuie sur `Ctrl + Shift + V` (avec l'extension *Markdown Preview Mermaid Support* installée) pour afficher les schémas interactifs ci-dessous.

---

## 1. Diagramme global des pipelines (Capture → Traitement → Moteurs 3D)

```mermaid
flowchart LR
    %% ================= 1. SOURCES MATERIELLES =================
    subgraph S["1. CAPTURE MATÉRIELLE & FORMATS BRUTS"]
        direction TB
        W1["📷 1 Webcam<br/><i>Flux USB / .mp4</i>"]
        F1["🎥 1 Orbbec Femto Bolt<br/><i>Orbbec Viewer (.bag) ou K4A (.mkv)</i>"]
        WN["📷 3 Webcams (Multi-cam)<br/><i>Flux synchronisés (.mp4)</i>"]
        FN["🎥 3 Orbbec Femto Bolt<br/><i>Sync Câble Master/Sub (.bag / .mkv)</i>"]
    end

    %% ================= 2. EXTRACTION & CALIBRATION =================
    subgraph E["2. EXTRACTION & CALIBRATION"]
        direction TB
        EXT["🐍 extract_bag.py (rosbags + OpenCV)<br/><i>Sortie : _rgb.mp4 + _depth_mm.npz + fx</i>"]
        K4A["📦 Orbbec K4A Wrapper / Body Tracking<br/><i>Dépôt : orbbec/OrbbecSDK-K4A-Wrapper</i>"]
        CAL["📐 Calibration Multi-Vues<br/><i>Dépôt : perfanalytics/pose2sim (.toml)</i>"]
    end

    %% ================= 3. ANALYSE BIOMECANIQUE / POSE =================
    subgraph P["3. ANALYSE POSE & CINÉMATIQUE"]
        direction TB
        S2D["🏃 Sports2D (Planaire 2D → 3D IK)<br/><i>Dépôt : perfanalytics/sports2d</i><br/><b>Sorties : .trc (marqueurs) + .mot (angles)</b>"]
        P2S["🌐 Pose2Sim (Triangulation 3D Multi-cam)<br/><i>Dépôt : perfanalytics/pose2sim</i><br/><b>Sorties : .trc + .mot (OpenSim)</b>"]
        OBT["🦴 Orbbec Body Tracking SDK (3D Natif)<br/><i>Dépôt : orbbec/OrbbecSDK_v2 / BodyTracking</i><br/><b>Sorties : Squelette 3D JSON / OSC / FBX</b>"]
    end

    %% ================= 4. MOTEURS 3D & TEMPS REEL =================
    subgraph M["4. MOTEURS 3D & VFX"]
        direction TB
        BL["🟠 Blender 4.5+<br/><i>Add-on OpenSim / Pose2Sim (.trc / .mot)</i><br/><i>ou Import .fbx / Nuage de points (.ply)</i>"]
        UN["⚫ Unity<br/><i>Orbbec SDK Unity Plugin (temps réel)</i><br/><i>ou Import .fbx / Retargeting Humanoid</i>"]
        UE["🔵 Unreal Engine<br/><i>LiveLink / Orbbec SDK UE Plugin</i><br/><i>ou Import .fbx / Animation Sequence</i>"]
        TD["🟣 TouchDesigner<br/><i>TOP Orbbec / Kinect Azure (temps réel)</i><br/><i>ou Movie File In (.mp4) + Numpy (.npz)</i>"]
    end

    %% ================= CONNEXIONS =================
    W1 -->|".mp4"| S2D
    F1 -->|".bag (ROS1)"| EXT
    EXT -->|"_rgb.mp4 + fx"| S2D
    F1 -->|".mkv (K4A)"| K4A
    K4A -->|"Flux RGB-D"| OBT

    WN -->|".mp4 x3"| CAL
    FN -->|".bag x3"| EXT
    EXT -->|"_rgb.mp4 x3"| CAL
    CAL --> P2S
    FN -->|".mkv x3"| K4A

    S2D -->|".trc / .mot"| BL
    P2S -->|".trc / .mot"| BL
    BL -->|"Export .fbx (Retargeting)"| UN
    BL -->|"Export .fbx (Retargeting)"| UE

    OBT -->|"OSC / JSON / C#"| UN
    OBT -->|"LiveLink / C++"| UE
    OBT -->|"OSC / TOP Natif"| TD
    EXT -->|"_depth_mm.npz / .mp4"| TD
    F1 -->|"Flux USB Direct"| TD
```

---

## 2. Diagrammes détaillés par configuration matérielle

### A. Pipeline : 1 Webcam (`Sports2D` Planaire → 3D IK)

```mermaid
flowchart LR
    W1["📷 1 Webcam<br/>Flux USB / .mp4"] -->|".mp4"| S2D["🏃 Sports2D (perfanalytics/sports2d)<br/>Détection 2D + Mise à l'échelle + IK"]
    S2D -->|".trc (marqueurs 3D)"| BL["🟠 Blender 4.5+<br/>Add-on OpenSim / Pose2Sim"]
    S2D -->|".mot (angles articulaires)"| BL
    BL -->|"Export .fbx (Retargeting)"| UN["⚫ Unity (Humanoid Rig)"]
    BL -->|"Export .fbx (Retargeting)"| UE["🔵 Unreal Engine"]
```

### B. Pipeline : 1 Orbbec Femto Bolt (Double voie : Biomécanique vs Temps Réel)

```mermaid
flowchart LR
    F1["🎥 1 Orbbec Femto Bolt<br/>Orbbec Viewer (.bag) ou K4A (.mkv)"]

    %% Voie A : Biomécanique Sports2D
    F1 -->|".bag (ROS1)"| EXT["🐍 extract_bag.py (rosbags + OpenCV)<br/>Extraction RGB + Depth + fx"]
    EXT -->|"_rgb.mp4 + fx"| S2D["🏃 Sports2D (perfanalytics/sports2d)<br/>Sorties : .trc + .mot"]
    S2D -->|".trc / .mot"| BL["🟠 Blender 4.5+<br/>Animation & Export .fbx"]
    BL -->|".fbx"| UN["⚫ Unity"]
    BL -->|".fbx"| UE["🔵 Unreal Engine"]

    %% Voie B : Depth & Temps Réel K4A
    EXT -->|"_depth_mm.npz / _depth.mp4"| TD["🟣 TouchDesigner<br/>Nuage de points / Depth Keying"]
    F1 -->|".mkv / USB Direct"| K4A["📦 OrbbecSDK-K4A-Wrapper<br/>+ Body Tracking SDK (32 joints)"]
    K4A -->|"Flux RGB-D / OSC"| TD
    K4A -->|"Plugin Unity / C#"| UN
    K4A -->|"LiveLink / C++"| UE
```

### C. Pipeline : 3 Webcams (Multi-vues synchronisées logicielles → `Pose2Sim`)

```mermaid
flowchart LR
    WN["📷 3 Webcams (Multi-vues)<br/>Captures simultanées (.mp4 x3)"]
    WN -->|"calib_cam1..3.mp4"| CAL["📐 Pose2Sim Calibration<br/>Génère Calib_scene.toml"]
    WN -->|"capture_cam1..3.mp4"| P2S["🌐 Pose2Sim (perfanalytics/pose2sim)<br/>Pose 2D + Triangulation 3D + IK"]
    CAL -->|"Calib_scene.toml"| P2S
    P2S -->|".trc + .mot + .osim"| BL["🟠 Blender 4.5+<br/>Add-on OpenSim / Retargeting"]
    BL -->|"Export .fbx"| UN["⚫ Unity (Humanoid)"]
    BL -->|"Export .fbx"| UE["🔵 Unreal Engine"]
```

### D. Pipeline : 3 Orbbec Femto Bolt (Sync Matérielle + Triangulation 3D & Volumétrie)

```mermaid
flowchart LR
    FN["🎥 3 Orbbec Femto Bolt<br/>Câble Sync Master / Sub1 / Sub2 (.bag x3)"]
    FN -->|".bag x3"| EXT["🐍 extract_bag.py (rosbags + OpenCV)<br/>Batch RGB + Depth 16-bit"]

    %% Branche Squelette Biomécanique 3D
    EXT -->|"_rgb.mp4 x3"| CAL["📐 Pose2Sim Calibration<br/>Calib_scene.toml"]
    EXT -->|"_rgb.mp4 x3"| P2S["🌐 Pose2Sim (perfanalytics/pose2sim)<br/>Triangulation 3D + IK"]
    CAL --> P2S
    P2S -->|".trc + .mot + .osim"| BL["🟠 Blender 4.5+<br/>Retargeting & Export .fbx"]
    BL -->|".fbx"| UN["⚫ Unity"]
    BL -->|".fbx"| UE["🔵 Unreal Engine"]

    %% Branche Nuage de points 3D / Volumétrie
    EXT -->|"_depth_mm.npz x3"| O3D["🧊 Fusion Open3D (Python)<br/>Reprojection 3D multi-vues"]
    CAL -->|"Extrinsèques .toml"| O3D
    O3D -->|"Maillage / Nuage .ply / .abc"| BL
    O3D -->|"Nuage de points / VFX"| TD["🟣 TouchDesigner"]
```

---

## 3. Tableau récapitulatif par scénario matériel

| Configuration Matérielle | Dépôt(s) GitHub & Outils | Formats Intermédiaires | Destination & Méthode d'intégration | 
| :--- | :--- | :--- | :--- | 
| **1 Webcam** | `perfanalytics/sports2d` | `.mp4` → `.trc` + `.mot` | **Blender** (via add-on Pose2Sim/OpenSim pour animer un rig), puis export `.fbx` vers **Unity / Unreal**. | 
| **1 Orbbec Femto Bolt** *(Approche Biomécanique)* | `orbbec/OrbbecViewer` + `extract_bag.py` (`rosbags`) + `perfanalytics/sports2d` | `.bag` → `_rgb.mp4` + `_depth_mm.npz` → `.trc` + `.mot` | **Blender** (`.trc`/`.mot`), **TouchDesigner** (`_rgb.mp4` + `_depth_mm.npz` pour nuage de points). | 
| **1 Orbbec Femto Bolt** *(Approche 3D Native / Temps Réel)* | `orbbec/OrbbecSDK_v2` + `orbbec/OrbbecSDK-K4A-Wrapper` + Body Tracking SDK | `.mkv` (K4A) ou flux USB direct → Squelette 3D (32 joints) | **TouchDesigner** (TOP Orbbec / Kinect Azure), **Unity** (Plugin Unity Orbbec), **Unreal** (Plugin UE / LiveLink). | 
| **3 Webcams** *(Multi-vues 3D)* | `perfanalytics/pose2sim` + `DavidPagnon/Sports2D` | `.mp4` (×3) + calibration `.toml` → `.trc` + `.mot` | **Blender** (import squelette 3D triangulé `.trc`/`.mot`), puis export `.fbx` vers **Unity / Unreal**. | 
| **3 Orbbec Femto Bolt** *(Multi-caméras synchronisées)* | `orbbec/OrbbecSDK_v2` (câble Sync) + `extract_bag.py` + `perfanalytics/pose2sim` | `.bag` (×3) → `_rgb.mp4` (×3) + `_depth_mm.npz` (×3) → `.trc` + `.mot` | **Blender / Unity / Unreal** (via Pose2Sim pour la biomécanique haute précision, ou fusion multi-capteurs K4A dans **TouchDesigner / Unity**). | 

---

## 4. Guide pas-à-pas : Pipeline Multi-Caméras (3× Femto Bolt → Pose2Sim → Blender → Unity)

### Étape A : Synchronisation matérielle (Master / Subordinate)

1. **Câblage en guirlande (*Daisy-Chain*) :** Relie `SYNC_OUT` de la caméra 1 (**Master**) à `SYNC_IN` de la caméra 2 (**Subordinate 1**), puis `SYNC_OUT` de la caméra 2 à `SYNC_IN` de la caméra 3 (**Subordinate 2**).
2. **Décalage infrarouge (*Subordinate Delay*) :** Applique un délai d'exposition de `160 µs` sur Subordinate 1 et `320 µs` sur Subordinate 2 afin d'éviter les interférences entre les faisceaux infrarouges ToF.
3. **Captures :** Enregistre d'abord un damier de calibration visible par les 3 caméras (`calib_cam1..3.bag`), puis le mouvement du sujet sans déplacer les caméras (`capture_cam1..3.bag`).

### Étape B : Extraction des flux (`extract_bag.py`)

```powershell
python extract_bag.py ./calib_cam1.bag
python extract_bag.py ./calib_cam2.bag
python extract_bag.py ./calib_cam3.bag

python extract_bag.py ./capture_cam1.bag
python extract_bag.py ./capture_cam2.bag
python extract_bag.py ./capture_cam3.bag
```

### Étape C : Triangulation 3D avec Pose2Sim

Organise les vidéos `_rgb.mp4` dans `calibration/extrinsics/` et `videos/`, puis exécute :

```python
from Pose2Sim import Pose2Sim

Pose2Sim.calibration()        # Génère Calib_scene.toml
Pose2Sim.poseEstimation()     # Détection 2D sur les 3 flux
Pose2Sim.triangulation()      # Reconstruction 3D (.trc)
Pose2Sim.filtering()          # Lissage Butterworth
Pose2Sim.markerAugmentation() # Enrichissement anatomique
Pose2Sim.kinematics()         # Cinématique inverse OpenSim (.mot)
```

### Étape D : Retargeting dans Blender et Export vers Unity

1. **Blender :** Importe `capture_scaled.osim` et `capture_ik.mot` via l'add-on *Pose2Sim/OpenSim*, transfère l'animation sur ton personnage cible (*Rokoko* ou *Auto-Rig Pro*), applique *Bake Action* (*Visual Keying*), puis exporte en `.fbx` (*Only Deform Bones*, *Apply Scalings = FBX All*).
2. **Unity :** Importe le `.fbx`, passe **Animation Type** sur **Humanoid** dans l'onglet *Rig*, coche **Bake Into Pose** sur *Root Transform Rotation* et *Position (Y)*, puis glisse le clip dans ton *Animator Controller*.