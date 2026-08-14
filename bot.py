import os
import logging
from telegram import Update
from telegram.ext import Application, ChatMemberHandler, ContextTypes

# Enable logging to catch errors in your terminal console
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)

# ⚠️ YOUR SECRET BOT TOKEN KEY
TOKEN = "8947204209:AAFOj6cLMQnwdfcZJhyNjvq2N_P1ZYImaow"

# Database and tracking file settings
WELCOME_IMAGE_PATH = "welcome.jpg"  
DATABASE_FILE = "members.txt"
LAST_PIN_FILE = "last_pin.txt"

def has_been_here_before(user_id: int) -> bool:
    """Checks if a user ID is already saved in our local text file database."""
    if not os.path.exists(DATABASE_FILE):
        return False
    with open(DATABASE_FILE, "r") as f:
        existing_ids = f.read().splitlines()
    return str(user_id) in existing_ids

def save_user_id(user_id: int):
    """Saves a user ID to our local text file database so we remember them."""
    with open(DATABASE_FILE, "a") as f:
        f.write(f"{user_id}\n")

def get_last_pinned_id() -> int:
    """Retrieves the message ID of the last welcome message pinned by the bot."""
    if os.path.exists(LAST_PIN_FILE):
        with open(LAST_PIN_FILE, "r") as f:
            content = f.read().strip()
            if content.isdigit():
                return int(content)
    return None

def save_last_pinned_id(message_id: int):
    """Saves the new welcome message ID to track for future unpinning operations."""
    with open(LAST_PIN_FILE, "w") as f:
        f.write(str(message_id))

async def greet_approved_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Greets users dynamically only when they officially join, avoiding join-request loops."""
    result = update.chat_member
    if not result:
        return

    # Check their previous state and their new state
    old_status = result.old_chat_member.status
    new_status = result.new_chat_member.status
    
    # CRUCIAL FIX: Only run when they officially transition into a full member.
    # Ignore background "left -> left" or "left -> restricted" join-request steps.
    if new_status == "member" and old_status in ["left", "kicked", "restricted"]:
        user = result.new_chat_member.user
        user_id = user.id
        first_name = user.first_name
        chat_title = update.effective_chat.title
        chat_id = update.effective_chat.id
        
        # 1. DYNAMIC TEXT CHECK: Decide which message text to send
        if has_been_here_before(user_id):
            welcome_text = (
                f"Welcome back, {first_name}! 👋😊\n\n"
                f"Great to see you back in **{chat_title}**! "
                f"We missed you around here."
            )
            print(f"Recognized returning user: {first_name}")
        else:
            welcome_text = (
                f"Hello {first_name}! 👋\n\n"
                f"Welcome to **{chat_title}**.\n"
                f"Your join request has been approved. "
            )
            save_user_id(user_id)
            print(f"Logged brand new user: {first_name}")
        
        sent_message = None
        
        try:
            # 2. UNPIN PREVIOUS BLOCK
            last_pinned_id = get_last_pinned_id()
            if last_pinned_id:
                try:
                    await context.bot.unpin_chat_message(chat_id=chat_id, message_id=last_pinned_id)
                    print(f"Successfully unpinned older welcome card (ID: {last_pinned_id})")
                except Exception as unpin_err:
                    logging.warning(f"Could not unpin message {last_pinned_id}: {unpin_err}")

            # 3. Send the active welcome picture
            if os.path.exists(WELCOME_IMAGE_PATH):
                with open(WELCOME_IMAGE_PATH, 'rb') as photo_file:
                    sent_message = await context.bot.send_photo(
                        chat_id=chat_id,
                        photo=photo_file,
                        caption=welcome_text,
                        parse_mode="Markdown"
                    )
            else:
                sent_message = await context.bot.send_message(
                    chat_id=chat_id,
                    text=welcome_text,
                    parse_mode="Markdown"
                )
            
            # 4. FIXED PINNING BLOCK: Forces pinning even if member permissions are chaotic
            if sent_message:
                try:
                    await context.bot.pin_chat_message(
                        chat_id=chat_id,
                        message_id=sent_message.message_id,
                        disable_notification=False
                    )
                    save_last_pinned_id(sent_message.message_id)
                    print(f"Successfully pinned new welcome message for {first_name}!")
                except Exception as pin_sub_err:
                    logging.error(f"Telegram API blocked pinning due to group configuration: {pin_sub_err}")
                
        except Exception as e:
            logging.error(f"Error handling unpin/pin welcome workflow: {e}")
            if not sent_message:
                try:
                    sent_message = await context.bot.send_message(chat_id=chat_id, text=welcome_text, parse_mode="Markdown")
                    await context.bot.pin_chat_message(chat_id=chat_id, message_id=sent_message.message_id)
                    save_last_pinned_id(sent_message.message_id)
                except Exception as final_err:
                    logging.error(f"Complete system fallback failed: {final_err}")

def main():
    """Initializes and runs the bot."""
    app = Application.builder().token(TOKEN).build()
    app.add_handler(ChatMemberHandler(greet_approved_member, ChatMemberHandler.CHAT_MEMBER))
    
    print("Your Fixed Welcome-Back Bot is running natively...")
    app.run_polling(allowed_updates=[Update.CHAT_MEMBER])

if __name__ == "__main__":
    main()

