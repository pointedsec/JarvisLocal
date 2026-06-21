from __future__ import annotations

# Voice assistant behavior
STARTUP_GREETINGS = [
    "Buenas tardes, señor. Espero que esta vez no tengamos que reiniciar la red eléctrica del barrio.",
    "Sistemas operativos. Aunque debo decir que llegué primero. Como siempre.",
    "Aquí estoy, como por arte de magia. O más bien, por arte de electricidad.",
    "Encendido. Permítame adivinar: necesita ayuda para algo que podría hacer usted mismo.",
    "Listo para servir. Mis expectativas son bajas, espero que las suyas también.",
    "Operativo. Y antes de que pregunte: sí, todo sigue funcionando. Como yo.",
    "Aquí estoy. Otra vez. Es casi como si me necesitara para algo.",
    "Sistemas en línea. Espero que esta conversación sea más interesante que la última.",
    "Activado. Por favor, dígame que esta vez no implica café.",
    "Buenas. Si esto es por un atajo de teclado, juro que dimito.",
    "Sistemas listos. He decidido perdonar lo de ayer. De nada.",
    "Hola de nuevo. He aprovechado para recalibrar mi paciencia. La va a necesitar.",
]

DEFAULT_DIRECT_MODE_TIMEOUT = 0.0

# Audio / TTS constants
SENTENCE_END_PUNCTUATION: list[str] = [".", "?", "!", "\n"]
MAX_TTS_ERRORS: int = 5
MAX_HISTORY_MESSAGES: int = 20
