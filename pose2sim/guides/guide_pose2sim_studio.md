# Guide d'utilisation : `pose2sim_studio.py`

## 1. Objet du script
`pose2sim_studio.py` est un utilitaire graphique permettant d'initialiser ou de mettre à jour en un clic un dossier d'essai **Pose2Sim**. Il automatise :
* La création de l'arborescence stricte attendue par Pose2Sim (`calibration/intrinsics/camXX/`, `calibration/extrinsics/camXX/`, `videos/`).
* La génération et le paramétrage du fichier `Config.toml` en mode calcul de calibration (`calibration_type = 'calculate'`), préconfiguré pour le **damier A3 asymétrique** (`8 × 5` cases $\rightarrow$ `[7, 4]` coins internes, cases de `50.0` mm).
* L'adaptation des paramètres de synchronisation selon que les caméras sont branchées sur un seul PC ou réparties sur plusieurs postes.

---

## 2. Lancement
Ouvrez un terminal dans votre dossier de travail (avec votre environnement virtuel Python 3.11 activé), puis exécutez :

```powershell
python pose2sim_studio.py
```

---

## 3. Description des options de l'interface

### Emplacement et nom
* **Répertoire parent (`Parcourir…`)** : Dossier racine dans lequel sera créé votre essai (éviter les chemins contenant des accents).
* **Nom du dossier** : Nom de l'essai à créer (ex. `DEMO`, `DEMO3`, `Saut_01`). Ce champ est volontairement vide par défaut pour éviter d'écraser un projet existant. Si vous saisissez le nom d'un projet déjà existant, ses dossiers sont conservés et seul son `Config.toml` est mis à jour.

### Architecture matérielle & Calibration
* **Nombre de webcams (`2` à `6`)** : Définit le nombre de sous-dossiers caméras créés (`cam01` à `camXX`) dans `intrinsics/` et `extrinsics/`.
* **Répartition des postes** :
  * **`1 seul PC`** : Toutes les webcams sont connectées sur le même ordinateur (enregistrement simultané via OBS + *Source Record*). Règle la fenêtre de recherche de synchronisation sur `approx_time_max_sync = 5.0` s.
  * **`1 PC / caméra`** : Chaque webcam est enregistrée indépendamment sur son propre ordinateur. Élargit automatiquement la fenêtre de synchronisation à `approx_time_max_sync = 20.0` s (pour absorber le délai manuel entre les démarrages OBS sur chaque PC) et génère un fichier mémo `README_CAPTURE_MULTI_PC.txt` dans le dossier du projet.
* **Injecter une calibration de test** : Copie un fichier `Calib_test.toml` dans `calibration/` afin de pouvoir tester les étapes 2 à 6 du pipeline 3D avant d'avoir filmé les vidéos de mire *(pensez alors à commenter `# Pose2Sim.calibration()` dans `run_pipeline.py`)*.

### Sujets et détection (RTMPose)
* **Suivi multi-personnes** :
  * **`Activé` (`multi_person = true`)** : Associe et reconstruit plusieurs personnes présentes simultanément dans la scène.
  * **`1 personne` (`multi_person = false`)** : Plus rapide et plus robuste lorsqu'un seul sujet est filmé.
* **Taille sujet (m)** : Utilisé par OpenSim à la fin du pipeline pour mettre le squelette `.osim` à l'échelle :
  * **`Auto` (`participant_height = 'auto'`)** : Estime automatiquement la stature de chaque sujet à partir des marqueurs 3D triangulés (recommandé en mode multi-personnes).
  * **`Manuelle`** : Utilise la taille exacte renseignée en mètres (ex. `1.75`).
* **Précision RTMPose** : Choisit le modèle de détection 2D :
  * **`Rapide` (`lightweight`)** : Idéal sur processeur (CPU) ou pour une vérification rapide.
  * **`Équilibré` (`balanced`)** : Bon compromis vitesse / précision.
  * **`Précis` (`performance`)** : Précision maximale sur les articulations (recommandé avec une carte graphique NVIDIA).

---

## 4. Arborescence générée
En cliquant sur **« Générer le projet »** (par exemple avec le nom `DEMO3` et `3` caméras), le script crée :

```text
DEMO3/
├── Config.toml                     # Fichier de configuration prêt à l'emploi
├── README_CAPTURE_MULTI_PC.txt     # Présent uniquement si "1 PC / caméra" est sélectionné
├── calibration/
│   ├── intrinsics/
│   │   ├── cam01/                  # Placer ici la vidéo du damier filmé devant cam01
│   │   ├── cam02/                  # Placer ici la vidéo du damier filmé devant cam02
│   │   └── cam03/                  # Placer ici la vidéo du damier filmé devant cam03
│   └── extrinsics/
│       ├── cam01/                  # Placer ici la vidéo du damier au sol vue par cam01
│       ├── cam02/                  # Placer ici la vidéo du damier au sol vue par cam02
│       └── cam03/                  # Placer ici la vidéo du damier au sol vue par cam03
└── videos/                         # Placer ici cam01.mp4, cam02.mp4, cam03.mp4
```