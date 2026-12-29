"""Page A-Frame autonome qui joue les .glb d'un export (ouverture par double-clic).

Les modèles sont intégrés à la page : un .html ouvert depuis le disque ne peut pas lire un fichier voisin.
"""
import base64
import html
import json
from pathlib import Path

# Version figée et empreinte : le navigateur refuse un fichier modifié
AFRAME = "https://cdn.jsdelivr.net/npm/aframe@1.7.1/dist/aframe-v1.7.1.min.js"
SRI = "sha384-q1j3u8zN/0QJFO0o9kVr8f8K90iXlGi6GHo+ou7YnVAfdgXmnH8W/naze8//B2c5"

PAGE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>__TITLE__</title>
<script src="__AFRAME__" integrity="__SRI__" crossorigin="anonymous"></script>
<style>
  #aide { position: fixed; top: 12px; left: 12px; z-index: 1; padding: 8px 14px; border-radius: 8px;
          background: #fff; color: #202124; font: 14px "Segoe UI", sans-serif; box-shadow: 0 1px 4px #0004; }
</style>
<script>
const MODELES = __MODELS__;
const COULEURS = ["#1a73e8", "#d93025", "#f9ab00", "#188038", "#9334e6", "#007b83"];

AFRAME.registerComponent("scene-mouvement", {
  init() {
    this.mixers = [];
    this.pause = false;
    document.querySelector("#sol").object3D.add(new THREE.GridHelper(20, 20, 0x9aa0a6, 0xdadce0));  // 1 m par case
    window.addEventListener("keydown", (e) => {
      if (e.code === "Space") { e.preventDefault(); this.pause = !this.pause; }
    });
    const boite = new THREE.Box3(), point = new THREE.Vector3();
    let restants = MODELES.length, maillages = 0;
    MODELES.forEach((texte) => {
      const octets = Uint8Array.from(atob(texte), (c) => c.charCodeAt(0));
      const entite = document.createElement("a-entity");
      entite.addEventListener("model-loaded", (e) => {
        const modele = e.detail.model;
        const mixer = new THREE.AnimationMixer(modele);
        modele.animations.forEach((clip) => mixer.clipAction(clip).play());
        this.mixers.push(mixer);
        let visible = false;
        modele.traverse((objet) => {
          if (!objet.isMesh) return;
          visible = true;
          objet.frustumCulled = false;
          if (!objet.material.name)  // mannequin sans matière
            objet.material = new THREE.MeshStandardMaterial({ color: COULEURS[maillages++ % COULEURS.length] });
        });
        if (!visible) this.el.object3D.add(new THREE.SkeletonHelper(modele));  // export sans mannequin
        // Trajet complet, pour cadrer la caméra
        const duree = Math.max(0, ...modele.animations.map((clip) => clip.duration));
        for (let i = 0; i <= 20; i++) {
          mixer.setTime(duree * i / 20);
          modele.updateMatrixWorld(true);
          modele.traverse((objet) => { if (objet.isBone) boite.expandByPoint(objet.getWorldPosition(point)); });
        }
        if (--restants === 0) {
          this.mixers.forEach((m) => m.setTime(0));
          this.cadrer(boite);
        }
      });
      entite.setAttribute("gltf-model", URL.createObjectURL(new Blob([octets])));
      this.el.appendChild(entite);
    });
  },
  cadrer(boite) {
    if (boite.isEmpty()) return;
    const recul = Math.max(2.5, (boite.max.x - boite.min.x) * 0.5);
    document.querySelector("#joueur").object3D.position.set(
      (boite.min.x + boite.max.x) / 2, 0, boite.max.z + recul);
  },
  tick(temps, delta) {
    if (!this.pause) this.mixers.forEach((m) => m.update(delta / 1000));
  },
});
</script>
</head>
<body>
<div id="aide">__TITLE__ · Espace : pause · ZQSD ou flèches : se déplacer · glisser : regarder</div>
<a-scene background="color: #f1f3f4">
  <a-entity id="joueur" position="0 0 4">
    <a-camera position="0 1.4 0"></a-camera>
  </a-entity>
  <a-entity light="type: hemisphere; intensity: 1.6; groundColor: #777"></a-entity>
  <a-entity light="type: directional; intensity: 1.2" position="2 4 3"></a-entity>
  <a-entity id="sol"></a-entity>
  <a-entity scene-mouvement></a-entity>
</a-scene>
</body>
</html>
"""


def write(folder, stem):
    """Crée <stem>_aframe.html avec tous les .glb du dossier ; None s'il n'y en a pas."""
    folder = Path(folder)
    models = [base64.b64encode(p.read_bytes()).decode("ascii") for p in sorted(folder.glob("*.glb"))]
    if not models:
        return None
    page = PAGE.replace("__TITLE__", html.escape(stem)).replace("__AFRAME__", AFRAME)
    page = page.replace("__SRI__", SRI).replace("__MODELS__", json.dumps(models))
    path = folder / f"{stem}_aframe.html"
    path.write_text(page, encoding="utf-8")
    return path
