##############################
# Rapport chiffré d'une campagne, pour les personnes sans accès au
# CRM. Commande python -m pipeline.report, après l'envoi.
# Il ne contient que des chiffres agrégés, jamais de nom, d'e-mail
# ni d'identifiant. Toute valeur qui porte sur moins de 10 personnes
# est masquée.
# Les ouvertures ne sont pas affichées. Odoo les enregistre quand
# même, par un pixel de suivi. Le rapport ne les exploite pas.
##############################
import re
from datetime import datetime
from pathlib import Path

from pipeline.campaign import campaign_name, find_campaigns
from pipeline.load_analytics import connect_analytics
from pipeline.odoo_client import OdooSettings, call, load_settings

# Seuil des petits groupes. Convention de la statistique publique,
# proche de la règle 10-5 de l'ONS, sans l'arrondi.
THRESHOLD = 10
MASKED = "masqué"
REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
# Une trace ouverte ou avec réponse est aussi un e-mail envoyé.
SENT_STATUSES = {"sent", "open", "reply"}
PENDING_STATUSES = {"outgoing", "process", "pending"}
DONATION_QUERY = (
    "SELECT count(*), count(DISTINCT donor_id), sum(amount_cents)"
    " FROM donations"
)


# Même nom de campagne que le pipeline. Le rapport s'arrête si elle
# est introuvable, en plusieurs exemplaires ou pas encore envoyée
def sent_campaign(settings: OdooSettings, name: str) -> int:
    found = find_campaigns(settings, name)
    if len(found) != 1 or found[0]["state"] != "done":
        raise SystemExit("Report stopped: campaign not found or not sent")
    return found[0]["id"]


# Seuls les statuts des traces sont lus, jamais les destinataires
def campaign_counts(settings: OdooSettings, mailing_id: int) -> dict:
    traces = call(settings, "mailing.trace", "search_read", {
        "domain": [["mass_mailing_id", "=", mailing_id]],
        "fields": ["trace_status", "failure_type"],
    })
    sent = sum(t["trace_status"] in SENT_STATUSES for t in traces)
    pending = sum(t["trace_status"] in PENDING_STATUSES for t in traces)
    blacklisted = sum(
        t["trace_status"] == "cancel" and t["failure_type"] == "mail_bl"
        for t in traces
    )
    return {
        "Personnes ciblées": len(traces),
        "E-mails envoyés": sent,
        "En attente d'envoi": pending,
        "Exclues par la liste noire": blacklisted,
        "Autres exclusions ou échecs": (
            len(traces) - sent - pending - blacklisted
        ),
    }


# Le nombre de personnes sert au seuil. Il n'est pas affiché.
def donation_figures() -> tuple:
    with connect_analytics() as conn:
        donations, donors, total = conn.execute(DONATION_QUERY).fetchone()
    figures = {
        "Dons": donations,
        "Total collecté": f"{(total or 0) / 100:.2f} €",
    }
    return figures, donors


# Les zéros sont affichés, par convention. Un zéro peut quand même
# révéler une information sur tout un groupe, limite notée dans le
# README. Une seule valeur entre 1 et 9 masque toute la campagne,
# pour qu'aucune ne puisse être recalculée par soustraction.
def mask_campaign(counts: dict) -> dict:
    if any(0 < value < THRESHOLD for value in counts.values()):
        return {label: MASKED for label in counts}
    return counts


# Un total calculé sur peu de personnes révèle presque leurs dons.
# Le bloc est masqué sous le seuil.
def mask_donations(figures: dict, donors: int) -> dict:
    if donors < THRESHOLD:
        return {label: MASKED for label in figures}
    return figures


def table(values: dict) -> list:
    rows = [f"| {label} | {value} |" for label, value in values.items()]
    return ["| Indicateur | Valeur |", "|---|---|", *rows]


def render(name: str, campaign: dict, donations: dict) -> str:
    lines = [
        f"# Rapport de campagne {name}",
        "",
        f"Généré le {datetime.now():%Y-%m-%d à %H:%M}.",
        "",
        "## Campagne",
        "",
        *table(campaign),
        "",
        "## Dons",
        "",
        *table(donations),
        "",
        f"Une valeur est masquée quand elle porte sur moins de {THRESHOLD}"
        " personnes. Si une valeur de la campagne est masquée, toutes le"
        " sont, pour qu'aucune ne puisse être recalculée.",
    ]
    return "\n".join(lines) + "\n"


# La période vient de .env. Seuls les lettres, les chiffres et le
# tiret sont acceptés. Le fichier reste donc dans reports/.
def report_path(name: str) -> Path:
    period = name.rsplit(" ", 1)[-1]
    if not re.fullmatch(r"[A-Za-z0-9-]+", period):
        raise SystemExit("Report stopped: invalid campaign period")
    return REPORTS_DIR / f"campagne-{period}.md"


def main() -> None:
    settings = load_settings()
    name = campaign_name()
    # La période est contrôlée avant tout appel à Odoo ou à la base.
    path = report_path(name)
    # Le rapport croise deux sources. Les traces d'Odoo pour la
    # campagne, la base d'analyse pour les dons.
    mailing_id = sent_campaign(settings, name)
    campaign = mask_campaign(campaign_counts(settings, mailing_id))
    figures, donors = donation_figures()
    report = render(name, campaign, mask_donations(figures, donors))
    # Un rapport existant pour la même période est remplacé.
    REPORTS_DIR.mkdir(exist_ok=True)
    path.write_text(report, encoding="utf-8")
    print(report)
    print(f"Report written: reports/{path.name}")


if __name__ == "__main__":
    main()