# Partie 3 — Grammaire NLTK, parsing FOL et génération de questions

## Rôle de P3

Selon `Répartition.txt`, la Personne 3 assure le pont linguistique et interactif entre l'utilisateur, le plateau virtuel (`ManorBoard`, P1) et le moteur d'inférence (`CrimeInference`, P2) :

- **Grammaires non contextuelles `.fcfg`** ([grammars/](grammars)) pour convertir les phrases françaises en logique du premier ordre (Critère #8).
- **Parseur NLP** ([nlp_parser.py](nlp_parser.py)) qui choisit automatiquement la bonne grammaire, gère les réponses `Oui`/`Non` et synchronise `ManorBoard` + `CrimeInference`.
- **Génération dynamique de questions** ([question_generator.py](question_generator.py)) selon ce qui manque à la base et au plateau (Critère #7).
- **Affichage écran et saisie console** ([console_ui.py](console_ui.py)) avec l'API commune `ask(question) -> réponse` pour P4 (Critères #1.2, #1.3 et #3.2).

---

## 1. Grammaires NLTK (`grammars/*.fcfg`)

Toutes les grammaires utilisent les identifiants exacts de [constants.py](constants.py) (`Black`, `Moutarde`, `Rose`, `Violet`, `Pervenche`, `Olive`, `Leblanc`, `Corde`, `Poignard`, `Revolver`, `Chandelier`, `Cle`, `Matraque`, `Cuisine`, `Salon`, `Bureau`, `Chambre`, `Cave`, `Veranda`).

| Fichier | Exemple de phrase | Expression FOL produite |
| --- | --- | --- |
| `personne_morte.fcfg` | `Black est mort` | `EstMort(Black)` |
| `personne_vivant.fcfg` | `Moutarde est vivant` | `EstVivant(Moutarde)` |
| `personne_morte_heure.fcfg` | `Black est mort à 21h` | `HeureCrime(21)` |
| `personne_piece.fcfg` | `Black est dans le bureau` | `Personne_Piece(Black,Bureau)` |
| `personne_piece_heure.fcfg` | `Moutarde était dans la véranda à 20h` | `Personne_Piece_Heure(Moutarde,Veranda,20)` |
| `arme_piece.fcfg` | `La corde est dans la cave` | `Arme_Piece(Corde,Cave)` |
| `personne_marque.fcfg` | `Black a des marques au cou` | `IndiceVictime(Black,MarqueCou)` |
| `oui_non.fcfg` | `Oui` / `1` / `Non` / `2` | `Reponse(Oui)` / `Reponse(Non)` |

### Choix de conception notables

- **Séparation `NpieceMasc` / `Npiece`** : la préposition contractée `au` ne s'applique qu'aux pièces masculines (`au salon`, `au bureau`), évitant des phrases invalides comme *« au cuisine »*.
- **6 indices médico-légaux distincts** dans `personne_marque.fcfg` et [inference_engine.py](inference_engine.py) :
  - `marques au cou` → `MarqueCou` (`Corde` / `Etranglement`)
  - `plaie par lame` → `PlaieLame` (`Poignard` / `CoupLame`)
  - `impact de balle` → `ImpactBalle` (`Revolver` / `CoupFeu`)
  - `traces de cire` → `TraceCire` (`Chandelier` / `CoupChandelier`)
  - `traces de graisse` → `TraceGraisse` (`Cle` / `CoupCle`)
  - `hématome` → `Hematome` (`Matraque` / `CoupMatraque`)

---

## 2. Parseur Français → FOL ([nlp_parser.py](nlp_parser.py))

La classe `FrenchFOLParser` remplace le `to_fol` manuel du notebook :

1. **`normalize(sentence)`** : supprime la ponctuation finale (`. ! ?`), uniformise la casse en minuscules (utile pour la reconnaissance vocale P4) et convertit `20 h` / `20 heures` en `20h`.
2. **`parse_to_fol(sentence)`** : teste les `.fcfg` chargées via `nltk.interpret_sents` et retourne l'expression FOL correspondante (ou `None` si incomprise, sans planter).
3. **`resolve_answer(sentence, expected_fact=None)`** :
   - Pour une phrase complète, retourne la clause FOL et ajoute `UneHeureApresCrime(h+1)` dès que `HeureCrime(h)` est reçu.
   - Pour `Oui` (`1`), transforme la réponse en `expected_fact` (issu de la question fermée posée).
   - Pour `Non` (`2`), n'ajoute aucune clause et signale le rejet (`status="no"`).
4. **`apply_to_system(sentence, board, engine, expected_fact=None)`** : injecte les nouvelles clauses dans `CrimeInference` (sans doublon) et met à jour `ManorBoard` en parallèle.
5. **`load_initial_facts_into_system(board, engine)`** : charge [faits_initiaux.txt](faits_initiaux.txt) au démarrage.

---

## 3. Générateur dynamique de questions ([question_generator.py](question_generator.py))

La classe `QuestionGenerator` inspecte l'état de `ManorBoard` et de `CrimeInference` pour poser la question la plus utile via `next_question(board, engine)` :

1. **Faits de base manquants** : victime, lieu ou heure du décès, puis indice médico-légal si l'agent est sur la scène du crime.
2. **Pièce courante (`board.current_room()`)** :
   - Si un suspect est déjà identifié (`get_suspect()`) et que l'agent est sur la scène du crime → question **Oui/Non** pour confirmer sa présence à `H` (`21h`).
   - Si aucune arme n'est encore enregistrée dans la pièce courante → question ouverte (*« Quelle arme se trouve dans ... ? »*).
   - Si l'arme du crime se trouve dans la pièce courante → question **Oui/Non** ciblée sur un suspect déjà aperçu sur la scène à `H`, sinon question ouverte sur `H+1` (*« Qui était dans ... à 22h ? »*).
   - Sinon, question ouverte sur la présence à l'heure du crime `H`.
3. **Questions globales** : si la pièce courante est complète, cherche les faits manquants dans les autres pièces ou pour les suspects sans horaire connu.

`record_response(question, result)` mémorise les questions posées et les faits rejetés (`Non` / `2`) afin d'éviter toute boucle. Dès que `engine.get_final_conclusion()` est disponible, `next_question()` retourne `None`.

---

## 4. Interface console et intégration P4 ([console_ui.py](console_ui.py))

`console_ui.py` fournit l'affichage écran (Critère #1.3), la saisie clavier (Critère #1.2) et la fonction `ask(question) -> str`.

Exemple de boucle minimale pour **P4** dans `main.py` :

```python
from console_ui import ask, display_conclusion, display_parsed_feedback, display_room_entry
from inference_engine import CrimeInference
from nlp_parser import FrenchFOLParser
from question_generator import QuestionGenerator
from world import ManorBoard

board = ManorBoard()
engine = CrimeInference()
parser = FrenchFOLParser()
generator = QuestionGenerator()

parser.load_initial_facts_into_system(board, engine)

while not engine.get_final_conclusion():
    display_room_entry(board)
    question = generator.next_question(board, engine)
    if question is None:
        break
    answer = ask(question)  # P4 peut brancher ici clavier, micro ou touches 1/2
    result = parser.apply_to_system(
        answer, board, engine, expected_fact=question.get("expected_fact")
    )
    generator.record_response(question, result)
    display_parsed_feedback(result)

display_conclusion(engine.get_final_conclusion(), engine.get_innocent())
```

---

## 5. Vérification de P3

Depuis `LABO3/` :

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Les tests P3 ([test_nlp_parser.py](tests/test_nlp_parser.py), [test_question_generator.py](tests/test_question_generator.py), [test_console_ui.py](tests/test_console_ui.py)) couvrent toutes les grammaires, le chargement de `faits_initiaux.txt`, la tolérance casse/accents, le mécanisme Oui/Non (`1`/`2`), le rejet d'hypothèse et des enquêtes complètes avec différents coupables et ordres de visite.

