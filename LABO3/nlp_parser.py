import re
from pathlib import Path

import nltk
from aima.logic import expr

from constants import GRAMMARS_DIR, INITIAL_FACTS_FILE


class FrenchFOLParser:
    """Transforme une phrase en français en logique du premier ordre avec les grammaires .fcfg"""

    def __init__(self):
        # On charge toutes les grammaires du dossier
        self.grammars = []
        for path in sorted(Path(GRAMMARS_DIR).glob("*.fcfg")):
            text = path.read_text(encoding="utf-8")
            self.grammars.append(nltk.grammar.FeatureGrammar.fromstring(text))

    @staticmethod
    def normalize(sentence):
        """Met la phrase en minuscule, enlève la ponctuation à la fin et colle les heures (21 h -> 21h)"""
        cleaned = " ".join(sentence.split()).rstrip(".!?;,").lower()
        return re.sub(r"\b(\d{1,2})\s+h(?:eures?)?\b", r"\1h", cleaned)

    def parse_to_fol(self, sentence):
        """Essaie chaque grammaire. Retourne la logique de la 1ere qui marche, sinon None"""
        cleaned = self.normalize(sentence)
        for grammar in self.grammars:
            try:
                results = nltk.interpret_sents([cleaned], grammar)[0]
            except ValueError:
                # Ça arrive quand un mot n'est pas dans la grammaire
                continue
            if results:
                return str(results[0][1])
        return None

    def resolve_answer(self, sentence, expected_fact=None):
        """Interprète la réponse.
        Pour un oui, on ajoute le fait de la question (expected_fact).
        Pour un non, on n'ajoute rien.
        Sinon c'est un fait normal.
        """
        fol = self.parse_to_fol(sentence)
        if fol is None:
            return {"status": "unrecognized", "clauses": []}
        if fol == "Reponse(Oui)":
            clauses = self.expand_clauses(expected_fact) if expected_fact else []
            return {"status": "yes", "clauses": clauses}
        if fol == "Reponse(Non)":
            return {"status": "no", "clauses": []}
        return {"status": "fact", "clauses": self.expand_clauses(fol)}

    @staticmethod
    def expand_clauses(clause):
        """Si on apprend l'heure du crime h, on ajoute aussi UneHeureApresCrime(h+1)"""
        clauses = [clause]
        match = re.fullmatch(r"HeureCrime\((\d+)\)", clause)
        if match:
            clauses.append(f"UneHeureApresCrime({int(match.group(1)) + 1})")
        return clauses

    @staticmethod
    def update_board(clause, board):
        """Met aussi le plateau à jour pour les positions des personnes et des armes"""
        compact = clause.replace(" ", "")
        match = re.fullmatch(r"Personne_Piece_Heure\((\w+),(\w+),(\d+)\)", compact)
        if match:
            board.place_person(match.group(1), match.group(2), int(match.group(3)))
        match = re.fullmatch(r"Arme_Piece\((\w+),(\w+)\)", compact)
        if match:
            board.place_weapon(match.group(1), match.group(2))

    def apply_to_system(self, sentence, board, engine, expected_fact=None):
        """Analyse la phrase et ajoute les nouveaux faits au moteur et au plateau"""
        result = self.resolve_answer(sentence, expected_fact)
        result["added_clauses"] = []
        for clause in result["clauses"]:
            if expr(clause) not in engine.crime_kb.clauses:
                engine.add_clause(clause)
                result["added_clauses"].append(clause)
            self.update_board(clause, board)
        return result

    def load_initial_facts_into_system(self, board, engine):
        """Lit le fichier des faits de départ (une phrase par ligne, # = commentaire)"""
        results = []
        for line in Path(INITIAL_FACTS_FILE).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            result = self.apply_to_system(line, board, engine)
            if result["status"] == "unrecognized":
                raise ValueError(f"Fait de départ pas compris : {line}")
            results.append(result)
        return results
