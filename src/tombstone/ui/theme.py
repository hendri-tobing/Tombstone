"""Gothic palette: ectoplasm green, blood red, crypt grey, tombstone white."""

from rich.theme import Theme

ECTOPLASM = "#00ff66"
BLOOD = "#ff3333"
CRYPT = "#888888"
BONE = "#eeeeee"
AMBER = "#ffaa33"

GOTHIC_THEME = Theme({
    "crypt.border": "grey50",
    "crypt.ghost": f"bold {ECTOPLASM}",
    "crypt.zombie": f"bold {BLOOD}",
    "crypt.restless": f"bold {AMBER}",
    "crypt.epitaph": "italic yellow",
    "crypt.dim": CRYPT,
})

TOMBSTONE_BANNER = rf"""[{ECTOPLASM}]
  _____ ___  __  __ ___  ___ _____ ___  _  _ ___
 |_   _/ _ \|  \/  | _ )/ __|_   _/ _ \| \| | __|
   | || (_) | |\/| | _ \\__ \ | || (_) | .` | _|
   |_| \___/|_|  |_|___/|___/ |_| \___/|_|\_|___|
[/{ECTOPLASM}][grey62]   ☠  D E A D  C O D E  &  G H O S T  E X O R C I S T  ☠[/grey62]
[italic grey50]   "Scare me, then make it easy."[/italic grey50]
"""

TOMBSTONE_ART = r"""
        _______________
       /               \
      /      R.I.P.     \
     |                   |
"""
