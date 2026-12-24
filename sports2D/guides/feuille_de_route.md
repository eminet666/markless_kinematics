# Feuille de route (bilan du 24/12/2026)

## État
L'essentiel fonctionne sous Windows : quatre onglets, analyse, résultats, export Blender 4.5.
Patchs livrés jusqu'à `patch_4_2`. Prochain patch de code : `patch_5_0`.

## Problèmes à résoudre
- [ ] Saut entre l'image 1 (T-pose de référence, en 0,0) et l'image 2 (position réelle).
- [ ] Vibration du squelette, même à l'arrêt.
- [ ] Identités fragmentées lors des croisements, sans correction possible.
- [ ] Incertitude quand un bras passe derrière le torse (limite d'une seule caméra).
- [ ] À vérifier : cadence des `.bvh` avec une vidéo à 29,97 i/s.

## À vérifier sous Windows
- [ ] Fenêtre de nommage, bouton OK, affichage à 125 % et 150 %.
- [ ] Vrai fichier `.bag`.
- [ ] Deux personnes : position relative dans Blender.
- [ ] `.fbx` dans Unity et Unreal.

## Propositions, dans l'ordre
- [ ] **Lot 5, placement à l'export** : « position réelle », « départ en 0,0 » (mêmes écarts entre personnes), « sur place ». T-pose alignée sur la première position ou retirée.
- [ ] **Lot 6, Unity** : import, Humanoid, pose de référence, scène à deux personnages.
- [ ] **Lot 7, qualité** : lissage adaptatif à l'arrêt, mesure de la vibration, comparaison avec et sans augmentation.
- [ ] **Lot 8, identités** : échanger ou fusionner des portions de suivi, puis recalculer.
- [ ] **Lot 9, autres sorties** : Unreal, TouchDesigner, export CSV/JSON, A-Frame.
- [ ] **Lot 10, étudiants** : `requirements.txt` figé, installation sur poste neuf, tutoriel illustré.

## Idée à étudier
Vidéo source en référence dans le `.blend`, pour contrôler le placement et la synchronisation.

## Point de vigilance
`app/core/launch.py` s'appuie sur des fonctions internes de Sports2D : figer sa version (testé avec 0.8.35).

## Pour démarrer la prochaine conversation
> Lis la feuille de route. On traite le lot 5 : diagnostic et proposition avant de coder.
