# Guide d'installation et d'exploitation : Sports2D vers Blender, Unity, Unreal & TouchDesigner

Ce guide synthétise la procédure complète pour installer **Sports2D** (et **OpenSim**) dans un environnement virtuel sous VS Code avec Python 3.12, puis importer et exploiter les captures de mouvement dans **Blender**, **Unity**, **Unreal Engine** et **TouchDesigner**.

---

## 1. Prérequis système

* **Visual Studio Code** installé.
* **Python 3.12** installé sur votre machine.
* **Microsoft Visual C++ Redistributable (x64)** (`vc_redist.x64.exe`) à jour sous Windows (indispensable pour le chargement des bibliothèques natives C++ d'OpenSim).
Vérification : taper la commande : 
```Get-ItemProperty HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*, HKLM:\Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall\* | Where-Object { $_.DisplayName -like "*Visual C++*x64*" } | Select-Object DisplayName, DisplayVersion```
Une ligne nommée Microsoft Visual C++ 2015-2022 Redistributable (x64) apparaît avec un numéro de version de type 14.40.xxxxx ou 14.42.xxxxx (ou supérieur).
* **Blender 4.4 ou 4.5 LTS** (recommandé pour l'add-on *Pose2Sim_Blender* ; Blender 5.0 peut rencontrer des incompatibilités de DLL avec OpenSim).

---

## 2. Configuration de l'environnement virtuel dans VS Code

Ouvrez votre dossier de projet dans VS Code et lancez le terminal intégré (`Ctrl + ù` ou *Terminal > Nouveau terminal*).

### Sur Windows (PowerShell)
```powershell
# 1. Créer l'environnement virtuel avec Python 3.12
py -3.12 -m venv .venv312

# 2. Autoriser l'exécution des scripts locaux si PowerShell bloque l'activation
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# 3. Activer l'environnement virtuel
.\.venv312\Scripts\Activate.ps1
```

### Sur macOS / Linux
```bash
# 1. Créer l'environnement virtuel avec Python 3.12
python3.12 -m venv .venv

# 2. Activer l'environnement virtuel
source .venv/bin/activate
```

> **Vérification :** Le préfixe `(.venv312)` doit apparaître au début de la ligne de commande dans le terminal.

---

## 3. Installation de Sports2D et OpenSim

Dans le terminal où `(.venv312)` est actif, installez `sports2d` ainsi que `opensim` (obligatoire pour activer la cinématique inverse et générer un squelette 3D animé) :

```bash
# Mettre à jour pip
python -m pip install --upgrade pip

# Installer Sports2D
python -m pip install sports2d

# Installer OpenSim (pour la cinématique inverse --do_ik True)
python -m pip install opensim
```

> **Vérification :**
> * Tapez `sports2d --help` pour confirmer l'installation de Sports2D.
> * Tapez `python -c "import opensim; print(opensim.__version__)"` pour vérifier qu'OpenSim se charge sans erreur.

---

## 4. Générer les fichiers de capture de mouvement

### Tester sur la vidéo de démonstration intégrée
```bash
sports2d --do_ik True
```
L'option --do_ik True active la cinématique inverse (Inverse Kinematics) via OpenSim dans Sports2D :

1. Calcul des rotations 3D : Au lieu de se limiter aux positions 2D/3D des points clés (.trc), elle calcule les rotations articulaires anatomiques complètes du corps.

2. Génération du squelette animé : elle produit un modèle `.osim` mis à l'échelle, un fichier d'angles `.mot` et un `.bvh` par personne.

> Les fichiers suffixés `_LSTM` n'apparaissent **qu'avec l'augmentation des marqueurs** (`do_augmentation`), qui est désactivée par défaut.

### Analyser votre propre vidéo
```bash
sports2d --video_input chemin/vers/votre_video.mp4 --do_ik True
```

### Fichiers générés dans le dossier de résultats
* **`.mp4`** : vidéo annotée.
* **`.trc` / `.c3d`** : trajectoires des points (`_px_` en pixels, `_m_` en mètres), un par personne.
* **`.osim`, `.mot`, `.bvh`** : squelette et animation (nécessitent `--do_ik True`).
* **`_calib.toml`** : calibration de la caméra.
* **`logs.txt`**, **`opensim_logs.txt`** : journaux, dont l'erreur de cinématique inverse.

---

## 5. Installation de l'add-on Pose2Sim dans Blender (4.4 / 4.5 LTS)

> **Facultatif.** Blender 4.5 importe les `.bvh` sans add-on (*Fichier > Importer > Motion Capture (.bvh)*), et l'interface du projet utilise cette voie.

1. Téléchargez l'archive officielle sans la décompresser :  
   `https://github.com/davidpagnon/Pose2Sim_Blender/raw/main/Pose2Sim_Blender.zip`
2. Ouvrez explicitement **Blender 4.5 LTS** (vérifiez le numéro de version sur l'écran d'accueil).
3. Allez dans **Edit > Preferences > Add-ons**.
4. Cliquez sur la petite flèche en haut à droite > **Install from Disk...** et sélectionnez `Pose2Sim_Blender.zip`.
5. Cochez la case **Pose2Sim Blender** pour l'activer (l'installation des dépendances en arrière-plan prend 1 à 2 minutes).

> **Vérification :** Appuyez sur la touche `N` dans la vue 3D : un onglet **Pose2Sim** apparaît dans le panneau latéral droit.

### Dépannage : Erreur `RuntimeError: DLL load failed while importing _common`
Si cette erreur apparaît lors de l'activation de l'add-on sous Windows :
1. Installez ou réparez **Microsoft Visual C++ Redistributable (x64)** (`vc_redist.x64.exe`) et redémarrez Windows.
2. Assurez-vous de ne pas utiliser Blender 5.0 (qui utilise Python 3.13+ incompatible avec certaines roues binaires d'OpenSim).
3. Si l'erreur persiste sous Blender 4.5, forcez la réinstallation d'OpenSim dans le Python interne de Blender via PowerShell :
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 4.5\4.5\python\bin\python.exe" -m pip install --force-reinstall --no-cache-dir opensim
   ```
4. **Contournement sans OpenSim :** L'import des marqueurs `.trc` (*OpenSim or Mocap imports > Markers*) fonctionne même sans la DLL d'OpenSim.

---

## 6. Importer et visualiser dans Blender

Ouvrez l'onglet **Pose2Sim** dans le panneau latéral droit (`N`) de la vue 3D :

1. **Régler la fréquence d'images :** Ajustez **Target framerate** en haut du panneau sur le FPS de votre vidéo d'origine (ex. `30` ou `60`).
2. **Importer la caméra et la vidéo (Optionnel) :**
   * Dans **Camera tools**, cliquez sur **Import** et choisissez le fichier `..._calib.toml`.
   * Cliquez sur **Show** et sélectionnez la vidéo `..._Sports2D.mp4`.
   * Dans **Other tools**, cliquez sur **See through camera** pour aligner la vue 3D avec la vidéo.
3. **Importer le squelette animé (`.osim` + `.mot`) :**
   * Dans **OpenSim or Mocap imports**, cliquez sur **Mocap or IK**.
   * Maintenez la touche `Maj` (Shift) enfoncée pour sélectionner simultanément **`..._LSTM.osim`** et **`..._LSTM_ik.mot`**, puis validez.
   * L'add-on génère le squelette animé dans la scène ainsi qu'un fichier `.bvh` dans votre dossier.

---

## 7. Passerelles vers Unity, Unreal Engine et TouchDesigner

| Logiciel cible | Format recommandé | Procédure d'export / import |
| :--- | :--- | :--- |
| **Unity** | `.fbx` | Unity n'importe pas le `.bvh` nativement. Exportez en `.fbx` depuis l'onglet Export, puis réglez le *Rig* en **Humanoid** et vérifiez la correspondance des os (un retargeting dans Blender peut être nécessaire). |
| **Unreal Engine** | `.fbx` | Exportez l'armature depuis Blender en **`.fbx`** (échelle `1.0`, armatures uniquement ou avec mesh) et utilisez l'**IK Retargeter** d'Unreal pour transférer l'animation sur votre squelette MetaHuman ou Mannequin. |
| **TouchDesigner** | `.glb` ou `.trc` | **Via 3D :** Cliquez sur **Export to GLB** dans *Other tools* de l'add-on Blender, puis importez le `.glb` dans TouchDesigner via un **FBX COMP** ou **USD COMP**.<br>**Via données brutes :** Chargez directement le fichier texte tabulé `.trc` dans un **Table DAT** relié à un **DAT to CHOP** pour récupérer les courbes X/Y/Z de chaque articulation. |

---

## 8. Utiliser l'interface du projet

Installation complémentaire, dans le venv : `python -m pip install rosbags` (lecture des `.bag`). **FFmpeg** doit être dans le `PATH` (découpe). Lancement : `python main.py`, puis **Vérifier l'installation**.

| Onglet | Actions |
|---|---|
| **1. Vidéos** | Ajouter une vidéo, extraire un `.bag` (RVB et profondeur), couper (`I` début, `O` fin). |
| **2. Analyse** | Choisir préréglage, nombre de personnes et lissage, puis lancer. Cliquer sur chaque personne, puis la nommer (facultatif). |
| **3. Résultats** | Lire les verdicts, comparer les analyses, corriger les noms, vider les archives. |
| **4. Export** | `.blend`, `.fbx` (Unity, Unreal), `.glb` (avec une page A-Frame `.html` à ouvrir par double-clic), `.csv` et `.json` (mètres, Y vers le haut, sans Blender), avec mannequin, un fichier par personne en option. Placement : position réelle, départ en 0,0 ou sur place ; « Poser au sol » ; T-pose en image 0 en option. |

Dossiers : `data/` (vidéos), `results/<vidéo>_Sports2D/`, `exports/<vidéo>_Sports2D/`. Les anciennes versions vont dans `_archives/`.

**Personnage Mixamo** (facultatif) : dans **4. Export**, choisir un `.fbx` « With Skin » en T-pose. Il remplace le mannequin (sauf `.fbx` Unity, où Unity fait le transfert). Alléger un fichier lourd : `python tools/alleger_fbx.py modele.fbx --texture 1024`.

**La personne tourne** (profil, dos) : cocher la case dans **2. Analyse**. Elle active le squelette 3D et l'augmentation, et estime la profondeur. Expérimental ; inutile si tout le monde reste de face.

**Écarter les bras** (**4. Export**) : ramène devant le torse les avant-bras et les mains qui le traversent ou passent derrière (ne pas l'utiliser pour des mains dans le dos). Commencer par « Léger » ; « Fort » pour un personnage épais. Les fichiers `.csv` et `.json` gardent le mouvement mesuré.

**Profondeur d'un `.bag`** : extraire le `.bag` (onglet 1), puis analyser le `_rgb.mp4` avec la case « Utiliser la profondeur » (sans effet sur une autre vidéo). Elle corrige les épaules, coudes et poignets. Ne pas découper la vidéo après extraction.

**Bonnes pratiques** : caméra fixe un peu en hauteur, corps entiers, bonne lumière, accord des personnes filmées, noms de fichiers sans accents. La taille saisie est celle de la personne au plus petit numéro à l'écran. La première image d'un `.bvh` est une pose de référence.
