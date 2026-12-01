"""Tests P4 : enquête complète via main.Detective, avec clavier et réponses simulés.

Les entrées (flèches, touches 1/2, phrases) sont fournies par un « humain simulé »
qui connaît la vérité cachée du scénario de README_P1 et répond aux questions
générées par QuestionGenerator (P3).
"""

import contextlib
import io as stdio
import re
import unittest
from unittest import mock

import io_channels
from main import Detective, find_room

# Vérité cachée du scénario (identique à README_P1 / test_question_generator)
ROOM_WEAPONS = {
    "Cuisine": "Le chandelier est dans la cuisine",
    "Salon": "Le revolver est dans le salon",
    "Bureau": "Le poignard est dans le bureau",
    "Chambre": "La matraque est dans la chambre",
    "Cave": "La corde est dans la cave",
    "Veranda": "La clé anglaise est dans la véranda",
}
SIGHTINGS_21 = {
    "Cuisine": "Violet était dans la cuisine à 21h",
    "Salon": "Pervenche était dans le salon à 21h",
    "Bureau": "Moutarde était dans le bureau à 21h",
    "Chambre": "Leblanc était dans la chambre à 21h",
    "Cave": "Rose était dans la cave à 21h",
    "Veranda": "Olive était dans la véranda à 21h",
}


class SimulatedHuman:
    """Répond aux questions de l'IA à partir du texte de la question."""

    def __init__(self):
        self.detective = None
        self.yes_no_count = 0

    def room(self):
        return self.detective.board.current_room()

    def ask_text(self, question, speak=True):
        if question and "Où suis-je" in question:
            return f"Tu es dans la {self.room().lower()}"
        last = self.last_question
        if "Quelle arme" in last:
            return ROOM_WEAPONS[self.room()]
        if "indice" in last:
            return "Black a des marques au cou"
        if re.search(r"Qui était dans .* à 21h", last):
            return SIGHTINGS_21[self.room()]
        if re.search(r"Qui était dans .*cave à 22h", last):
            return "Moutarde était dans la cave à 22h"
        return ""  # je ne sais pas

    def ask_yes_no(self, question):
        self.yes_no_count += 1
        if question.startswith("Veux-tu"):
            return True
        return bool(re.search(r"Moutarde était dans .*cave à 22h", question))

    def say(self, text, speak=True):
        self.last_question = text
        print(f"[IA] {text}")


class TestFullInvestigation(unittest.TestCase):
    def test_find_room(self):
        self.assertEqual(find_room("Tu es dans la véranda"), "Veranda")
        self.assertIsNone(find_room("je ne sais pas"))

    def test_scenario_reaches_conclusion(self):
        human = SimulatedHuman()
        human.last_question = ""
        keys = iter([io_channels.KEY_RIGHT] * 12)
        out = stdio.StringIO()
        with mock.patch.object(io_channels, "read_key", lambda: next(keys)), \
                mock.patch.object(io_channels, "ask_text", human.ask_text), \
                mock.patch.object(io_channels, "ask_yes_no", human.ask_yes_no), \
                mock.patch.object(io_channels, "say", human.say), \
                contextlib.redirect_stdout(out):
            detective = Detective()
            human.detective = detective
            detective.run()

        self.assertTrue(detective.solved, out.getvalue()[-2000:])
        self.assertIn("Colonel Moutarde a tué Monsieur Black dans le bureau avec une corde à 21h",
                      out.getvalue())


if __name__ == "__main__":
    unittest.main()
