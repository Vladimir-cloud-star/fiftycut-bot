import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from datetime import datetime

# ========== БЕРЁМ ДАННЫЕ ИЗ ПЕРЕМЕННЫХ ОКРУЖЕНИЯ (БЕЗОПАСНО) ==========
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
CHANNEL_LINK = os.getenv("CHANNEL_LINK", "https://t.me/FiftyCut")

if not BOT_TOKEN or not ADMIN_ID:
    raise ValueError("Ошибка: не заданы переменные окружения BOT_TOKEN или ADMIN_ID")

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Создание бота и диспетчера
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ========== ОПРЕДЕЛЕНИЕ СОСТОЯНИЙ (ШАГОВ ОПРОСА) ==========
class OrderForm(StatesGroup):
    choosing_format = State()
    choosing_music = State()
    waiting_music_file = State()
    choosing_voice = State()
    waiting_voice_text = State()
    waiting_idea = State()
    waiting_files = State()

# ========== КЛАВИАТУРЫ ==========
format_kb = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🎥 YouTube (до 10 мин)", callback_data="format_youtube")],
    [InlineKeyboardButton(text="✂️ Короткое видео (до 3 мин)", callback_data="format_short")],
    [InlineKeyboardButton(text="📱 Reels / TikTok / Shorts", callback_data="format_vertical")],
    [InlineKeyboardButton(text="🔧 Доработка готового видео", callback_data="format_fix")],
    [InlineKeyboardButton(text="❓ Другое", callback_data="format_other")]
])

music_kb = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🎵 Владимир подберёт сам", callback_data="music_my")],
    [InlineKeyboardButton(text="📎 У меня есть готовая музыка", callback_data="music_user")],
    [InlineKeyboardButton(text="🔇 Без музыки", callback_data="music_none")]
])

voice_kb = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🎙️ Да, нужна озвучка", callback_data="voice_yes")],
    [InlineKeyboardButton(text="🔇 Озвучка не нужна", callback_data="voice_no")]
])

ready_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="✅ Готово, все файлы отправил")]],
    resize_keyboard=True
)

confirm_kb = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="✅ Да, отправить заявку", callback_data="confirm_yes")],
    [InlineKeyboardButton(text="✏️ Нет, заполнить заново", callback_data="confirm_no")]
])

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========
order_data = {}

async def send_order_to_admin(user_id: int, username: str, data: dict, files_count: int):
    format_names = {
        "youtube": "YouTube (до 10 мин)",
        "short": "Короткое видео (до 3 мин)",
        "vertical": "Reels / TikTok / Shorts",
        "fix": "Доработка готового видео",
        "other": data.get("format_other_text", "Другое")
    }
    
    music_status = {
        "my": "🎵 Владимир подберёт сам",
        "user": "📎 Прислал свою музыку",
        "none": "🔇 Без музыки"
    }
    
    voice_status = {
        "yes": "Да",
        "no": "Нет"
    }
    
    message_text = (
        f"🔔 НОВАЯ ЗАЯВКА!\n\n"
        f"От: @{username} (ID: {user_id})\n\n"
        f"📁 Формат: {format_names.get(data.get('format'), data.get('format'))}\n"
        f"🎵 Музыка: {music_status.get(data.get('music'), data.get('music'))}\n"
        f"🎙️ Озвучка: {voice_status.get(data.get('voice'), data.get('voice'))}\n"
        f"📝 Пожелания: {data.get('idea', 'Не указаны')}\n"
        f"📎 Файлов получено: {files_count}\n\n"
        f"📅 Дата: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    )
    
    if data.get('voice_text'):
        message_text += f"\n🎙️ Текст озвучки: {data['voice_text']}"
    
    await bot.send_message(ADMIN_ID, message_text)

# ========== ХЭНДЛЕРЫ (КОРОТКИЕ ВЕРСИИ ДЛЯ ЭКОНОМИИ МЕСТА) ==========
@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "🎬 Привет! Я бот видеомонтажёра Владимира.\n\n"
        "Я помогу тебе оформить заказ на монтаж видео за 50₽ + отзыв.\n\n"
        "Готов начать? Нажми /order"
    )

@dp.message(Command("order"))
async def cmd_order(message: Message, state: FSMContext):
    await state.set_state(OrderForm.choosing_format)
    await message.answer("1️⃣ Какой формат видео тебе нужен?", reply_markup=format_kb)

@dp.callback_query(OrderForm.choosing_format, F.data.startswith("format_"))
async def process_format(callback: CallbackQuery, state: FSMContext):
    format_choice = callback.data.replace("format_", "")
    await state.update_data(format=format_choice)
    await callback.message.edit_text("2️⃣ Что насчёт музыки?", reply_markup=music_kb)
    await state.set_state(OrderForm.choosing_music)
    await callback.answer()

