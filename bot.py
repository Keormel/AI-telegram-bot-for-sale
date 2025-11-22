import asyncio
import random
import os
from dotenv import load_dotenv
from pyrogram import Client, filters
from pyrogram.enums import ParseMode
from pyrogram.types import Message, ReplyKeyboardMarkup, InlineKeyboardMarkup, InlineKeyboardButton
from llm import find_best_matches, analyze_image_colors, describe_color
import db

load_dotenv()

API_ID = os.getenv("API_ID")
API_HASH = os.getenv("API_HASH")
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

if not all([API_ID, API_HASH, BOT_TOKEN]):
    raise ValueError("❌ Отсутствуют переменные окружения в .env файле: API_ID, API_HASH, BOT_TOKEN")

try:
    API_ID = int(API_ID)
except ValueError:
    raise ValueError("❌ API_ID должен быть числом")

app = Client("shoe_ai_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)

main_keyboard = ReplyKeyboardMarkup(
    [
        ["🧠 ИИ-Помощник"],
        ["📋 Мои заказы"],
        ["🧹 Очистить контекст"]
    ],
    resize_keyboard=True
)

print("Загрузка модели эмбеддингов...")
print("Mодель загружена.")
print("Бот запущен...")


@app.on_message(filters.command("start"))
async def start_command(client: Client, message: Message):
    user_id = message.from_user.id
    db.save_user_context(user_id, {})
    await message.reply(
        "👋 Привет! Я твой ИИ-стилист с 50-летним опытом в мире моды. "
        "Отправь фото своей одежды или опиши свой стиль — я подберу идеальные кроссовки из ассортимента магазина 👟",
        reply_markup=main_keyboard
    )


@app.on_message(filters.regex("🧹 Очистить контекст"))
async def clear_context(client: Client, message: Message):
    user_id = message.from_user.id
    db.save_user_context(user_id, {})
    await message.reply("✅ Контекст очищен. Начнём подбор заново!", reply_markup=main_keyboard)


@app.on_message(filters.regex("🧠 ИИ-Помощник"))
async def ai_helper(client: Client, message: Message):
    await message.reply(
        "Опиши, какую одежду ты носишь, или отправь фото — я подберу подходящие кроссовки 👟",
        reply_markup=main_keyboard
    )


@app.on_message(filters.regex("📋 Мои заказы"))
async def my_orders(client: Client, message: Message):
    user_id = message.from_user.id
    orders = db.get_user_orders(user_id)
    
    if not orders:
        await message.reply("📭 У вас нет заказов", reply_markup=main_keyboard)
        return
    
    order_text = "📋 <b>Ваши заказы:</b>\n\n"
    for order in orders:
        order_text += f"#{order['id']} - {order['item_name']}\n💰 {order['price']} ₽\n📊 Статус: {order['status']}\n\n"
    
    await message.reply(order_text, parse_mode=ParseMode.HTML, reply_markup=main_keyboard)


async def send_item_with_order_button(client, message, item, score=None):
    caption = f"<b>{item['full_name']}</b>\n"
    caption += f"<i>{item['description']}</i>\n\n"
    caption += f"💰 <b>Цена:</b> {item['price']} ₽"
    if score:
        caption += f"\n⭐ <b>Совпадение:</b> {score*100:.0f}%"
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"✅ Заказать", callback_data=f"order_{item['id']}_{item['price']}")],
    ])
    
    try:
        await message.reply_photo(
            item['photo'], 
            caption=caption, 
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard
        )
    except Exception:
        await message.reply(caption, parse_mode=ParseMode.HTML, reply_markup=keyboard)


