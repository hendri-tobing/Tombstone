"""
Gothic UI Theme and ASCII Graphics.
Ectoplasm Green (#00FF66), Blood Red (#FF3333), Crypt Grey (#888888), Tombstone White (#EEEEEE).
"""

from rich.style import Style
from rich.theme import Theme

GOTHIC_THEME = Theme({
    "crypt.border": "grey50",
    "crypt.ghost": "bold spring_green3",
    "crypt.zombie": "bold red",
    "crypt.safe": "bold cyan",
    "crypt.epitaph": "italic yellow",
    "crypt.title": "bold white on grey15",
    "crypt.warning": "bold orange3",
})

TOMBSTONE_BANNER = r"""
 [spring_green3]
  _____ ___  __  __ ___  ___ _____ ___  _  _ ___ 
 |_   _/ _ \|  \/  | _ )/ __|_   _/ _ \| \| | __|
   | || (_) | |\/| | _ \\__ \ | || (_) | .` | _| 
   |_| \___/|_|  |_|___/|___/ |_| \___/|_|\_|___|
 [/spring_green3]
 [grey62]   ☠️  D E A D  C O D E  &  G H O S T  E X O R C I S T  ☠️ [/grey62]
 [italic grey50]  "Where abandoned functions rest in eternal peace"[/italic grey50]
"""

SKULL_ART = r"""
         .---.
        /     \
       | () () |
        \  ^  /
         |||||
"""
