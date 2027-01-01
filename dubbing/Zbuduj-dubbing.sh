#!/bin/sh
# Otwiera okno buildera. Potrzebny jest Python 3 i pakiet python3-tk (bez niego program dziala w konsoli).
# Z opcjami (--port FOLDER --pc FOLDER) od razu dziala w konsoli.
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ $# -gt 0 ]; then
    exec python3 -B "$HERE/narzedzia/dubbing.py" "$@"
fi
exec python3 -B "$HERE/narzedzia/okno.py"