@app.on_callback_query()
async def handle_order(client: Client, callback_query):
    user_id = callback_query.from_user.id
    data = callback_query.data
    
    if data.startswith("order_"):
        try:
            _, item_id, price = data.split("_")
            item_id = int(item_id)
            price = float(price)
            
            items = db.get_all_items()
            item = next((i for i in items if i['id'] == item_id), None)
            
            if item:
                draft_data = {
                    "item_id": item_id,
                    "item_name": item['full_name'],
                    "price": price,
                    "step": "name"
                }
                db.save_order_draft(user_id, draft_data)
                
                await callback_query.answer()
                await callback_query.message.reply(
                    "📝 Спасибо за интерес к товару!\n\n"
                    "Начнём оформление заказа. Укажи, пожалуйста, своё <b>имя и фамилию</b>:",
                    parse_mode=ParseMode.HTML
                )
            else:
                await callback_query.answer("❌ Товар не найден", show_alert=True)
        except Exception as e:
            print(f"❌ Ошибка при обработке заказа: {e}")
            await callback_query.answer("❌ Ошибка", show_alert=True)
    
    elif data.startswith("confirm_order_"):
        user_id = callback_query.from_user.id
        draft_data = db.get_order_draft(user_id)
        
        if draft_data and draft_data.get("step") == "confirm":
            try:
                order_id = db.save_order(
                    user_id,
                    draft_data["item_id"],
                    draft_data["item_name"],
                    draft_data["price"],
                    draft_data["full_name"],
                    draft_data["phone"],
                    draft_data["telegram_contact"],
                    draft_data["size"],
                    draft_data["address"]
                )
                
                db.delete_order_draft(user_id)
                
                await callback_query.answer()
                await callback_query.message.reply(
                    f"✅ <b>Заказ #{order_id} успешно принят!</b>\n\n"
                    f"Спасибо за покупку! 🎉\n"
                    f"Администратор свяжется с вами в ближайшее время.",
                    parse_mode=ParseMode.HTML,
                    reply_markup=main_keyboard
                )
                
                if ADMIN_ID:
                    admin_message = (
                        f"📦 <b>НОВЫЙ ЗАКАЗ #{order_id}</b>\n\n"
                        f"<b>Товар:</b> {draft_data['item_name']}\n"
                        f"<b>Цена:</b> {draft_data['price']} ₽\n\n"
                        f"<b>Данные покупателя:</b>\n"
                        f"👤 ФИО: {draft_data['full_name']}\n"
                        f"📞 Телефон: {draft_data['phone']}\n"
                        f"💬 Telegram: {draft_data['telegram_contact']}\n"
                        f"👟 Размер: {draft_data['size']}\n"
                        f"📍 Адрес: {draft_data['address']}\n\n"
                        f"<b>Статус:</b> pending"
                    )
                    try:
                        await client.send_message(ADMIN_ID, admin_message, parse_mode=ParseMode.HTML)
                    except Exception as e:
                        print(f"❌ Ошибка отправки админу: {e}")
            except Exception as e:
                print(f"❌ Ошибка сохранения заказа: {e}")
                await callback_query.answer("❌ Ошибка при сохранении заказа", show_alert=True)
    
    elif data == "cancel_order":
        user_id = callback_query.from_user.id
        db.delete_order_draft(user_id)
        await callback_query.answer()
        await callback_query.message.reply("❌ Заказ отменён.", reply_markup=main_keyboard)


