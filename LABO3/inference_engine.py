from aima.logic import *
from constants import *


class CrimeInference:
    """Base de connaissances en logique du premier ordre (AIMA) pour trouver qui, quoi, où et quand"""

    def __init__(self):
        self.clauses = []
        self.initialize_KB()
        self.inference_rules()
        self.crime_kb = FolKB(self.clauses)

    def initialize_KB(self):
        """Faits de base sur le monde, vrais pour toutes les enquêtes"""
        # PieceDifferente(Bureau, Cuisine), etc. Sert pour les alibis
        for r1 in ROOMS:
            for r2 in ROOMS:
                if r1 != r2:
                    self.clauses.append(expr(f"PieceDifferente({r1},{r2})"))

        for r1 in WEAPONS:
            for r2 in WEAPONS:
                if r1 != r2:
                    self.clauses.append(expr(f"ArmeDifferente({r1},{r2})"))

        for weapon in WEAPONS:
            self.clauses.append(expr(f"Arme({weapon})"))
        for room in ROOMS:
            self.clauses.append(expr(f"Piece({room})"))
        for person in ALL_PERSONS:
            self.clauses.append(expr(f"Personne({person})"))

        # Chaque arme donne une façon de tuer, et chaque façon laisse un indice sur le corps
        # ex. la corde -> étranglement -> marques au cou
        weapon_clues = [
            ("Corde", "Etranglement", "MarqueCou"),
            ("Poignard", "CoupLame", "PlaieLame"),
            ("Revolver", "CoupFeu", "ImpactBalle"),
            ("Chandelier", "CoupChandelier", "TraceCire"),
            ("Cle", "CoupCle", "TraceGraisse"),
            ("Matraque", "CoupMatraque", "Hematome"),
        ]
        for weapon, method, clue in weapon_clues:
            self.clauses.append(expr(f"Arme_Methode({weapon},{method})"))
            self.clauses.append(expr(f"Indice_Methode({clue},{method})"))

    def inference_rules(self):
        """Les règles pour déduire le crime"""
        # La pièce où est le mort, c'est la pièce du crime
        self.clauses.append(expr('EstMort(x) & Personne_Piece(x, y) ==> PieceCrime(y)'))

        # L'indice sur le corps donne la méthode, et la méthode donne l'arme
        self.clauses.append(expr(
            'EstMort(x) & IndiceVictime(x,i) & Indice_Methode(i,m) & Arme_Methode(a,m) ==> ArmeCrime(a)'))
        self.clauses.append(expr('ArmeCrime(a) & Arme_Methode(a,m) ==> MethodeCrime(m)'))

        # Le mort est la victime, et il est innocent (pas de suicide)
        self.clauses.append(expr('EstMort(x) ==> Victime(x)'))
        self.clauses.append(expr('EstMort(x) ==> Innocent(x)'))

        # Quelqu'un de vivant qui était dans une autre pièce à l'heure du crime a un alibi
        self.clauses.append(expr(
            'EstVivant(p) & HeureCrime(h) & Personne_Piece_Heure(p,r2,h) & PieceCrime(r1)'
            ' & PieceDifferente(r1,r2) ==> Innocent(p)'))

        # Quelqu'un de vivant trouvé une heure après le crime dans la pièce où est l'arme du crime
        # (pas la scène) est suspect
        self.clauses.append(expr(
            'EstVivant(p) & UneHeureApresCrime(h1) & Personne_Piece_Heure(p,r2,h1) & PieceCrime(r1)'
            ' & PieceDifferente(r1,r2) & ArmeCrime(a) & Arme_Piece(a,r2) ==> Suspect(p)'))

        # Le suspect qui était sur la scène à l'heure du crime, c'est le meurtrier
        self.clauses.append(expr(
            'Suspect(p) & PieceCrime(r) & HeureCrime(h) & Personne_Piece_Heure(p,r,h) ==> Meurtrier(p)'))

    def add_clause(self, clause_string):
        """Ajoute un fait à la base"""
        self.crime_kb.tell(expr(clause_string))

    def ask_value(self, query):
        """Pose une question à la base, ex. 'Victime(x)'. Retourne la valeur de x ou False"""
        result = self.crime_kb.ask(expr(query))
        return result[x] if result else False

    def get_victim(self):
        return self.ask_value('Victime(x)')

    def get_crime_room(self):
        return self.ask_value('PieceCrime(x)')

    def get_crime_weapon(self):
        return self.ask_value('ArmeCrime(x)')

    def get_crime_method(self):
        return self.ask_value('MethodeCrime(x)')

    def get_crime_hour(self):
        return self.ask_value('HeureCrime(x)')

    def get_crime_hour_plus_one(self):
        return self.ask_value('UneHeureApresCrime(x)')

    def get_suspect(self):
        return self.ask_value('Suspect(x)')

    def get_culprit(self):
        return self.ask_value('Meurtrier(x)')

    def get_innocent(self):
        """Tous les innocents, sans doublons"""
        res = []
        for elt in fol_bc_ask(self.crime_kb, expr('Innocent(x)')):
            if elt[x] not in res:
                res.append(elt[x])
        return res

    def get_final_conclusion(self):
        """La phrase finale si on sait tout, sinon False"""
        culprit = self.get_culprit()
        victim = self.get_victim()
        room = self.get_crime_room()
        weapon = self.get_crime_weapon()
        hour = self.get_crime_hour()
        if False in (culprit, victim, room, weapon, hour):
            return False

        culprit, victim, room, weapon = str(culprit), str(victim), str(room), str(weapon)
        room_article = "la" if room in {"Cuisine", "Chambre", "Cave", "Veranda"} else "le"
        weapon_article = "une" if weapon in {"Corde", "Cle", "Matraque"} else "un"
        return (
            f"{DISPLAY_NAMES[culprit]} a tué {DISPLAY_NAMES[victim]} dans {room_article} "
            f"{DISPLAY_NAMES[room]} avec {weapon_article} {DISPLAY_NAMES[weapon]} à {hour}h"
        )
