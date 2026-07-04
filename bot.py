"""
Telegram-бот "30 кроків добра" — м'який чек-лист мікрокроків.

Запуск:
    1. pip install -r requirements.txt
    2. Встановити змінну середовища BOT_TOKEN (токен від @BotFather)
    3. python bot.py

Прогрес кожного користувача зберігається в локальному файлі progress.db (SQLite),
тож він не зникає після перезапуску бота.
"""

import os
import random
import sqlite3
import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "progress.db")

# ---------------------------------------------------------------------------
# Дані: 6 категорій, 30 кроків
# ---------------------------------------------------------------------------
DATA = [
    {"emoji": "🛋️", "title": "Побут та фізичний простір", "items": [
        {"t": "Заправити ліжко", "d": "Навіть якщо це єдине, що вдасться зробити за ранок, у кімнаті вже з'явиться острівець порядку."},
        {"t": "Відчинити вікно на 5 хвилин", "d": "Свіже повітря та кисень допомагають знизити рівень стресу."},
        {"t": "Прибрати одну річ на місце", "d": "Не треба мити всю квартиру — просто поставте горнятко в раковину або підніміть одяг зі стільця."},
        {"t": "Замінити постіль або рушник", "d": "Свіжість навколо дає підсвідоме відчуття оновлення."},
        {"t": "Викинути одну непотрібну річ", "d": "Чек, обгортку чи порожню баночку — очищення простору знижує ментальне навантаження."},
    ]},
    {"emoji": "🛁", "title": "Турбота про тіло", "items": [
        {"t": "Випити склянку чистої води", "d": "Дегідратація посилює відчуття втоми та тривоги."},
        {"t": "Вмити обличчя прохолодною водою", "d": "Це простий спосіб стимулювати блукаючий нерв і трохи \"заземлитися\"."},
        {"t": "Почистити зуби", "d": "Коли важко з базовою гігієною, ця дія — уже величезна перемога."},
        {"t": "Розчесати волосся або зробити легкий самомасаж голови", "d": "Це повертає контакт із власним тілом."},
        {"t": "Прийняти теплий душ", "d": "Дозвольте воді просто стікати по тілу, змиваючи напругу."},
        {"t": "З'їсти щось поживне", "d": "Навіть якщо немає апетиту — кілька горіхів, шматочок сиру чи фрукт, щоб підтримати сили."},
    ]},
    {"emoji": "🏃", "title": "Рух та заземлення", "items": [
        {"t": "Посидіти 5 хвилин на сонці", "d": "Денне світло допомагає регулювати циркадні ритми."},
        {"t": "Потягнутися в ліжку", "d": "Зробіть кілька м'яких рухів усім тілом, розправте плечі."},
        {"t": "Зробити 10 повільних кроків по кімнаті", "d": "Просто пройдіться, відчуваючи стопами підлогу."},
        {"t": "Змінити позу", "d": "Якщо ви довго лежали, сядьте; якщо сиділи — підніміться бодай на хвилину."},
        {"t": "Вийти на вулицю без мети", "d": "Навіть якщо це просто вихід на ганок або 5 хвилин навколо будинку."},
    ]},
    {"emoji": "🧠", "title": "Ментальне розвантаження", "items": [
        {"t": "Записати всі думки на папір", "d": "Метод \"зливу думок\": випишіть усе, що лякає чи дратує, щоб звільнити голову."},
        {"t": "Дихати за квадратом", "d": "4 секунди вдих, 4 — затримка, 4 — видих, 4 — затримка. 3–4 циклів достатньо."},
        {"t": "Дозволити собі нічого не робити", "d": "Скажіть собі: \"Зараз я маю повне право просто лежати без почуття провини\"."},
        {"t": "Увімкнути приємний фоновий шум", "d": "Звуки дощу, лісу чи спокійна музика замість тривожних новин."},
        {"t": "Подивитися на щось красиве чи живе", "d": "На кімнатну рослину, небо за вікном, домашнього улюбленця."},
        {"t": "Обійняти когось або себе", "d": "Обійми стимулюють окситоцин. Можна міцно загорнутися в теплий плед."},
    ]},
    {"emoji": "📱", "title": "Цифровий простір та соціум", "items": [
        {"t": "Поставити телефон на \"Не турбувати\" на годину", "d": "Очистіть цей час від інформаційного шуму."},
        {"t": "Відписатися від одного тривожного каналу", "d": "Менше токсичного контенту — більше спокою."},
        {"t": "Написати одній близькій людині", "d": "Достатньо короткого \"Привіт, я на зв'язку, але поки без ресурсу\"."},
        {"t": "Послухати одну улюблену пісню", "d": "Музика має прямий доступ до наших емоційних центрів."},
    ]},
    {"emoji": "✨", "title": "Фокус на крихтах позитиву", "items": [
        {"t": "Записати ОДНУ річ, за яку ви вдячні сьогодні", "d": "Сонце, смачна кава, тепла ковдра — підійде будь-яка дрібниця."},
        {"t": "Похвалити себе за будь-яку дію", "d": "Навіть за те, що ви просто прочитали цей текст."},
        {"t": "Скласти план лише на НАСТУПНУ ГОДИНУ", "d": "Наприклад: \"Зараз я просто п'ю чай\"."},
        {"t": "Вчасно лягти в ліжко", "d": "Навіть якщо не спиться, просто вимкніть світло і дайте тілу відпочити."},
    ]},
]

