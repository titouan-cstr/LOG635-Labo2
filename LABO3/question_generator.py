"""Générateur dynamique de questions (Critère #7).

Analyse l'état actuel du plateau (`ManorBoard`) et de la base de
connaissances (`CrimeInference`) pour déterminer quelles informations
manquent encore à la résolution du crime, puis génère des questions
ouvertes ou fermées (Oui/Non).
"""

from constants import DISPLAY_NAMES, PERSONS, VICTIM

FEMININE_ROOMS = {"Cuisine", "Chambre", "Veranda"}


def format_entity(entity):
    """Retourne le nom français lisible d'une entité de `constants.py`."""
    return DISPLAY_NAMES.get(entity, entity)


def room_with_article(room):
    """Retourne le nom de la pièce précédé de son article (`la cuisine`, `le bureau`)."""
    article = "la" if room in FEMININE_ROOMS else "le"
    return f"{article} {format_entity(room)}"


class QuestionGenerator:
    """Génère la prochaine question pertinente selon les faits manquants."""

    def __init__(self):
        """Initialise la mémoire des hypothèses écartées et des questions posées."""
        self.rejected_facts = set()
        self.question_attempts = {}

    def reset(self):
        """Réinitialise l'historique des questions pour une nouvelle enquête."""
        self.rejected_facts.clear()
        self.question_attempts.clear()

    def record_response(self, question, result):
        """Met à jour l'historique interne après le traitement d'une réponse.

        Args:
            question: Dictionnaire retourné précédemment par `next_question`.
            result: Dictionnaire retourné par `FrenchFOLParser.apply_to_system`.
        """
        if not question:
            return
        key = question.get("key")
        if key:
            self.question_attempts[key] = self.question_attempts.get(key, 0) + 1

        if result and result.get("status") == "no" and question.get("expected_fact"):
            self.rejected_facts.add(question["expected_fact"])

    @staticmethod
    def _build_question(key, text, kind="open", expected_fact=None, target_room=None):
        """Construit un dictionnaire normalisé décrivant une question pour P3/P4."""
        return {
            "key": key,
            "text": text,
            "kind": kind,
            "expected_fact": expected_fact,
            "target_room": target_room,
        }

    @staticmethod
    def _as_int(value):
        """Convertit une valeur retournée par `CrimeInference` en entier si possible."""
        if value is False or value is None:
            return None
        return int(str(value))

    @staticmethod
    def _as_str(value):
        """Convertit une valeur retournée par `CrimeInference` en chaîne si présente."""
        if value is False or value is None:
            return None
        return str(value)

    @staticmethod
    def _has_sighting_at(board, person, hour):
        """Indique si `person` a déjà une position connue à `hour`."""
        return any(entry["hour"] == hour for entry in board.get_person_timeline(person))

    @staticmethod
    def _room_has_sighting_at(board, room, hour):
        """Indique si au moins une personne a été vue dans `room` à `hour`."""
        sightings = board.get_room_state(room)["sightings"]
        return any(entry["hour"] == hour for entry in sightings)

    def _suspects_without_sighting(self, board, hour, victim):
        """Retourne les suspects vivants sans position enregistrée à `hour`."""
        return [
            person
            for person in PERSONS
            if person != victim and not self._has_sighting_at(board, person, hour)
        ]

    def _candidate_base_questions(self, board, engine):
        """Génère les questions de base si `faits_initiaux.txt` est incomplet."""
        candidates = []
        victim = self._as_str(engine.get_victim())
        crime_room = self._as_str(engine.get_crime_room())
        crime_hour = self._as_int(engine.get_crime_hour())

        if victim is None:
            candidates.append(
                self._build_question(
                    key="base:victim",
                    text="Qui est la victime du meurtre ?",
                )
            )
            return candidates

        victim_label = format_entity(victim)
        if crime_room is None:
            candidates.append(
                self._build_question(
                    key="base:crime_room",
                    text=f"Dans quelle pièce {victim_label} a-t-il été retrouvé ?",
                )
            )

        if crime_hour is None:
            candidates.append(
                self._build_question(
                    key="base:crime_hour",
                    text=f"À quelle heure {victim_label} est-il mort ?",
                )
            )

        if self._as_str(engine.get_crime_weapon()) is None and crime_room is not None:
            if board.current_room() == crime_room:
                candidates.append(
                    self._build_question(
                        key=f"clue:{victim}",
                        text=f"Quel indice médico-légal observez-vous sur {victim_label} ?",
                        target_room=crime_room,
                    )
                )

        return candidates

    def _candidate_room_questions(self, board, engine, room):
        """Génère les questions liées à une pièce précise (`room`)."""
        candidates = []
        crime_room = self._as_str(engine.get_crime_room())
        crime_weapon = self._as_str(engine.get_crime_weapon())
        crime_hour = self._as_int(engine.get_crime_hour())
        next_hour = self._as_int(engine.get_crime_hour_plus_one())
        victim = self._as_str(engine.get_victim()) or VICTIM
        room_label = room_with_article(room)

        # 1. Si le suspect est déjà identifié mais qu'il manque son passage sur la scène à l'heure du crime
        suspect = self._as_str(engine.get_suspect())
        if suspect and crime_room and crime_hour is not None and room == crime_room:
            if not self._has_sighting_at(board, suspect, crime_hour):
                expected = f"Personne_Piece_Heure({suspect},{crime_room},{crime_hour})"
                if expected not in self.rejected_facts:
                    candidates.append(
                        self._build_question(
                            key=f"confirm_crime_room:{suspect}:{crime_hour}",
                            text=(
                                f"Est-ce que {format_entity(suspect)} était dans "
                                f"{room_with_article(crime_room)} à {crime_hour}h ?"
                            ),
                            kind="yes_no",
                            expected_fact=expected,
                            target_room=crime_room,
                        )
                    )

        # 2. Localiser l'arme présente dans la pièce si aucune n'y est enregistrée
        weapons_here = board.get_weapons_in_room(room)
        if not weapons_here and board.get_unlocated_weapons():
            candidates.append(
                self._build_question(
                    key=f"weapon:{room}",
                    text=f"Quelle arme se trouve dans {room_label} ?",
                    target_room=room,
                )
            )

        # 3. Si la pièce contient l'arme du crime (hors scène), vérifier qui y était à H+1
        if (
            crime_weapon
            and crime_room
            and next_hour is not None
            and room != crime_room
            and crime_weapon in weapons_here
            and self._as_str(engine.get_suspect()) is None
        ):
            # Si quelqu'un a déjà été vu sur la scène à l'heure du crime, proposer une confirmation Oui/Non
            if crime_hour is not None:
                scene_visitors = [
                    s["person"]
                    for s in board.get_room_state(crime_room)["sightings"]
                    if s["hour"] == crime_hour and s["person"] != victim
                ]
                for person in scene_visitors:
                    if not self._has_sighting_at(board, person, next_hour):
                        expected = f"Personne_Piece_Heure({person},{room},{next_hour})"
                        if expected not in self.rejected_facts:
                            candidates.append(
                                self._build_question(
                                    key=f"confirm_weapon_room:{person}:{room}:{next_hour}",
                                    text=(
                                        f"Est-ce que {format_entity(person)} était dans "
                                        f"{room_label} à {next_hour}h ?"
                                    ),
                                    kind="yes_no",
                                    expected_fact=expected,
                                    target_room=room,
                                )
                            )

            if not self._room_has_sighting_at(board, room, next_hour):
                candidates.append(
                    self._build_question(
                        key=f"who_at:{room}:{next_hour}",
                        text=f"Qui était dans {room_label} à {next_hour}h ?",
                        target_room=room,
                    )
                )

        # 4. Vérifier les passages à l'heure du crime dans la pièce courante
        if crime_hour is not None and not self._room_has_sighting_at(board, room, crime_hour):
            candidates.append(
                self._build_question(
                    key=f"who_at:{room}:{crime_hour}",
                    text=f"Qui était dans {room_label} à {crime_hour}h ?",
                    target_room=room,
                )
            )

        return candidates

    def _candidate_global_questions(self, board, engine):
        """Génère les questions globales lorsqu'il manque des faits hors pièce courante."""
        candidates = []
        victim = self._as_str(engine.get_victim()) or VICTIM
        crime_room = self._as_str(engine.get_crime_room())
        crime_weapon = self._as_str(engine.get_crime_weapon())
        crime_hour = self._as_int(engine.get_crime_hour())
        next_hour = self._as_int(engine.get_crime_hour_plus_one())

        if crime_weapon is None and crime_room is not None:
            candidates.append(
                self._build_question(
                    key=f"clue:{victim}",
                    text=f"Quel indice médico-légal observez-vous sur {format_entity(victim)} ?",
                    target_room=crime_room,
                )
            )

        # Vérifier en priorité la pièce contenant l'arme du crime ou la scène du crime
        suspect = self._as_str(engine.get_suspect())
        if suspect and crime_room and crime_hour is not None:
            if not self._has_sighting_at(board, suspect, crime_hour):
                expected = f"Personne_Piece_Heure({suspect},{crime_room},{crime_hour})"
                if expected not in self.rejected_facts:
                    candidates.append(
                        self._build_question(
                            key=f"confirm_crime_room:{suspect}:{crime_hour}",
                            text=(
                                f"Est-ce que {format_entity(suspect)} était dans "
                                f"{room_with_article(crime_room)} à {crime_hour}h ?"
                            ),
                            kind="yes_no",
                            expected_fact=expected,
                            target_room=crime_room,
                        )
                    )

        # Questions sur les autres pièces
        for room in board.get_room_order():
            if room != board.current_room():
                candidates.extend(self._candidate_room_questions(board, engine, room))

        # Questions directes sur la localisation des suspects à l'heure du crime ou H+1
        if crime_hour is not None:
            for person in self._suspects_without_sighting(board, crime_hour, victim):
                candidates.append(
                    self._build_question(
                        key=f"where:{person}:{crime_hour}",
                        text=f"Où était {format_entity(person)} à {crime_hour}h ?",
                    )
                )

        if next_hour is not None:
            for person in self._suspects_without_sighting(board, next_hour, victim):
                candidates.append(
                    self._build_question(
                        key=f"where:{person}:{next_hour}",
                        text=f"Où était {format_entity(person)} à {next_hour}h ?",
                    )
                )

        return candidates

    def next_question(self, board, engine):
        """Retourne la prochaine question à poser, ou `None` si l'enquête est résolue.

        Priorise dans l'ordre :
        1. Les faits de base manquants (victime, pièce, heure, indice médico-légal).
        2. Les questions liées à la pièce où se trouve actuellement l'agent.
        3. Les questions globales (autres pièces, positions manquantes à H et H+1).
        """
        if engine.get_final_conclusion():
            return None

        candidates = []
        candidates.extend(self._candidate_base_questions(board, engine))
        candidates.extend(self._candidate_room_questions(board, engine, board.current_room()))
        candidates.extend(self._candidate_global_questions(board, engine))

        if not candidates:
            return None

        # Dédupliquer par clé en conservant l'ordre de priorité, puis choisir la moins posée
        unique = []
        seen_keys = set()
        for item in candidates:
            if item["key"] not in seen_keys:
                seen_keys.add(item["key"])
                unique.append(item)

        return min(unique, key=lambda q: self.question_attempts.get(q["key"], 0))
