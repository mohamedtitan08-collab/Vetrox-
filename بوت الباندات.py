import sqlite3
import datetime
import asyncio
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from telegram.error import BadRequest, NetworkError, Forbidden

# --- الإعدادات ---
TOKEN = '8620126833:AAGIJBI6-pHxZTx8EfQvVaMTxYQhkli7v7o'
ADMIN_ID = 8216889664
CHANNEL_LINK = 'https://t.me/Hamo_channel1'
CHANNEL_ID = '@Hamo_channel1'

# إعداد السجلات لتتبع الأخطاء في اللوحة
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

def get_db():
    return sqlite3.connect('vetrox_v33.db')

def init_db():
    conn = get_db() ; cursor = conn.cursor()
    cursor.execute('CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, points INTEGER DEFAULT 0, last_gift TEXT, ref_count INTEGER DEFAULT 0)')
    cursor.execute('CREATE TABLE IF NOT EXISTS categories (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, description TEXT, content TEXT, price INTEGER)')
    cursor.execute('CREATE TABLE IF NOT EXISTS gift_codes (code TEXT PRIMARY KEY, points INTEGER, max_uses INTEGER, current_uses INTEGER DEFAULT 0)')
    
    try:
        cursor.execute('ALTER TABLE categories ADD COLUMN description TEXT')
    except:
        pass
        
    conn.commit() ; conn.close()

init_db()

# --- دالة التحقق من الاشتراك ---
async def is_subscribed(context: ContextTypes.DEFAULT_TYPE, user_id: int):
    if user_id == ADMIN_ID: return True
    try:
        member = await context.bot.get_chat_member(chat_id=CHANNEL_ID, user_id=user_id)
        return member.status in ['member', 'administrator', 'creator']
    except: return False

