##############################
# Nettoyage : normalise les e-mails, convertit les dates, puis regroupe les dons par personne.
# Le journal n'affiche que des nombres, jamais de nom ni d'e-mail.
##############################
import logging

import pandas as pd

logger = logging.getLogger(__name__)

# Reproduit la règle de casse d'Odoo (_normalize_email dans odoo/tools/mail.py, image odoo:19.0-20261123) :
# partie locale en minuscules seulement si elle est en ASCII, domaine toujours en minuscules.
# L'extraction est simplifiée : seuls les espaces autour de l'adresse sont retirés.
def normalize_email(email: str) -> str:
    local_part, at, domain = email.strip().rpartition("@")
    try:
        local_part.encode("ascii")
    except UnicodeEncodeError:
        pass
    else:
        local_part = local_part.lower()
    return local_part + at + domain.lower()


def clean_donations(donations: pd.DataFrame) -> pd.DataFrame:
    # Copie : le tableau reçu de l'ingestion n'est pas modifié
    cleaned = donations.copy()
    cleaned["email"] = cleaned["email"].map(normalize_email)
    # Dates converties en objets date Python.
    cleaned["donated_at"] = pd.to_datetime(
        cleaned["donated_at"], format="%Y-%m-%d"
    ).dt.date
    logger.info("Donations cleaned: %d", len(cleaned))
    return cleaned

# Attend la sortie de clean_donations : le regroupement se fait sur l'e-mail normalisé.
# Une ligne par personne, avec le nom et le consentement du don le plus récent : la dernière volonté exprimée
def build_donors(cleaned: pd.DataFrame) -> pd.DataFrame:
    donors = cleaned.sort_values(["donated_at", "donation_id"]).drop_duplicates(
        subset="email", keep="last", ignore_index=True
    )[["email", "name", "email_marketing_consent"]]
    logger.info("Donors found: %d", len(donors))
    return donors