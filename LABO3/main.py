# Lancement depuis LABO3/ : python main.py

import re
import unicodedata

import io_channels as io
from constants import DISPLAY_NAMES, ROOMS
from inference_engine import CrimeInference
from nlp_parser import FrenchFOLParser
from question_generator import QuestionGenerator, format_entity, room_with_article
from world import ManorBoard

# Chaque flèche appelle une méthode de déplacement du plateau
ARROW_ACTIONS = {
    io.KEY_RIGHT: "next_room",   # pièce suivante
    io.KEY_LEFT: "prev_room",    # pièce précédente
    io.KEY_UP: "first_room",     # première pièce
    io.KEY_DOWN: "last_room",    # dernière pièce
}

HELP_TEXT = """
Commandes :
  ← →   pièce précédente / suivante      ↑ ↓   première / dernière pièce
  E     questions sur la pièce actuelle   F     m'apprendre un fait (clavier ou micro)
  V     dicter un fait au micro           R     résumé de l'enquête
  D     ce que j'ai déduit jusqu'ici      H     aide        Q   quitter
Questions oui/non : touche 1 = oui, 2 = non.
Questions ouvertes : répondez par une phrase complète (Entrée vide = je ne sais pas),
ou tapez 'v' puis Entrée pour répondre au micro.
"""

# Exemple de réponse affiché selon le type de question
ANSWER_HINTS = {
    "weapon": "ex. « Le revolver est dans le salon »",
    "who_at": "ex. « Rose était dans le salon à 21h »",
    "where": "ex. « Olive était dans la véranda à 21h »",
    "clue": "ex. « Black a des marques au cou »",
    "base": "ex. « Black est mort à 21h »",
}


def find_room(answer):
    """Trouve la pièce dans une réponse courte comme « Tu es dans la véranda »"""
    # On enlève les accents pour que « véranda » donne « veranda »
    text = unicodedata.normalize("NFKD", answer.lower())
    words = re.findall(r"[a-z]+", "".join(c for c in text if not unicodedata.combining(c)))
    return next((room for room in ROOMS if room.lower() in words), None)


