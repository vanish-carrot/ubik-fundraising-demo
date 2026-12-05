##############################
# Synchronisation avec Odoo : chaque personne reçoit un identifiant de donateur·rice, rangé dans le champ ref de sa fiche
# Cet identifiant relie la fiche Odoo aux dons de la base d'analyse, qui ne contient ni nom ni e-mail
# UUID n'est ni chronologique, ni calculé à partir de l'identité de la personne. Pas de triangulation possible
# Une fiche existante n'est jamais modifiée, sauf pour lui ajouter un identifiant s'il manque
# Plusieurs fiches pour la même adresse, une fiche archivée ou un ref étranger. La personne est mise de côté pour une vérification humaine.
# Sans consentement explicite, l'adresse est ajoutée à la liste noire d'Odoo. Le pipeline n'en retire/supprime jamais personne.
# Relancer la synchronisation ne crée pas de doublon.
# Le journal n'affiche que des nombres.
##############################
import logging
import uuid

import pandas as pd

from pipeline.odoo_client import OdooSettings, call

logger = logging.getLogger(__name__)

# Les recherches incluent les fiches & les entrées archivées
ALL_RECORDS = {"active_test": False}

# N'accepte que la forme exacte écrite par le pipeline. ref est un champ générique d'Odoo, que l'équipe peut remplir autrement
def is_donor_id(value) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        parsed = uuid.UUID(value)
    except ValueError:
        return False
    return (
        str(parsed) == value
        and parsed.variant == uuid.RFC_4122
        and parsed.version == 4
    )

# Une seule recherche pour toutes les adresses, sur l'adresse normalisée par Odoo. Même règle de casse qu'au nettoyage.
def find_partners(settings: OdooSettings, emails: list) -> dict:
    partners = call(settings, "res.partner", "search_read", {
        "domain": [["email_normalized", "in", emails]],
        "fields": ["email_normalized", "ref", "active"],
        "context": ALL_RECORDS,
    })
    by_email = {}
    for partner in partners:
        by_email.setdefault(partner["email_normalized"], []).append(partner)
    return by_email


# Chaque personne reçoit exactement une valeur dans donor_ids, None si elle est mise de côté. L'ordre reste aligné sur le tableau.
# Les créations sont regroupées en un seul appel, et chaque appel JSON-2 est une transaction.
def sync_partners(settings: OdooSettings, donors: pd.DataFrame) -> tuple:
    by_email = find_partners(settings, donors["email"].tolist())
    counts = {"found": 0, "created": 0, "ref_added": 0, "to_review": 0}
    donor_ids = []
    to_create = []
    for donor in donors.itertuples(index=False):
        matches = by_email.get(donor.email, [])
        if not matches:
            new_id = str(uuid.uuid4())
            to_create.append({"name": donor.name, "email": donor.email, "ref": new_id})
            donor_ids.append(new_id)
            counts["created"] += 1
        elif len(matches) > 1 or not matches[0]["active"]:
            donor_ids.append(None)
            counts["to_review"] += 1
        elif is_donor_id(matches[0]["ref"]):
            donor_ids.append(matches[0]["ref"])
            counts["found"] += 1
        elif not matches[0]["ref"]:
            new_id = str(uuid.uuid4())
            call(settings, "res.partner", "write", {
                "ids": [matches[0]["id"]], "vals": {"ref": new_id},
            })
            donor_ids.append(new_id)
            counts["ref_added"] += 1
        else:
            donor_ids.append(None)
            counts["to_review"] += 1
    if to_create:
        call(settings, "res.partner", "create", {"vals_list": to_create})
    return donor_ids, counts


# Un consentement absent ou manquant vaut refus. Mieux vaut ne pas contacter par doute que contacter par erreur
# create renvoie une entrée existante sans la réactiver si elle est archivée. action_add la réactive (testé contre Odoo)
# Les entrées archivées sont comptées avant, pour que les réactivations apparaissent dans le journal.
def blacklist_without_consent(settings: OdooSettings, donors: pd.DataFrame) -> tuple:
    emails = donors.loc[donors["email_marketing_consent"].ne(True), "email"].tolist()
    if not emails:
        return 0, 0
    before = call(settings, "mail.blacklist", "search_read", {
        "domain": [["email", "in", emails]],
        "fields": ["active"],
        "context": ALL_RECORDS,
    })
    reactivated = sum(1 for entry in before if not entry["active"])
    entry_ids = call(settings, "mail.blacklist", "create", {
        "vals_list": [{"email": email} for email in emails],
    })
    for entry_id in entry_ids:
        call(settings, "mail.blacklist", "action_add", {"ids": [entry_id]})
    return len(entry_ids), reactivated


# Le journal des fiches est écrit avant la liste noire. En cas d'arrêt, on sait déjà ce qui a été fait dans Odoo
# Les personnes sans identifiant sont écartées. Leurs dons ne seront pas chargés. Nécessite vérification humaine.
def sync_donors(settings: OdooSettings, donors: pd.DataFrame) -> pd.DataFrame:
    donor_ids, counts = sync_partners(settings, donors)
    logger.info(
        "Partners found: %d, created: %d, ref added: %d, to review: %d",
        counts["found"], counts["created"], counts["ref_added"], counts["to_review"],
    )
    ensured, reactivated = blacklist_without_consent(settings, donors)
    logger.info("Blacklist entries ensured: %d, reactivated: %d", ensured, reactivated)
    synced = donors.assign(donor_id=donor_ids)
    return synced[synced["donor_id"].notna()].reset_index(drop=True)