from aiogram import Bot


async def send_message_to_user(bot: Bot, user_id: int, text: str, reply_markup = None) -> bool:
    try:
        await bot.send_message(chat_id=user_id, text=text, reply_markup=reply_markup)
        return True
    except Exception as e:
        # print(f"❌ Ошибка при отправке сообщения {user_id}: {e}")
        raise e


async def mass_mailing(bot: Bot, users: list[int], text: str) -> bool:
    try:
        for user in users:
            await send_message_to_user(bot, user, text)
        return True
    except Exception as e:
        print(str(e))
        return False