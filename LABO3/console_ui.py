"""Interface console d'affichage et de saisie.

Fournit l'affichage des messages de l'IA à l'écran, la saisie
de faits en français au clavier et la fonction `ask(question)`
servant d'interface commune entre les agents.
"""

from question_generator import format_entity, room_with_article


def display_message(message):
    """Affiche un message de l'agent IA à l'écran (Critère #1.3)."""
    print(f"[IA] {message}")


def display_room_entry(board):
    """Affiche la pièce dans laquelle l'agent vient d'entrer."""
    nav = board.get_navigation_info()
    room = nav["current_room"]
    display_message(
        f"J'entre dans {room_with_article(room)} "
        f"({nav['index'] + 1}/{nav['total']})."
    )


def display_question(question):
    """Affiche une question (et les touches 1/2 si Oui/Non)."""
    if question is None:
        return
    display_message(question["text"])
    if question.get("kind") == "yes_no":
        print("     -> Répondre : [1] Oui  |  [2] Non  (ou saisir Oui / Non)")
    target = question.get("target_room")
    if target:
        print(f"     -> Pièce concernée : {format_entity(target)}")


def display_parsed_feedback(result):
    """Affiche un retour clair après l'analyse d'une réponse utilisateur."""
    status = result.get("status")
    if status == "unrecognized":
        display_message("Je n'ai pas compris cette phrase. Essayez une formulation simple.")
        return
    if status == "no":
        display_message("Compris, cette hypothèse est écartée.")
        return
    added = result.get("added_clauses", [])
    if added:
        display_message(f"Fait enregistré : {', '.join(added)}")
    elif result.get("clauses"):
        display_message("Ce fait était déjà dans ma base de connaissances.")


def display_conclusion(conclusion, innocents=None):
    """Affiche la déduction finale de l'enquête et la liste des innocents."""
    if not conclusion:
        display_message("Je n'ai pas encore assez d'indices pour conclure.")
        return
    display_message(f"Affaire résolue ! {conclusion}")
    if innocents:
        names = ", ".join(format_entity(str(person)) for person in innocents)
        display_message(f"Personnes innocentées : {names}")


def prompt_console_answer(question=None, input_fn=input):
    """Lit une réponse ou un fait au clavier dans la console (Critère #1.2)."""
    if question and question.get("kind") == "yes_no":
        prompt = "Votre réponse (1=Oui, 2=Non, ou phrase) > "
    else:
        prompt = "Votre fait en français > "
    try:
        return input_fn(prompt).strip()
    except EOFError:
        return ""


def ask(question, input_fn=input):
    """API commune `ask(question) -> réponse`.
    Affiche la question à l'écran et lit la réponse saisie au clavier.
    """
    display_question(question)
    return prompt_console_answer(question, input_fn=input_fn)

