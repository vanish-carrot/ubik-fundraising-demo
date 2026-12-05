##############################
# Tests du cas qui réussit pour les réglages d'Odoo : chaque valeur
# arrive dans le bon champ & le port par défaut s'applique.
# Avec les tests d'échec de test_odoo_client.py, ils fixent le
# comportement de load_settings.
# Ils lisent des .env temporaires, jamais le vrai.
# Lancement depuis la racine du dépôt : python -m pytest
##############################
import pytest

import pipeline.odoo_client as odoo_client


# Port absent ou vide : 8069, le port par défaut de compose.yaml.
# Un port fourni est utilisé tel quel. La base et la clé ont des
# valeurs différentes : une inversion des deux champs serait détectée
@pytest.mark.parametrize(
    "port_line, expected_url",
    [
        ("", "http://127.0.0.1:8069"),
        ("ODOO_HOST_PORT=\n", "http://127.0.0.1:8069"),
        ("ODOO_HOST_PORT=18069\n", "http://127.0.0.1:18069"),
    ],
    ids=["port-absent", "port-empty", "port-set"],
)
def test_load_settings_maps_values_to_fields(
        tmp_path, monkeypatch, port_line, expected_url):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "ODOO_DB_NAME=test-db\nODOO_API_KEY=test-key\n" + port_line
    )
    monkeypatch.setattr(odoo_client, "ENV_FILE", env_file)
    settings = odoo_client.load_settings()
    assert settings.url == expected_url
    assert settings.database == "test-db"
    assert settings.api_key == "test-key"