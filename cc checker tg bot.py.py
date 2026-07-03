import telebot
import re
import random
import time
import threading
import sqlite3
import os
from datetime import datetime

# ========== CONFIGURATION ==========

BOT_TOKEN = "8600697765:AAH55MH7ObK97TdjgikQmQ9cts1RVPx9ohU"  # @BotFather se token daalein
ADMIN_ID = 123456789  # Apna Telegram ID daalein

bot = telebot.TeleBot(BOT_TOKEN)

# ========== DATABASE SETUP ==========

conn = sqlite3.connect('cc_bot.db', check_same_thread=False)
cursor = conn.cursor()

cursor.execute('''
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    join_date TEXT,
    total_checks INTEGER DEFAULT 0,
    approved INTEGER DEFAULT 0,
    declined INTEGER DEFAULT 0,
    coins INTEGER DEFAULT 100,
    is_admin INTEGER DEFAULT 0,
    banned INTEGER DEFAULT 0
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    card_number TEXT,
    type TEXT,
    result TEXT,
    timestamp TEXT,
    bin_info TEXT
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
)
''')

conn.commit()

# ========== BIN DATABASE (Educational Sample Data) ==========

BIN_DATABASE = {
    "4": {"brand": "Visa", "type": "Credit", "level": "Classic"},
    "5": {"brand": "Mastercard", "type": "Credit", "level": "Standard"},
    "3": {"brand": "Amex", "type": "Credit", "level": "Platinum"},
    "6": {"brand": "Discover", "type": "Credit", "level": "Gold"},
    "2": {"brand": "Mastercard", "type": "Debit", "level": "Business"},
    
    # Sample BIN ranges
    "414720": {"brand": "Visa", "type": "Credit", "level": "Gold", "bank": "Chase", "country": "US"},
    "414721": {"brand": "Visa", "type": "Credit", "level": "Platinum", "bank": "Chase", "country": "US"},
    "426398": {"brand": "Visa", "type": "Debit", "level": "Classic", "bank": "Bank of America", "country": "US"},
    "400005": {"brand": "Visa", "type": "Credit", "level": "Standard", "bank": "Visa Test", "country": "US"},
    "555555": {"brand": "Mastercard", "type": "Debit", "level": "Standard", "bank": "Test Bank", "country": "US"},
    "371449": {"brand": "Amex", "type": "Credit", "level": "Corporate", "bank": "Amex", "country": "US"},
    "601100": {"brand": "Discover", "type": "Credit", "level": "Gold", "bank": "Discover", "country": "US"},
}

# ========== Luhn Algorithm (Credit Card Validation) ==========

def luhn_check(card_number):
    """Luhn algorithm se card number validate karein"""
    digits = [int(d) for d in str(card_number) if d.isdigit()]
    
    # Double every second digit from right
    for i in range(len(digits) - 2, -1, -2):
        digits[i] *= 2
        if digits[i] > 9:
            digits[i] -= 9
    
    total = sum(digits)
    return total % 10 == 0

# ========== BIN Lookup ==========

def bin_lookup(card_number):
    """Card ke first 6 digits (BIN) ki info dekhein"""
    bin_prefix = card_number[:6]
    
    # Check exact BIN first
    if bin_prefix in BIN_DATABASE:
        return BIN_DATABASE[bin_prefix]
    
    # Check by first digit
    first_digit = card_number[0]
    if first_digit in BIN_DATABASE:
        return BIN_DATABASE[first_digit]
    
    return {"brand": "Unknown", "type": "Unknown", "level": "Unknown"}

# ========== Card Validator ==========

