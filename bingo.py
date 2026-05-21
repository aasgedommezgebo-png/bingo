import asyncio
import random
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, CallbackQueryHandler, filters

import os
TOKEN = os.getenv("8668855422:AAHy1yqEi6c0eb2SVXen09mBecb3yuoXZNw")
ADMIN_ID = 6654835556

temp_user = {}
user_step = {}
user_form_msg = {}

# ======================
# TICKET TYPES
# ======================
TICKET_POOLS = {
    "50": [f"EM50-{str(i).zfill(4)}" for i in range(1, 351)],
    "100": [f"EM100-{str(i).zfill(4)}" for i in range(1, 351)],
    "200": [f"EM200-{str(i).zfill(4)}" for i in range(1, 351)],
}

# ======================
# KEYBOARDS
# ======================
def price_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("50 Birr", callback_data="price_50"),
            InlineKeyboardButton("100 Birr", callback_data="price_100"),
            InlineKeyboardButton("200 Birr", callback_data="price_200"),
        ]
    ])

def edit_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✏️ Name", callback_data="edit_name"),
            InlineKeyboardButton("✏️ Phone", callback_data="edit_phone"),
        ],
        [
            InlineKeyboardButton("✏️ Price", callback_data="edit_price"),
            InlineKeyboardButton("✏️ Tickets", callback_data="edit_tickets"),
        ]
    ])

# ======================
# PROGRESS UI
# ======================
def progress_text(user):
    steps = 0
    for field in ["name", "phone", "price", "tickets"]:
        if user.get(field):
            steps += 1
    percent = steps * 25
    bar = "█" * steps + "░" * (4 - steps)

    return (
        f"📋 Lottery Form\n"
        f"{bar} {percent}%\n\n"
        f"👤 Name: {user.get('name','❌')}\n"
        f"📞 Phone: {user.get('phone','❌')}\n"
        f"💰 Price: {user.get('price','❌')}\n"
        f"🎟 Tickets: {user.get('tickets','❌')}\n"
    )

async def update_form(context, user_id, prompt_text, keyboard=None):
    """Show buttons on top and prompt text below for user input."""
    msg_id = user_form_msg[user_id]
    user = temp_user[user_id]

    full_text = progress_text(user) + "\n" + prompt_text

    await context.bot.edit_message_text(
        chat_id=user_id,
        message_id=msg_id,
        text=full_text,
        reply_markup=keyboard if keyboard else edit_keyboard()
    )

# ======================
# START
# ======================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    temp_user[user_id] = {}
    user_step[user_id] = "name"

    levels = (
        "🎰 LOTTERY LEVELS\n\n"
        "💰 50 Birr → Prize: 12,500 Birr\n"
        "💰 100 Birr → Prize: 25,000 Birr\n"
        "💰 200 Birr → Prize: 50,000 Birr\n\n"
        "👇 Start registration below"
    )

    msg = await update.message.reply_text(levels + "\n\n📤 Enter your name:")
    user_form_msg[user_id] = msg.message_id

# ======================
# BUTTON HANDLER
# ======================
async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    data = query.data

    # Ignore if user has no session
    if user_id not in temp_user:
        return

    # -------- EDIT FIELDS --------
    if data.startswith("edit_"):
        field = data.split("_")[1]
        user_step[user_id] = field
        prompt = f"✏️ Enter {field}:"
        if field == "price":
            await update_form(context, user_id, prompt, price_keyboard())
        else:
            await update_form(context, user_id, prompt)
        return

    # -------- PRICE SELECT --------
    if data.startswith("price_"):
        price = data.split("_")[1]
        temp_user[user_id]["price"] = price
        user_step[user_id] = "tickets"
        await update_form(context, user_id, "🎟 Enter ticket count:")
        return

    # -------- ADMIN APPROVE / REJECT --------
    if data.startswith("approve_") or data.startswith("reject_"):
        if query.from_user.id != ADMIN_ID:
            await query.answer("Not allowed", show_alert=True)
            return

        target_id = int(data.split("_")[1])
        user = temp_user.get(target_id)
        if not user:
            await query.edit_message_text("❌ User data missing")
            return

        if data.startswith("approve_"):
            await context.bot.send_message(
                target_id,
                "✅ PAYMENT APPROVED\n\n🎟 Your Tickets:\n" +
                "\n".join(user["assigned_tickets"])
            )
            await context.bot.send_message(target_id, "🎉 Good luck! Winner will be announced soon.")
            await query.edit_message_text("✅ Approved")
        else:
            await context.bot.send_message(target_id, "❌ Payment Rejected")
            await query.edit_message_text("❌ Rejected")

        temp_user.pop(target_id, None)
        return

# ======================
# HANDLE TEXT
# ======================
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    text = update.message.text

    if user_id not in user_step:
        return

    step = user_step[user_id]
    user = temp_user[user_id]

    # -------- NAME --------
    if step == "name":
        user["name"] = text
        user_step[user_id] = "phone"
        await update_form(context, user_id, "📞 Enter phone:")
        return

    # -------- PHONE --------
    if step == "phone":
        user["phone"] = text
        user_step[user_id] = "price"
        await update_form(context, user_id, "💰 Select price:", price_keyboard())
        return

    # -------- TICKETS --------
    if step == "tickets":
        try:
            count = int(text)
        except:
            await update_form(context, user_id, "❗ Enter a valid number of tickets")
            return

        if "price" not in user:
            await update_form(context, user_id, "❗ Please select price first")
            return

        price = user["price"]
        tickets = random.sample(TICKET_POOLS[price], count)
        total = count * int(price)

        user["tickets"] = count
        user["assigned_tickets"] = tickets
        user["total"] = total

        # Send request automatically to admin
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✅ Approve", callback_data=f"approve_{user_id}"),
                InlineKeyboardButton("❌ Reject", callback_data=f"reject_{user_id}")
            ]
        ])
        await context.bot.send_message(
            ADMIN_ID,
            f"📢 NEW PAYMENT REQUEST\n\n"
            f"👤 Name: {user['name']}\n"
            f"📞 Phone: {user['phone']}\n"
            f"💰 Price: {user['price']} Birr\n"
            f"🎟 Count: {count}\n"
            f"💵 Total: {total} Birr\n\n"
            "🎫 Tickets:\n" + "\n".join(tickets),
            reply_markup=keyboard
        )

        await update_form(
            context,
            user_id,
            "💳 PAYMENT INFORMATION\n\n"
            "CBE: 1000108968943\n"
            "TELEBIRR: 0914746511\n"
            "WEGAGEN: 0055811830101\n\n"
            "⏳ Request sent to admin. Please wait."
        )

        user_step.pop(user_id)
        return

# ======================
# MAIN
# ======================
def main():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("🚀 Bot running...")
    app.run_polling()

if __name__ == "__main__":
    main()
