"""Tests unitaires pour le générateur dynamique de questions (`question_generator.py`)."""

import unittest

from constants import INITIAL_FACTS_FILE
from inference_engine import CrimeInference
from nlp_parser import FrenchFOLParser
from question_generator import QuestionGenerator
from world import ManorBoard


class TestQuestionGenerator(unittest.TestCase):
    """Vérifie la génération de questions, la gestion du Non et la convergence."""

    def setUp(self):
        self.parser = FrenchFOLParser()
        self.generator = QuestionGenerator()

    def test_asks_forensic_clue_in_crime_room_when_missing(self):
        """Dans la scène du crime, demande l'indice médico-légal si inconnu."""
        board = ManorBoard()
        engine = CrimeInference()
        self.parser.load_initial_facts_into_system(board, engine, INITIAL_FACTS_FILE)
        board.move_to("Bureau")

        question = self.generator.next_question(board, engine)
        self.assertIsNotNone(question)
        self.assertIn("indice", question["text"].lower())
        self.assertEqual(question["target_room"], "Bureau")

    def test_generates_yes_no_question_and_handles_no_rejection(self):
        """Propose une question Oui/Non pertinente et ne la répète pas après Non."""
        board = ManorBoard()
        engine = CrimeInference()
        self.parser.load_initial_facts_into_system(board, engine, INITIAL_FACTS_FILE)

        for fact in (
            "Black a des marques au cou",
            "Moutarde était dans le bureau à 21h",
            "La corde est dans la cave",
        ):
            self.parser.apply_to_system(fact, board, engine)

        board.move_to("Cave")
        question = self.generator.next_question(board, engine)
        self.assertIsNotNone(question)
        self.assertEqual(question["kind"], "yes_no")
        self.assertEqual(question["expected_fact"], "Personne_Piece_Heure(Moutarde,Cave,22)")

        # L'utilisateur répond Non (touche 2) : on ne doit plus reposer cette hypothèse
        res = self.parser.apply_to_system("2", board, engine, expected_fact=question["expected_fact"])
        self.generator.record_response(question, res)

        next_q = self.generator.next_question(board, engine)
        self.assertIsNotNone(next_q)
        self.assertNotEqual(next_q.get("expected_fact"), question["expected_fact"])

    def test_full_automated_investigation_via_generated_questions(self):
        """Simule une partie complète guidée uniquement par `QuestionGenerator`."""
        board = ManorBoard()
        engine = CrimeInference()
        self.parser.load_initial_facts_into_system(board, engine, INITIAL_FACTS_FILE)

        # Vérité cachée du scénario (aucun lien codé en dur dans QuestionGenerator)
        room_weapons = {
            "Cuisine": "Le chandelier est dans la cuisine",
            "Salon": "Le revolver est dans le salon",
            "Bureau": "Le poignard est dans le bureau",
            "Chambre": "La matraque est dans la chambre",
            "Cave": "La corde est dans la cave",
            "Veranda": "La clé anglaise est dans la véranda",
        }
        room_sightings_21 = {
            "Cuisine": "Violet était dans la cuisine à 21h",
            "Salon": "Pervenche était dans le salon à 21h",
            "Bureau": "Moutarde était dans le bureau à 21h",
            "Chambre": "Leblanc était dans la chambre à 21h",
            "Cave": "Rose était dans la cave à 21h",
            "Veranda": "Olive était dans la véranda à 21h",
        }

        yes_no_asked = 0
        steps = 0
        for _ in range(len(board.get_room_order())):
            while steps < 30:
                q = self.generator.next_question(board, engine)
                if q is None:
                    break
                steps += 1
                room = board.current_room()

                if q["key"].startswith("clue:"):
                    answer = "Black a des marques au cou"
                elif q["key"].startswith("weapon:"):
                    answer = room_weapons[room]
                elif q["kind"] == "yes_no":
                    yes_no_asked += 1
                    expected = q["expected_fact"]
                    answer = "1" if expected == "Personne_Piece_Heure(Moutarde,Cave,22)" else "2"
                elif q["key"] == f"who_at:{room}:21":
                    answer = room_sightings_21[room]
                elif q["key"] == f"who_at:{room}:22" and room == "Cave":
                    answer = "Moutarde était dans la cave à 22h"
                else:
                    # Passe à la pièce suivante quand il n'y a plus rien de neuf ici
                    break

                res = self.parser.apply_to_system(
                    answer, board, engine, expected_fact=q["expected_fact"]
                )
                self.generator.record_response(q, res)

            if engine.get_final_conclusion():
                break
            board.next_room()

        self.assertGreaterEqual(yes_no_asked, 1)
        self.assertIsNone(self.generator.next_question(board, engine))
        self.assertEqual(
            engine.get_final_conclusion(),
            "Colonel Moutarde a tué Monsieur Black dans le bureau avec une corde à 21h",
        )

    def test_alternative_scenario_order_cave_before_bureau(self):
        """Vérifie la flexibilité quand on visite la Cave avant le Bureau et avec un autre coupable."""
        board = ManorBoard()
        engine = CrimeInference()
        self.parser.load_initial_facts_into_system(board, engine, INITIAL_FACTS_FILE)

        # On découvre d'abord une autre arme du crime (Poignard dans le Salon) et Rose à 22h
        for fact in (
            "Black a une plaie par lame",
            "Le poignard est dans le salon",
            "Rose était dans le salon à 22h",
        ):
            self.parser.apply_to_system(fact, board, engine)

        # L'IA doit demander en Oui/Non si Rose était dans le Bureau à 21h
        board.move_to("Bureau")
        q = self.generator.next_question(board, engine)
        self.assertIsNotNone(q)
        self.assertEqual(q["kind"], "yes_no")
        self.assertEqual(q["expected_fact"], "Personne_Piece_Heure(Rose,Bureau,21)")

        res = self.parser.apply_to_system("1", board, engine, expected_fact=q["expected_fact"])
        self.generator.record_response(q, res)

        self.assertIsNone(self.generator.next_question(board, engine))
        self.assertEqual(
            engine.get_final_conclusion(),
            "Mademoiselle Rose a tué Monsieur Black dans le bureau avec un poignard à 21h",
        )


if __name__ == "__main__":
    unittest.main()

