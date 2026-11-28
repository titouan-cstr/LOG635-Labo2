"""Vérifie les déductions de P2 avec le scénario de référence."""

import unittest

from inference_engine import CrimeInference


def build_scenario():
    engine = CrimeInference()
    facts = [
        "EstMort(Black)",
        "Personne_Piece(Black,Bureau)",
        "HeureCrime(21)",
        "UneHeureApresCrime(22)",
        "IndiceVictime(Black,MarqueCou)",
        "Arme_Piece(Chandelier,Cuisine)",
        "Arme_Piece(Revolver,Salon)",
        "Arme_Piece(Poignard,Bureau)",
        "Arme_Piece(Matraque,Chambre)",
        "Arme_Piece(Corde,Cave)",
        "Arme_Piece(Cle,Veranda)",
    ]
    at_crime_hour = {
        "Moutarde": "Bureau",
        "Rose": "Salon",
        "Violet": "Cuisine",
        "Pervenche": "Salon",
        "Olive": "Veranda",
        "Leblanc": "Chambre",
    }
    one_hour_later = {
        "Moutarde": "Cave",
        "Rose": "Salon",
        "Violet": "Cuisine",
        "Pervenche": "Bureau",
        "Olive": "Veranda",
        "Leblanc": "Chambre",
    }

    facts.extend(f"EstVivant({person})" for person in at_crime_hour)
    facts.extend(
        f"Personne_Piece_Heure({person},{room},21)"
        for person, room in at_crime_hour.items()
    )
    facts.extend(
        f"Personne_Piece_Heure({person},{room},22)"
        for person, room in one_hour_later.items()
    )
    for fact in facts:
        engine.add_clause(fact)
    return engine


class TestCrimeInference(unittest.TestCase):
    def test_reference_scenario_produces_the_expected_conclusion(self):
        engine = build_scenario()

        self.assertEqual(str(engine.get_victim()), "Black")
        self.assertEqual(str(engine.get_crime_room()), "Bureau")
        self.assertEqual(str(engine.get_crime_weapon()), "Corde")
        self.assertEqual(str(engine.get_crime_method()), "Etranglement")
        self.assertEqual(str(engine.get_crime_hour()), "21")
        self.assertEqual(str(engine.get_suspect()), "Moutarde")
        self.assertEqual(str(engine.get_culprit()), "Moutarde")
        self.assertEqual(
            engine.get_final_conclusion(),
            "Colonel Moutarde a tué Monsieur Black dans le bureau "
            "avec une corde à 21h",
        )

    def test_pervenche_is_innocent_due_to_her_alibi(self):
        engine = build_scenario()
        innocents = {str(person) for person in engine.get_innocent()}

        self.assertIn("Pervenche", innocents)
        self.assertNotEqual(str(engine.get_suspect()), "Pervenche")

    def test_weapon_in_the_crime_room_is_not_enough_to_identify_it(self):
        engine = CrimeInference()
        for fact in (
            "EstMort(Black)",
            "Personne_Piece(Black,Bureau)",
            "Arme_Piece(Poignard,Bureau)",
        ):
            engine.add_clause(fact)

        self.assertFalse(engine.get_crime_weapon())
        self.assertFalse(engine.get_final_conclusion())

    def test_missing_facts_do_not_produce_a_final_conclusion(self):
        self.assertFalse(CrimeInference().get_final_conclusion())

    def test_alternative_weapon_clue_deduces_different_culprit(self):
        engine = CrimeInference()
        for fact in (
            "EstMort(Black)",
            "Personne_Piece(Black,Salon)",
            "HeureCrime(20)",
            "UneHeureApresCrime(21)",
            "IndiceVictime(Black,PlaieLame)",
            "Arme_Piece(Poignard,Cuisine)",
            "EstVivant(Rose)",
            "Personne_Piece_Heure(Rose,Salon,20)",
            "Personne_Piece_Heure(Rose,Cuisine,21)",
        ):
            engine.add_clause(fact)

        self.assertEqual(str(engine.get_crime_weapon()), "Poignard")
        self.assertEqual(str(engine.get_crime_method()), "CoupLame")
        self.assertEqual(str(engine.get_culprit()), "Rose")
        self.assertEqual(
            engine.get_final_conclusion(),
            "Mademoiselle Rose a tué Monsieur Black dans le salon "
            "avec un poignard à 20h",
        )


if __name__ == "__main__":
    unittest.main()
