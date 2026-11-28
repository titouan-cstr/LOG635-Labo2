"""Module d'analyse syntaxique et sémantique (NLP)

Traduit des phrases simples en français en expressions de logique du premier
ordre (FOL) à l'aide des grammaires `.fcfg` de NLTK, gère les réponses
Oui/Non liées à une question posée et synchronise `ManorBoard` avec
`CrimeInference`.
"""

import re
from pathlib import Path

import nltk
from aima.logic import expr

from constants import GRAMMARS_DIR, INITIAL_FACTS_FILE, VICTIM
from world import load_initial_facts


class FrenchFOLParser:
    """Analyseur français -> FOL basé sur les grammaires `.fcfg` du projet."""

    def __init__(self, grammars_dir=GRAMMARS_DIR):
        """Charge toutes les grammaires `.fcfg` présentes dans `grammars_dir`.

        Args:
            grammars_dir: Chemin du dossier contenant les fichiers `.fcfg`.
        """
        self.grammars_dir = Path(grammars_dir)
        if not self.grammars_dir.is_dir():
            raise FileNotFoundError(f"Dossier de grammaires introuvable : {self.grammars_dir}")

        self.grammars = {}
        for path in sorted(self.grammars_dir.glob("*.fcfg")):
            with path.open("r", encoding="utf-8") as handle:
                self.grammars[path.stem] = nltk.grammar.FeatureGrammar.fromstring(handle.read())

        if not self.grammars:
            raise ValueError(f"Aucune grammaire .fcfg trouvée dans : {self.grammars_dir}")

    @staticmethod
    def normalize(sentence):
        """Nettoie une phrase française avant l'analyse par NLTK.

        Supprime les espaces superflus et la ponctuation finale, et uniformise
        les heures écrites avec espace (ex. `21 h` -> `21h`).
        """
        if not isinstance(sentence, str):
            return ""
        cleaned = " ".join(sentence.strip().split())
        cleaned = cleaned.rstrip(".!?;,").lower()
        cleaned = re.sub(r"\b(\d{1,2})\s+h(?:eures?)?\b", r"\1h", cleaned)
        return cleaned.strip()

    def parse_to_fol(self, sentence, grammar_name=None):
        """Convertit une phrase française en expression FOL.

        Args:
            sentence: Phrase saisie par l'utilisateur ou lue depuis un fichier.
            grammar_name: Nom optionnel (sans `.fcfg`) pour cibler une grammaire.

        Returns:
            Chaîne FOL (ex. `'Arme_Piece(Corde,Cave)'`), ou `None` si aucune
            grammaire ne reconnaît la phrase.
        """
        cleaned = self.normalize(sentence)
        if not cleaned:
            return None

        if grammar_name is not None:
            if grammar_name not in self.grammars:
                raise KeyError(f"Grammaire inconnue : {grammar_name!r}")
            candidates = [(grammar_name, self.grammars[grammar_name])]
        else:
            candidates = list(self.grammars.items())

        for _, grammar in candidates:
            try:
                results = nltk.interpret_sents([cleaned], grammar)[0]
            except ValueError:
                # NLTK lève ValueError si un mot de la phrase est absent du lexique
                continue
            if results:
                _, semrep = results[0]
                return str(semrep)

        return None

    def resolve_answer(self, sentence, expected_fact=None):
        """Interprète une phrase ou une réponse Oui/Non dans son contexte.

        Args:
            sentence: Réponse reçue (texte libre, voix ou `'1'`/`'2'`).
            expected_fact: Clause FOL associée si la dernière question était
                une question fermée Oui/Non (ex. `'Personne_Piece_Heure(Moutarde,Cave,22)'`).

        Returns:
            Dictionnaire avec les clés :
            - `status`: `'fact'`, `'yes'`, `'yes_without_context'`, `'no'` ou `'unrecognized'`
            - `fol`: expression FOL brute produite par la grammaire (ou `None`)
            - `clauses`: liste des clauses FOL à ajouter dans `CrimeInference`
            - `answer`: `True` pour Oui, `False` pour Non, `None` sinon
        """
        fol = self.parse_to_fol(sentence)
        if fol is None:
            return {
                "status": "unrecognized",
                "fol": None,
                "clauses": [],
                "answer": None,
            }

        if fol == "Reponse(Oui)":
            if expected_fact:
                clauses = self._expand_derived_clauses(expected_fact)
                return {
                    "status": "yes",
                    "fol": fol,
                    "clauses": clauses,
                    "answer": True,
                }
            return {
                "status": "yes_without_context",
                "fol": fol,
                "clauses": [],
                "answer": True,
            }

        if fol == "Reponse(Non)":
            return {
                "status": "no",
                "fol": fol,
                "clauses": [],
                "answer": False,
            }

        return {
            "status": "fact",
            "fol": fol,
            "clauses": self._expand_derived_clauses(fol),
            "answer": None,
        }

    @staticmethod
    def _expand_derived_clauses(clause):
        """Ajoute `UneHeureApresCrime(h+1)` lorsqu'une clause `HeureCrime(h)` est reçue."""
        clauses = [clause]
        match = re.fullmatch(r"HeureCrime\((\d{1,2})\)", clause.replace(" ", ""))
        if match:
            hour = int(match.group(1))
            next_hour = (hour % 24) + 1
            clauses.append(f"UneHeureApresCrime({next_hour})")
        return clauses

    @staticmethod
    def _find_person_room(board, person):
        """Retourne la pièce actuelle de `person` sur le plateau, ou la pièce courante."""
        for room in board.get_room_order():
            if person in board.get_persons_in_room(room):
                return room
        return board.current_room()

    def _sync_board_from_fol(self, clause, board):
        """Synchronise l'état de `ManorBoard` (P1) à partir d'une clause FOL."""
        compact = clause.replace(" ", "")

        match = re.fullmatch(r"EstMort\((\w+)\)", compact)
        if match:
            board.set_person_status(match.group(1), "mort")
            return

        match = re.fullmatch(r"EstVivant\((\w+)\)", compact)
        if match:
            board.set_person_status(match.group(1), "vivant")
            return

        match = re.fullmatch(r"HeureCrime\((\d{1,2})\)", compact)
        if match:
            victim = board.get_summary().get("victim") or VICTIM
            board.set_person_status(victim, "mort", hour=int(match.group(1)))
            return

        match = re.fullmatch(r"Personne_Piece\((\w+),(\w+)\)", compact)
        if match:
            board.place_person(match.group(1), room=match.group(2))
            return

        match = re.fullmatch(r"Personne_Piece_Heure\((\w+),(\w+),(\d{1,2})\)", compact)
        if match:
            board.place_person(match.group(1), room=match.group(2), hour=int(match.group(3)))
            return

        match = re.fullmatch(r"Arme_Piece\((\w+),(\w+)\)", compact)
        if match:
            board.place_weapon(match.group(1), room=match.group(2))
            return

        match = re.fullmatch(r"IndiceVictime\((\w+),(\w+)\)", compact)
        if match:
            person, clue = match.group(1), match.group(2)
            room = self._find_person_room(board, person)
            board.record_clue(clue, room=room)

    def apply_to_system(self, sentence, board, engine, expected_fact=None):
        """Analyse une phrase, ajoute les clauses à `engine` et met à jour `board`.

        Args:
            sentence: Phrase française ou réponse `'Oui'`/`'Non'`/`'1'`/`'2'`.
            board: Instance de `ManorBoard`.
            engine: Instance de `CrimeInference`.
            expected_fact: Clause FOL attendue si on répond à une question Oui/Non.

        Returns:
            Résultat retourné par `resolve_answer` enrichi des clauses réellement ajoutées.
        """
        result = self.resolve_answer(sentence, expected_fact=expected_fact)
        added = []
        for clause in result["clauses"]:
            parsed_expr = expr(clause)
            if parsed_expr not in engine.crime_kb.clauses:
                engine.add_clause(clause)
                added.append(clause)
            self._sync_board_from_fol(clause, board)

        result["added_clauses"] = added
        return result

    def load_initial_facts_into_system(self, board, engine, filepath=INITIAL_FACTS_FILE):
        """Charge le fichier `.txt` initial et injecte chaque fait dans `board` et `engine`."""
        facts = load_initial_facts(filepath)
        results = []
        for fact in facts:
            res = self.apply_to_system(fact, board, engine)
            if res["status"] == "unrecognized":
                raise ValueError(f"Fait initial non reconnu par les grammaires : {fact!r}")
            results.append(res)
        return results

