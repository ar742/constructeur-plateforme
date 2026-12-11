#!/bin/sh
# Mac et Linux : ouvre le formulaire de départ (Python 3.9 ou plus récent).
cd "$(dirname "$0")" && exec python3 -X utf8 moteur/plateforme.py formulaire
