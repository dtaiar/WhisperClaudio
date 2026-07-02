from pathlib import Path

from whisperclaudio.config import DEFAULT_CONFIG_TOML, Config


def test_first_load_writes_default_file(tmp_path: Path):
    path = tmp_path / "config.toml"
    config = Config.load(path)
    assert path.exists()
    assert config.model == "small"
    assert config.hotkey_mode == "hold"
    assert config.ollama_enabled is False


def test_default_toml_parses_to_defaults(tmp_path: Path):
    path = tmp_path / "config.toml"
    path.write_text(DEFAULT_CONFIG_TOML)
    assert Config.load(path) == Config()


def test_custom_values_and_dictionary(tmp_path: Path):
    path = tmp_path / "config.toml"
    path.write_text(
        'model = "tiny"\nhotkey = "f9"\nhotkey_mode = "toggle"\n'
        '[dictionary]\n"figma" = "Figma"\n'
    )
    config = Config.load(path)
    assert config.model == "tiny"
    assert config.hotkey == "f9"
    assert config.hotkey_mode == "toggle"
    assert config.dictionary == {"figma": "Figma"}


def test_unknown_keys_ignored(tmp_path: Path):
    path = tmp_path / "config.toml"
    path.write_text('model = "tiny"\nfuture_option = true\n')
    assert Config.load(path).model == "tiny"
