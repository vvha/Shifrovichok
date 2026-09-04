import bot.safe_funcs
from aiogram import Router, types
from aiogram.filters import CommandStart

from bot.config import Config
from bot.keyboards import KeyboardManager as KBM
import bot.texts as text
from bot.utils import HTTPClient, is_admin

config = Config()

router = Router()

@router.message(CommandStart())
async def cmd_start(message: types.Message, backend_client: HTTPClient):
    async with backend_client:
        tg_id = message.from_user.id
        response = await backend_client.post(url=f"/clients", json={"tg_id": tg_id})
        is_created = response.json().get("is_created")
        if is_created:
            response = await backend_client.post(url=f"/subscriptions", json={"tg_id": tg_id, "period": "DAYS_1"})
            admin_msg =f"Пробная подписка клиента {tg_id} активирована" if response.status_code == 200 else f"Ошибка при создании подписки {tg_id}"
            for admin in config.ADMIN_IDS:
                if response.status_code == 200:
                    await message.bot.send_message(chat_id=admin, text=admin_msg)

        await message.answer(
            text.TEXT_NEW_CLIENT if is_created else text.TEXT_START,
            reply_markup=KBM.main_keyboard(is_admin(tg_id)),
            parse_mode="HTML"
        )


@router.callback_query(lambda c: c.data == "info")
async def info_callback(callback_query: types.CallbackQuery):
    await callback_query.message.edit_text(text=text.TEXT_INFO, reply_markup=KBM.info(), parse_mode="Markdown")
    await callback_query.answer()

@router.callback_query(lambda c: c.data == "guide")
async def guide_callback(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(text=text.GUIDE_MAIN, reply_markup=KBM.guide(), parse_mode="Markdown")
    await callback_query.answer()


@router.callback_query(lambda c: c.data == "phone_guide")
async def guide_phone_callback(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(text=text.GUIDE_PHONE, reply_markup=KBM.guide(), parse_mode="HTML")
    await callback_query.answer()


@router.callback_query(lambda c: c.data == "pc_guide")
async def guide_pc_callback(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(text=text.GUIDE_PC, reply_markup=KBM.guide(), parse_mode="HTML")
    await callback_query.answer()


@router.callback_query(lambda c: c.data == "tv_guide")
async def guide_tv_callback(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(text=text.GUIDE_TV, reply_markup=KBM.guide(), parse_mode="HTML")
    await callback_query.answer()


@router.callback_query(lambda c: c.data == "back_to_main")
async def back_to_main(callback_query: types.CallbackQuery):
    tg_id = callback_query.from_user.id
    await callback_query.answer()
    await callback_query.message.delete()
    await callback_query.message.answer(
        text.TEXT_START,
        reply_markup=KBM.main_keyboard(is_admin(tg_id)),
        parse_mode="HTML"
    )


@router.callback_query(lambda c: c.data == "usage_policy")
async def usage_policy(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(text=text.TEXT_USAGE_POLICY, reply_markup=KBM.usage_policy(), parse_mode="HTML")
    await callback_query.answer()


# @router.callback_query(lambda c: c.data == "support")
# async def support(callback_query: types.CallbackQuery):
#     await callback_query.message.delete()
#     await callback_query.message.answer(text=text.get_support_text("@shifrsupport"), reply_markup=KBM.support(), parse_mode="HTML")
#     await callback_query.answer()

@router.callback_query(lambda c: c.data == "tg_proxy")
async def tg_proxy_list(callback_query: types.CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer(text=text.TELEGRAM_PROXIES, reply_markup=KBM.telegram_proxies(), parse_mode="HTML")
    await callback_query.answer()


# @router.message(F.text == BTN_TEXT.BUTTON_GUIDE)
# async def guide(message: types.Message):
#     await message.delete()
#     await message.answer(text=text.GUIDE_MAIN, reply_markup=KBM.guide(), parse_mode="Markdown")
#
#
# @router.message(F.text == BTN_TEXT.BUTTON_GUIDE_PHONE)
# async def guide_phone_reply(message: types.Message):
#     await message.delete()
#     await message.answer(text=text.GUIDE_PHONE, reply_markup=KBM.guide(), parse_mode="HTML")
#
#
# @router.message(F.text == BTN_TEXT.BUTTON_GUIDE_PC)
# async def guide_pc_reply(message: types.Message):
#     await message.delete()
#     await message.answer(text=text.GUIDE_PC, reply_markup=KBM.guide(), parse_mode="HTML")
#
#
# @router.message(F.text == BTN_TEXT.BUTTON_GUIDE_TV)
# async def guide_tv_reply(message: types.Message):
#     await message.delete()
#     await message.answer(text=text.GUIDE_TV, reply_markup=KBM.guide(), parse_mode="HTML")
#
# @router.message(F.text == BTN_TEXT.BUTTON_BACK)
# async def back_to_main(message: types.Message):
#     await message.delete()
#     await cmd_start(message)
