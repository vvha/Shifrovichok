from aiogram import Bot


async def send_message_to_user(bot: Bot, user_id: int, text: str) -> bool:
    try:
        await bot.send_message(user_id, text, parse_mode="HTML")
        return True
    except Exception as e:
        # print(f"❌ Ошибка при отправке сообщения {user_id}: {e}")
        return False


async def mass_mailing(bot: Bot, users: list[int], text: str) -> bool:
    try:
        for user in users:
            await send_message_to_user(bot, user, text)
        return True
    except Exception as e:
        print(str(e))
        return False