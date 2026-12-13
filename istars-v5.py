"""i_stars casting registration & automatic announcement bot.

Requires: python-telegram-bot >= 22.0 (Python 3.11 – 3.15 compatible).
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path
from urllib.parse import urlencode

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatType
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("i_stars_bot")

NAME, AGE, LOCATION, PHONE, INTEREST, PHOTO_1, PHOTO_2, PHOTO_3 = range(8)
MIN_AGE = 6
MAX_AGE = 90

DEFAULT_ANNOUNCEMENT = (
    "🌟 i_stars agentligiga kasting va ro‘yxatdan o‘tish boshlandi!\n\n"
    "Ro‘yxatdan o‘tish uchun yosh chegarasi: 6 yoshdan 90 yoshgacha "
    "(18 yoshga to‘lmagan nomzodlar ota-ona yoki qonuniy vasiy roziligi bilan qatnashadi).\n\n"
    "Ism-familiya, yosh, hudud, telefon raqami, qiziqish va 3 ta rasm ko‘rib chiqish uchun "
    "faqat mas’ul adminlar ko‘radigan yopiq chatga yuboriladi.\n\n"
    "Ariza topshirish uchun quyidagi tugma orqali botga o‘ting va "
    "«📝 Ro‘yxatdan o‘tish» tugmasini bosing:"
)


def load_dotenv_file() -> None:
    """Load key=value pairs from local .env if present (without overriding existing env)."""
    env_candidates = [
        Path.cwd() / ".env",
        Path(__file__).resolve().parent / ".env",
    ]
    for env_path in env_candidates:
        if not env_path.is_file():
            continue
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
        break


def register_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("📝 Ro‘yxatdan o‘tish", callback_data="register")]]
    )


def bot_link_keyboard(bot_username: str | None) -> InlineKeyboardMarkup | None:
    if not bot_username:
        return None
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🤖 Botga o‘tish va ariza topshirish", url=f"https://t.me/{bot_username}")]]
    )


def share_bot_keyboard(bot_username: str | None) -> InlineKeyboardMarkup | None:
    if not bot_username:
        return None
    bot_url = f"https://t.me/{bot_username}"
    share_text = (
        "Aktyor, aktrisalik, san’at va Instagram serialga chiqishga qiziqadigan "
        "do‘stlaringizga yuboring:"
    )
    share_url = f"https://t.me/share/url?{urlencode({'url': bot_url, 'text': share_text})}"
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("📤 Do‘stlarga ulashish", url=share_url)],
            [InlineKeyboardButton("🤖 Bot havolasi", url=bot_url)],
        ]
    )


def is_admin(user_id: int | None, context: ContextTypes.DEFAULT_TYPE) -> bool:
    admin_id = context.bot_data.get("admin_user_id")
    return user_id is not None and admin_id is not None and user_id == admin_id


def normalize_phone(raw: str) -> str | None:
    cleaned = "".join(ch for ch in raw.strip() if ch.isdigit() or ch == "+")
    digits = "".join(ch for ch in cleaned if ch.isdigit())
    if not 7 <= len(digits) <= 15:
        return None
    if cleaned.startswith("+"):
        return f"+{digits}"
    return f"+{digits}"


async def send_announcement(app_or_context: Application | ContextTypes.DEFAULT_TYPE, custom_text: str = "") -> None:
    bot = app_or_context.bot
    bot_data = app_or_context.bot_data
    target_chat_id = bot_data.get("channel_chat_id")
    if target_chat_id is None:
        raise RuntimeError("CHANNEL_CHAT_ID belgilanmagan.")

    text = custom_text.strip() or DEFAULT_ANNOUNCEMENT
    markup = bot_link_keyboard(bot.username) if not custom_text.strip() else None
    await bot.send_message(
        chat_id=target_chat_id,
        text=text,
        reply_markup=markup,
    )


async def on_startup(app: Application) -> None:
    """Automatically post announcement to the target group/channel when bot starts."""
    if not app.bot_data.get("auto_post_on_start", False):
        return
    target_chat_id = app.bot_data.get("channel_chat_id")
    if target_chat_id is None:
        return
    try:
        await send_announcement(app)
        log.info("Startup announcement automatically sent to %s", target_chat_id)
    except TelegramError:
        log.exception("Failed to send automatic startup announcement to %s", target_chat_id)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message:
        return
    if update.effective_chat and update.effective_chat.type != ChatType.PRIVATE:
        await message.reply_text("Maxfiylik uchun bot bilan shaxsiy chatda yozishing.")
        return
    await message.reply_text(
        "Assalomu alaykum! i_stars agentligiga xush kelibsiz.\n\n"
        f"Ro‘yxatdan o‘tish uchun yosh chegarasi: {MIN_AGE} yoshdan {MAX_AGE} yoshgacha "
        "(18 yoshga to‘lmaganlar ota-ona yoki qonuniy vasiy roziligi bilan ariza topshiradi).\n\n"
        "Ism, yosh, hududingiz, telefon raqamingiz, qiziqishingiz va 3 ta rasmingiz arizani ko‘rib "
        "chiqish uchun faqat mas’ul adminlar ko‘radigan yopiq chatga yuboriladi. "
        "Uy manzilingizni yubormang; shahar/tuman kifoya. Davom etish orqali "
        "ushbu ma’lumotlarni ko‘rib chiqishga yuborishga rozilik bildirasiz.",
        reply_markup=register_keyboard(),
    )


async def chat_id_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not message or not chat:
        return
    await message.reply_text(
        f"Chat ID: `{chat.id}`\n"
        f"Chat turi: `{chat.type}`\n"
        f"Sizning User ID: `{user.id if user else 'noma’lum'}`",
        parse_mode="Markdown",
    )


async def post_now(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Immediately and automatically send announcement to target chat without confirmation."""
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return

    if not is_admin(user.id, context):
        await message.reply_text("Bu buyruq faqat mas’ul admin uchun.")
        return

    custom_text = " ".join(context.args).strip() if context.args else ""
    target_chat_id = context.bot_data.get("channel_chat_id")

    try:
        await send_announcement(context, custom_text=custom_text)
    except TelegramError as exc:
        log.exception("Failed to send post to target chat")
        await message.reply_text(
            f"❌ Yuborishda xatolik yuz berdi:\n`{exc.message}`\n\n"
            "Bot ushbu guruhga qo‘shilgani va xabar yozish huquqi borligini tekshiring.",
            parse_mode="Markdown",
        )
        return

    await message.reply_text(
        f"✅ Ma’lumot `{target_chat_id}` guruhiga avtomatik yuborildi!",
        parse_mode="Markdown",
    )


