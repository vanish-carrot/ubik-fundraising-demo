##############################
# Point d'entrée unique du pipeline. python -m pipeline.run
# Il enchaîne les étapes
# lecture des dons, nettoyage, synchronisation avec Odoo, 
# chargement de la base d'analyse, puis
# lecture du segment.
# Chaque étape peut être relancée sans créer de doublon.
# Avant le lancement, conteneurs démarrés, fausse API lancée, clé
# d'API Odoo valide dans .env.
##############################
import logging

from pipeline.clean import build_donors, clean_donations
from pipeline.ingest import fetch_donations
from pipeline.load_analytics import load_donations
from pipeline.odoo_client import load_settings
from pipeline.segment import fetch_segment
from pipeline.sync_odoo import sync_donors


def main() -> None:
    # Affiche le journal de toutes les étapes. Chacune n'y écrit que
    # des nombres, jamais de donnée personnelle.
    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    # Les e-mails circulent entre les étapes, en mémoire. Ils partent
    # vers Odoo, jamais vers la base d'analyse.
    cleaned = clean_donations(fetch_donations())
    synced = sync_donors(load_settings(), build_donors(cleaned))
    load_donations(cleaned, synced)
    # La transaction du chargement est déjà validée. Le segment voit
    # donc les dons de ce lancement.
    fetch_segment()


if __name__ == "__main__":
    main()