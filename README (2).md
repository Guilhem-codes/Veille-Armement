# Veille armement : carte mondiale

Carte interactive des actualités en armement, aéronautique militaire, drones militaires et lutte anti-drone (ventes, annonces, innovations, nouveaux modèles), avec une fiche par pays et un onglet BITD.

## Fonctionnement
1. **Chaque matin**, `collect.py` (lancé par GitHub Actions) lit des recherches Google Actualités en anglais et en français et quelques médias spécialisés, garde les articles qui parlent d'un fait précis (contrat, nouveau modèle, essai, livraison…), et demande à Gemini de les trier et de les résumer en français.
2. Le résultat est écrit dans **`a_valider.json`** : ce sont des *propositions*, pas des faits validés.
3. Tu les relis dans l'onglet **À valider** de la carte (ou en mettant `"statut": "valide"` / `"rejete"` dans `a_valider.json`).
4. `valider.py` verse les propositions validées dans **`donnees.json`**, que la carte lit à chaque ouverture.

## Fichiers
- `index.html` : la carte (BITD et frontières intégrées).
- `donnees.json` : actualités validées (14 au départ).
- `a_valider.json`, `vus.json` : propositions en attente, articles déjà examinés.
- `collect.py`, `valider.py`, `.github/workflows/veille.yml` : le circuit automatique.

## Limites
- La BITD (entreprises, spécialités, sites) est écrite de mémoire par une IA, non vérifiée, et la couverture est inégale selon les pays. Elle est figée dans `index.html` : la collecte ne la met pas à jour.
- Les logos viennent du service de favicons de Google ; des initiales s'affichent s'ils ne chargent pas.
- Le script ne voit que ce que publient ses sources : il peut manquer des faits ou en proposer à tort. La relecture sert à ça.
- Le modèle peut se tromper sur les pays concernés ou la date : vérifie avant de valider.
- Les frontières viennent de Natural Earth (convention unique).
