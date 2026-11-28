"""Tests unitaires pour le parseur français -> FOL (`nlp_parser.py`)."""

import unittest

from constants import INITIAL_FACTS_FILE, PERSONS
from inference_engine import CrimeInference
from nlp_parser import FrenchFOLParser
from world import ManorBoard


class TestFrenchFOLParser(unittest.TestCase):
    """Vérifie l'analyse grammaticale, le Oui/Non et la synchro plateau + KB."""

    def setUp(self):
        self.parser = FrenchFOLParser()

    def test_parses_all_initial_facts_file_lines(self):
        """Toutes les phrases de `faits_initiaux.txt` doivent charger dans board et engine."""
        board = ManorBoard()
        engine = CrimeInference()

        results = self.parser.load_initial_facts_into_system(board, engine, INITIAL_FACTS_FILE)
        self.assertGreaterEqual(len(results), 9)

        summary = board.get_summary()
        self.assertEqual(summary["victim"], "Black")
        self.assertEqual(summary["crime_hour"], 21)
        self.assertEqual(board.get_persons_in_room("Bureau"), ["Black"])
        for suspect in PERSONS:
            self.assertEqual(summary["statuses"][suspect], "vivant")

        self.assertEqual(str(engine.get_victim()), "Black")
        self.assertEqual(str(engine.get_crime_room()), "Bureau")
        self.assertEqual(str(engine.get_crime_hour()), "21")
        self.assertEqual(str(engine.get_crime_hour_plus_one()), "22")

    def test_parses_all_six_forensic_clues_and_variants(self):
        """Chaque indice médico-légal des 6 armes produit la bonne clause FOL."""
        cases = [
            ("Black a des marques au cou.", "IndiceVictime(Black,MarqueCou)"),
            ("Monsieur Black a une plaie par lame", "IndiceVictime(Black,PlaieLame)"),
            ("Black a un impact de balle !", "IndiceVictime(Black,ImpactBalle)"),
            ("Black a des traces de cire", "IndiceVictime(Black,TraceCire)"),
            ("Black a des traces de graisse", "IndiceVictime(Black,TraceGraisse)"),
            ("Black a un hématome", "IndiceVictime(Black,Hematome)"),
        ]
        for sentence, expected in cases:
            self.assertEqual(self.parser.parse_to_fol(sentence), expected)

    def test_parses_weapons_rooms_and_timed_movements(self):
        """Gère les armes, pièces, accents, titres et espaces avant 'h'."""
        cases = [
            ("Le chandelier est dans la cuisine", "Arme_Piece(Chandelier,Cuisine)"),
            ("La clé anglaise se trouve dans la véranda", "Arme_Piece(Cle,Veranda)"),
            ("Il y a une corde dans la cave", "Arme_Piece(Corde,Cave)"),
            ("Le poignard est au bureau", "Arme_Piece(Poignard,Bureau)"),
            ("Moutarde était dans la véranda à 20 h", "Personne_Piece_Heure(Moutarde,Veranda,20)"),
            ("Colonel Moutarde se trouvait dans la cave à 22h", "Personne_Piece_Heure(Moutarde,Cave,22)"),
            ("colonel Moutarde était dans la Véranda à 20 heures", "Personne_Piece_Heure(Moutarde,Veranda,20)"),
            ("Pervenche est au salon à 21h", "Personne_Piece_Heure(Pervenche,Salon,21)"),
            ("OUI", "Reponse(Oui)"),
        ]
        for sentence, expected in cases:
            self.assertEqual(self.parser.parse_to_fol(sentence), expected)

    def test_yes_no_answers_with_expected_fact(self):
        """Oui/'1' injecte le fait candidat; Non/'2' n'ajoute rien."""
        board = ManorBoard()
        engine = CrimeInference()
        candidate = "Personne_Piece_Heure(Moutarde,Cave,22)"

        res_no = self.parser.apply_to_system("2", board, engine, expected_fact=candidate)
        self.assertEqual(res_no["status"], "no")
        self.assertFalse(res_no["answer"])
        self.assertEqual(res_no["added_clauses"], [])
        self.assertEqual(board.get_person_timeline("Moutarde"), [])

        res_yes = self.parser.apply_to_system("1", board, engine, expected_fact=candidate)
        self.assertEqual(res_yes["status"], "yes")
        self.assertTrue(res_yes["answer"])
        self.assertEqual(res_yes["added_clauses"], [candidate])
        self.assertEqual(
            board.get_person_timeline("Moutarde"),
            [{"room": "Cave", "hour": 22}],
        )

    def test_unrecognized_sentence_does_not_crash_or_mutate(self):
        """Une phrase hors grammaire retourne 'unrecognized' proprement."""
        board = ManorBoard()
        engine = CrimeInference()
        initial_clause_count = len(engine.crime_kb.clauses)

        res = self.parser.apply_to_system("Il fait beau aujourd'hui", board, engine)
        self.assertEqual(res["status"], "unrecognized")
        self.assertIsNone(res["fol"])
        self.assertEqual(res["added_clauses"], [])
        self.assertEqual(len(engine.crime_kb.clauses), initial_clause_count)

    def test_duplicate_sentence_does_not_duplicate_kb_clauses(self):
        """Répéter le même fait ne crée pas de doublon dans la base FOL."""
        board = ManorBoard()
        engine = CrimeInference()

        first = self.parser.apply_to_system("La corde est dans la cave", board, engine)
        second = self.parser.apply_to_system("La corde est dans la cave", board, engine)
        self.assertEqual(first["added_clauses"], ["Arme_Piece(Corde,Cave)"])
        self.assertEqual(second["added_clauses"], [])

    def test_end_to_end_french_investigation_reaches_final_conclusion(self):
        """Chaîne complète : faits initiaux + phrases françaises + Oui -> coupable déduit."""
        board = ManorBoard()
        engine = CrimeInference()
        self.parser.load_initial_facts_into_system(board, engine, INITIAL_FACTS_FILE)

        french_facts = [
            "Black a des marques au cou",
            "Le chandelier est dans la cuisine",
            "Le revolver est dans le salon",
            "Le poignard est dans le bureau",
            "La matraque est dans la chambre",
            "La corde est dans la cave",
            "La clé anglaise est dans la véranda",
            "Moutarde était dans le bureau à 21h",
            "Pervenche était dans le salon à 21h",
            "Pervenche était dans le bureau à 22h",
            "Rose était dans le salon à 21h",
            "Violet était dans la cuisine à 21h",
            "Olive était dans la véranda à 21h",
            "Leblanc était dans la chambre à 21h",
        ]
        for phrase in french_facts:
            res = self.parser.apply_to_system(phrase, board, engine)
            self.assertEqual(res["status"], "fact")

        # Confirmation finale par touche 1 (Oui) pour Critère #3.2
        confirm = self.parser.apply_to_system(
            "Oui",
            board,
            engine,
            expected_fact="Personne_Piece_Heure(Moutarde,Cave,22)",
        )
        self.assertEqual(confirm["status"], "yes")

        self.assertEqual(
            engine.get_final_conclusion(),
            "Colonel Moutarde a tué Monsieur Black dans le bureau avec une corde à 21h",
        )
        self.assertIn("Pervenche", {str(p) for p in engine.get_innocent()})


if __name__ == "__main__":
    unittest.main()

