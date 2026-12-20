import asyncio
import json
import os
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
DATA_FILE = "anime_data.json"

bot = Bot(token=TOKEN)
dp = Dispatcher()

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

class AddAnime(StatesGroup):
    code = State()
    photo = State()
    caption = State()
    videos = State()

def make_keyboard(code: str, total: int):
    buttons = []
    row = []
    for i in range(1, total + 1):
        row.append(InlineKeyboardButton(text=str(i), callback_data=f"ep:{code}:{i}"))
        if len(row) == 5:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)

@dp.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext):
    if ADMIN_ID and message.from_user.id != ADMIN_ID:
        return
    await state.set_state(AddAnime.code)
    await message.answer("1️⃣ Anime uchun qisqa kod yozing (masalan: omadsiz2):")

@dp.message(AddAnime.code)
async def add_code(message: Message, state: FSMContext):
    code = message.text.strip().lower()
    await state.update_data(code=code, videos=[])
    await state.set_state(AddAnime.photo)
    await message.answer("2️⃣ Anime poster rasmini yuboring:")

@dp.message(AddAnime.photo, F.photo)
async def add_photo(message: Message, state: FSMContext):
    await state.update_data(photo=message.photo[-1].file_id)
    await state.set_state(AddAnime.caption)
    await message.answer("3️⃣ Anime tavsif matnini yuboring:")

@dp.message(AddAnime.caption)
async def add_caption(message: Message, state: FSMContext):
    await state.update_data(caption=message.text)
    await state.set_state(AddAnime.videos)
    await message.answer("4️⃣ Endi qismlar videolarini 1-qismdan boshlab ketma-ket yuboring.\nHammasini yuborib bo'lgach /done deb yozing:")

@dp.message(AddAnime.videos, F.video)
async def add_video(message: Message, state: FSMContext):
    data = await state.get_data()
    videos = data["videos"]
    videos.append(message.video.file_id)
    await state.update_data(videos=videos)
    await message.answer(f"✅ {len(videos)}-qism qo'shildi. Keyingisini yuboring yoki /done bosing.")

@dp.message(Command("done"), AddAnime.videos)
async def add_done(message: Message, state: FSMContext):
    data = await state.get_data()
    db = load_data()
    db[data["code"]] = {
        "photo": data["photo"],
        "caption": data["caption"],
        "videos": data["videos"]
    }
    save_data(db)
    await state.clear()
    me = await bot.get_me()
    link = f"https://t.me{me.username}?start={data['code']}"
    await message.answer(f"🎉 Tayyor! Jami {len(data['videos'])} ta qism saqlandi.\n\nKanalga qo'yish uchun havola:\n{link}")

@dp.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject):
    code = (command.args or "").strip().lower()
    db = load_data()
    if code in db:
        anime = db[code]
        kb = make_keyboard(code, len(anime["videos"]))
        await message.answer_photo(photo=anime["photo"], caption=anime["caption"], reply_markup=kb)
    else:
        await message.answer("👋 Xush kelibsiz! Anime ko'rish uchun kanalimizdagi tugmani bosing.")

@dp.callback_query(F.data.startswith("ep:"))
async def send_episode(call: CallbackQuery):
    _, code, ep_str = call.data.split(":")
    ep = int(ep_str)
    db = load_data()
    if code not in db:
        await call.answer("Topilmadi", show_alert=True)
        return
    videos = db[code]["videos"]
    if 1 <= ep <= len(videos):
        await call.message.answer_video(video=videos[ep - 1], caption=f"🎬 {ep}-qism")
        await call.answer()

async def health(request):
    return web.Response(text="OK")

async def main():
    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", "8000"))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
