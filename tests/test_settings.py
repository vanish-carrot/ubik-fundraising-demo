##############################
# Tests de read_env, la lecture commune des réglages.
# Ils lisent des .env temporaires, jamais le vrai.
# Lancement depuis la racine du dépôt : python -m pytest
##############################
import pytest

from pipeline.settings import read_env


# Crée un .env temporaire dans le dossier propre à chaque test.
def write_env(tmp_path, content):
    env_file = tmp_path / ".env"
    env_file.write_text(content)
    return env_file


# OTHER_SECRET est dans le fichier, mais pas dans le résultat 
# chaque appelant ne reçoit que ce qu'il demande.
def test_returns_only_requested_settings(tmp_path):
    env_file = write_env(tmp_path, "WANTED=a\nOPTIONAL=b\nOTHER_SECRET=c\n")
    values = read_env(env_file, ("WANTED",), ("OPTIONAL",))
    assert values == {"WANTED": "a", "OPTIONAL": "b"}


# Une valeur facultative absente vaut None 
# le défaut appartient à l'appelant, pas à la lecture du fichier.
def test_missing_optional_setting_is_none(tmp_path):
    env_file = write_env(tmp_path, "WANTED=a\n")
    values = read_env(env_file, ("WANTED",), ("OPTIONAL",))
    assert values == {"WANTED": "a", "OPTIONAL": None}


# match exige le message de notre garde-fou
# une TypeError levée par Python lui-même ne suffit pas.
@pytest.mark.parametrize(
    "required, optional",
    [
        ("WANTED", ()),
        (("WANTED",), "OPTIONAL"),
        (["WANTED"], ()),
    ],
    ids=["required-string", "optional-string", "required-list"],
)
def test_names_must_be_tuples(tmp_path, required, optional):
    env_file = write_env(tmp_path, "WANTED=a\n")
    with pytest.raises(TypeError, match="tuples of setting names"):
        read_env(env_file, required, optional)


# Les deux tests suivants sont déjà couverts côté client 
# ils sont repris ici sur read_env directement.
def test_missing_file_is_refused(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_env(tmp_path / ".env", ("WANTED",))


def test_empty_required_setting_is_refused(tmp_path):
    env_file = write_env(tmp_path, "WANTED=\n")
    with pytest.raises(ValueError, match="WANTED"):
        read_env(env_file, ("WANTED",))