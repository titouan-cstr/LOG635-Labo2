from constants import ROOMS, WEAPONS


class ManorBoard:
    """Le plateau du manoir. Garde la pièce où est l'IA et ce qu'on a appris sur chaque pièce.
    Rien n'est codé en dur, tout est ajouté pendant l'enquête.
    """

    def __init__(self):
        self.rooms = list(ROOMS)
        self.current_index = 0
        self._rooms_state = {
            room: {"visited": False, "weapons": [], "sightings": []}
            for room in self.rooms
        }
        self._weapon_locations = {}
        self._person_timelines = {}

    # Déplacement avec les flèches. On boucle au bout de la liste
    def current_room(self):
        return self.rooms[self.current_index]

    def next_room(self):
        self.current_index = (self.current_index + 1) % len(self.rooms)

    def prev_room(self):
        self.current_index = (self.current_index - 1) % len(self.rooms)

    def first_room(self):
        self.current_index = 0

    def last_room(self):
        self.current_index = len(self.rooms) - 1

    def move_to(self, room):
        self.current_index = self.rooms.index(room)

    def get_room_order(self):
        return list(self.rooms)

    def mark_room_visited(self, room):
        self._rooms_state[room]["visited"] = True

    def place_weapon(self, weapon, room):
        """Met l'arme dans la pièce. Si elle était ailleurs, on l'enlève de l'ancienne pièce"""
        old_room = self._weapon_locations.get(weapon)
        if old_room and old_room != room:
            self._rooms_state[old_room]["weapons"].remove(weapon)
        if weapon not in self._rooms_state[room]["weapons"]:
            self._rooms_state[room]["weapons"].append(weapon)
        self._weapon_locations[weapon] = room

    def place_person(self, person, room, hour):
        """Note que la personne était dans la pièce à cette heure"""
        sighting = {"person": person, "hour": hour}
        if sighting not in self._rooms_state[room]["sightings"]:
            self._rooms_state[room]["sightings"].append(sighting)
        timeline = self._person_timelines.setdefault(person, [])
        if {"room": room, "hour": hour} not in timeline:
            timeline.append({"room": room, "hour": hour})

    def get_room_state(self, room):
        return self._rooms_state[room]

    def get_weapons_in_room(self, room):
        return self._rooms_state[room]["weapons"]

    def get_person_timeline(self, person):
        return self._person_timelines.get(person, [])

    def get_unlocated_weapons(self):
        """Les armes qu'on n'a pas encore trouvées"""
        return [w for w in WEAPONS if w not in self._weapon_locations]
