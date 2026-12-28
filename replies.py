"""
Все реплики, которые бот отправляет пользователям и модераторам, собраны здесь.
Чтобы поменять формулировку — правь только этот файл, логику в других местах трогать не нужно.

ВАЖНО: динамические данные (тексты заданий, названия подарков, имена каналов и т.п.)
экранируются через html.escape, т.к. бот работает в ParseMode.HTML.
"""
from html import escape

# ---------------- /start ----------------

BANNED = "🚫 Ты заблокирован и не можешь участвовать в розыгрыше."
LOCKED_ON_START = "⏳ Доступ временно заблокирован из-за превышения лимита попыток. Попробуй позже."
LOCKED_STATUS = "⏳ Доступ временно заблокирован. Попробуй позже."

WELCOME = (
    "👋 Добро пожаловать в розыгрыш NFT-подарков!\n\n"
    "Нажми «Начать», чтобы узнать, какой подарок тебе выпадет 🎁"
)

GIFT_ASSIGNED_REMINDER = "Твой подарок уже определён — жми «Поехали», чтобы начать выполнять задания:"
ROLLING_REMINDER = "🎲 Кубик уже бросается, подожди пару секунд…"
GIFT_ROLL_FAILED = "⚠️ Не получилось бросить кубик — техническая проблема. Нажми «Начать» ещё раз."

REVIEW_WAIT = "⏳ Твой предыдущий скриншот ещё проверяется модераторами, подожди."
SPONSORS_REMINDER = "📢 Подпишись на каналы ниже и нажми «Проверить подписки»:"


def active_task_reminder(task_text: str, photo_count: int | None = None) -> str:
    text = escape(task_text)
    msg = (
        f"У тебя уже есть активное задание:\n\n«{text}»\n\n"
        "Пришли скриншот, когда выполнишь его 📸"
    )
    if photo_count is not None:
        msg += f"\n\n📸 Уже принято: {photo_count}"
    return msg


AWAITING_MANAGER_REMINDER = "Ты уже прошёл все шаги — осталось только написать менеджеру, чтобы забрать подарок:"
GIFT_ALREADY_GIVEN = "🎉 Ты уже получил свой подарок. Всё выполнено, спасибо за участие!"
GIFT_GIVEN_CONFIRMED = "🎉 Поздравляем! Подарок отмечен как выданный. Спасибо за участие в розыгрыше!"


# ---------------- уведомление менеджера ----------------

def manager_notify(mention: str, nft_number: int) -> str:
    return f"🔔 Пользователь {mention} дошёл до конца и ждёт подарок №{nft_number}."


def given_marked(mention: str) -> str:
    return f"✅ Отмечено: {mention} получил подарок."


def given_by_someone_else(mention: str) -> str:
    return f"✅ {mention} — подарок уже отмечен выданным."


WAITING_LIST_EMPTY = "Сейчас никто не ждёт подарок."
GIVEN_USAGE = "Пришли ID или @username пользователя, которому выдал подарок:"
GIVEN_NOT_FOUND = "Не нашёл такого пользователя. Проверь ID или @username."


def given_wrong_status(mention: str, status: str) -> str:
    return (
        f"У {mention} статус «{escape(str(status))}», а не «ждёт менеджера» — "
        "возможно, уже отмечено или это не тот человек."
    )


# ---------------- приём скриншотов ----------------

STEP1_ALBUM_REJECTED = "Нужен только один скриншот — пришли, пожалуйста, одно фото 🙏"
ALREADY_IN_REVIEW = "⏳ Скриншот уже отправлен на проверку — жди результата, новые не нужны."
PHOTO_NOT_NEEDED = "Сейчас скриншот не требуется 🙂"

SCREENSHOT_SENT_STEP1 = "⏳ Скриншот отправлен на проверку модераторам, подожди немного."
SCREENSHOTS_SENT_STEP2 = "⏳ Скриншоты отправлены на проверку модераторам, подожди немного."

DUPLICATE_SCREENSHOT = (
    "⚠️ Этот скриншот уже был отправлен ранее — повторные скрины не принимаются. "
    "Пришли свежий скриншот 📸"
)

MODERATION_FORWARD_FAILED = (
    "⚠️ Не получилось отправить скриншот на проверку — техническая проблема на нашей стороне. "
    "Пришли его ещё раз, пожалуйста."
)


def progress_bar(count: int, required: int) -> str:
    """Текстовый прогресс-бар, например ▰▰▰▱▱▱▱▱▱▱."""
    required = max(required, 1)
    filled = max(0, min(count, required))
    return "▰" * filled + "▱" * (required - filled)


def step2_progress(count: int, required: int) -> str:
    return f"📸 Принято {count}/{required}\n{progress_bar(count, required)}"


