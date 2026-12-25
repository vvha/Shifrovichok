from aiogram import Bot


async def send_message_to_user(bot: Bot, user_id: int, text: str, reply_markup = None, entities = None) -> bool:
    try:
        await bot.send_message(chat_id=user_id, text=text, reply_markup=reply_markup, entities=entities)
        return True
    except Exception as e:
        # print(f"❌ Ошибка при отправке сообщения {user_id}: {e}")
        raise e


async def send_photo_to_user(bot: Bot, user_id: int, photo: str, caption: str = None, reply_markup = None,
                             entities = None) -> bool:
    try:
        await bot.send_photo(chat_id=user_id, photo=photo, caption=caption, reply_markup=reply_markup,
                             caption_entities=entities)
        return True
    except Exception as e:
        raise e


async def mass_mailing(bot: Bot, users: list[int], text: str | None, photo: str = None, entities = None) -> bool:
    for user in users:
        try:
            if photo:
                await send_photo_to_user(bot, user, photo, caption=text, entities=entities)
            else:
                await send_message_to_user(bot, user, text, entities=entities)
        except Exception as e:
            print(str(e))
    return True