async def begin_registration(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query or not query.message:
        return ConversationHandler.END
    await query.answer()
    context.user_data.clear()
    await query.message.reply_text("Ism va familiyangizni yozing:")
    return NAME


async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    value = (update.message.text or "").strip()
    if not 3 <= len(value) <= 100:
        await update.message.reply_text("Iltimos, ism-familiyangizni to‘liq yozing (3–100 belgi).")
        return NAME
    context.user_data["name"] = value
    await update.message.reply_text(f"Yoshingizni raqam bilan yozing ({MIN_AGE}–{MAX_AGE}):")
    return AGE


async def get_age(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    raw = (update.message.text or "").strip()
    if not raw.isdecimal():
        await update.message.reply_text(
            f"Yoshingizni faqat raqam bilan kiriting ({MIN_AGE} dan {MAX_AGE} gacha)."
        )
        return AGE
    age = int(raw)
    if not MIN_AGE <= age <= MAX_AGE:
        await update.message.reply_text(
            f"Kechirasiz, ro‘yxatdan o‘tish uchun yosh chegarasi {MIN_AGE} yoshdan {MAX_AGE} yoshgacha."
        )
        context.user_data.clear()
        return ConversationHandler.END
    context.user_data["age"] = age
    await update.message.reply_text("Yashash hududingizni yozing (shahar/tuman; uy manzilini yubormang):")
    return LOCATION


async def get_location(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    value = (update.message.text or "").strip()
    if not 2 <= len(value) <= 120:
        await update.message.reply_text("Shahar yoki tumanni kiriting (2–120 belgi).")
        return LOCATION
    context.user_data["location"] = value
    await update.message.reply_text("Telefon raqamingizni yozing (masalan: +998901234567):")
    return PHONE


async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    raw = (
        update.message.contact.phone_number
        if update.message and update.message.contact
        else (update.message.text or "")
    )
    phone = normalize_phone(raw)
    if not phone:
        await update.message.reply_text(
            "Iltimos, telefon raqamini to‘g‘ri kiriting (masalan: +998901234567)."
        )
        return PHONE
    context.user_data["phone"] = phone
    await update.message.reply_text("Qiziqishlaringizni yozing (masalan: qo‘shiq, aktyorlik, reklama):")
    return INTEREST


async def get_interest(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    value = (update.message.text or "").strip()
    if not 2 <= len(value) <= 500:
        await update.message.reply_text("Qiziqishingizni 2–500 belgi bilan yozing.")
        return INTEREST
    context.user_data["interest"] = value
    await update.message.reply_text("1/3-rasmingizni yuboring (foto ko‘rinishida):")
    return PHOTO_1


async def receive_photo(update: Update, context: ContextTypes.DEFAULT_TYPE, number: int) -> int:
    if not update.message or not update.message.photo:
        await update.effective_message.reply_text("Iltimos, rasmni fayl emas, oddiy foto sifatida yuboring.")
        return number

    context.user_data.setdefault("photos", []).append(update.message.photo[-1].file_id)

    if number < PHOTO_3:
        next_step = number - PHOTO_1 + 2
        await update.message.reply_text(f"{next_step}/3-rasmingizni yuboring:")
        return number + 1

    review_chat_id = context.bot_data["review_chat_id"]
    data = context.user_data
    user = update.effective_user
    username = f"@{user.username}" if user and user.username else "ko‘rsatilmagan"
    user_id = user.id if user else "noma’lum"
    age_note = " (voyaga yetmagan — ota-ona roziligi talab etiladi)" if data["age"] < 18 else ""

    summary_text = (
        "🆕 i_stars ro‘yxatdan o‘tish arizasi\n\n"
        f"👤 Ism-familiya: {data['name']}\n"
        f"🎂 Yosh: {data['age']}{age_note}\n"
        f"📍 Hudud: {data['location']}\n"
        f"📞 Telefon: {data['phone']}\n"
        f"🎭 Qiziqish: {data['interest']}\n"
        f"📱 Telegram: {username}\n"
        f"🆔 User ID: {user_id}\n\n"
        "🔒 Arizani faqat adminlar ko‘radigan yopiq chatda saqlang."
    )

    try:
        await context.bot.send_message(chat_id=review_chat_id, text=summary_text)
        for index, file_id in enumerate(data["photos"], start=1):
            await context.bot.send_photo(
                chat_id=review_chat_id,
                photo=file_id,
                caption=f"{data['name']} — rasm {index}/3" if index == 1 else None,
            )
    except TelegramError:
        log.exception("Failed to forward registration to review chat")
        await update.message.reply_text(
            "Arizani yuborishda texnik xatolik yuz berdi. Iltimos, birozdan keyin /start orqali qayta urinib ko‘ring."
        )
        context.user_data.clear()
        return ConversationHandler.END

    bot_username = context.bot.username
    bot_link_line = f"https://t.me/{bot_username}" if bot_username else "Bot havolasi mavjud emas"
    await update.message.reply_text(
        "Tabriklaymiz, siz endi a’zo bo‘ldingiz! 🎉\n\n"
        "Aktyor, aktrisalik, san’at va Instagram serialga chiqishga qiziqadigan do‘stlaringizga yuboring:\n"
        f"{bot_link_line}",
        reply_markup=share_bot_keyboard(bot_username),
    )
    context.user_data.clear()
    return ConversationHandler.END


async def photo_1(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await receive_photo(update, context, PHOTO_1)


async def photo_2(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await receive_photo(update, context, PHOTO_2)


async def photo_3(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await receive_photo(update, context, PHOTO_3)


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.effective_message.reply_text(
        "Ro‘yxatdan o‘tish bekor qilindi. Qayta boshlash uchun /start bosing."
    )
    return ConversationHandler.END


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.exception("Unhandled bot error", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "Xatolik yuz berdi. Iltimos, birozdan keyin /start orqali qayta urinib ko‘ring."
            )
        except TelegramError:
            pass


def _parse_required_int(env_name: str) -> int:
    raw = os.environ.get(env_name, "").strip()
    if not raw:
        raise SystemExit(f"{env_name} muhit o‘zgaruvchisini belgilang.")
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{env_name} raqamli Telegram ID bo‘lishi kerak.") from exc


def _parse_optional_int(env_name: str) -> int | None:
    raw = os.environ.get(env_name, "").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{env_name} raqamli Telegram ID bo‘lishi kerak.") from exc


def main() -> None:
    load_dotenv_file()

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN muhit o‘zgaruvchisini belgilang.")

    review_chat_id = _parse_required_int("REVIEW_CHAT_ID")
    channel_chat_id = _parse_optional_int("CHANNEL_CHAT_ID") or review_chat_id
    admin_user_id = _parse_optional_int("ADMIN_USER_ID")
    auto_post_on_start = os.environ.get("AUTO_POST_ON_START", "1").strip().lower() in {"1", "true", "yes"}

    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

    app = Application.builder().token(token).post_init(on_startup).build()
    app.bot_data["review_chat_id"] = review_chat_id
    app.bot_data["channel_chat_id"] = channel_chat_id
    app.bot_data["admin_user_id"] = admin_user_id
    app.bot_data["auto_post_on_start"] = auto_post_on_start

    flow = ConversationHandler(
        entry_points=[CallbackQueryHandler(begin_registration, pattern="^register$")],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_age)],
            LOCATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_location)],
            PHONE: [
                MessageHandler((filters.TEXT | filters.CONTACT) & ~filters.COMMAND, get_phone)
            ],
            INTEREST: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_interest)],
            PHOTO_1: [MessageHandler(filters.PHOTO, photo_1), MessageHandler(~filters.COMMAND, photo_1)],
            PHOTO_2: [MessageHandler(filters.PHOTO, photo_2), MessageHandler(~filters.COMMAND, photo_2)],
            PHOTO_3: [MessageHandler(filters.PHOTO, photo_3), MessageHandler(~filters.COMMAND, photo_3)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        per_message=False,
        allow_reentry=True,
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("id", chat_id_cmd))
    app.add_handler(CommandHandler("post", post_now))
    app.add_handler(flow)
    app.add_error_handler(error_handler)

    log.info(
        "i_stars bot started | age=%s-%s | review_chat=%s | channel_chat=%s | auto_post=%s",
        MIN_AGE,
        MAX_AGE,
        review_chat_id,
        channel_chat_id,
        auto_post_on_start,
    )
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