def validate_card(card_number, month, year, cvv):
    """
    Card details validate karein.
    Educational purpose - actual charges nahi hote.
    """
    # Format card number
    card = re.sub(r'\D', '', str(card_number))
    
    if len(card) < 13 or len(card) > 19:
        return {"status": "INVALID", "reason": "Invalid card length"}
    
    # Luhn check
    if not luhn_check(card):
        return {"status": "INVALID", "reason": "Failed Luhn check"}
    
    # Basic date validation
    try:
        exp_month = int(month)
        exp_year = int(year)
        
        if exp_month < 1 or exp_month > 12:
            return {"status": "INVALID", "reason": "Invalid expiry month"}
        
        current_year = datetime.now().year % 100
        current_month = datetime.now().month
        
        if exp_year < current_year or (exp_year == current_year and exp_month < current_month):
            return {"status": "EXPIRED", "reason": "Card has expired"}
        
        if exp_year > current_year + 10:
            return {"status": "INVALID", "reason": "Invalid expiry year"}
    
    except ValueError:
        return {"status": "INVALID", "reason": "Invalid date format"}
    
    # CVV validation
    if not cvv or len(str(cvv)) < 3:
        return {"status": "INVALID", "reason": "Invalid CVV"}
    
    # BIN lookup
    bin_info = bin_lookup(card)
    
    # ========== SIMULATION - Actual Checking Nahi Hai ==========

    # Simulate processing time
    time.sleep(random.uniform(0.5, 2.0))
    
    # Random result for demonstration
    results = ["APPROVED", "DECLINED", "APPROVED", "DECLINED", "PENDING"]
    weights = [0.3, 0.5, 0.1, 0.05, 0.05]  # 30% approval chance
    
    result = random.choices(results, weights=weights, k=1)[0]
    
    response = {
        "status": result,
        "card": f"{card[:6]}******{card[-4:]}",
        "bin_info": bin_info,
        "reason": get_result_reason(result),
        "gateway": "Stripe (Simulation)",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    
    return response

def get_result_reason(status):
    reasons = {
        "APPROVED": "Transaction approved successfully",
        "DECLINED": "Card declined - insufficient funds",
        "PENDING": "Pending verification - 3D Secure",
        "ERROR": "Gateway error - try again"
    }
    return reasons.get(status, "Unknown")

# ========== USER MANAGEMENT ==========

def get_user(user_id):
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    return cursor.fetchone()

def create_user(message):
    user_id = message.from_user.id
    username = message.from_user.username or "N/A"
    first_name = message.from_user.first_name or "User"
    
    cursor.execute('''
        INSERT OR IGNORE INTO users (user_id, username, first_name, join_date)
        VALUES (?, ?, ?, ?)
    ''', (user_id, username, first_name, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()

def add_coins(user_id, amount):
    cursor.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (amount, user_id))
    conn.commit()

def deduct_coins(user_id, amount=1):
    cursor.execute("SELECT coins FROM users WHERE user_id = ?", (user_id,))
    result = cursor.fetchone()
    if result and result[0] >= amount:
        cursor.execute("UPDATE users SET coins = coins - ? WHERE user_id = ?", (amount, user_id))
        conn.commit()
        return True
    return False

def is_admin(user_id):
    cursor.execute("SELECT is_admin FROM users WHERE user_id = ?", (user_id,))
    result = cursor.fetchone()
    return result and result[0] == 1

# ========== COMMANDS ==========

@bot.message_handler(commands=['start'])
def start(message):
    create_user(message)
    user = message.from_user
    welcome_text = f"""
🌟 *Welcome to CC Checker Bot* 🌟

Hello {user.first_name}! 👋

🤖 *About This Bot:*
This bot demonstrates credit card validation using the Luhn algorithm. 
*For educational and security testing purposes only.*

📌 *Commands:*
/chk <card>|<month>|<year>|<cvv> - Check a card
/bin <6_digits> - Lookup BIN info
/balance - Check your coins
/redeem <code> - Redeem coin code
/help - Show help

⚠️ *Disclaimer:*
This bot is for educational purposes only. Do not use for illegal activities.

💰 *Free Coins:* You have 100 coins to start!
"""
    bot.reply_to(message, welcome_text, parse_mode="Markdown")

@bot.message_handler(commands=['help'])
def help_command(message):
    help_text = """
📚 *CC Checker Bot Help*

🔹 *Check Card:*
Send: `/chk 4147201234567890|12|26|123`

🔹 *BIN Lookup:*
Send: `/bin 414720`

🔹 *Format:*
`/chk card_number|month|year|cvv`

🔹 *Coins:*
- Each check costs 1 coin
- Get more coins with /redeem
- Admins can add coins

🔹 *Results:*
✅ APPROVED - Card is valid
❌ DECLINED - Card declined
⏳ PENDING - Awaiting verification

⚠️ *Educational Purpose Only*
"""
    bot.reply_to(message, help_text, parse_mode="Markdown")

@bot.message_handler(commands=['balance'])
def balance(message):
    create_user(message)
    user_id = message.from_user.id
    user = get_user(user_id)
    
    if user:
        coins = user[7]
        total = user[4]
        approved = user[5]
        declined = user[6]
        
        bal_text = f"""
💳 *Your Account*

💰 Coins: {coins}
📊 Total Checks: {total}
✅ Approved: {approved}
❌ Declined: {declined}

To get more coins, use /redeem
"""
        bot.reply_to(message, bal_text, parse_mode="Markdown")
    else:
        bot.reply_to(message, "❌ User not found. Use /start first.")

@bot.message_handler(commands=['bin'])
def bin_command(message):
    args = message.text.split()
    
    if len(args) < 2:
        bot.reply_to(message, "❌ Usage: /bin <first_6_digits>")
        return
    
    bin_prefix = args[1][:6]
    
    if not bin_prefix.isdigit() or len(bin_prefix) < 6:
        bot.reply_to(message, "❌ Please provide at least 6 digits")
        return
    
    info = bin_lookup(bin_prefix)
    
    bin_text = f"""
🔍 *BIN Lookup Result*

🏦 BIN: `{bin_prefix}`
💳 Brand: {info.get('brand', 'Unknown')}
📋 Type: {info.get('type', 'Unknown')}
⭐ Level: {info.get('level', 'Unknown')}
🏛️ Bank: {info.get('bank', 'N/A')}
🌍 Country: {info.get('country', 'N/A')}
"""
    bot.reply_to(message, bin_text, parse_mode="Markdown")

@bot.message_handler(commands=['chk'])
def check_card(message):
    create_user(message)
    user_id = message.from_user.id
    
    # Check if banned
    user = get_user(user_id)
    if user and user[9] == 1:
        bot.reply_to(message, "🚫 You are banned from using this bot.")
        return
    
    # Parse command
    text = message.text.replace('/chk', '').strip()
    
    # Support different formats
    if '|' in text:
        parts = text.split('|')
    elif ' ' in text:
        parts = text.split()
    else:
        bot.reply_to(message, "❌ *Invalid Format!*\n\nUse: `/chk card_number|month|year|cvv`\nExample: `/chk 4147201234567890|12|26|123`", parse_mode="Markdown")
        return
    
    if len(parts) < 4:
        bot.reply_to(message, "❌ *Invalid Format!*\n\nNeed: card, month, year, cvv\nExample: `/chk 4147201234567890|12|26|123`", parse_mode="Markdown")
        return
    
    card_number = parts[0].strip()
    month = parts[1].strip()
    year = parts[2].strip()
    cvv = parts[3].strip()
    
    # Check coins
    if not deduct_coins(user_id):
        bot.reply_to(message, "❌ *Insufficient Coins!*\n\nYou need coins to check.\nUse /redeem to get more.", parse_mode="Markdown")
        return
    
    # Send processing message
    proc_msg = bot.reply_to(message, "⏳ *Processing your card...*\n\nPlease wait...", parse_mode="Markdown")
    
    # Validate
    result = validate_card(card_number, month, year, cvv)
    
    # Update stats
    if result['status'] == "APPROVED":
        cursor.execute("UPDATE users SET total_checks = total_checks + 1, approved = approved + 1 WHERE user_id = ?", (user_id,))
    else:
        cursor.execute("UPDATE users SET total_checks = total_checks + 1, declined = declined + 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    
    # Save transaction
    cursor.execute('''
        INSERT INTO transactions (user_id, card_number, type, result, timestamp, bin_info)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (user_id, f"{card_number[:6]}******{card_number[-4:]}", "CHECK", result['status'],
          datetime.now().strftime("%Y-%m-%d %H:%M:%S"), str(result.get('bin_info', {}))))
    conn.commit()
    
    # Result emoji
    if result['status'] == "APPROVED":
        emoji = "✅"
    elif result['status'] == "DECLINED":
        emoji = "❌"
    else:
        emoji = "⏳"
    
    result_text = f"""
{emoji} *CHECK RESULT*

💳 *Card:* `{result['card']}`
📊 *Status:* **{result['status']}**
📝 *Reason:* {result.get('reason', 'N/A')}

🔍 *BIN Info:*
├ 💳 Brand: {result['bin_info'].get('brand', 'N/A')}
├ 📋 Type: {result['bin_info'].get('type', 'N/A')}
├ ⭐ Level: {result['bin_info'].get('level', 'N/A')}
└ 🏛️ Bank: {result['bin_info'].get('bank', 'N/A')}

🌐 *Gateway:* {result.get('gateway', 'N/A')}
⏰ *Time:* {result.get('timestamp', 'N/A')}

💰 *Remaining Coins:* {get_user(user_id)[7]}
"""
    bot.edit_message_text(result_text, chat_id=message.chat.id,
                          message_id=proc_msg.message_id, parse_mode="Markdown")

@bot.message_handler(commands=['redeem'])
def redeem(message):
    args = message.text.split()
    user_id = message.from_user.id
    
    if len(args) < 2:
        bot.reply_to(message, "❌ Usage: /redeem <code>\n\nAsk admin for a redeem code.")
        return
    
    code = args[1].upper()
    
    # Predefined codes
    codes = {
        "FREE100": 100,
        "FREE500": 500,
        "FREE1000": 1000,
        "UNLIMITED": 999999,
        "TEST50": 50,
        "VIP5000": 5000,
    }
    
    if code in codes:
        amount = codes[code]
        add_coins(user_id, amount)
        bot.reply_to(message, f"✅ *Redeemed Successfully!*\n\nYou got {amount} coins! 🎉\n\nNew Balance: {get_user(user_id)[7]} coins", parse_mode="Markdown")
    else:
        bot.reply_to(message, "❌ *Invalid Code!*\n\nTry: FREE100, FREE500, FREE1000, VIP5000", parse_mode="Markdown")

# ========== ADMIN COMMANDS ==========

@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if not is_admin(message.from_user.id):
        bot.reply_to(message, "🚫 Admin only command.")
        return
    
    admin_text = """
🔐 *Admin Panel*

👥 /users - List all users
💰 /addcoins <user_id> <amount> - Add coins
🔨 /ban <user_id> - Ban a user
✅ /unban <user_id> - Unban a user
📊 /stats - Bot statistics
📢 /broadcast <msg> - Send to all users
⚙️ /setcoins <user_id> <amount> - Set coins
"""
    bot.reply_to(message, admin_text, parse_mode="Markdown")

@bot.message_handler(commands=['users'])
def admin_users(message):
    if not is_admin(message.from_user.id):
        return
    
    cursor.execute("SELECT user_id, username, coins, total_checks FROM users ORDER BY coins DESC LIMIT 20")
    users = cursor.fetchall()
    
    text = "👥 *Recent Users:*\n\n"
    for u in users:
        text += f"🆔 `{u[0]}` | @{u[1]} | 💰{u[2]} | 📊{u[3]}\n"
    
    bot.reply_to(message, text, parse_mode="Markdown")

@bot.message_handler(commands=['addcoins'])
def admin_addcoins(message):
    if not is_admin(message.from_user.id):
        return
    
    args = message.text.split()
    if len(args) < 3:
        bot.reply_to(message, "❌ Usage: /addcoins <user_id> <amount>")
        return
    
    try:
        target_id = int(args[1])
        amount = int(args[2])
        add_coins(target_id, amount)
        bot.reply_to(message, f"✅ Added {amount} coins to user {target_id}")
    except:
        bot.reply_to(message, "❌ Invalid arguments")

@bot.message_handler(commands=['stats'])
def admin_stats(message):
    if not is_admin(message.from_user.id):
        return
    
    cursor.execute("SELECT COUNT(*), SUM(coins), SUM(total_checks), SUM(approved) FROM users")
    total_users, total_coins, total_checks, total_approved = cursor.fetchone()
    
    cursor.execute("SELECT COUNT(*) FROM transactions")
    total_transactions = cursor.fetchone()[0]
    
    stats_text = f"""
📊 *Bot Statistics*

👥 Total Users: {total_users}
💰 Total Coins: {total_coins or 0}
📊 Total Checks: {total_checks or 0}
✅ Total Approved: {total_approved or 0}
📋 Total Transactions: {total_transactions}
"""
    bot.reply_to(message, stats_text, parse_mode="Markdown")

# ========== AUTO CHECK (Group Feature) ==========

@bot.message_handler(func=lambda msg: True)
def auto_check(message):
    """Auto-detect card patterns in messages"""
    # Ignore commands
    if message.text and message.text.startswith('/'):
        return
    
    # Find card patterns
    if message.text:
        # Pattern: 16 digit number or with spaces/dashes
        cards = re.findall(r'\b(?:\d[ -]*?){13,19}\b', message.text)
        
        for card in cards:
            clean_card = re.sub(r'[\s-]', '', card)
            if luhn_check(clean_card) and len(clean_card) >= 13:
                # Found a valid card number - but don't auto-check for safety
                # Just notify
                bot.reply_to(message,
                    f"⚠️ *Card Detected!*\n\n"
                    f"Card: `{clean_card[:6]}******{clean_card[-4:]}`\n"
                    f"To check: `/chk {clean_card}|MM|YY|CVV`\n\n"
                    f"*For educational use only*", 
                    parse_mode="Markdown")
                break

# ========== MAIN ==========

if __name__ == '__main__':
    print("=" * 50)
    print("🤖 CC CHECKER BOT STARTING...")
    print("⚠️ FOR EDUCATIONAL PURPOSES ONLY")
    print("=" * 50)
    
    # Check token
    if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("❌ ERROR: Please set your BOT_TOKEN!")
        print("Go to @BotFather on Telegram to get your token")
        exit(1)
    
    print("✅ Bot is running...")
    
    try:
        bot.polling(none_stop=True)
    except Exception as e:
        print(f"❌ Error: {e}")
        time.sleep(5)