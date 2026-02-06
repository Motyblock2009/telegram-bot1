import json
import os
import time
import hashlib
from io import BytesIO

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.exceptions import TelegramForbiddenError

# ================= НАСТРОЙКИ =================
BOT_TOKEN = "7950408222:AAHuq2a4JMDmHd7uC29QKJ-dSiiCI0_4UrQ"

ADMINS = {
    5445428885,
    908132156
}

SUPPORT_USERNAME = "@fxww88"
PRIVATE_CHANNEL_ID = -1003897475695
PRICE = "500 ₽"

DATA_FILE = "users.json"

# ================= INIT =================
bot = Bot(BOT_TOKEN)
dp = Dispatcher()

# ================= SAFE SEND =================
async def safe_send(uid: int, text: str):
    try:
        await bot.send_message(uid, text)
    except TelegramForbiddenError:
        pass

# ================= STORAGE =================
def load_users():
    if not os.path.exists(DATA_FILE):
        return {}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_users():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

users = load_users()

def get_user(uid: int):
    uid = str(uid)
    if uid not in users:
        users[uid] = {
            "status": "none",   # none | pending | approved
            "pdf_hash": None
        }
        save_users()
    return users[uid]

def is_admin(uid: int) -> bool:
    return uid in ADMINS

# ================= KEYBOARDS =================
menu_kb = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="💳 Купить доступ", callback_data="buy")],
    [InlineKeyboardButton(text="📊 Мой статус", callback_data="status")],
    [InlineKeyboardButton(text="🆘 Поддержка", callback_data="support")]
])

# ================= COMMANDS =================
@dp.message(Command("start"))
async def start(m: types.Message):
    get_user(m.from_user.id)
    await m.answer(
        "💎 **VIP-доступ**\n\n"
        "✔ Полный доступ к материалам\n"
        "✔ Регулярные обновления\n"
        "✔ Поддержка администратора\n\n"
        "⬇️ Выберите действие:",
        reply_markup=menu_kb
    )

@dp.message(Command("help"))
async def help_cmd(m: types.Message):
    await m.answer(
        "❓ **Помощь**\n\n"
        f"💰 Стоимость: {PRICE}\n"
        "📄 Отправлять: PDF-чек\n"
        "⏳ Проверка: до 30 минут\n"
        f"🆘 Поддержка: {SUPPORT_USERNAME}"
    )

@dp.message(Command("admin"))
async def admin_cmd(m: types.Message):
    if not is_admin(m.from_user.id):
        await m.answer("⛔ У вас нет прав администратора.")
        return

    pending = sum(1 for u in users.values() if u["status"] == "pending")
    total = len(users)

    await m.answer(
        "👮 **Админ-панель**\n\n"
        f"👥 Пользователей: {total}\n"
        f"⏳ На проверке: {pending}\n\n"
        "Администрирование происходит через кнопки под PDF-чеками."
    )

# ================= MENU =================
@dp.callback_query(lambda c: c.data == "support")
async def support(c: CallbackQuery):
    await c.message.answer(f"🆘 Поддержка: {SUPPORT_USERNAME}")
    await c.answer()

@dp.callback_query(lambda c: c.data == "status")
async def status(c: CallbackQuery):
    s = get_user(c.from_user.id)["status"]
    text = {
        "none": "❌ Вы ещё не начинали оплату",
        "pending": "⏳ Чек на проверке",
        "approved": "✅ Доступ уже выдан"
    }[s]
    await c.message.answer(text)
    await c.answer()

@dp.callback_query(lambda c: c.data == "buy")
async def buy(c: CallbackQuery):
    u = get_user(c.from_user.id)

    if u["status"] == "approved":
        await c.message.answer("⛔ Доступ уже был выдан.")
        await c.answer()
        return

    await c.message.answer(
        "💳 **Оплата VIP-доступа**\n\n"
        f"💰 **Стоимость: {PRICE}**\n\n"
        "Карта:\n"
        "2200 7008 8565 3856\n"
        "Получатель: Матвей Ш.\n\n"
        "📄 После оплаты отправьте **PDF-чек**."
    )
    await c.answer()

# ================= PDF =================
@dp.message(lambda m: m.document is not None)
async def pdf(m: types.Message):
    u = get_user(m.from_user.id)

    if u["status"] != "none":
        await m.answer("⛔ Чек уже был отправлен или доступ выдан.")
        return

    if not m.document.file_name.lower().endswith(".pdf"):
        await m.answer("❌ Пожалуйста, отправьте PDF-чек.")
        return

    buf = BytesIO()
    await bot.download(m.document, destination=buf)
    pdf_hash = hashlib.sha256(buf.getvalue()).hexdigest()

    for other in users.values():
        if other.get("pdf_hash") == pdf_hash:
            await m.answer("⛔ Этот чек уже использовался.")
            return

    u["status"] = "pending"
    u["pdf_hash"] = pdf_hash
    save_users()

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"ok:{m.from_user.id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"no:{m.from_user.id}")
        ]
    ])

    for admin in ADMINS:
        await bot.send_document(
            admin,
            m.document.file_id,
            caption=f"💳 Новый платёж\n💰 {PRICE}\nID: {m.from_user.id}",
            reply_markup=kb
        )

    await m.answer(
        "✅ Чек получен.\n"
        "ℹ️ Проверка выполняется вручную администратором.\n"
        "Обычно до 30 минут."
    )

# ================= ADMIN ACTIONS =================
@dp.callback_query(lambda c: c.data.startswith("ok:"))
async def approve(c: CallbackQuery):
    if not is_admin(c.from_user.id):
        return

    uid = int(c.data.split(":")[1])
    u = get_user(uid)
    u["status"] = "approved"
    save_users()

    invite = await bot.create_chat_invite_link(
        PRIVATE_CHANNEL_ID,
        member_limit=1,
        expire_date=int(time.time()) + 600
    )

    await safe_send(
        uid,
        "🎉 **Оплата подтверждена!**\n\n"
        f"Вот ссылка на закрытый канал:\n{invite.invite_link}\n\n"
        "Если будут вопросы — напишите в поддержку."
    )
    await c.answer("Подтверждено")

@dp.callback_query(lambda c: c.data.startswith("no:"))
async def reject(c: CallbackQuery):
    if not is_admin(c.from_user.id):
        return

    uid = int(c.data.split(":")[1])
    users[str(uid)] = {"status": "none", "pdf_hash": None}
    save_users()

    await safe_send(uid, "❌ Оплата отклонена. Напишите в поддержку.")
    await c.answer("Отклонено")

# ================= START =================
async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
