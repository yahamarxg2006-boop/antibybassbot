from helper.helper_func import *
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
import humanize
from config import MSG_EFFECT


@Client.on_message(filters.command('start') & filters.private)
@force_sub
async def start_command(client: Client, message: Message):
    user_id = message.from_user.id
    present = await client.mongodb.present_user(user_id)
    if not present:
        try:
            await client.mongodb.add_user(user_id)
        except Exception as e:
            client.LOGGER(__name__, client.name).warning(f"Error adding a user:\n{e}")
    is_banned = await client.mongodb.is_banned(user_id)
    if is_banned:
        return await message.reply("**You have been banned from using this bot!**")
    text = message.text
    if len(text) > 7:
        try:
            base64_string = text.split(" ", 1)[1]
        except IndexError:
            return

        # ---------- Anti-Bypass: wrapper token coming back from a completed shortlink ----------
        if base64_string.startswith("v_"):
            token = base64_string[2:]
            real_payload = await client.mongodb.claim_verify_token(token)
            if not real_payload:
                # token doesn't exist, or was already used once before -> reused/shared shortlink
                await client.mongodb.log_bypass_attempt(user_id)
                return await message.reply(
                    "<b>🚫 Bypass Detected!</b>\n\n"
                    "<i>This verification link is invalid or has already been used. "
                    "Please get a fresh link and complete it properly to receive your file.</i>"
                )
            base64_string = real_payload  # fall through to normal file-serving logic below

        else:
            # ---------- Anti-Bypass: direct/raw file link hit without going through a shortlink ----------
            # Real file payloads are only ever wrapped as v_<token> links handed out via shortener.
            # Anything else hitting /start with a payload that isn't a v_ token is a bypass attempt.
            await client.mongodb.log_bypass_attempt(user_id)
            return await message.reply(
                "<b>🚫 Bypass Detected!</b>\n\n"
                "<i>You must complete the verification link to access this file. "
                "Direct access is not allowed.</i>"
            )

        string = await decode(base64_string)
        argument = string.split("-")
        
        ids = []
        if len(argument) == 3:
            try:
                start = int(int(argument[1]) / abs(client.db))
                end = int(int(argument[2]) / abs(client.db))
                ids = range(start, end + 1) if start <= end else list(range(start, end - 1, -1))
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Error decoding IDs: {e}")
                return

        elif len(argument) == 2:
            try:
                ids = [int(int(argument[1]) / abs(client.db_channel.id))]
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Error decoding ID: {e}")
                return
        temp_msg = await message.reply("Wait A Sec..")
        
        try:
            messages = await get_messages(client, ids)
        except Exception as e:
            await temp_msg.edit_text("Something Went Wrong..!")
            client.LOGGER(__name__, client.name).warning(f"Error getting messages: {e}")
            return
        finally:
            if messages:
                await temp_msg.delete()
            else:
                await temp_msg.edit("Couldn't find the files in the database.")

        yugen_msgs = []

        for msg in messages:
            caption = (client.messages.get('CAPTION', '').format(previouscaption=msg.caption.html if msg.caption else msg.document.file_name) if bool(client.messages.get('CAPTION', '')) and bool(msg.document)
                       else ("" if not msg.caption else msg.caption.html))


            reply_markup = msg.reply_markup if not client.disable_btn else None

            try:
                copied_msg = await msg.copy(chat_id=message.from_user.id, caption=caption, 
                                            reply_markup=(reply_markup if not client.disable_btn else None), protect_content=client.protect)
                yugen_msgs.append(copied_msg)
            except FloodWait as e:
                await asyncio.sleep(e.x)
                copied_msg = await msg.copy(chat_id=message.from_user.id, caption=caption, 
                                            reply_markup=(reply_markup if not client.disable_btn else None), protect_content=client.protect)
                yugen_msgs.append(copied_msg)
            except Exception as e:
                client.LOGGER(__name__, client.name).warning(f"Failed to send message: {e}")
                pass
        if messages:
            if client.auto_del > 0:
                enter = text
                k = await client.send_message(chat_id=message.from_user.id, 
                                          text=f'<blockquote><b><i>This File is deleting automatically in {humanize.naturaldelta(client.auto_del)}. Forward in your Saved Messages..!</i></b></blockquote>')
                asyncio.create_task(delete_files(yugen_msgs, client, k, enter))
                return
    else:
        buttons = [[InlineKeyboardButton("⚠️ ᴀʙᴏᴜᴛ ⚠️", callback_data = "about"), InlineKeyboardButton("✌️ ᴏᴡɴᴇʀ ✌️", user_id = client.owner)]]
        if user_id in client.admins:
            buttons.insert(0, [InlineKeyboardButton("⛩️ ꜱᴇᴛᴛɪɴɢꜱ ⛩️", callback_data="settings")])
        photo = client.messages.get("START_PHOTO", "")
        if photo:
            await client.send_photo(
                chat_id=message.chat.id,
                photo=photo,
                caption=client.messages.get('START', 'No Start Msg').format(
                    first=message.from_user.first_name,
                    last=message.from_user.last_name,
                    username=None if not message.from_user.username else '@' + message.from_user.username,
                    mention=message.from_user.mention,
                    id=message.from_user.id
                        
                ),
                message_effect_id=MSG_EFFECT,
                reply_markup=InlineKeyboardMarkup(buttons)
            )
        else:
            await client.send_message(
                chat_id=message.chat.id,
                text=client.messages.get('START', 'No Start Message').format(
                    first=message.from_user.first_name,
                    last=message.from_user.last_name,
                    username=None if not message.from_user.username else '@' + message.from_user.username,
                    mention=message.from_user.mention,
                    id=message.from_user.id
                        
                ),
                message_effect_id=MSG_EFFECT,
                reply_markup=InlineKeyboardMarkup(buttons)
            )
        return