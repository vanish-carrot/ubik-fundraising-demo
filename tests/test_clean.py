##############################
# Tests nettoyage sur des données en mémoire
# API n'est pas nécessaire.
##############################
import datetime

import pandas as pd

from pipeline.clean import build_donors, clean_donations, normalize_email


def test_normalize_email_strips_spaces_and_lowercases_ascii():
    assert normalize_email(" Person.A@Example.org ") == "person.a@example.org"

# Règle d'Odoo : une partie locale avec un caractère non ASCII garde sa casse, le domaine passe en minuscules
def test_normalize_email_keeps_non_ascii_local_part():
    assert normalize_email("Élise@Example.org") == "Élise@example.org"


# Vérifie aussi que le tableau d'origine reste intact après le nettoyage.
def test_clean_donations_converts_dates_without_changing_input():
    raw = pd.DataFrame([
        {"donation_id": "T1", "name": "Person A", "email": " Person.A@Example.org ",
         "amount_cents": 100, "donated_at": "2026-01-15", "email_marketing_consent": True},
    ])
    cleaned = clean_donations(raw)
    assert cleaned.loc[0, "donated_at"] == datetime.date(2026, 1, 15)
    assert cleaned.loc[0, "email"] == "person.a@example.org"
    assert raw.loc[0, "email"] == " Person.A@Example.org "

# Person A a trois dons, écrit de trois façons. Le plus récent (T4) est placé au milieu pour vérifier le tri par date
# Attendu : une seule ligne pour Person A, avec le nom & le consentement retiré de T4
def test_build_donors_merges_variants_and_keeps_latest_values():
    raw = pd.DataFrame([
        {"donation_id": "T1", "name": "Person A", "email": " person.a@example.org ",
         "amount_cents": 100, "donated_at": "2026-01-15", "email_marketing_consent": True},
        {"donation_id": "T4", "name": "P. A", "email": "PERSON.A@example.org",
         "amount_cents": 400, "donated_at": "2026-03-01", "email_marketing_consent": False},
        {"donation_id": "T2", "name": "Person A", "email": "Person.A@Example.org",
         "amount_cents": 200, "donated_at": "2026-02-01", "email_marketing_consent": True},
        {"donation_id": "T3", "name": "Person B", "email": "person.b@example.org",
         "amount_cents": 300, "donated_at": "2026-01-20", "email_marketing_consent": True},
    ])
    donors = build_donors(clean_donations(raw))
    # Les colonnes transmises à l'étape suivante ne contiennent ni montant ni identifiant de don.
    assert list(donors.columns) == ["email", "name", "email_marketing_consent"]
    assert len(donors) == 2
    person_a = donors[donors["email"] == "person.a@example.org"].iloc[0]
    assert person_a["name"] == "P. A"
    assert not person_a["email_marketing_consent"]