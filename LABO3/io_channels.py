import os
import sys

import speech_recognition as sr
from gtts import gTTS
from playsound3 import playsound

from constants import TTS_OUTPUT_FILE

TTS_LANG = "fr"
STT_LANG = "fr-FR"

# retourné par read_key()
KEY_UP = "UP"
KEY_DOWN = "DOWN"
KEY_LEFT = "LEFT"
KEY_RIGHT = "RIGHT"
KEY_ESC = "ESC"

VOICE_TRIGGERS = ("v",)


def info(text):
    """Affiche un message à l'écran"""
    print(text, flush=True)

def say(text):
    """Affiche le message de l'IA et le lit"""
    print(f"[IA] {text}", flush=True)
    os.makedirs(os.path.dirname(TTS_OUTPUT_FILE), exist_ok=True)
    gTTS(text=text, lang=TTS_LANG).save(TTS_OUTPUT_FILE)
    playsound(TTS_OUTPUT_FILE)

def listen():
    """Écoute le micro et retourne la phrase entendue, ou None si rien compris"""
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        info("   [Micro] Parlez maintenant...")
        try:
            audio = recognizer.listen(source, timeout=8, phrase_time_limit=8)
        except sr.WaitTimeoutError:
            info("   (aucune parole détectée)")
            return None
    try:
        text = recognizer.recognize_google(audio, language=STT_LANG)
    except sr.UnknownValueError:
        info("   (je n'ai pas compris ce qui a été dit)")
        return None
    info(f"   [Micro] Entendu : « {text} »")
    return text

def read_key():
    """Attend une touche et retourne son code (Windows, macOS et Linux)"""
    if os.name == "nt":
        import msvcrt
        char = msvcrt.getwch()
        # Pour Windows, flèches sont en 2 caractères. Préfixe + code
        if char in ("\x00", "\xe0"):
            code = msvcrt.getwch()
            return {"H": KEY_UP, "P": KEY_DOWN, "K": KEY_LEFT, "M": KEY_RIGHT}.get(code, "")
    else:
        import termios
        import tty
        # Pour  macOS/Linux,  on passe le terminal en mode brut pour lire une seule touche
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            char = sys.stdin.read(1)
            # Les flèches en 3 caractères
            if char == "\x1b":
                code = sys.stdin.read(2)
                return {"[A": KEY_UP, "[B": KEY_DOWN, "[D": KEY_LEFT, "[C": KEY_RIGHT}.get(code, KEY_ESC)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    if char == "\x03":  # Ctrl+C
        raise KeyboardInterrupt
    if char == "\x1b":
        return KEY_ESC
    return char.lower()

def ask_yes_no(question):
    """Pose une question oui/non, on répond avec 1 (oui) ou 2 (non)"""
    say(question)
    info("   [1] Oui    [2] Non")
    while True:
        key = read_key()
        if key == "1":
            info("   > Oui")
            return True
        if key == "2":
            info("   > Non")
            return False

def ask_text(question):
    """Pose une question ouverte, on répond au clavier ou au micro.
    Taper v puis Entrée active le micro. Si ça ne marche pas, on redemande.
    """
    if question:
        say(question)
    while True:
        answer = input("   Vous (texte, ou 'v' pour parler) > ").strip()
        if answer.lower() not in VOICE_TRIGGERS:
            return answer
        heard = listen()
        if heard:
            return heard
        info("   Réessayez au clavier ou avec 'v'.")
