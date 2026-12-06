##############################
# Chargement des dons dans la base d'analyse.
# Chaque don est rangé sous l'identifiant aléatoire de la personne,
# le même que dans le champ ref de sa fiche Odoo. L'e-mail ne sert
# qu'au rapprochement, en mémoire : seuls l'identifiant, le numéro
# du don, le montant & la date arrivent dans PostgreSQL.
# Dans la logqique Privacy by Design, 
# la base d'analyse ne contient ni nom ni e-mail
##############################
import logging
import uuid
from pathlib import Path

import pandas as pd
import psycopg

from pipeline.settings import read_env

logger = logging.getLogger(__name__)

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

# Les valeurs partent séparément de la requête (%s) : pas d'injection.
# Une ligne déjà présente est ignorée, jamais modifiée. Une relance
# n'ajoute donc rien.
INSERT_DONOR = (
    "INSERT INTO donors (donor_id) VALUES (%s)"
    " ON CONFLICT DO NOTHING"
)
INSERT_DONATION = (
    "INSERT INTO donations"
    " (donation_id, donor_id, amount_cents, donated_at)"
    " VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING"
)


def connect_analytics() -> psycopg.Connection:
    # Seuls les réglages de la base d'analyse sont lus dans .env.
    values = read_env(
        ENV_FILE,
        ("ANALYTICS_DB_USER", "ANALYTICS_DB_PASSWORD", "ANALYTICS_DB_NAME"),
        ("POSTGRES_HOST_PORT",),
    )
    # PostgreSQL n'est publié que sur la machine. 5433 est le port
    # par défaut du projet. L'attente est limitée à 10 secondes si la
    # base ne répond pas.
    return psycopg.connect(
        host="127.0.0.1",
        port=values["POSTGRES_HOST_PORT"] or "5433",
        dbname=values["ANALYTICS_DB_NAME"],
        user=values["ANALYTICS_DB_USER"],
        password=values["ANALYTICS_DB_PASSWORD"],
        connect_timeout=10,
    )


def load_donations(cleaned: pd.DataFrame, synced: pd.DataFrame) -> dict:
    # La correspondance entre e-mail et identifiant n'existe qu'ici,
    # en mémoire. Elle vient des fiches Odoo synchronisées.
    ids_by_email = dict(zip(synced["email"], synced["donor_id"]))
    donor_ids = cleaned["email"].map(ids_by_email)
    # Les dons des personnes mises de côté pour vérification n'ont
    # pas d'identifiant. Ils ne sont pas chargés, mais comptés
    kept = cleaned.assign(donor_id=donor_ids)[donor_ids.notna()]
    # Seules ces valeurs partent vers la base. ni nom ni e-mail.
    # uuid.UUID refuse un identifiant qui n'est pas un UUID valide.
    donor_rows = [(uuid.UUID(d),) for d in synced["donor_id"]]
    donation_rows = [
        (row.donation_id, uuid.UUID(row.donor_id),
         int(row.amount_cents), row.donated_at)
        for row in kept.itertuples(index=False)
    ]
    # Une seule transaction qui est validée à la sortie du bloc,
    # ou entièrement annulée en cas d'erreur. 
    # Logique du tout ou rien.
    with connect_analytics() as conn:
        with conn.cursor() as cur:
            cur.executemany(INSERT_DONOR, donor_rows)
            donors_added = cur.rowcount
            cur.executemany(INSERT_DONATION, donation_rows)
            donations_added = cur.rowcount
    # rowcount ne compte que les lignes insérées
    # 0 à la relance.
    counts = {
        "donors_added": donors_added,
        "donations_added": donations_added,
        "donations_skipped": len(cleaned) - len(kept),
    }
    # Le journal ne contient que des nombres.
    logger.info(
        "Analytics donors added: %d, donations added: %d, skipped: %d",
        counts["donors_added"], counts["donations_added"],
        counts["donations_skipped"],
    )
    return counts