async def subscription_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = f"⚠️ يجب عليك الاشتراك في القناة أولاً لتتمكن من استخدام البوت:\n\n{CHANNEL_LINK}"
    keyboard = [[InlineKeyboardButton("✅ تحقق من الاشتراك", callback_data="check_sub")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    if update.callback_query: await update.callback_query.message.edit_text(text, reply_markup=reply_markup)
    else: await update.message.reply_text(text, reply_markup=reply_markup)

# --- دالة الواجهة الأساسية ---
async def show_main(update: Update, context: ContextTypes.DEFAULT_TYPE, edit=False):
    uid = update.effective_user.id
    if not await is_subscribed(context, uid):
        await subscription_msg(update, context) ; return

    conn = get_db() ; cursor = conn.cursor()
    cursor.execute("SELECT points FROM users WHERE user_id = ?", (uid,))
    res = cursor.fetchone()
    pts = res[0] if res else 0
    conn.close()

    keyboard = [
        [InlineKeyboardButton("✨ العروض والخدمات المتوفرة ✨", callback_data="view_cats")],
        [InlineKeyboardButton("💰 تجميع نقاط", callback_data="earn"), InlineKeyboardButton("👤 حسابي", callback_data="my_info")],
        [InlineKeyboardButton("🎁 الهدية اليومية", callback_data="daily_gift")],
        [InlineKeyboardButton("💸 تحويل نقاط", callback_data="tr_points"), InlineKeyboardButton("🎫 استرداد كود", callback_data="redeem_code")],
        [InlineKeyboardButton("🔥✅ القناة الرسمية ✅🔥", url=CHANNEL_LINK)],
        [InlineKeyboardButton("⚙️ لوحة تحكم الإدارة ⚙️", callback_data="admin_main")] if uid == ADMIN_ID else []
    ]
    text = f"🛡️ نورت ياحب بوت 𝑽𝑬𝑻𝑹𝑶𝑿 𝑨𝑳𝑺𝑶𝑯𝑨𝑮𝑰 ⊀𝟑𝟑𝟑 هنا هتلاقي كل ما يخص المجال 🥷🏼\n\n💰 رصيدك الحالي: {pts} نقطة"
    reply_markup = InlineKeyboardMarkup([b for b in keyboard if b])
    
    try:
        if edit and update.callback_query: await update.callback_query.message.edit_text(text, reply_markup=reply_markup)
        else: await context.bot.send_message(chat_id=update.effective_chat.id, text=text, reply_markup=reply_markup)
    except: pass

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    args = context.args 
    conn = get_db() ; cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (uid,))
    if not cursor.fetchone():
        cursor.execute("INSERT INTO users (user_id, points) VALUES (?, 0)", (uid,))
        if args and args[0].isdigit() and int(args[0]) != uid:
            referrer = int(args[0])
            cursor.execute("UPDATE users SET points = points + 5, ref_count = ref_count + 1 WHERE user_id = ?", (referrer,))
            try: await context.bot.send_message(chat_id=referrer, text="🎉 حصلت على 5 نقاط لأن صديقك اشترك عبر رابطك!")
            except: pass
        conn.commit()
    conn.close()
    await show_main(update, context)

# --- معالجة الأزرار ---
async def cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query ; d = q.data ; uid = q.from_user.id
    
    if d == "check_sub":
        if await is_subscribed(context, uid): await show_main(update, context, edit=True)
        else: await q.answer("❌ لم تشترك بعد.", show_alert=True)
        return
        
    if not await is_subscribed(context, uid): return

    conn = get_db() ; cursor = conn.cursor()

    if d == "back":
        context.user_data.clear()
        await show_main(update, context, edit=True)
    
    elif d == "my_info":
        cursor.execute("SELECT points, ref_count FROM users WHERE user_id = ?", (uid,))
        res = cursor.fetchone()
        pts, refs = (res[0], res[1]) if res else (0, 0)
        await q.message.edit_text(f"👤 **حسابك**\n🆔 الآيدي: `{uid}`\n💰 نقاطك: {pts}\n👥 إحالاتك: {refs}", 
                                  reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back")]]), parse_mode="Markdown")

    elif d == "earn":
        link = f"https://t.me/{context.bot.username}?start={uid}"
        await q.message.edit_text(f"💰 شارك الرابط:\n`{link}`\nتحصل على 5 نقاط لكل عضو.", 
                                  reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back")]]), parse_mode="Markdown")

    elif d == "daily_gift":
        now = datetime.date.today().isoformat()
        cursor.execute("SELECT last_gift FROM users WHERE user_id = ?", (uid,))
        last = cursor.fetchone()[0]
        if last != now:
            cursor.execute("UPDATE users SET points = points + 5, last_gift = ? WHERE user_id = ?", (now, uid))
            conn.commit() ; await q.answer("🎉 تم استلام 5 نقاط!", show_alert=True)
            await show_main(update, context, edit=True)
        else: await q.answer("❌ استلمتها مسبقاً.", show_alert=True)

    elif d == "view_cats":
        cursor.execute("SELECT id, name FROM categories")
        rows = cursor.fetchall()
        if not rows: await q.answer("⚠️ لا توجد عروض.", show_alert=True)
        else:
            btns = [[InlineKeyboardButton(r[1], callback_data=f"info_{r[0]}")] for r in rows]
            btns.append([InlineKeyboardButton("🔙 رجوع", callback_data="back")])
            await q.message.edit_text("✨ العروض المتوفرة:", reply_markup=InlineKeyboardMarkup(btns))

    elif d.startswith("info_"):
        cursor.execute("SELECT name, description, price FROM categories WHERE id = ?", (d.split("_")[1],))
        res = cursor.fetchone()
        await q.message.edit_text(f"📦 {res[0]}\n📝 {res[1]}\n💰 السعر: {res[2]}", 
                                  reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("💳 شراء", callback_data=f"buy_{d.split('_')[1]}")], [InlineKeyboardButton("🔙 رجوع", callback_data="view_cats")]]))

    elif d.startswith("buy_"):
        cursor.execute("SELECT price, content FROM categories WHERE id = ?", (d.split("_")[1],))
        off = cursor.fetchone()
        cursor.execute("SELECT points FROM users WHERE user_id = ?", (uid,))
        pts = cursor.fetchone()[0]
        if pts >= off[0]:
            cursor.execute("UPDATE users SET points = points - ? WHERE user_id = ?", (off[0], uid))
            conn.commit()
            await q.answer("✅ تم الشراء", show_alert=True)
            await context.bot.send_message(chat_id=uid, text=f"✅ طلبك:\n\n{off[1]}")
        else: await q.answer("❌ نقاطك ناقصة", show_alert=True)

    # --- أزرار الإدارة المحدثة ---
    elif d == "admin_main" and uid == ADMIN_ID:
        cursor.execute("SELECT COUNT(*) FROM users")
        user_count = cursor.fetchone()[0]
        btns = [
            [InlineKeyboardButton("➕ إضافة عرض", callback_data="adm_add"), InlineKeyboardButton("🗑️ حذف عرض", callback_data="adm_del_list")],
            [InlineKeyboardButton("🎫 كود نقاط", callback_data="adm_gen"), InlineKeyboardButton("💰 إرسال نقاط ID", callback_data="adm_send")],
            [InlineKeyboardButton("📢 إذاعة (رسالة جماعية)", callback_data="adm_broadcast")],
            [InlineKeyboardButton("🔙 رجوع", callback_data="back")]
        ]
        await q.message.edit_text(f"⚙️ لوحة الإدارة:\n\n📊 عدد مستخدمي البوت: {user_count}", reply_markup=InlineKeyboardMarkup(btns))

    elif d == "adm_broadcast" and uid == ADMIN_ID:
        context.user_data['st'] = 'BROADCAST'
        await q.message.reply_text("📢 أرسل الرسالة التي تريد إرسالها لجميع المستخدمين:")

    elif d == "adm_del_list" and uid == ADMIN_ID:
        cursor.execute("SELECT id, name FROM categories")
        rows = cursor.fetchall()
        if not rows: await q.answer("لا يوجد عروض")
        else:
            btns = [[InlineKeyboardButton(f"🗑️ {r[1]}", callback_data=f"confirmdel_{r[0]}")] for r in rows]
            btns.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_main")])
            await q.message.edit_text("اختر القسم المراد حذفه:", reply_markup=InlineKeyboardMarkup(btns))

    elif d.startswith("confirmdel_") and uid == ADMIN_ID:
        cursor.execute("DELETE FROM categories WHERE id = ?", (d.split("_")[1],))
        conn.commit()
        await q.answer("✅ تم الحذف")
        await cb(update, context)

    elif d == "adm_add" and uid == ADMIN_ID: 
        context.user_data['st'] = 'ADD_NAME'
        await q.message.reply_text("1️⃣ أرسل اسم العرض:")
        
    elif d == "adm_gen": context.user_data['st'] = 'GEN_CODE'; await q.message.reply_text("الكود | النقاط | المرات")
    elif d == "adm_send": context.user_data['st'] = 'ADM_ID'; await q.message.reply_text("ارسل آيدي المستخدم:")
    elif d == "tr_points": context.user_data['st'] = 'TR_ID'; await q.message.reply_text("ارسل آيدي المستلم:")
    elif d == "redeem_code": context.user_data['st'] = 'REDEEM'; await q.message.reply_text("ارسل الكود:")

    conn.close() ; await q.answer()

