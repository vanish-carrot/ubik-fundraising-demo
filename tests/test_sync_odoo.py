##############################
# Tests de la synchronisation avec Odoo, sans Odoo.
# FakeOdoo remplace call dans pipeline.sync_odoo, là où le module l'utilise. Il enregistre chaque appel :
# les tests vérifient les appels envoyés, mais aussi ceux qui ne doivent pas partir.
# Seconde sécurité : des réglages fictifs, avec une fausse clé et le port 9
# Données fictives : noms neutres et adresses en example.org
# Lancement depuis la racine du dépôt : python -m pytest
##############################
import uuid

import pandas as pd
import pytest

import pipeline.sync_odoo as sync_odoo
from pipeline.odoo_client import OdooSettings

SETTINGS = OdooSettings("http://127.0.0.1:9", "test", "fake-key")
# UUID 4 écrit à la main : le 4 en tête du troisième groupe donne la version, le 9 en tête du quatrième la variante.
VALID_ID = "3f2504e0-4f89-41d3-9a0c-0305e82c3301"
EMAIL = "person.a@example.org"


class FakeOdoo:
    def __init__(self):
        self.partners = []
        self.blacklist = []
        self.calls = []

    def __call__(self, settings, model, method, params):
        self.calls.append((model, method, params))
        if method == "search_read":
            return self.partners if model == "res.partner" else self.blacklist
        if method == "create":
            return list(range(1, len(params["vals_list"]) + 1))
        return None

    def methods(self):
        return [(model, method) for model, method, _ in self.calls]


@pytest.fixture
def fake(monkeypatch):
    odoo = FakeOdoo()
    monkeypatch.setattr(sync_odoo, "call", odoo)
    return odoo


def donors(*rows):
    return pd.DataFrame(rows, columns=["email", "name", "email_marketing_consent"])

# Seule la forme exacte écrite par le pipeline passe. not-a-uuid vérifie que l'erreur du constructeur est bien attrapée.
@pytest.mark.parametrize(
    "value, expected",
    [
        (VALID_ID, True),
        (VALID_ID.upper(), False),
        ("{" + VALID_ID + "}", False),
        ("urn:uuid:" + VALID_ID, False),
        (VALID_ID.replace("-", ""), False),
        ("6ba7b810-9dad-11d1-80b4-00c04fd430c8", False),
        ("C123", False),
        ("", False),
        (False, False),
        (None, False),
    ],
    ids=["canonical-v4", "uppercase", "braces", "urn", "no-hyphens",
         "version-1", "not-a-uuid", "empty", "odoo-false", "none"],
)
def test_is_donor_id(value, expected):
    assert sync_odoo.is_donor_id(value) is expected


def test_generated_ids_are_accepted():
    assert sync_odoo.is_donor_id(str(uuid.uuid4()))


def test_new_donor_is_created_with_a_new_id(fake):
    result = sync_odoo.sync_donors(SETTINGS, donors((EMAIL, "Person A", True)))
    assert fake.methods() == [("res.partner", "search_read"), ("res.partner", "create")]
    created = fake.calls[1][2]["vals_list"]
    assert created == [{"name": "Person A", "email": EMAIL, "ref": result.loc[0, "donor_id"]}]
    assert sync_odoo.is_donor_id(result.loc[0, "donor_id"])

# Aucun write. Une fiche qui a déjà un identifiant n'est pas modifiée.
def test_partner_with_valid_ref_is_reused_without_write(fake):
    fake.partners = [{"id": 7, "email_normalized": EMAIL, "ref": VALID_ID, "active": True}]
    result = sync_odoo.sync_donors(SETTINGS, donors((EMAIL, "Person A", True)))
    assert fake.methods() == [("res.partner", "search_read")]
    assert result.loc[0, "donor_id"] == VALID_ID


def test_partner_without_ref_gets_a_new_id(fake):
    fake.partners = [{"id": 7, "email_normalized": EMAIL, "ref": False, "active": True}]
    result = sync_odoo.sync_donors(SETTINGS, donors((EMAIL, "Person A", True)))
    assert fake.methods() == [("res.partner", "search_read"), ("res.partner", "write")]
    written = fake.calls[1][2]
    assert written["ids"] == [7]
    assert written["vals"]["ref"] == result.loc[0, "donor_id"]
    assert sync_odoo.is_donor_id(written["vals"]["ref"])

