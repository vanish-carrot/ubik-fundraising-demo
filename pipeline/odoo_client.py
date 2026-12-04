##############################
# Client JSON-2 minimal pour Odoo, utilisé par tout le pipeline.
# Il ne lit que trois réglages dans .env : le port d'Odoo, le nom de la base & la clé d'API
# La clé n'apparaît ni à l'affichage des réglages, ni dans les messages d'erreur
# Une réponse d'erreur d'Odoo contient la trace complète, données comprises. Elle n'est jamais lue.
##############################
from dataclasses import dataclass, field
from pathlib import Path

import requests
from dotenv import dotenv_values

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
TIMEOUT_SECONDS = 10
USER_AGENT = "ubik-donations-pipeline"

# La session ignore .netrc et les proxys définis dans l'environnement (vérifié dans le code de requests 2.34.2)
# Un .netrc pourrait remplacer l'en-tête qui porte la clé, et un proxy ferait passer la clé, en clair, par un serveur intermédiaire.
# Le pipeline ne parle qu'à Odoo
_session = requests.Session()
_session.trust_env = False

# la clé est exclue de l'affichage des réglages repr=False
# Ne protège pas d'une conversion (asdict, vars). Ne jamais afficher, journaliser ni convertir ces réglages.
@dataclass(frozen=True)
class OdooSettings:
    url: str
    database: str
    api_key: str = field(repr=False)


def load_settings() -> OdooSettings:
    if not ENV_FILE.is_file():
        raise FileNotFoundError(f"Missing settings file: {ENV_FILE}")
    values = dotenv_values(ENV_FILE)
    # Une variable vide, sans "=" ou absente arrête le programme. Le message nomme la variable, jamais sa valeur.
    for name in ("ODOO_DB_NAME", "ODOO_API_KEY"):
        if not values.get(name):
            raise ValueError(f"Missing or empty setting: {name}")
    # Odoo n'est publié que sur la machine. 8069 est le port par défaut de compose.yaml.
    return OdooSettings(
        url=f"http://127.0.0.1:{values.get('ODOO_HOST_PORT') or '8069'}",
        database=values["ODOO_DB_NAME"],
        api_key=values["ODOO_API_KEY"],
    )


def call(settings: OdooSettings, model: str, method: str, params: dict):
    # La clé passe dans un en-tête, jamais dans l'URL car les messages d'erreur affichent l'URL
    # Charset & User-Agent sont recommandés par la documentation JSON-2 d'Odoo 19
    response = _session.post(
        f"{settings.url}/json/2/{model}/{method}",
        headers={
            "Authorization": f"Bearer {settings.api_key}",
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": USER_AGENT,
            "X-Odoo-Database": settings.database,
        },
        json=params,
        timeout=TIMEOUT_SECONDS,
    )
    # Arrêt sur une réponse d'erreur, avant d'en lire le corps.
    response.raise_for_status()
    return response.json()