# --- معالجة الرسائل ---
async def handle_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text: return
    uid, txt, st = update.effective_user.id, update.message.text, context.user_data.get('st')
    conn = get_db() ; cursor = conn.cursor()

    # نظام الإذاعة
    if st == 'BROADCAST' and uid == ADMIN_ID:
        cursor.execute("SELECT user_id FROM users")
        users = cursor.fetchall()
        success, fail = 0, 0
        msg = await update.message.reply_text(f"⏳ جاري الإرسال إلى {len(users)} مستخدم...")
        for user in users:
            try:
                await context.bot.send_message(chat_id=user[0], text=txt)
                success += 1
                await asyncio.sleep(0.05) # لتجنب الحظر من التليجرام
            except: fail += 1
        await msg.edit_text(f"✅ اكتملت الإذاعة:\n\n✅ تم الإرسال لـ: {success}\n❌ فشل الإرسال لـ: {fail}")
        context.user_data.clear()

    # نظام الإضافة المتتالي
    elif st == 'ADD_NAME' and uid == ADMIN_ID:
        context.user_data['name'] = txt
        context.user_data['st'] = 'ADD_DESC'
        await update.message.reply_text("2️⃣ أرسل الوصف العام (يظهر للكل):")
        
    elif st == 'ADD_DESC' and uid == ADMIN_ID:
        context.user_data['desc'] = txt
        context.user_data['st'] = 'ADD_CONT'
        await update.message.reply_text("3️⃣ أرسل المحتوى السري (يظهر بعد الشراء):")

    elif st == 'ADD_CONT' and uid == ADMIN_ID:
        context.user_data['cont'] = txt
        context.user_data['st'] = 'ADD_PRC'
        await update.message.reply_text("4️⃣ أرسل السعر (أرقام فقط):")

    elif st == 'ADD_PRC' and uid == ADMIN_ID:
        if txt.isdigit():
            cursor.execute("INSERT INTO categories (name, description, content, price) VALUES (?,?,?,?)", 
                           (context.user_data['name'], context.user_data['desc'], context.user_data['cont'], int(txt)))
            conn.commit(); await update.message.reply_text("✅ تم إضافة العرض"); context.user_data.clear()
        else:
            await update.message.reply_text("⚠️ أرسل السعر كرقم:")

    # بقية الأوامر الأصلية
    elif st == 'ADM_ID' and uid == ADMIN_ID:
        context.user_data['target'] = txt; context.user_data['st'] = 'ADM_AMT'; await update.message.reply_text("الكمية؟")
    elif st == 'ADM_AMT' and uid == ADMIN_ID:
        cursor.execute("UPDATE users SET points = points + ? WHERE user_id = ?", (int(txt), context.user_data['target']))
        conn.commit(); await update.message.reply_text("✅ تم الإرسال"); context.user_data.clear()
        try: await context.bot.send_message(chat_id=context.user_data['target'], text=f"🎁 أرسل لك المطور {txt} نقطة")
        except: pass
    elif st == 'TR_ID':
        context.user_data['to'] = txt; context.user_data['st'] = 'TR_AMT'; await update.message.reply_text("الكمية؟")
    elif st == 'TR_AMT':
        cursor.execute("SELECT points FROM users WHERE user_id = ?", (uid,))
        res = cursor.fetchone()
        if res and res[0] >= int(txt):
            cursor.execute("UPDATE users SET points = points - ? WHERE user_id = ?", (int(txt), uid))
            cursor.execute("UPDATE users SET points = points + ? WHERE user_id = ?", (int(txt), context.user_data['to']))
            conn.commit(); await update.message.reply_text("✅ تم التحويل"); context.user_data.clear()
        else: await update.message.reply_text("❌ نقاطك لا تكفي")
    elif st == 'REDEEM':
        cursor.execute("SELECT points, max_uses, current_uses FROM gift_codes WHERE code = ?", (txt,))
        c = cursor.fetchone()
        if c and c[2] < c[1]:
            cursor.execute("UPDATE gift_codes SET current_uses = current_uses + 1 WHERE code = ?", (txt,))
            cursor.execute("UPDATE users SET points = points + ? WHERE user_id = ?", (c[0], uid))
            conn.commit(); await update.message.reply_text(f"✅ تم شحن {c[0]} نقطة"); context.user_data.clear()
        else: await update.message.reply_text("❌ كود خطأ أو منتهي")
    
    conn.close()

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_msg))
    
    print("--- البوت يعمل الآن بنجاح ---")
    app.run_polling(drop_pending_updates=True)

if __name__ == '__main__':
    try: main()
    except Exception as e: print(f"حدث خطأ: {e}")
    