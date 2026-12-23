# Fiche Mémo : Capture vidéo avec OBS Studio sur macOS (Pose2Sim / Sports2D)

## 1. Installation d'OBS Studio sur Mac
1. Rendez-vous sur [obsproject.com/fr/download](https://obsproject.com/fr/download) et cliquez sur **macOS**.
2. Choisissez l'installateur correspondant à la puce de votre Mac (menu Pomme $\rightarrow$ **À propos de ce Mac**) :
   * **macOS (Apple Silicon)** : puces Apple M1, M2, M3, M4…
   * **macOS (Intel)** : processeurs Intel.
3. Ouvrez le fichier `.dmg`, glissez **OBS** dans le dossier **Applications**, puis lancez-le.
4. Accordez les **autorisations macOS** demandées au premier démarrage (*Caméra*, *Microphone* et *Enregistrement de l'écran*).

---

## 2. Verrouillage matériel de la webcam (Indispensable)
Contrairement à Windows, macOS ne permet pas de régler l'exposition ou la mise au point directement depuis OBS Studio. Pour éviter les variations de framerate et le flou de mouvement :

1. Installez un utilitaire gratuit de contrôle UVC pour Mac (ex. **CameraController** via Homebrew `brew install --cask cameracontroller`, ou **Logi Tune** pour les webcams Logitech).
2. Avant chaque session d'enregistrement, verrouillez ces paramètres :
   * **Exposition (Exposure)** : Désactivez le mode *Auto* et fixez un temps d'exposition court (image lumineuse mais sans traînée lors des mouvements rapides).
   * **Mise au point (Focus)** : Désactivez l'*Autofocus* (sauf si votre webcam est à focale fixe).
   * **Balance des blancs (White Balance)** : Désactivez le mode *Auto* (ex. `4600` K).
   * **Fréquence anti-scintillement** : Réglez sur **`50 Hz`** (réseau électrique européen).

---

## 3. Configuration d'OBS Studio (à faire une seule fois)

### A. Paramètres vidéo généraux (**OBS Studio > Réglages > Vidéo**)
* **Résolution de base (canevas)** et **Résolution de sortie (mise à l'échelle)** : `1920x1080`
* **Valeurs de FPS courantes** : **`30`** ou **`60`** *(doit être strictement identique sur tous les postes de capture)*.

### B. Paramètres de sortie (**OBS Studio > Réglages > Sortie > Enregistrement**)
* **Chemin d'enregistrement** : Dossier de destination sur votre Mac (ex. `Bureau/Captures_OBS`).
* **Format d'enregistrement** : **`mp4`**
* **Encodeur vidéo** : **`Apple VT H264 Hardware Encoder`** *(utilise l'accélération matérielle du Mac et préserve le processeur)*.
* **Contrôle du débit** : `CBR` à `15 000 Kbps` (ou `CRF` / qualité constante).

### C. Ajout de la source caméra (Panneau **Sources** $\rightarrow$ **`+`**)
1. Sélectionnez **Périphérique de capture vidéo**, nommez la source (ex. `cam01`) et choisissez votre webcam USB.
2. Décochez **Utiliser un préréglage** si nécessaire pour forcer manuellement :
   * **Résolution** : `1920x1080`
   * **FPS** : `30` ou `60` (identique aux réglages vidéo d'OBS).
3. Ajustez l'image à la taille du cadre (**Clic droit sur l'aperçu** $\rightarrow$ **Transformer** $\rightarrow$ **Étendre à l'écran**).

---

## 4. Protocole de tournage (Dispositif Multi-PC / Mac)

1. **Calibration intrinsèque (1 caméra à la fois)** : Cliquez sur **Démarrer l'enregistrement** et filmez le damier A3 en mouvement sous tous les angles (centre, bords, inclinaisons) pendant 15–20 s. Renommez le fichier `camXX.mp4` (ex. `cam02.mp4`).
2. **Calibration extrinsèque (tous les postes en chevauchement)** : Posez le damier A3 à plat au centre de la scène, visible par toutes les caméras. Lancez l'enregistrement sur tous les postes, attendez 3–5 s en simultané, puis coupez. **Ne bougez plus la caméra ensuite.** Renommez le fichier `camXX.mp4`.
3. **Capture du mouvement** : Démarrez l'enregistrement sur chaque poste, demandez au sujet d'effectuer un **saut vertical franc** dès le début de la prise (pour la synchronisation logicielle), puis réalisez l'action.
4. **Transfert vers le PC de calcul** : Copiez les trois fichiers (`intrinsics`, `extrinsics`, `videos`) sur le PC principal dans l'arborescence générée par `pose2sim_studio.py`.

*(Astuce : Pour une analyse 2D sur une seule caméra avec **Sports2D**, seule l'étape 3 est nécessaire, idéalement en filmant le sujet de profil ou de face par rapport au plan du mouvement).*