@app.on_message(filters.text & ~filters.command(["start"]))
async def handle_text(client: Client, message: Message):
    user_id = message.from_user.id
    query = message.text.strip()
    
    if query in ["🧠 ИИ-Помощник", "📋 Мои заказы", "🧹 Очистить контекст"]:
        return
    
    draft_data = db.get_order_draft(user_id)
    
    if draft_data and draft_data.get("step") == "name":
        draft_data["full_name"] = query
        draft_data["step"] = "phone"
        db.save_order_draft(user_id, draft_data)
        await message.reply(
            f"✅ Спасибо, {query}!\n\n"
            f"Теперь укажи свой <b>номер телефона</b>:",
            parse_mode=ParseMode.HTML
        )
        return
    
    elif draft_data and draft_data.get("step") == "phone":
        draft_data["phone"] = query
        draft_data["step"] = "telegram"
        db.save_order_draft(user_id, draft_data)
        await message.reply(
            f"✅ Номер получен: {query}\n\n"
            f"Укажи свой <b>Telegram контакт</b> (@username или номер телефона для связи):",
            parse_mode=ParseMode.HTML
        )
        return
    
    elif draft_data and draft_data.get("step") == "telegram":
        draft_data["telegram_contact"] = query
        draft_data["step"] = "size"
        db.save_order_draft(user_id, draft_data)
        await message.reply(
            f"✅ Telegram контакт: {query}\n\n"
            f"Укажи <b>размер кроссовок</b> (например: 36, 37, 38 и т.д.):",
            parse_mode=ParseMode.HTML
        )
        return
    
    elif draft_data and draft_data.get("step") == "size":
        draft_data["size"] = query
        draft_data["step"] = "address"
        db.save_order_draft(user_id, draft_data)
        await message.reply(
            f"✅ Размер: {query}\n\n"
            f"Укажи свой <b>адрес доставки</b>:",
            parse_mode=ParseMode.HTML
        )
        return
    
    elif draft_data and draft_data.get("step") == "address":
        draft_data["address"] = query
        draft_data["step"] = "confirm"
        db.save_order_draft(user_id, draft_data)
        
        confirm_text = (
            f"📋 <b>Проверь данные заказа:</b>\n\n"
            f"<b>Товар:</b> {draft_data['item_name']}\n"
            f"<b>Цена:</b> {draft_data['price']} ₽\n\n"
            f"<b>Твои данные:</b>\n"
            f"👤 ФИО: {draft_data['full_name']}\n"
            f"📞 Телефон: {draft_data['phone']}\n"
            f"💬 Telegram: {draft_data['telegram_contact']}\n"
            f"👟 Размер: {draft_data['size']}\n"
            f"📍 Адрес: {draft_data['address']}\n\n"
            f"Всё верно?"
        )
        
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✅ Подтвердить", callback_data="confirm_order_yes"),
                InlineKeyboardButton("❌ Отменить", callback_data="cancel_order")
            ]
        ])
        
        await message.reply(confirm_text, parse_mode=ParseMode.HTML, reply_markup=keyboard)
        return
    
    print(f"🧠 Новый текстовый запрос: {query}")
    
    await message.reply("⏳ Ищу подходящие кроссовки...", reply_markup=main_keyboard)
    
    matches = find_best_matches(query, user_id)
    if not matches:
        await message.reply("😔 Не нашёл подходящие модели по вашему запросу.", reply_markup=main_keyboard)
        return
    
    matches = matches[:5]
    
    for item in matches:
        await send_item_with_order_button(client, message, item, item.get('score'))
        await asyncio.sleep(random.uniform(1, 2))


@app.on_message(filters.photo)
async def handle_photo(client: Client, message: Message):
    user_id = message.from_user.id
    print(f"📸 Пользователь {user_id} отправил фото")
    
    file_path = await message.download(file_name=f"user_{user_id}.jpg")
    
    colors = analyze_image_colors(file_path)
    color_desc = describe_color(colors)
    db.save_user_context(user_id, {"color": color_desc})
    
    await message.reply(
        f"🧠 Вижу ваш стиль — преимущественно <b>{color_desc}</b> цвета.\n⏳ Ищу подходящие варианты...",
        parse_mode=ParseMode.HTML
    )
    
    user_context = f"Пользователь ищет кроссовки {color_desc} цвета"
    matches = find_best_matches(user_context, user_id)
    
    if not matches:
        await message.reply("😔 Не удалось найти похожие модели.", reply_markup=main_keyboard)
        return
    
    matches = matches[:5]
    
    for item in matches:
        await send_item_with_order_button(client, message, item, item.get('score'))
        await asyncio.sleep(random.uniform(1, 2))


app.run()
