"""DATA_DIR resolution: environment, then .env, then <repo>/data (config.resolve_data_dir)."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from usdjpy import config  # noqa: E402


def test_default_is_repo_data(tmp_path):
    assert config.resolve_data_dir(env={}, env_file=tmp_path / "missing.env") == config.REPO_DATA_DIR


def test_dotenv_path_is_used(tmp_path):
    ssd = tmp_path / "ssd" / "usdjpy-data"
    ssd.mkdir(parents=True)
    env = tmp_path / ".env"
    env.write_text(f'# my drive\n\nexport USDJPY_DATA_DIR="{ssd}"\nOTHER=x\n')
    assert config.resolve_data_dir(env={}, env_file=env) == ssd.resolve()


def test_environment_overrides_dotenv(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    env = tmp_path / ".env"
    env.write_text(f"USDJPY_DATA_DIR={a}\n")
    assert config.resolve_data_dir(env={"USDJPY_DATA_DIR": str(b)}, env_file=env) == b.resolve()


def test_blank_or_commented_value_falls_back(tmp_path):
    env = tmp_path / ".env"
    env.write_text("# USDJPY_DATA_DIR=/Volumes/Gone\nUSDJPY_DATA_DIR=\n")
    assert config.resolve_data_dir(env={}, env_file=env) == config.REPO_DATA_DIR


def test_tilde_and_trailing_comment(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "d").mkdir()
    env = tmp_path / ".env"
    env.write_text("USDJPY_DATA_DIR=~/d  # on the SSD\n")
    assert config.resolve_data_dir(env={}, env_file=env) == (tmp_path / "d").resolve()


def test_missing_folder_raises_instead_of_falling_back(tmp_path):
    env = tmp_path / ".env"
    env.write_text(f"USDJPY_DATA_DIR={tmp_path / 'unplugged'}\n")
    with pytest.raises(RuntimeError, match="plug the drive in"):
        config.resolve_data_dir(env={}, env_file=env)


def test_calendars_stay_in_repo():
    assert config.CALENDARS_DIR == config.ROOT / "data" / "calendars"
    assert (config.CALENDARS_DIR / "fomc_decisions.csv").exists()
