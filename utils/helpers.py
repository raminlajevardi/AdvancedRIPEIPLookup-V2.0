import requests
from .network import get_ripe_db_info

def extract_last_as(as_path: str) -> str:
    """Extract the last AS number from an AS Path string."""
    if not as_path or not as_path.strip():
        return ""
    # اطمینان از اینکه as_path یک رشته است و به درستی تقسیم می‌شود
    as_path = str(as_path).strip()
    as_numbers = as_path.split()
    return as_numbers[-1] if as_numbers else ""

def get_as_name_and_netname(prefix: str, origin_as: str) -> tuple:
    """Get AS name and netname for a prefix and origin AS."""
    try:
        ripe_data = get_ripe_db_info(prefix)
        netname = ripe_data.get("netname", "")
        url = f"https://stat.ripe.net/data/as-overview/data.json?resource=AS{origin_as}"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        as_name = data.get("data", {}).get("holder", "")
        return as_name, netname
    except Exception:
        return "", ""