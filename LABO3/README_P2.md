# Partie 2 — Base de connaissances et déduction

## Rôle de P2

P2 utilise AIMA (`FolKB`, `expr` et `ask`) pour déduire la solution à partir
des faits de l'enquête. La classe `CrimeInference` reste basée sur celle du
professeur dans `Reasoning System.ipynb`.

P2 ne convertit pas les phrases françaises en logique : le notebook présente
`to_fol` pour cette conversion, et P3 doit adapter les grammaires et fournir
les faits sous forme FOL. P2 les ajoute à la base avec `add_clause()`.

## Faits et prédicats

Les faits transmis au moteur utilisent les identifiants de `constants.py` :

| Exemple | Signification |
| --- | --- |
| `EstMort(Black)` | Black est mort |
| `Personne_Piece(Black,Bureau)` | Black a été trouvé au Bureau |
| `HeureCrime(21)` | Le crime a eu lieu à 21 h |
| `MarqueCou(Black)` | Black a des marques au cou |
| `Arme_Methode(Corde,Etranglement)` | La Corde provoque un étranglement |
| `Indice_Methode(MarqueCou,Etranglement)` | Les marques au cou indiquent un étranglement |
| `Arme_Piece(Corde,Cave)` | La Corde est dans la Cave |
| `Personne_Piece_Heure(Moutarde,Cave,22)` | Moutarde était dans la Cave à 22 h |

L'ordre des arguments est important : `Arme_Piece(arme, pièce)` et
`Personne_Piece_Heure(personne, pièce, heure)`.

## Règles utilisées

1. Une personne morte est la victime; sa position permet de déduire la pièce du
   crime.
2. Les marques au cou indiquent un étranglement, et le fait de base associe
   l'étranglement à la Corde. Le simple fait de trouver une arme dans la pièce
   du crime ne suffit pas : le Poignard du Bureau est une fausse piste.
3. Le notebook du professeur calcule l'heure suivante en Python et ajoute le
   fait correspondant, par exemple `UneHeureApresCrime(22)` pour un crime à
   21 h. AIMA ne fait pas cette addition automatiquement.
4. Une personne vivante retrouvée à cette heure avec l'arme du crime, dans une
   pièce différente de la scène, devient suspecte.
5. Une personne vivante située dans une autre pièce à l'heure du crime a un
   alibi.
6. Le suspect qui était aussi sur la scène du crime à l'heure du crime est
   déduit comme meurtrier.

## Résultat attendu avec le scénario de P1

Les faits attendus dans la base incluent notamment :

```text
EstMort(Black)
Personne_Piece(Black,Bureau)
HeureCrime(21)
MarqueCou(Black)
EstVivant(Moutarde)
Personne_Piece_Heure(Moutarde,Bureau,21)
Personne_Piece_Heure(Moutarde,Cave,22)
Arme_Piece(Corde,Cave)
```

Le moteur doit répondre :

- victime : `Black`
- pièce : `Bureau`
- arme : `Corde`
- méthode : `Etranglement`
- suspect et meurtrier : `Moutarde`
- heure : `21`

Pervenche est innocente grâce à son alibi au Salon à 21 h, même si elle se
trouve au Bureau à 22 h. Le moteur peut ensuite formater la conclusion :

> Colonel Moutarde a tué Monsieur Black dans le bureau avec une corde à 21h

Les méthodes `get_victim()`, `get_crime_room()`, `get_crime_weapon()`,
`get_crime_method()`, `get_crime_hour()`, `get_suspect()` et `get_innocent()`
reprennent et complètent les requêtes du notebook. `get_culprit()` et
`get_final_conclusion()` exposent la déduction finale.

## À coordonner avec les autres parties

- **P1** fournit les faits du monde et le scénario; `world.py` ne les ajoute
  pas automatiquement à la base FOL.
- **P3** doit mettre à jour les grammaires pour produire exactement les
  prédicats et les noms actuels. La conversion `to_fol` du notebook est un
  exemple, pas encore une intégration dans `main.py`.
- **P4** devra transmettre au moteur les faits obtenus et ajouter
  `UneHeureApresCrime(...)` comme dans le notebook.

## Vérification de P2

Depuis `LABO3/`, lancer les tests de l'ensemble du projet :

```bash
python3 -m unittest discover -s tests -v
```

Les tests P2 vérifient la solution de référence, l'alibi de Pervenche, la
fausse piste du Poignard et le comportement si les faits sont incomplets.
