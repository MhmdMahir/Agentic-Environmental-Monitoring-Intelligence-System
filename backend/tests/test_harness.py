from src.auth.config import auth_settings


def test_conftest_env_wins_over_dotenv():
    assert auth_settings.CASDOOR_ENDPOINT == "http://casdoor.test"
