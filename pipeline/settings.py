##############################
# Lecture des réglages du pipeline dans .env, mise en commun pour ne pas recopier les mêmes contrôles dans chaque composant.
# Chaque appelant donne le chemin du fichier et la liste des valeurs dont il a besoin. Il ne reçoit que celles-là, pas le reste du .env.
##############################
from pathlib import Path

from dotenv import dotenv_values


def read_env(env_file: Path, required: tuple, optional: tuple = ()) -> dict:
    # Les noms doivent être des tuples ("NOM",) avec la virgule sinon Python verrait une simple chaîne.
    if not isinstance(required, tuple) or not isinstance(optional, tuple):
        raise TypeError("required and optional must be tuples of setting names")
    if not env_file.is_file():
        raise FileNotFoundError(f"Missing settings file: {env_file}")
    # dotenv_values ne touche pas à l'environnement du programme. Les mots de passe de .env n'y arrivent pas.
    # Le fichier complet n'existe que dans cette fonction. Seules les valeurs demandées en sortent
    values = dotenv_values(env_file, interpolate=False)
    # Une valeur obligatoire vide, sans "=" ou absente arrête le programme. Le message donne le nom de la variable jamais sa valeur.
    for name in required:
        if not values.get(name):
            raise ValueError(f"Missing or empty setting: {name}")
    return {name: values.get(name) for name in required + optional}