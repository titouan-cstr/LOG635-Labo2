# Classe CrimeInference

from aima.logic import *
from constants import *

# Permet d'inferer qui est le meurtrier, quand, comment, où il a tué.
class CrimeInference:

    def __init__(self):
        self.weapons = WEAPONS
        self.rooms = ROOMS
        self.persons = PERSONS + [VICTIM]
        
        # Liste de clauses (faits) qui seront stockées dans la base de connaissance.
        self.clauses = []        
        
        self.base_clauses()
        self.initialize_KB()
        self.inference_rules()
        
        # Base de connaissances (First-order logic - FOL)
        self.crime_kb = FolKB(self.clauses)

    # Déclaration dans la logique du premier ordre
    def base_clauses(self):
        # Le paramètre est une arme
        self.arme_clause = 'Arme({})'
        
        # Le paramètre est une pièce
        self.piece_clause = 'Piece({})'
        
        # Le paramètre est une persone
        self.personne_clause = 'Personne({})'

        # paramètre 1 : arme; paramètre 2 : pièce
        # p.ex.: Le couteau se trouve dans la cuisine
        self.weapon_room_clause = 'Arme_Piece({},{})'

        # paramètre 1 : personne; paramètre 2 : pièce; paramètre 3 : heure
        # p.ex.: Mustart était dans la cuisine à 11h00
        self.person_room_hour_clause = 'Personne_Piece_Heure({}, {}, {})'

        # paramètre 1 : personne; paramètre 2 : piece
        # p.ex.: Mustard se trouve dans la cuisine
        self.person_room_clause = 'Personne_Piece({}, {})'

        # paramète 1 : personne
        # p. ex.: Mustard est mort
        self.dead_clause = 'EstMort({})'
        
        # paramète 1 : personne
        # p. ex.: Mustard est vivant
        self.alive_clause = 'EstVivant({})'

        # paramètre 1 : personne
        # p. ex.: Mustard est la victime
        self.victim_clause = 'Victime({})'

        # paramètre 1 : personne; paramètre 2 : indice médico-légal
        # p. ex.: Black a une plaie par lame -> IndiceVictime(Black, PlaieLame)
        self.victim_clue_clause = 'IndiceVictime({}, {})'

        # paramètre 1 : piece; paramètre 2 : piece
        self.room_different_clause = 'PieceDifferente({},{})'

        # paramètre 1 : piece; paramètre 2 : piece
        self.weapon_different_clause = 'ArmeDifferente({},{})'

        # paramètre 1 : heure
        self.crime_hour_clause = 'HeureCrime({})'

        # paramètre 1 : heure
        self.crime_hour_plus_one_clause = 'UneHeureApresCrime({})'

    def initialize_KB(self):
        # Clause pour differencier les pièces
        for i in range(len(self.rooms)):
            for j in range(len(self.rooms)):
                if i != j:
                    # Le bureau est different de la cuisine = PieceDifferente(Bureau, Cuisine)
                    self.clauses.append(expr(self.room_different_clause.format(self.rooms[i], self.rooms[j])))

        # Clause pour differencier les armes
        for i in range(len(self.weapons)):
            for j in range(len(self.weapons)):
                if i != j:
                    # Le couteau est different de la corde = ArmeDifferente(Couteau, Corde)
                    self.clauses.append(expr(self.weapon_different_clause.format(self.weapons[i], self.weapons[j])))

        # Initialiser KB sur Armes, Pieces, Personnes
        for weapon in self.weapons:
            # Le couteau est une arme = Arme(Couteau)
            self.clauses.append(expr(self.arme_clause.format(weapon)))

        for room in self.rooms:
            # La cuisine est une pièce = Piece(Cuisine)
            self.clauses.append(expr(self.piece_clause.format(room)))

        for person in self.persons:
            # Mustar est une personne = Personne(Mustard)
            self.clauses.append(expr(self.personne_clause.format(person)))

        # Connaissances de base : associe chaque indice médico-légal à une méthode
        # et à une arme correspondante (une par arme du manoir).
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
    
    # Expressions dans la logique du premier ordre permettant de déduire les caractéristiques du meurtre
    def inference_rules(self):
        # Determine la piece du crime
        self.clauses.append(expr('EstMort(x) & Personne_Piece(x, y) ==> PieceCrime(y)'))

        # L'indice et la méthode permettent d'inférer l'arme sans prendre
        # automatiquement toutes les armes présentes dans la pièce du crime.
        self.clauses.append(expr(
            'EstMort(x) & IndiceVictime(x,i) & Indice_Methode(i,m) & Arme_Methode(a,m) ==> ArmeCrime(a)'))
        self.clauses.append(expr('ArmeCrime(a) & Arme_Methode(a,m) ==> MethodeCrime(m)'))

        # Si la personne est morte alors elle est la victime et ce n'est pas un suicide
        self.clauses.append(expr('EstMort(x) ==> Victime(x)'))

        # Si la personne est morte alors elle est innocente et ce n'est pas un suicide
        self.clauses.append(expr('EstMort(x) ==> Innocent(x)'))

        # Une personne vivante située ailleurs à l'heure du crime a un alibi.
        self.clauses.append(expr(
            'EstVivant(p) & HeureCrime(h) & Personne_Piece_Heure(p,r2,h) & PieceCrime(r1)'
            ' & PieceDifferente(r1,r2) ==> Innocent(p)'))

        # Une personne vivante retrouvée avec l'arme du crime après le meurtre
        # est suspecte si elle est dans une pièce autre que la scène du crime.
        self.clauses.append(expr(
            'EstVivant(p) & UneHeureApresCrime(h1) & Personne_Piece_Heure(p,r2,h1) & PieceCrime(r1)'
            ' & PieceDifferente(r1,r2) & ArmeCrime(a) & Arme_Piece(a,r2) ==> Suspect(p)'))

        # Parmi les suspects, celui qui était sur la scène à l'heure du crime est le meurtrier.
        self.clauses.append(expr(
            'Suspect(p) & PieceCrime(r) & HeureCrime(h) & Personne_Piece_Heure(p,r,h) ==> Meurtrier(p)'))

    # Ajouter des clauses, c'est-à-dire des faits, à la base de connaissances
    def add_clause(self, clause_string):
        self.crime_kb.tell(expr(clause_string))

    # Demander à la base de connaissances qui est la victime
    def get_victim(self):
        result = self.crime_kb.ask(expr('Victime(x)'))
        if not result:
            return False
        else:
            return result[x]
        
    # Demander à la base de connaissances la pièce du meurtre
    def get_crime_room(self):
        result = self.crime_kb.ask(expr('PieceCrime(x)'))
        if not result:
            return False
        else:
            return result[x]

    # Demander à la base de connaissances l'arme du meurtrier
    def get_crime_weapon(self):
        result = self.crime_kb.ask(expr('ArmeCrime(x)'))
        if not result:
            return result
        else:
            return result[x]

    def get_crime_method(self):
        result = self.crime_kb.ask(expr('MethodeCrime(x)'))
        if not result:
            return result
        else:
            return result[x]

    # Demander à la base de connaissances l'heure du meurtre
    def get_crime_hour(self):
        result = self.crime_kb.ask(expr('HeureCrime(x)'))
        if not result:
            return result
        else:
            return result[x]

    def get_crime_hour_plus_one(self):
        result = self.crime_kb.ask(expr('UneHeureApresCrime(x)'))
        if not result:
            return result
        else:
            return result[x]
    
    # Demander à la base de connaissances le suspect
    def get_suspect(self):
        result = self.crime_kb.ask(expr('Suspect(x)'))
        if not result:
            return result
        else:
            return result[x]

    def get_culprit(self):
        result = self.crime_kb.ask(expr('Meurtrier(x)'))
        if not result:
            return result
        else:
            return result[x]

    # Demander à la base de connaissances la liste d'innocents
    def get_innocent(self):
        result = list(fol_bc_ask(self.crime_kb, expr('Innocent(x)')))
        res = []

        for elt in result:
            if not res.__contains__(elt[x]):
                res.append(elt[x])
        return res

    def get_final_conclusion(self):
        """Retourne la conclusion demandée, ou False si les faits sont incomplets."""
        culprit = self.get_culprit()
        victim = self.get_victim()
        room = self.get_crime_room()
        weapon = self.get_crime_weapon()
        hour = self.get_crime_hour()

        if any(value is False for value in (culprit, victim, room, weapon, hour)):
            return False

        culprit = str(culprit)
        victim = str(victim)
        room = str(room)
        weapon = str(weapon)

        room_article = "la" if room in {"Cuisine", "Chambre", "Veranda"} else "le"
        weapon_article = "une" if weapon in {"Corde", "Cle", "Matraque"} else "un"
        return (
            f"{DISPLAY_NAMES[culprit]} a tué {DISPLAY_NAMES[victim]} dans {room_article} "
            f"{DISPLAY_NAMES[room]} avec {weapon_article} {DISPLAY_NAMES[weapon]} à {hour}h"
        )