def step2_duplicate(count: int, required: int) -> str:
    return (
        "⚠️ Этот скриншот уже был принят — повторно он не считается.\n"
        f"Пришли другой скриншот 📸\n\n📸 Принято {count}/{required}\n{progress_bar(count, required)}"
    )


def step2_album_summary(count: int, required: int) -> str:
    return f"📸 Альбом получен: {count}/{required}\n{progress_bar(count, required)}"


# ---------------- проверка подписок ----------------

SUBSCRIBE_ALERT = "Подпишись на все каналы!"
ALL_SUBSCRIBED_ALERT = "Все подписки на месте! 🎉"


def not_subscribed_list(names: list[str]) -> str:
    joined = "\n".join(f"• {escape(n)}" for n in names)
    return f"❗ Ты ещё не подписан на:\n{joined}"


# ---------------- выдача заданий ----------------

def step1_task(text: str, deadline: str | None = None) -> str:
    deadline_line = f"\n⏰ Успей до <b>{escape(deadline)}</b>" if deadline else ""
    return (
        "🎬 <b>Шаг 1 из 3</b>\n\n"
        "В течение <b>5 минут</b> напиши этот текст в ответ на чужой комментарий "
        "под видео в TikTok, с которого ты перешёл:\n\n"
        f"«<b>{escape(text)}</b>»{deadline_line}\n\n"
        "Сделай скриншот своего комментария и пришли его сюда 📸"
    )


def step2_task(text: str, deadline: str | None = None) -> str:
    deadline_line = f"\n⏰ Успей до <b>{escape(deadline)}</b>" if deadline else ""
    return (
        "🎬 <b>Шаг 2 из 3</b>\n\n"
        "В течение <b>20 минут</b> напиши этот текст под <b>10 разными видео</b> в TikTok:\n\n"
        f"«<b>{escape(text)}</b>»{deadline_line}\n\n"
        "Присылай скриншоты сюда по одному — как только наберётся 10, я отправлю их на проверку 📸\n"
        "Повторно отправленные скрины не засчитываются."
    )


STEP3_SPONSORS = "📢 <b>Шаг 3 из 3</b>\n\nПодпишись на все каналы ниже, затем нажми «Проверить подписки»:"

TASK_TIMEOUT = "⏰ Время вышло! Задание аннулировано, вот новое:"


# ---------------- подписи в группе модерации ----------------

def moderation_caption_step1(mention: str, task_text: str) -> str:
    return (
        f"🆕 Проверка — шаг 1\n"
        f"Пользователь: {mention}\n"
        f"Требуемый текст:\n«{escape(task_text)}»"
    )


def moderation_caption_step2(mention: str, task_text: str, photo_count: int) -> str:
    return (
        f"🆕 Проверка — шаг 2 ({photo_count} скриншотов)\n"
        f"Пользователь: {mention}\n"
        f"Требуемый текст:\n«{escape(task_text)}»"
    )


# ---------------- решение модерации ----------------

STEP1_APPROVED = "✅ Первое задание принято! Переходим дальше."
STEP2_APPROVED = "✅ Второе задание принято! Остался последний шаг."


def rejected_locked(max_attempts: int, lockout_hours: int) -> str:
    return (
        f"❌ Задание отклонено. Превышен лимит попыток ({max_attempts}).\n"
        f"Доступ заблокирован на {lockout_hours} часов."
    )


def rejected_retry(attempts_left: int) -> str:
    return (
        f"❌ Задание отклонено. Осталось попыток: {attempts_left}.\n\n"
        "Убедись, что на скриншоте виден именно тот текст комментария, который был выдан "
        "(слово в слово), и что это свежий скрин под нужным видео — не старое фото. "
        "Вот новое задание:"
    )


# ---------------- модератор нажал кнопку ----------------

NOT_A_MODERATOR = "Ты не модератор."
ALREADY_HANDLED = "Уже обработано другим модератором."
MOD_APPROVED_ALERT = "Принято ✅"
MOD_REJECTED_ALERT = "Отклонено ❌"


# ---------------- подарок (кубик бросается в начале, сразу после «Начать») ----------------

ALL_CHECKS_PASSED = "🎉 Все проверки пройдены! Остался последний шаг — получить подарок."


def gift_assigned(name: str, description: str) -> str:
    return (
        f"🎁 Тебе выпал подарок:\n\n<b>{escape(name)}</b>\n{escape(description)}\n\n"
        "Чтобы забрать его, нужно выполнить несколько простых шагов. Готов?"
    )


def gift_assigned_fallback(value: int) -> str:
    return (
        f"🎁 Тебе выпало число {value}!\n\n"
        "Чтобы забрать подарок, нужно выполнить несколько простых шагов. Готов?"
    )


def manager_instructions(price_stars: int) -> str:
    return (
        "Нажми на кнопку ниже — откроется чат с менеджером с уже готовым сообщением. "
        f"Останется отправить его и перевести комиссию <b>{price_stars} Stars</b> ⭐"
    )
