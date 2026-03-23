import asyncio
import aiosqlite
import re
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

DB_NAME = "links.db"

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                url TEXT,
                category TEXT,
                title TEXT,
                added_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        await db.commit()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Welcome! Send me any link starting with http:// or https://"
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.message.from_user.id
    
    url_pattern = r'https?://\S+'
    urls = re.findall(url_pattern, text)
    
    if urls:
        url = urls[0]
        context.user_data['pending_url'] = url
        context.user_data['pending_title'] = text.replace(url, '').strip() or url
        
        categories = ['Food', 'Culture', 'Health', 'Tech', 'Work', 'Personal', 'Read Later']
        keyboard = []
        for cat in categories:
            keyboard.append([InlineKeyboardButton(cat, callback_data=f"save_{cat}")])
        keyboard.append([InlineKeyboardButton("➕ New Category", callback_data="new_cat")])
        
        await update.message.reply_text(
            f"🔗 Link found: {url}\n\nPick a category:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    else:
        await update.message.reply_text("Please send a valid URL starting with http:// or https://")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id
    
    if data.startswith("save_"):
        category = data.replace("save_", "")
        url = context.user_data.get('pending_url')
        title = context.user_data.get('pending_title', url)
        
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute(
                "INSERT INTO links (user_id, url, category, title) VALUES (?, ?, ?, ?)",
                (user_id, url, category, title)
            )
            await db.commit()
        
        await query.edit_message_text(f"✅ Saved to {category}!\n\n{url}")
        
    elif data == "new_cat":
        await query.edit_message_text("Send me the name of your new category:")
        context.user_data['awaiting_category'] = True
        
    elif data.startswith("view_"):
        category = data.replace("view_", "")
        await show_category_links(update, context, user_id, category)
        
    elif data == "back_to_cats":
        await show_user_categories(update, context, user_id)

async def show_user_categories(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT DISTINCT category, COUNT(*) FROM links WHERE user_id = ? GROUP BY category",
            (user_id,)
        )
        cats = await cursor.fetchall()
    
    if not cats:
        await context.bot.send_message(user_id, "No saved links yet!")
        return
    
    keyboard = [[InlineKeyboardButton(f"{c} ({n})", callback_data=f"view_{c}")] for c, n in cats]
    await context.bot.send_message(user_id, "Your categories:", reply_markup=InlineKeyboardMarkup(keyboard))

async def show_category_links(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int, category: str):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT url, title, added_date FROM links WHERE user_id = ? AND category = ? ORDER BY added_date DESC",
            (user_id, category)
        )
        links = await cursor.fetchall()
    
    if not links:
        text = f"No links in '{category}' yet."
    else:
        text = f"📁 {category} ({len(links)} links):\n\n"
        for i, (url, title, date) in enumerate(links, 1):
            text += f"{i}. {title[:50]}...\n🔗 {url}\n🕐 {date[:10]}\n\n"
    
    keyboard = [[InlineKeyboardButton("◀️ Back", callback_data="back_to_cats")]]
    await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), disable_web_page_preview=True)

async def categories(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    await show_user_categories(update, context, user_id)

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get('awaiting_category'):
        new_cat = update.message.text.strip()
        context.user_data['awaiting_category'] = False
        
        url = context.user_data.get('pending_url')
        title = context.user_data.get('pending_title', url)
        user_id = update.message.from_user.id
        
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute(
                "INSERT INTO links (user_id, url, category, title) VALUES (?, ?, ?, ?)",
                (user_id, url, new_cat, title)
            )
            await db.commit()
        
        await update.message.reply_text(f"✅ Saved to '{new_cat}'!")

def main():
    # Get token from environment variable
    TOKEN = os.environ.get("8773120781:AAHODUk3kQG2jv2EnaR3qHZ3sjgej1YQX0s")
    
    if not TOKEN:
        print("❌ Error: BOT_TOKEN not found!")
        return
    
    application = Application.builder().token(TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("categories", categories))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    application.add_handler(MessageHandler(filters.Entity("url"), handle_message))
    
    print("🤖 Bot is running 24/7!")
    application.run_polling()

if __name__ == "__main__":
    asyncio.run(init_db())
    main()
