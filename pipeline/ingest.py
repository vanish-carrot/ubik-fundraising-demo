##############################
# Ingestion : lit les dons de la fausse API et les range dans un tableau pandas, une ligne par don.
# Aucun nettoyage ici : pandas déduit seulement les types à la lecture.
# Le journal n'affiche que le nombre de dons, jamais leur contenu.
# Lancement seul, pour tester (API lancée) : python -m pipeline.ingest
##############################
import logging

import pandas as pd
import requests

logger = logging.getLogger(__name__)

API_URL = "http://127.0.0.1:8001/donations"
TIMEOUT_SECONDS = 10
EXPECTED_COLUMNS = [
    "donation_id",
    "name",
    "email",
    "amount_cents",
    "donated_at",
    "email_marketing_consent",
]


def fetch_donations(url: str = API_URL) -> pd.DataFrame:
    # Sans timeout, requests peut attendre indéfiniment une API qui ne répond pas.
    response = requests.get(url, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    donations = pd.DataFrame(response.json())
    # Arrête si un champ du contrat manque dans toute la réponse, par exemple si la source change de format.
    # Le message ne contient que des noms de colonnes, jamais de données.
    missing = set(EXPECTED_COLUMNS) - set(donations.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    logger.info("Donations read: %d", len(donations))
    return donations


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    fetch_donations()