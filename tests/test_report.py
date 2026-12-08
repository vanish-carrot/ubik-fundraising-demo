##############################
# Tests des règles de masquage du rapport et du chemin du fichier.
# Ces fonctions ne font que des calculs. Les tests n'appellent ni
# Odoo ni la base d'analyse.
# Avec les données de démo, tout est masqué. Ces tests prouvent
# l'autre sens, au-dessus du seuil les chiffres s'affichent.
# Lancement depuis la racine du dépôt. python -m pytest
##############################
import pytest

from pipeline.report import (
    MASKED,
    REPORTS_DIR,
    mask_campaign,
    mask_donations,
    report_path,
)


# Des zéros seuls restent affichés.
def test_zero_counts_are_shown():
    counts = {"a": 0, "b": 0}
    assert mask_campaign(counts) == counts


# Une seule valeur entre 1 et 9 masque toute la campagne, zéro
# compris. 1 est testé à part, c'est le cas le plus identifiant.
@pytest.mark.parametrize("small", [1, 9], ids=["one", "nine"])
def test_one_small_count_masks_the_whole_campaign(small):
    counts = {"a": 12, "b": small, "c": 0}
    assert mask_campaign(counts) == {"a": MASKED, "b": MASKED, "c": MASKED}


# Le seuil est "moins de 10". À 10 tout s'affiche.
def test_counts_at_threshold_are_shown():
    counts = {"a": 12, "b": 10, "c": 0}
    assert mask_campaign(counts) == counts


# Les dons sont masqués avec 9 personnes, affichés avec 10.
@pytest.mark.parametrize(
    "donors, masked",
    [(9, True), (10, False)],
    ids=["below-threshold", "at-threshold"],
)
def test_donations_masked_below_threshold(donors, masked):
    figures = {"Dons": 15, "Total collecté": "100.00 €"}
    expected = {label: MASKED for label in figures} if masked else figures
    assert mask_donations(figures, donors) == expected


def test_report_path_stays_in_reports_dir():
    path = report_path("[pipeline] Passage au don régulier 2026-12")
    assert path == REPORTS_DIR / "campagne-2026-12.md"


# Une période qui pourrait sortir de reports/ arrête le rapport.
# match exige le message de notre garde, pas n'importe quelle erreur.
@pytest.mark.parametrize(
    "period",
    ["../x", "x/y", "x.md"],
    ids=["parent-dir", "sub-dir", "dot"],
)
def test_report_path_refuses_unsafe_period(period):
    with pytest.raises(SystemExit, match="invalid campaign period"):
        report_path(f"[pipeline] Passage au don régulier {period}")