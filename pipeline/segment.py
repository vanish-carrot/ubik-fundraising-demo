##############################
# Lecture du segment de la campagne dans la base d'analyse.
# Le segment ne contient que des identifiants aléatoires. Ils servent
# ensuite à cibler les fiches Odoo par leur champ ref.
# Aucun nom ni aucun e-mail ne passe par ce fichier.
##############################
import logging

from pipeline.load_analytics import connect_analytics

logger = logging.getLogger(__name__)

# L'ordre est fixe pour obtenir la même liste à chaque lancement.
SEGMENT_QUERY = "SELECT donor_id FROM one_time_donors ORDER BY donor_id"


def fetch_segment() -> list[str]:
    with connect_analytics() as conn:
        rows = conn.execute(SEGMENT_QUERY).fetchall()
    # Odoo stocke le ref sous forme de texte. La conversion rend les
    # identifiants comparables.
    donor_ids = [str(row[0]) for row in rows]
    # Le journal affiche la taille du segment, même petite. Il sert à
    # l'exploitation, et la personne qui lance le pipeline a déjà
    # accès à Odoo. Le seuil des petits groupes s'applique au rapport.
    logger.info("Segment one_time_donors: %d", len(donor_ids))
    return donor_ids