import secrets
from pyrogram import Client
from pyrogram.types import Message


async def create_shortlink_wrapper(client: Client, file_payload: str) -> str:
    """
    Given the real (base64) file payload, creates a one-time verification token
    and returns the Telegram 'wrapper' deep-link tied to it.

    This wrapper link is what the ADMIN shortens manually in Arolinks and shares
    with users. It is NOT the real file link, so a user can never get the file
    by pasting/typing it directly — only by completing the shortlink, which
    redirects here.
    """
    token = secrets.token_urlsafe(16)
    # token -> real file payload mapping, not yet "claimed" by any user
    await client.mongodb.create_verify_token(0, token, file_payload)
    wrapper_link = f"https://t.me/{client.username}?start=v_{token}"
    return wrapper_link

