import aiohttp
from config import AROLINKS_API_KEY

AROLINKS_BASE_URL = "https://arolinks.com/api"


async def get_shortlink(long_url: str) -> str:
    """
    Shortens a URL using the Arolinks API.
    Falls back to the original long_url if shortening fails for any reason,
    so the bot never breaks even if Arolinks is briefly down.
    """
    if not AROLINKS_API_KEY:
        return long_url

    params = {
        "api": AROLINKS_API_KEY,
        "url": long_url,
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(AROLINKS_BASE_URL, params=params, timeout=15) as resp:
                data = await resp.json()
                if data.get("status") == "success":
                    return data.get("shortenedUrl", long_url)
                return long_url
    except Exception:
        return long_url
