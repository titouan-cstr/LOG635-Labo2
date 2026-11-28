"""Tests unitaires pour l'interface console P3 (`console_ui.py`)."""

from io import StringIO
import unittest
from unittest.mock import patch

import console_ui
from world import ManorBoard


class TestConsoleUI(unittest.TestCase):
    """Vérifie l'affichage écran (Critère #1.3) et l'API `ask` (Critère #1.2)."""

    def test_display_room_entry_and_conclusion(self):
        board = ManorBoard()
        board.move_to("Veranda")

        with patch("sys.stdout", new_callable=StringIO) as buf:
            console_ui.display_room_entry(board)
            console_ui.display_conclusion(
                "Colonel Moutarde a tué Monsieur Black dans le bureau avec une corde à 21h",
                innocents=["Pervenche"],
            )
            output = buf.getvalue()

        self.assertIn("véranda", output)
        self.assertIn("6/6", output)
        self.assertIn("Affaire résolue", output)
        self.assertIn("Madame Pervenche", output)

    def test_ask_displays_question_and_returns_user_input(self):
        question = {
            "key": "confirm_weapon_room:Moutarde:Cave:22",
            "text": "Est-ce que Colonel Moutarde était dans la cave à 22h ?",
            "kind": "yes_no",
            "expected_fact": "Personne_Piece_Heure(Moutarde,Cave,22)",
            "target_room": "Cave",
        }

        with patch("sys.stdout", new_callable=StringIO) as buf:
            answer = console_ui.ask(question, input_fn=lambda _: " 1 ")
            output = buf.getvalue()

        self.assertEqual(answer, "1")
        self.assertIn("Est-ce que Colonel Moutarde", output)
        self.assertIn("[1] Oui", output)
        self.assertIn("[2] Non", output)


if __name__ == "__main__":
    unittest.main()
