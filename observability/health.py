import sqlite3

import requests

from config.settings import settings
from observability.logger import get_logger

logger = get_logger("health")


def check_config() -> bool:
    try:
        assert settings.project_root.exists()
        logger.info("config_check_passed", project_root=str(settings.project_root))
        return True
    except Exception as e:  # noqa: BLE001
        logger.error("config_check_failed", error=str(e))
        return False


def check_database() -> bool:
    try:
        db_path = settings.artifact_db
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
        conn.execute("SELECT 1")
        conn.close()
        logger.info("database_check_passed", db_path=str(db_path))
        return True
    except Exception as e:  # noqa: BLE001
        logger.error("database_check_failed", error=str(e))
        return False


def check_llm() -> bool:
    try:
        provider = settings.llm_provider.lower()
        if provider == "ollama":
            url = f"{settings.ollama_host}/api/tags"
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                logger.info(
                    "llm_check_passed",
                    provider=provider,
                    host=settings.ollama_host,
                )
                return True
        else:
            if settings.llm_api_key:
                logger.info("llm_check_passed", provider=provider)
                return True
        logger.warning(
            "llm_check_warning",
            provider=provider,
            message="LLM endpoint or API key not fully verified",
        )
        return True
    except Exception as e:  # noqa: BLE001
        logger.warning(
            "llm_check_warning",
            error=str(e),
            message="LLM connectivity check failed (will rely on fallbacks)",
        )
        return True


def check_oauth() -> bool:
    token_path = settings.project_root / "token.json"
    cred_path = settings.project_root / "credentials.json"
    exists = token_path.exists() or cred_path.exists()
    if exists:
        logger.info(
            "oauth_check_passed",
            token_present=token_path.exists(),
            credentials_present=cred_path.exists(),
        )
    else:
        logger.warning(
            "oauth_check_warning",
            message="No token.json or credentials.json found in root (required for live Classroom API)",
        )
    return True


def run_preflight_checks() -> bool:
    logger.info("starting_preflight_checks")
    ok_cfg = check_config()
    ok_db = check_database()
    ok_llm = check_llm()
    check_oauth()

    all_passed = ok_cfg and ok_db and ok_llm
    if all_passed:
        logger.info("preflight_checks_completed_successfully")
    else:
        logger.error("preflight_checks_failed")
    return all_passed
