##############################
# Client JSON-2 minimal pour Odoo, partagé par toutes les étapes
# qui lui parlent.
# Il ne lit que trois réglages dans .env : le port d'Odoo, le nom
# de la base et la clé d'API.
# La clé n'apparaît ni à l'affichage des réglages, ni dans les
# messages d'erreur.
# Une réponse d'erreur d'Odoo contient la trace de l'exception, qui
# peut inclure des données. Le pipeline ne la lit jamais.
##############################
from dataclasses import dataclass, field
from pathlib import Path

import requests

from pipeline.settings import read_env

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
TIMEOUT_SECONDS = 10
USER_AGENT = "ubik-donations-pipeline"

# La session ignore .netrc et les proxys définis dans l'environnement
# (vérifié dans le code de requests 2.34.2). Un .netrc pourrait
# remplacer l'en-tête qui porte la clé, et un proxy pourrait faire
# passer la clé en clair par un serveur intermédiaire. Ce client ne
# parle qu'à Odoo, sur la machine : il n'a besoin ni de l'un ni de
# l'autre.
_session = requests.Session()
_session.trust_env = False


# repr=False exclut la clé de l'affichage des réglages. Il ne protège
# pas d'une conversion (asdict, vars) : ne jamais afficher, journaliser
# ni convertir ces réglages.
@dataclass(frozen=True)
class OdooSettings:
    url: str
    database: str
    api_key: str = field(repr=False)


def load_settings() -> OdooSettings:
    # read_env vérifie le fichier et les valeurs obligatoires, et ne
    # renvoie que les trois valeurs demandées.
    values = read_env(
        ENV_FILE, ("ODOO_DB_NAME", "ODOO_API_KEY"), ("ODOO_HOST_PORT",)
    )
    # Odoo n'est publié que sur la machine. 8069 est le port par défaut
    # de compose.yaml.
    return OdooSettings(
        url=f"http://127.0.0.1:{values.get('ODOO_HOST_PORT') or '8069'}",
        database=values["ODOO_DB_NAME"],
        api_key=values["ODOO_API_KEY"],
    )


def call(settings: OdooSettings, model: str, method: str, params: dict):
    # La clé passe dans un en-tête, jamais dans l'URL : les messages
    # d'erreur affichent l'URL. Le charset et le User-Agent sont
    # recommandés par la documentation JSON-2 d'Odoo 19.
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