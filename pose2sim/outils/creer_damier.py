import matplotlib.pyplot as plt
import numpy as np

# Configuration du damier asymétrique (8x5 cases -> 7x4 coins internes)
CASES_X = 8
CASES_Y = 5

# Dimensions de la page A3 paysage et marges (en mm)
PAGE_LARGEUR_MM = 420.0
PAGE_HAUTEUR_MM = 297.0
MARGE_MM = 10.0  # 1 cm (haut, bas, gauche, droite)

# Calcul automatique de la taille maximale d'une case respectant les marges
zone_utile_x = PAGE_LARGEUR_MM - 2 * MARGE_MM
zone_utile_y = PAGE_HAUTEUR_MM - 2 * MARGE_MM
TAILLE_CASE_MM = min(zone_utile_x / CASES_X, zone_utile_y / CASES_Y)  # 50.0 mm pour 8x5 sur A3

# Dimensions réelles du damier
damier_largeur_mm = CASES_X * TAILLE_CASE_MM
damier_hauteur_mm = CASES_Y * TAILLE_CASE_MM

# Création de la grille binaire
damier = np.indices((CASES_Y, CASES_X)).sum(axis=0) % 2

# Création de la figure aux dimensions exactes du format A3 (en pouces)
fig = plt.figure(figsize=(PAGE_LARGEUR_MM / 25.4, PAGE_HAUTEUR_MM / 25.4), dpi=300)

# Positionnement centré sur la page A3 (en proportions normalisées [0..1])
left = ((PAGE_LARGEUR_MM - damier_largeur_mm) / 2.0) / PAGE_LARGEUR_MM
bottom = ((PAGE_HAUTEUR_MM - damier_hauteur_mm) / 2.0) / PAGE_HAUTEUR_MM
width = damier_largeur_mm / PAGE_LARGEUR_MM
height = damier_hauteur_mm / PAGE_HAUTEUR_MM

ax = fig.add_axes([left, bottom, width, height])
ax.imshow(damier, cmap="gray", interpolation="nearest")
ax.axis("off")

nom_fichier = f"damier_A3_asymetrique_{CASES_X-1}x{CASES_Y-1}_{TAILLE_CASE_MM:.1f}mm.pdf"
fig.savefig(nom_fichier, format="pdf")

print(f"PDF A3 généré : {nom_fichier}")
print(f"Dimensions damier : {damier_largeur_mm:.1f} x {damier_hauteur_mm:.1f} mm")
print(
    f"Marges réelles : gauche/droite = {(PAGE_LARGEUR_MM - damier_largeur_mm)/2:.1f} mm | "
    f"haut/bas = {(PAGE_HAUTEUR_MM - damier_hauteur_mm)/2:.1f} mm"
)
print(
    f"Rappel Config.toml -> intrinsics_corners_nb = [{CASES_X-1}, {CASES_Y-1}] | "
    f"intrinsics_square_size = {TAILLE_CASE_MM:.1f}"
)