@dp.callback_query(OrderForm.choosing_music, F.data.startswith("music_"))
async def process_music(callback: CallbackQuery, state: FSMContext):
    music_choice = callback.data.replace("music_", "")
    await state.update_data(music=music_choice)
    
    if music_choice == "user":
        await callback.message.edit_text("🎵 Пришли аудиофайл или ссылку на музыку:")
        await state.set_state(OrderForm.waiting_music_file)
    else:
        await callback.message.edit_text("3️⃣ Нужна ли озвучка?", reply_markup=voice_kb)
        await state.set_state(OrderForm.choosing_voice)
    await callback.answer()

@dp.message(OrderForm.waiting_music_file, F.audio | F.document | F.text)
async def process_music_file(message: Message, state: FSMContext):
    await state.update_data(music_user_text="Музыка получена")
    await message.answer("✅ Музыка получена!\n\n3️⃣ Нужна ли озвучка?", reply_markup=voice_kb)
    await state.set_state(OrderForm.choosing_voice)

@dp.callback_query(OrderForm.choosing_voice, F.data.startswith("voice_"))
async def process_voice(callback: CallbackQuery, state: FSMContext):
    voice_choice = callback.data.replace("voice_", "")
    await state.update_data(voice=voice_choice)
    
    if voice_choice == "yes":
        await callback.message.edit_text("🎙️ Пришли текст для озвучки или напиши «на твой вкус»:")
        await state.set_state(OrderForm.waiting_voice_text)
    else:
        await callback.message.edit_text("4️⃣ Опиши пожелания (стиль, настроение):")
        await state.set_state(OrderForm.waiting_idea)
    await callback.answer()

@dp.message(OrderForm.waiting_voice_text, F.text)
async def process_voice_text(message: Message, state: FSMContext):
    await state.update_data(voice_text=message.text)
    await message.answer("4️⃣ Опиши пожелания (стиль, настроение):")
    await state.set_state(OrderForm.waiting_idea)

@dp.message(OrderForm.waiting_idea, F.text)
async def process_idea(message: Message, state: FSMContext):
    await state.update_data(idea=message.text)
    await state.update_data(files=[])
    await message.answer(
        "5️⃣ Присылай исходники (видео, фото, аудио). Когда закончишь — нажми «Готово».",
        reply_markup=ready_kb
    )
    await state.set_state(OrderForm.waiting_files)

@dp.message(OrderForm.waiting_files, F.video | F.photo | F.document | F.audio)
async def process_file(message: Message, state: FSMContext):
    data = await state.get_data()
    files_list = data.get("files", [])
    files_list.append("файл получен")
    await state.update_data(files=files_list)
    await message.answer(f"✅ Получено! Файлов: {len(files_list)}. Присылай ещё или нажми «Готово».")

@dp.message(OrderForm.waiting_files, F.text == "✅ Готово, все файлы отправил")
async def process_ready(message: Message, state: FSMContext):
    data = await state.get_data()
    files_count = len(data.get("files", []))
    
    format_names = {
        "youtube": "YouTube (до 10 мин)",
        "short": "Короткое (до 3 мин)",
        "vertical": "Reels / Shorts",
        "fix": "Доработка",
        "other": data.get("format_other_text", "Другое")
    }
    
    confirm_text = (
        f"📋 Проверь данные:\n\n"
        f"📁 Формат: {format_names.get(data.get('format'), data.get('format'))}\n"
        f"🎵 Музыка: {data.get('music')}\n"
        f"🎙️ Озвучка: {data.get('voice')}\n"
        f"📝 Пожелания: {data.get('idea', 'Не указаны')}\n"
        f"📎 Файлов: {files_count}\n\n"
        f"Всё верно?"
    )
    await message.answer(confirm_text, reply_markup=confirm_kb)
    await state.clear()

@dp.callback_query(F.data == "confirm_yes")
async def process_confirm_yes(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    user_id = callback.from_user.id
    username = callback.from_user.username or callback.from_user.first_name
    files_count = len(data.get("files", []))
    
    await send_order_to_admin(user_id, username, data, files_count)
    await callback.message.edit_text(
        f"✅ Заявка отправлена!\n\n"
        f"Ответ придёт в течение 1-2 часов.\n"
        f"Подпишись на канал: {CHANNEL_LINK}\n\n"
        f"Спасибо! 🙌"
    )
    await callback.answer()

@dp.callback_query(F.data == "confirm_no")
async def process_confirm_no(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text("❌ Отменено. Напиши /order для нового заказа.")
    await callback.answer()

@dp.message()
async def handle_unknown(message: Message):
    await message.answer("Напиши /start или /order")

async def main():
    print("🤖 Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())