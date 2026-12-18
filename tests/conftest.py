# Rend importables les modules de services/ et webapp/ depuis les tests.
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'services'))
sys.path.insert(0, os.path.join(RACINE, 'webapp'))
