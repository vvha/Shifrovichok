from aiogram import Router, types
from bot.keyboards import KeyboardManager as KBM
from bot.services.vpn_management.interfaces import IVPNManager
import bot.texts as text
from bot.config import Config
import time

router = Router()


@router.callback_query(lambda c: c.data == "my_subscription")
async def profile(callback_query: types.CallbackQuery, vpn_manager: IVPNManager):
    # await vpn_manager.get_subscription(int(callback_query.id))
    sub = await vpn_manager.get_subscription(callback_query.from_user.id)
    try:
        expiry_date = sub["expires_at"].strftime("%Y.%m.%d")
        sub_url = f"{Config.SUB_CONV_URL}{sub['sub_id']}"
        await callback_query.message.delete()
        await callback_query.message.answer(
            text=text.get_profile_text(sub_url, expiry_date),
            reply_markup=KBM.profile(), parse_mode="HTML"
        )
    except Exception as e:
        await callback_query.message.answer(
            text='''⛔ Ошибка вывода подписки.
                 повторите попытку позже''',
            reply_markup=KBM.profile(), parse_mode="HTML"
        )
        print(e)


@router.callback_query(lambda c: c.data == "subscribe")
async def pay_for_sub(callback_query: types.CallbackQuery, vpn_manager: IVPNManager):
    await callback_query.message.delete()
    await callback_query.message.answer(
        text=text.PAYMENT_PLACEHOLDER, reply_markup=KBM.technical_placeholder(), parse_mode="HTML"
    )
    await callback_query.answer()

