##############################
# Préparation de la campagne dans Odoo, en brouillon.
# Le pipeline ne l'envoie jamais. Une personne la relit & l'envoie
# manuellement depuis Odoo.
# La cible est désignée par les identifiants du segment, jamais par
# des noms ou des e-mails. La liste noire d'Odoo s'applique à l'envoi
# & exclut les personnes sans consentement.
# Une campagne par période. Une campagne existante n'est jamais
# recréée ni modifiée, ce qui évite un second envoi aux mêmes
# personnes.
##############################
import logging
from ast import literal_eval
from datetime import date

from pipeline.odoo_client import ENV_FILE, OdooSettings, call
from pipeline.settings import read_env

logger = logging.getLogger(__name__)

# Les recherches incluent les fiches & les campagnes archivées
ALL_RECORDS = {"active_test": False}

SUBJECT = "Un geste par mois pour défendre les droits humains"
EMAIL_FROM = "noreply@ubik.example.org"
# t-out insère le nom de chaque destinataire. À l'envoi, Odoo
# remplace /unsubscribe_from_list par un lien personnel & signé.
BODY_HTML = (
    '<p>Bonjour <t t-out="object.name"/>,</p>'
    "<p>Votre don a déjà fait la différence. Grâce à vous, nos équipes"
    " poursuivent leur travail sur le terrain.</p>"
    "<p>Pour aller plus loin, vous pouvez nous soutenir chaque mois."
    " Un don régulier nous donne la stabilité nécessaire pour agir sur"
    " le long terme.</p>"
    '<p><a href="https://ubik.example.org/don-regulier">'
    "Je soutiens Ubik chaque mois</a></p>"
    "<p>Merci de votre confiance,<br/>L'équipe d'Ubik</p>"
    '<p style="font-size: 12px; color: #666666;">Pour toute question sur'
    ' vos données, écrivez à <a href="mailto:dpo@ubik.example.org">'
    "dpo@ubik.example.org</a>.<br/>"
    "Vous ne souhaitez plus recevoir nos e-mails ?"
    ' <a href="/unsubscribe_from_list">Se désinscrire</a></p>'
)


# Une campagne par mois, par défaut. CAMPAIGN_PERIOD force un autre
# nom pour les tests & les démos. Un avertissement le signale.
def campaign_name() -> str:
    values = read_env(ENV_FILE, (), ("CAMPAIGN_PERIOD",))
    period = values["CAMPAIGN_PERIOD"]
    if period:
        logger.warning("Campaign period forced by CAMPAIGN_PERIOD")
    else:
        period = f"{date.today():%Y-%m}"
    return f"[pipeline] Passage au don régulier {period}"


# Le ciblage n'est défini qu'ici. La création et le contrôle
# utilisent donc la même définition.
def target_domain(donor_ids: list) -> list:
    return [("ref", "in", donor_ids)]


# Recherche par nom exact, archives comprises. 
# Une campagne archivée n'est donc pas recréée.
def find_campaigns(settings: OdooSettings, name: str) -> list:
    return call(settings, "mailing.mailing", "search_read", {
        "domain": [["name", "=", name]],
        "fields": ["id", "state"],
        "context": ALL_RECORDS,
    })


# L'identifiant du modèle res.partner est cherché, pas écrit en dur.
def partner_model_id(settings: OdooSettings) -> int:
    models = call(settings, "ir.model", "search_read", {
        "domain": [["model", "=", "res.partner"]],
        "fields": ["id"],
    })
    return models[0]["id"]


# Relit le brouillon en lecture seule. La case d'exclusion doit être
# cochée et le ciblage identique au segment. Le comptage prouve
# qu'Odoo sait appliquer ce ciblage. Il inclut les archives, car il
# vérifie le brouillon, pas la portée de l'envoi.
# Le message d'erreur ne contient aucune donnée.
def check_draft(settings: OdooSettings, ids: list, donor_ids: list) -> None:
    mailing = call(settings, "mailing.mailing", "read", {
        "ids": ids,
        "fields": ["mailing_domain", "use_exclusion_list"],
    })[0]
    domain = literal_eval(mailing["mailing_domain"])
    same_target = (
        [list(term) for term in domain]
        == [list(term) for term in target_domain(donor_ids)]
    )
    targeted = call(settings, "res.partner", "search_count", {
        "domain": domain,
        "context": ALL_RECORDS,
    })
    if (not mailing["use_exclusion_list"] or not same_target
            or targeted != len(donor_ids)):
        raise RuntimeError("Campaign draft differs from the current segment")


def prepare_campaign(settings: OdooSettings, donor_ids: list) -> str:
    # Segment vide, aucune campagne.
    if not donor_ids:
        logger.info("Campaign skipped: empty segment")
        return "skipped"
    name = campaign_name()
    logger.info("Campaign name: %s", name)
    existing = find_campaigns(settings, name)
    # Plusieurs campagnes du même nom. Rien n'est fait, une personne
    # doit vérifier manuellement
    if len(existing) > 1:
        logger.info("Campaigns to review: %d with the same name", len(existing))
        return "to_review"
    # Une campagne existante n'est pas modifiée. Un brouillon est
    # seulement revérifié. Une campagne envoyée ne l'est pas.
    if existing:
        if existing[0]["state"] == "draft":
            check_draft(settings, [existing[0]["id"]], donor_ids)
        logger.info("Campaign already present, not changed")
        return "present"
    # L'éditeur d'Odoo affiche body_arch. Vide, il propose des modèles
    # & efface le texte à l'enregistrement. Le même HTML va donc dans
    # body_arch &  body_html.
    # Le Reply-To et la case d'exclusion sont écrits explicitement,
    # sans compter sur les valeurs par défaut.
    # Le ciblage est écrit avec repr. Odoo le relit avec literal_eval.
    created = call(settings, "mailing.mailing", "create", {"vals_list": [{
        "name": name,
        "subject": SUBJECT,
        "email_from": EMAIL_FROM,
        "reply_to_mode": "new",
        "reply_to": EMAIL_FROM,
        "body_arch": BODY_HTML,
        "body_html": BODY_HTML,
        "mailing_model_id": partner_model_id(settings),
        "mailing_domain": repr(target_domain(donor_ids)),
        "use_exclusion_list": True,
    }]})
    check_draft(settings, created, donor_ids)
    logger.info("Campaign created as draft, segment size: %d", len(donor_ids))
    return "created"