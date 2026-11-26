"""Alembic.ini uses ConfigParser, which treats % as interpolation syntax."""


def prepare_database_url_for_alembic_ini(url: str) -> str:
    """Escape literal % for set_main_option; get_main_option returns the original URL."""
    return url.replace("%", "%%")