# Ni write ni create. La fiche n'est pas touchée, & la personne est écartée en attendant une vérification humaine.
@pytest.mark.parametrize(
    "partners",
    [
        [{"id": 7, "email_normalized": EMAIL, "ref": VALID_ID, "active": True},
         {"id": 8, "email_normalized": EMAIL, "ref": False, "active": True}],
        [{"id": 7, "email_normalized": EMAIL, "ref": VALID_ID, "active": False}],
        [{"id": 7, "email_normalized": EMAIL, "ref": "C123", "active": True}],
    ],
    ids=["several-partners", "archived-partner", "foreign-ref"],
)
def test_partners_to_review_are_left_untouched(fake, partners):
    fake.partners = partners
    result = sync_odoo.sync_donors(SETTINGS, donors((EMAIL, "Person A", True)))
    assert fake.methods() == [("res.partner", "search_read")]
    assert result.empty

# Trois personnes, trois cas. Vérifie qu'aucun identifiant n'est attribué à la mauvaise personne.
# Une seule recherche pour toutes les adresses, archives comprises, & l'ordre fiches puis liste noire.
def test_mixed_batch_keeps_ids_aligned_and_searches_once(fake):
    fake.partners = [
        {"id": 7, "email_normalized": "found@example.org", "ref": VALID_ID, "active": True},
        {"id": 8, "email_normalized": "review@example.org", "ref": "C123", "active": True},
    ]
    people = donors(
        ("new@example.org", "New", False),
        ("found@example.org", "Found", True),
        ("review@example.org", "Review", True),
    )
    result = sync_odoo.sync_donors(SETTINGS, people)
    search = fake.calls[0][2]
    assert search["domain"] == [["email_normalized", "in",
        ["new@example.org", "found@example.org", "review@example.org"]]]
    assert search["context"] == {"active_test": False}
    assert fake.methods() == [
        ("res.partner", "search_read"),
        ("res.partner", "create"),
        ("mail.blacklist", "search_read"),
        ("mail.blacklist", "create"),
        ("mail.blacklist", "action_add"),
    ]
    assert result["email"].tolist() == ["new@example.org", "found@example.org"]
    assert result.loc[0, "donor_id"] == fake.calls[1][2]["vals_list"][0]["ref"]
    assert result.loc[1, "donor_id"] == VALID_ID

# Un refus & une valeur manquante mènent tous deux à la liste noire. Person A, qui consent, n'est même pas recherchée.
# L'entrée archivée trouvée avant l'appel est comptée comme réactivée.
def test_missing_or_refused_consent_goes_to_the_blacklist(fake):
    fake.blacklist = [{"id": 1, "active": False}]
    people = donors(
        ("person.a@example.org", "Person A", True),
        ("person.b@example.org", "Person B", False),
        ("person.c@example.org", "Person C", None),
    )
    ensured, reactivated = sync_odoo.blacklist_without_consent(SETTINGS, people)
    assert fake.calls[0][2]["domain"] == [
        ["email", "in", ["person.b@example.org", "person.c@example.org"]]
    ]
    assert fake.calls[0][2]["context"] == {"active_test": False}
    assert fake.methods() == [
        ("mail.blacklist", "search_read"),
        ("mail.blacklist", "create"),
        ("mail.blacklist", "action_add"),
        ("mail.blacklist", "action_add"),
    ]
    assert fake.calls[1][2]["vals_list"] == [
        {"email": "person.b@example.org"},
        {"email": "person.c@example.org"},
    ]
    assert (ensured, reactivated) == (2, 1)

# Passe par sync_donors. La recherche de fiches prouve que le faux Odoo est actif, puis aucun appel à la liste noire.
def test_full_consent_makes_no_blacklist_call(fake):
    sync_odoo.sync_donors(SETTINGS, donors((EMAIL, "Person A", True)))
    assert fake.methods() == [("res.partner", "search_read"), ("res.partner", "create")]