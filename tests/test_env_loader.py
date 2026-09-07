import os

from agents.collectors.env import load_dotenv


def test_load_dotenv_sets_new_vars(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("MY_TEST_TOKEN=abc123\n# comment\n\nOTHER=1\n", encoding="utf-8")
    monkeypatch.delenv("MY_TEST_TOKEN", raising=False)
    monkeypatch.delenv("OTHER", raising=False)

    load_dotenv(env_file)

    assert os.environ["MY_TEST_TOKEN"] == "abc123"
    assert os.environ["OTHER"] == "1"


def test_load_dotenv_does_not_override_existing_env(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("MY_TEST_TOKEN=from_file\n", encoding="utf-8")
    monkeypatch.setenv("MY_TEST_TOKEN", "from_real_env")

    load_dotenv(env_file)

    assert os.environ["MY_TEST_TOKEN"] == "from_real_env"


def test_load_dotenv_missing_file_is_a_no_op(tmp_path):
    load_dotenv(tmp_path / "does_not_exist.env")  # must not raise
