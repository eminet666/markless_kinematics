# Feuille de route (bilan du 26/12/2026)

## État
Lots 5 à 8 terminés. Patchs livrés jusqu'à `patch_8_3`. Prochain : `patch_9_0`.

Environnement : Windows, Python 3.12 (venv), Sports2D 0.8.35, Pose2Sim 0.10.51, Blender 4.5 LTS, Unity 6.3.

## Fait
- **Lot 5, placement** : position réelle, départ en 0,0, sur place, « Poser au sol », T-pose en option, personnes synchronisées, cadence de la vidéo. Horizon de la caméra à 0° par défaut.
- **Lot 6, Unity** : `.fbx` par personne (T-pose en pose de repos), `unity/Editor/Sports2DImport.cs` (Humanoid automatique). Validé. La scène de démonstration (`patch_6_1`) n'est pas retenue.
- **Lot 7, qualité** : lissage adaptatif et augmentation par défaut, indicateurs de vibration (mm et degrés).
- **Lot 8, suivi** : fenêtre « Corriger le suivi » (échanger, fusionner, couper, rotations) et recalcul sans nouvelle détection (`app/core/recompute.py`).

## Lot 9 : autres sorties (dans cet ordre)
- [ ] Export CSV / JSON des points et des angles, avec le même placement que dans Blender.
- [ ] A-Frame : page de démonstration lisant le `.glb` animé.
- [ ] TouchDesigner : CSV dans un Table DAT, puis CHOP.
- [ ] Unreal : `.fbx` en T-pose, IK Retargeter.

## Lot 10 : étudiants
- [ ] `requirements.txt` figé, installation sur poste neuf, tutoriel illustré.

## À vérifier sous Windows
- [ ] Affichage à 125 % et 150 % (nouvelles cartes et fenêtre de correction).
- [ ] Vrai fichier `.bag`.
- [ ] Fusion et coupe dans la fenêtre de correction.
- [ ] Rotations sur d'autres clips (tour complet, danseurs proches, sol).

## Limites connues
- Une seule caméra : profondeur non mesurée, bras masqués incertains.
- Correction des rotations expérimentale, validée sur un clip à deux personnes.
- Un fragment de suivi n'est récupérable que s'il a été cliqué à la sélection.
- La vidéo annotée n'est pas refaite après une correction.

## Points de vigilance
- `app/core/launch.py` et `recompute.py` s'appuient sur des fonctions internes de Sports2D et Pose2Sim : ne pas changer leurs versions sans retester.
- Sports2D refuse toute clé inconnue dans `reglages.toml`.
- Aucune vidéo ni aucun résultat de personnes réelles dans le dépôt Git.

## Pour démarrer la prochaine conversation
> Lis la feuille de route et le code joint. On traite le lot 9, en commençant par l'export CSV / JSON : diagnostic et proposition avant de coder.
