from constants import DISPLAY_NAMES, PERSONS, VICTIM

FEMININE_ROOMS = {"Cuisine", "Chambre", "Cave", "Veranda"}


def format_entity(entity):
    """Donne le nom lisible d'une entité (ex. Moutarde -> Colonel Moutarde)"""
    return DISPLAY_NAMES.get(entity, entity)


def room_with_article(room):
    """Donne la pièce avec son article (la cuisine, le bureau)"""
    article = "la" if room in FEMININE_ROOMS else "le"
    return f"{article} {format_entity(room)}"


class QuestionGenerator:
    """Choisit la prochaine question selon ce qui manque pour résoudre le crime"""

    def __init__(self):
        # Faits auxquels l'humain a répondu non, pour ne pas les redemander
        self.rejected_facts = set()
        # Combien de fois on a posé chaque question
        self.question_attempts = {}

    def record_response(self, question, result):
        """Note qu'on a posé la question, et si la réponse était non"""
        key = question["key"]
        self.question_attempts[key] = self.question_attempts.get(key, 0) + 1
        if result.get("status") == "no" and question.get("expected_fact"):
            self.rejected_facts.add(question["expected_fact"])

    @staticmethod
    def _build_question(key, text, kind="open", expected_fact=None, target_room=None):
        """Crée le dictionnaire d'une question.
        key sert à reconnaître la question, kind vaut "open" ou "yes_no",
        expected_fact est le fait ajouté si on répond oui et target_room
        est la pièce où l'IA doit être pour poser la question.
        """
        return {
            "key": key,
            "text": text,
            "kind": kind,
            "expected_fact": expected_fact,
            "target_room": target_room,
        }

    @staticmethod
    def _as_int(value):
        """Le moteur retourne False quand il ne sait pas, sinon on veut un int"""
        return None if value is False else int(str(value))

    @staticmethod
    def _as_str(value):
        """Le moteur retourne False quand il ne sait pas, sinon on veut un str"""
        return None if value is False else str(value)

    @staticmethod
    def _has_sighting_at(board, person, hour):
        """Est-ce qu'on sait où était cette personne à cette heure ?"""
        return any(entry["hour"] == hour for entry in board.get_person_timeline(person))

    @staticmethod
    def _room_has_sighting_at(board, room, hour):
        """Est-ce que quelqu'un a été vu dans cette pièce à cette heure ?"""
        return any(entry["hour"] == hour for entry in board.get_room_state(room)["sightings"])

    def _suspects_without_sighting(self, board, hour, victim):
        """Les suspects dont on ne connaît pas encore la position à cette heure"""
        return [
            person
            for person in PERSONS
            if person != victim and not self._has_sighting_at(board, person, hour)
        ]

    def _confirm_question(self, person, room, hour, key):
        """Question oui/non « Est-ce que X était dans Y à Zh ? », sauf si on a déjà eu non"""
        expected = f"Personne_Piece_Heure({person},{room},{hour})"
        if expected in self.rejected_facts:
            return None
        return self._build_question(
            key=key,
            text=f"Est-ce que {format_entity(person)} était dans {room_with_article(room)} à {hour}h ?",
            kind="yes_no",
            expected_fact=expected,
            target_room=room,
        )

    def _candidate_base_questions(self, board, engine):
        """Questions de base si le fichier de départ ne dit pas tout"""
        candidates = []
        victim = self._as_str(engine.get_victim())
        crime_room = self._as_str(engine.get_crime_room())
        crime_hour = self._as_int(engine.get_crime_hour())

        if victim is None:
            candidates.append(self._build_question("base:victim", "Qui est la victime du meurtre ?"))
            return candidates

        victim_label = format_entity(victim)
        if crime_room is None:
            candidates.append(self._build_question(
                "base:crime_room", f"Dans quelle pièce {victim_label} a-t-il été retrouvé ?"))

        if crime_hour is None:
            candidates.append(self._build_question(
                "base:crime_hour", f"À quelle heure {victim_label} est-il mort ?"))

        # On regarde le corps seulement si on est sur la scène du crime
        if engine.get_crime_weapon() is False and crime_room and board.current_room() == crime_room:
            candidates.append(self._build_question(
                f"clue:{victim}",
                f"Quel indice médico-légal observez-vous sur {victim_label} ?",
                target_room=crime_room,
            ))

        return candidates

    def _candidate_room_questions(self, board, engine, room):
        """Questions qu'on peut poser dans une pièce donnée"""
        candidates = []
        crime_room = self._as_str(engine.get_crime_room())
        crime_weapon = self._as_str(engine.get_crime_weapon())
        crime_hour = self._as_int(engine.get_crime_hour())
        next_hour = self._as_int(engine.get_crime_hour_plus_one())
        suspect = self._as_str(engine.get_suspect())
        victim = self._as_str(engine.get_victim()) or VICTIM
        room_label = room_with_article(room)

        # 1. On a un suspect : était-il sur la scène à l'heure du crime ?
        if suspect and crime_room and crime_hour is not None and room == crime_room:
            if not self._has_sighting_at(board, suspect, crime_hour):
                question = self._confirm_question(
                    suspect, crime_room, crime_hour, f"confirm_crime_room:{suspect}:{crime_hour}")
                if question:
                    candidates.append(question)

        # 2. Aucune arme connue ici : on demande laquelle s'y trouve
        weapons_here = board.get_weapons_in_room(room)
        if not weapons_here and board.get_unlocated_weapons():
            candidates.append(self._build_question(
                f"weapon:{room}", f"Quelle arme se trouve dans {room_label} ?", target_room=room))

        # 3. L'arme du crime est ici (hors scène) : qui y était une heure après le crime ?
        if (crime_weapon and crime_room and next_hour is not None and room != crime_room
                and crime_weapon in weapons_here and suspect is None):
            # Ceux qu'on a vus sur la scène à l'heure du crime, on demande en oui/non
            if crime_hour is not None:
                for s in board.get_room_state(crime_room)["sightings"]:
                    person = s["person"]
                    if s["hour"] != crime_hour or person == victim:
                        continue
                    if not self._has_sighting_at(board, person, next_hour):
                        question = self._confirm_question(
                            person, room, next_hour, f"confirm_weapon_room:{person}:{room}:{next_hour}")
                        if question:
                            candidates.append(question)

            if not self._room_has_sighting_at(board, room, next_hour):
                candidates.append(self._build_question(
                    f"who_at:{room}:{next_hour}",
                    f"Qui était dans {room_label} à {next_hour}h ?",
                    target_room=room,
                ))

        # 4. Qui était dans cette pièce à l'heure du crime ?
        if crime_hour is not None and not self._room_has_sighting_at(board, room, crime_hour):
            candidates.append(self._build_question(
                f"who_at:{room}:{crime_hour}",
                f"Qui était dans {room_label} à {crime_hour}h ?",
                target_room=room,
            ))

        return candidates

    def _candidate_global_questions(self, board, engine):
        """Questions sur les autres pièces et sur les positions encore inconnues"""
        candidates = []
        victim = self._as_str(engine.get_victim()) or VICTIM
        crime_room = self._as_str(engine.get_crime_room())
        crime_hour = self._as_int(engine.get_crime_hour())
        next_hour = self._as_int(engine.get_crime_hour_plus_one())
        suspect = self._as_str(engine.get_suspect())

        if engine.get_crime_weapon() is False and crime_room:
            candidates.append(self._build_question(
                f"clue:{victim}",
                f"Quel indice médico-légal observez-vous sur {format_entity(victim)} ?",
                target_room=crime_room,
            ))

        if suspect and crime_room and crime_hour is not None:
            if not self._has_sighting_at(board, suspect, crime_hour):
                question = self._confirm_question(
                    suspect, crime_room, crime_hour, f"confirm_crime_room:{suspect}:{crime_hour}")
                if question:
                    candidates.append(question)

        for room in board.get_room_order():
            if room != board.current_room():
                candidates.extend(self._candidate_room_questions(board, engine, room))

        # Où étaient les suspects à l'heure du crime, puis une heure après ?
        for hour in (crime_hour, next_hour):
            if hour is None:
                continue
            for person in self._suspects_without_sighting(board, hour, victim):
                candidates.append(self._build_question(
                    f"where:{person}:{hour}", f"Où était {format_entity(person)} à {hour}h ?"))

        return candidates

    def next_question(self, board, engine):
        """Retourne la prochaine question, ou None si l'enquête est résolue.
        On regarde d'abord les faits de base, puis la pièce actuelle, puis le reste.
        Parmi ces questions, on prend celle qu'on a le moins posée.
        """
        if engine.get_final_conclusion():
            return None

        candidates = (self._candidate_base_questions(board, engine)
                      + self._candidate_room_questions(board, engine, board.current_room())
                      + self._candidate_global_questions(board, engine))

        # On enlève les doublons en gardant l'ordre de priorité
        unique = []
        seen = set()
        for q in candidates:
            if q["key"] not in seen:
                seen.add(q["key"])
                unique.append(q)
        if not unique:
            return None
        return min(unique, key=lambda q: self.question_attempts.get(q["key"], 0))