class Detective:
    """Le détective : il se déplace dans le manoir, pose des questions et déduit"""

    def __init__(self):
        self.board = ManorBoard()
        self.engine = CrimeInference()
        self.parser = FrenchFOLParser()
        self.generator = QuestionGenerator()
        self.solved = False

    def learn(self, answer, question=None):
        """Transforme la réponse en logique et l'ajoute à la base de connaissances"""
        expected = question.get("expected_fact") if question else None
        result = self.parser.apply_to_system(answer, self.board, self.engine, expected_fact=expected)
        if question:
            self.generator.record_response(question, result)
        self.show_feedback(result)
        self.check_deduction()

    def show_feedback(self, result):
        """Dit à l'humain si on a compris sa phrase"""
        if result["status"] == "unrecognized":
            io.info("[IA] Je n'ai pas compris cette phrase. Essayez une formulation simple.")
        elif result["status"] == "no":
            io.info("[IA] Compris, cette hypothèse est écartée.")
        elif result["added_clauses"]:
            io.info(f"[IA] Fait enregistré : {', '.join(result['added_clauses'])}")
        elif result["clauses"]:
            io.info("[IA] Ce fait était déjà dans ma base de connaissances.")

    def check_deduction(self):
        """Demande au moteur s'il trouve le coupable, et l'annonce si oui"""
        conclusion = self.engine.get_final_conclusion()
        if not conclusion:
            return
        self.solved = True
        io.info("")
        io.say("J'ai résolu l'enquête !")
        self.show_deductions()
        io.say(conclusion)

    def show_deductions(self):
        """Affiche ce que le moteur arrive à déduire pour l'instant"""
        e = self.engine

        def fmt(value):
            return format_entity(str(value)) if value is not False else "inconnu"

        hour = e.get_crime_hour()
        innocents = [format_entity(str(p)) for p in e.get_innocent()]
        io.info("   --- Déductions ---")
        io.info(f"   Victime  : {fmt(e.get_victim())}")
        io.info(f"   OÙ       : {fmt(e.get_crime_room())}")
        io.info(f"   COMMENT  : {fmt(e.get_crime_weapon())} ({fmt(e.get_crime_method())})")
        io.info(f"   QUAND    : {str(hour) + 'h' if hour is not False else 'inconnu'}")
        io.info(f"   Suspect  : {fmt(e.get_suspect())}")
        io.info(f"   QUI      : {fmt(e.get_culprit())}")
        io.info(f"   Innocents: {', '.join(innocents) if innocents else 'aucun'}")

    def load_initial_facts(self):
        """Lit les faits de départ dans le fichier texte"""
        io.info("Chargement des faits de départ :")
        for result in self.parser.load_initial_facts_into_system(self.board, self.engine):
            io.info(f"   [fichier] {', '.join(result['clauses'])}")

    def move(self, key):
        """Déplace l'IA selon la flèche, puis entre dans la pièce"""
        getattr(self.board, ARROW_ACTIONS[key])()
        self.enter_room()

    def enter_room(self):
        """En entrant dans une pièce inconnue, l'IA demande où elle est"""
        room = self.board.current_room()
        if self.board.get_room_state(room)["visited"]:
            io.say(f"Je retourne dans {room_with_article(room)}.")
        else:
            io.say("J'entre dans une nouvelle pièce.")
            named = find_room(io.ask_text("Où suis-je ?"))
            while not named:
                io.say("Je ne connais pas cette pièce.")
                named = find_room(io.ask_text("Où suis-je ?"))
            # Si l'humain dit une autre pièce, on le croit et on s'y place
            if named != room:
                self.board.move_to(named)
                room = named
            self.board.mark_room_visited(room)
            io.say(f"J'entre dans {room_with_article(room)}.")
        if io.ask_yes_no("Veux-tu que je pose mes questions ici ?"):
            self.question_round()

    def question_round(self):
        """Pose les questions qui concernent la pièce actuelle.
        On arrête quand l'enquête est résolue, quand la question suivante parle
        d'une autre pièce (il faut y aller avec les flèches) ou quand on retombe
        sur une question déjà posée.
        """
        room = self.board.current_room()
        asked = set()
        while not self.solved:
            question = self.generator.next_question(self.board, self.engine)
            if question is None:
                io.say("Je n'ai plus de questions.")
                return
            target = question.get("target_room")
            if target and target != room:
                io.say(f"Je n'ai plus de questions ici. Emmène-moi dans {room_with_article(target)}.")
                return
            if question["key"] in asked:
                io.say("Je n'ai plus de questions ici.")
                return
            asked.add(question["key"])
            self.ask_question(question)

    def ask_question(self, question):
        """Pose la question : touches 1/2 si c'est oui/non, sinon texte ou micro"""
        if question["kind"] == "yes_no":
            answer = "1" if io.ask_yes_no(question["text"]) else "2"
        else:
            io.say(question["text"])
            hint = ANSWER_HINTS.get(question["key"].split(":")[0])
            if hint:
                io.info(f"   ({hint})")
            answer = io.ask_text(None)
        if not answer:
            # Réponse vide = « je ne sais pas », on note l'essai pour passer à autre chose
            self.generator.record_response(question, {"status": "unrecognized"})
            return
        self.learn(answer, question)

    def show_summary(self):
        """Affiche les pièces visitées et ce qu'on y a trouvé"""
        io.info("   --- Résumé ---")
        for room in self.board.get_room_order():
            state = self.board.get_room_state(room)
            mark = "x" if state["visited"] else " "
            weapons = ", ".join(DISPLAY_NAMES[w] for w in state["weapons"]) or "-"
            sightings = ", ".join(f"{DISPLAY_NAMES[s['person']]} ({s['hour']}h)"
                                  for s in state["sightings"]) or "-"
            io.info(f"   [{mark}] {DISPLAY_NAMES[room]:<10} armes: {weapons:<20} vus: {sightings}")

    def run(self):
        """Boucle principale : on lit une touche et on fait l'action qui va avec"""
        io.info("=" * 60)
        io.info("   DÉTECTIVE IA — Le meurtre de Monsieur Black")
        io.info("=" * 60)
        io.say("Bonjour, je suis le détective IA. Aidons-nous à résoudre ce meurtre.")
        self.load_initial_facts()
        io.info(HELP_TEXT)
        self.enter_room()

        while not self.solved:
            io.info(f"\n[Pièce actuelle : {format_entity(self.board.current_room())}]"
                    "  (flèches, E, F, V, R, D, H, Q)")
            key = io.read_key()
            if key in ARROW_ACTIONS:
                self.move(key)
            elif key == "e":
                self.question_round()
            elif key == "f":
                sentence = io.ask_text("Quel fait veux-tu m'apprendre ?")
                if sentence:
                    self.learn(sentence)
            elif key == "v":
                io.say("Je t'écoute.")
                sentence = io.listen()
                if sentence:
                    self.learn(sentence)
            elif key == "r":
                self.show_summary()
            elif key == "d":
                self.show_deductions()
            elif key == "h":
                io.info(HELP_TEXT)
            elif key in ("q", io.KEY_ESC):
                io.say("Au revoir, l'enquête reste ouverte.")
                return
        io.info("\nFin de l'enquête.")


if __name__ == "__main__":
    Detective().run()