# Плаский список усіх кроків із наскрізним ідентифікатором "cat-item"
ALL_STEPS = []
for ci, cat in enumerate(DATA):
    for ii, item in enumerate(cat["items"]):
        ALL_STEPS.append({"id": f"{ci}-{ii}", "cat": ci, "item": ii, **item})

TOTAL_STEPS = len(ALL_STEPS)  # 30


# ---------------------------------------------------------------------------
# База даних
# ---------------------------------------------------------------------------
def db_init():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS progress (
            user_id INTEGER NOT NULL,
            step_id TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 1,
            PRIMARY KEY (user_id, step_id)
        )
    """)
    conn.commit()
    conn.close()


def get_done_ids(user_id: int) -> set:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT step_id FROM progress WHERE user_id = ?", (user_id,)).fetchall()
    conn.close()
    return {r[0] for r in rows}


def toggle_step(user_id: int, step_id: str) -> bool:
    """Перемикає стан кроку, повертає True якщо тепер виконано."""
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT 1 FROM progress WHERE user_id = ? AND step_id = ?", (user_id, step_id)
    ).fetchone()
    if row:
        conn.execute("DELETE FROM progress WHERE user_id = ? AND step_id = ?", (user_id, step_id))
        now_done = False
    else:
        conn.execute("INSERT INTO progress (user_id, step_id, done) VALUES (?, ?, 1)", (user_id, step_id))
        now_done = True
    conn.commit()
    conn.close()
    return now_done


def reset_progress(user_id: int):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM progress WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Допоміжні функції відображення
# ---------------------------------------------------------------------------
def progress_bar_text(done: int, total: int = TOTAL_STEPS, width: int = 12) -> str:
    filled = round(width * done / total) if total else 0
    bar = "🟩" * filled + "⬜️" * (width - filled)
    pct = round(100 * done / total) if total else 0
    return f"{bar}\n{done} із {total} кроків ({pct}%)"


def main_menu_keyboard():
    buttons = [
        [InlineKeyboardButton("📋 Список кроків", callback_data="menu:categories")],
        [InlineKeyboardButton("🎲 3 кроки на сьогодні", callback_data="menu:random")],
        [InlineKeyboardButton("📊 Мій прогрес", callback_data="menu:progress")],
        [InlineKeyboardButton("🔄 Скинути прогрес", callback_data="menu:reset_confirm")],
    ]
    return InlineKeyboardMarkup(buttons)


def categories_keyboard():
    buttons = []
    for ci, cat in enumerate(DATA):
        buttons.append([InlineKeyboardButton(f"{cat['emoji']} {cat['title']}", callback_data=f"cat:{ci}")])
    buttons.append([InlineKeyboardButton("⬅️ Назад", callback_data="menu:main")])
    return InlineKeyboardMarkup(buttons)


def category_steps_keyboard(ci: int, done_ids: set):
    cat = DATA[ci]
    buttons = []
    for ii, item in enumerate(cat["items"]):
        step_id = f"{ci}-{ii}"
        mark = "✅" if step_id in done_ids else "⬜️"
        buttons.append([InlineKeyboardButton(f"{mark} {item['t']}", callback_data=f"toggle:{step_id}:cat:{ci}")])
    buttons.append([InlineKeyboardButton("⬅️ До категорій", callback_data="menu:categories")])
    return InlineKeyboardMarkup(buttons)


def random_steps_keyboard(step_ids: list, done_ids: set):
    buttons = []
    for step_id in step_ids:
        step = next(s for s in ALL_STEPS if s["id"] == step_id)
        mark = "✅" if step_id in done_ids else "⬜️"
        buttons.append([InlineKeyboardButton(f"{mark} {step['t']}", callback_data=f"toggle:{step_id}:random:{','.join(step_ids)}")])
    buttons.append([InlineKeyboardButton("🎲 Обрати ще раз", callback_data="menu:random")])
    buttons.append([InlineKeyboardButton("⬅️ Головне меню", callback_data="menu:main")])
    return InlineKeyboardMarkup(buttons)


WELCOME_TEXT = (
    "🌿 *30 кроків добра*\n\n"
    "Маленькі, ніжні дії, щоб потроху повернути собі відчуття опори.\n"
    "Не всі одразу — досить одного кроку за раз.\n\n"
    "Обери, з чого почати:"
)


# ---------------------------------------------------------------------------
# Хендлери команд
# ---------------------------------------------------------------------------
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        WELCOME_TEXT, parse_mode="Markdown", reply_markup=main_menu_keyboard()
    )


async def cmd_progress(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    done = len(get_done_ids(user_id))
    await update.message.reply_text(progress_bar_text(done))


async def cmd_reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reset_progress(update.effective_user.id)
    await update.message.reply_text("Прогрес скинуто. Починаємо з чистого аркуша 🌱")


# ---------------------------------------------------------------------------
# Хендлер натискань на inline-кнопки
# ---------------------------------------------------------------------------
async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    data = query.data
    await query.answer()

    if data == "menu:main":
        await query.edit_message_text(WELCOME_TEXT, parse_mode="Markdown", reply_markup=main_menu_keyboard())
        return

    if data == "menu:categories":
        await query.edit_message_text("Обери категорію кроків:", reply_markup=categories_keyboard())
        return

    if data == "menu:progress":
        done = len(get_done_ids(user_id))
        await query.edit_message_text(progress_bar_text(done), reply_markup=main_menu_keyboard())
        return

    if data == "menu:reset_confirm":
        buttons = InlineKeyboardMarkup([
            [InlineKeyboardButton("Так, скинути все", callback_data="menu:reset_do")],
            [InlineKeyboardButton("Скасувати", callback_data="menu:main")],
        ])
        await query.edit_message_text("Скинути весь прогрес? Це не можна відмінити.", reply_markup=buttons)
        return

    if data == "menu:reset_do":
        reset_progress(user_id)
        await query.edit_message_text("Прогрес скинуто. Починаємо з чистого аркуша 🌱", reply_markup=main_menu_keyboard())
        return

    if data == "menu:random":
        done_ids = get_done_ids(user_id)
        pool = [s["id"] for s in ALL_STEPS if s["id"] not in done_ids]
        if not pool:
            await query.edit_message_text(
                "🌿 Усі 30 кроків уже зроблено! Можеш скинути прогрес, щоб почати новий цикл.",
                reply_markup=main_menu_keyboard(),
            )
            return
        picks = random.sample(pool, k=min(3, len(pool)))
        text = "🌸 *Сьогоднішній фокус.* Спробуй виконати хоча б один — цього вже достатньо:"
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=random_steps_keyboard(picks, done_ids))
        return

    if data.startswith("cat:"):
        ci = int(data.split(":")[1])
        done_ids = get_done_ids(user_id)
        cat = DATA[ci]
        await query.edit_message_text(
            f"{cat['emoji']} *{cat['title']}*", parse_mode="Markdown",
            reply_markup=category_steps_keyboard(ci, done_ids),
        )
        return

    if data.startswith("toggle:"):
        # формат: toggle:<step_id>:cat:<ci>   або   toggle:<step_id>:random:<id1,id2,id3>
        parts = data.split(":")
        step_id = parts[1]
        toggle_step(user_id, step_id)
        done_ids = get_done_ids(user_id)

        if parts[2] == "cat":
            ci = int(parts[3])
            cat = DATA[ci]
            await query.edit_message_text(
                f"{cat['emoji']} *{cat['title']}*", parse_mode="Markdown",
                reply_markup=category_steps_keyboard(ci, done_ids),
            )
        elif parts[2] == "random":
            step_ids = parts[3].split(",")
            text = "🌸 *Сьогоднішній фокус.* Спробуй виконати хоча б один — цього вже достатньо:"
            await query.edit_message_text(text, parse_mode="Markdown", reply_markup=random_steps_keyboard(step_ids, done_ids))
        return


def main():
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise SystemExit(
            "Не знайдено BOT_TOKEN. Встанови змінну середовища BOT_TOKEN зі значенням, "
            "яке видав @BotFather, і запусти ще раз."
        )

    db_init()

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("progress", cmd_progress))
    app.add_handler(CommandHandler("reset", cmd_reset))
    app.add_handler(CallbackQueryHandler(on_callback))

    log.info("Бот запущено. Натисни Ctrl+C для зупинки.")
    app.run_polling()


if __name__ == "__main__":
    main()
