import os

REQUEST_TIMEOUT = 5


def get_api_base_url() -> str:
    return os.environ.get("API_BASE_URL", "http://localhost:8080").rstrip("/")
