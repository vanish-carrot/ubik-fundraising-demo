##############################
# Tests du client Odoo. Ils n'appellent pas Odoo et ne lisent jamais le vrai .env.
# monkeypatch redirige ENV_FILE vers un dossier temporaire (tmp_path). La redirection est annulée à la fin de chaque test.
# Lancement depuis la racine du dépôt : python -m pytest
##############################
import pytest

import pipeline.odoo_client as odoo_client


def test_load_settings_fails_when_env_file_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(odoo_client, "ENV_FILE", tmp_path / ".env")
    with pytest.raises(FileNotFoundError):
        odoo_client.load_settings()


# Les trois formes d'une clé manquante. La forme sans "=" donne None : sans le garde-fou, "Bearer None" partirait dans l'en-tête.
@pytest.mark.parametrize(
    "content",
    [
        "ODOO_DB_NAME=test\nODOO_API_KEY=\n",
        "ODOO_DB_NAME=test\nODOO_API_KEY\n",
        "ODOO_DB_NAME=test\n",
    ],
    ids=["empty", "no-equals-sign", "absent"],
)
def test_load_settings_fails_when_api_key_is_missing_or_empty(tmp_path, monkeypatch, content):
    env_file = tmp_path / ".env"
    env_file.write_text(content)
    monkeypatch.setattr(odoo_client, "ENV_FILE", env_file)
    with pytest.raises(ValueError, match="ODOO_API_KEY"):
        odoo_client.load_settings()


# Rend permanent le contrôle du masquage : une régression sur repr=False serait détectée à chaque lancement.
def test_settings_repr_hides_api_key():
    settings = odoo_client.OdooSettings("http://127.0.0.1:8069", "test", "secret-value")
    assert "secret-value" not in repr(settings)
import pytest

import pipeline.odoo_client as odoo_client


def test_load_settings_fails_when_env_file_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(odoo_client, "ENV_FILE", tmp_path / ".env")
    with pytest.raises(FileNotFoundError):
        odoo_client.load_settings()


@pytest.mark.parametrize(
    "content",
    [
        "ODOO_DB_NAME=test\nODOO_API_KEY=\n",
        "ODOO_DB_NAME=test\nODOO_API_KEY\n",
        "ODOO_DB_NAME=test\n",
    ],
    ids=["empty", "no-equals-sign", "absent"],
)
def test_load_settings_fails_when_api_key_is_missing_or_empty(tmp_path, monkeypatch, content):
    env_file = tmp_path / ".env"
    env_file.write_text(content)
    monkeypatch.setattr(odoo_client, "ENV_FILE", env_file)
    with pytest.raises(ValueError, match="ODOO_API_KEY"):
        odoo_client.load_settings()


def test_settings_repr_hides_api_key():
    settings = odoo_client.OdooSettings("http://127.0.0.1:8069", "test", "secret-value")
    assert "secret-value" not in repr(settings)