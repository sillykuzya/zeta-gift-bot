"""
Все реплики, которые бот отправляет пользователям и модераторам, собраны здесь.
Чтобы поменять формулировку — правь только этот файл, логику в других местах трогать не нужно.

Стиль: премиальные карточки ZETA GIFT — разделители, blockquote-вставки, бейджи и акценты.
ВАЖНО: динамические данные (тексты заданий, названия подарков, имена каналов и т.п.)
экранируются через html.escape, т.к. бот работает в ParseMode.HTML.
"""
from html import escape

DIVIDER = "━━━━━━━━━━━━━━━━━━"

# ---------------- /start ----------------

BANNED = (
    "🚫 <b>ДОСТУП ЗАКРЫТ</b>\n"
    f"{DIVIDER}\n"
    "Ты заблокирован и не можешь участвовать в розыгрыше."
)
LOCKED_ON_START = (
    "⏳ <b>ДОСТУП ВРЕМЕННО ЗАКРЫТ</b>\n"
    f"{DIVIDER}\n"
    "Слишком много неудачных попыток. Попробуй позже."
)
LOCKED_STATUS = (
    "⏳ <b>ДОСТУП ВРЕМЕННО ЗАКРЫТ</b>\n"
    f"{DIVIDER}\n"
    "Попробуй позже."
)

WELCOME = (
    "🎁 <b>ZETA GIFT</b> · <i>розыгрыш NFT-подарков Telegram</i>\n"
    f"{DIVIDER}\n"
    "<b>Брось кубик и получи подарок</b> 👇🎁\n"
    "<blockquote>1–6 — у каждой грани кубика свой реальный коллекционный подарок Telegram.\n"
    "Выполни 3 простых шага и забери его.</blockquote>"
)

GIFT_ASSIGNED_REMINDER = (
    "🎁 <b>ТВОЙ ПОДАРОК УЖЕ ОПРЕДЕЛЁН</b>\n"
    f"{DIVIDER}\n"
    "Он никуда не денется — осталось выполнить 3 шага.\n"
    "Жми <b>«ПОЕХАЛИ»</b>, чтобы начать 👇"
)
ROLLING_REMINDER = "🎲 <b>Кубик уже в игре…</b>\nПодожди пару секунд — подарок вот-вот определится."
GIFT_ROLL_FAILED = (
    "⚠️ <b>СБОЙ БРОСКА</b>\n"
    f"{DIVIDER}\n"
    "Не получилось определить подарок — техническая заминка.\n"
    "Нажми /start и попробуй ещё раз."
)

REVIEW_WAIT = (
    "⏳ <b>СКРИНШОТ НА ПРОВЕРКЕ</b>\n"
    f"{DIVIDER}\n"
    "Модераторы уже смотрят. Дождись вердикта — повторно отправлять ничего не нужно."
)
SPONSORS_REMINDER = (
    "📢 <b>ШАГ 3 ИЗ 3 · ФИНАЛЬНЫЙ РЫВОК</b>\n"
    f"{DIVIDER}\n"
    "Подпишись на каналы ниже и нажми <b>«ПРОВЕРИТЬ ПОДПИСКИ»</b> — и подарок твой 👇"
)


def active_task_reminder(task_text: str, photo_count: int | None = None) -> str:
    text = escape(task_text)
    msg = (
        "🔥 <b>АКТИВНОЕ ЗАДАНИЕ</b>\n"
        f"{DIVIDER}\n"
        f"<blockquote>«{text}»</blockquote>\n"
        "📸 Пришли скриншот, когда выполнишь."
    )
    if photo_count is not None:
        msg += f"\n\n📸 Уже принято: <b>{photo_count}</b>"
    return msg


AWAITING_MANAGER_REMINDER = (
    "💎 <b>ОСТАЛСЯ ПОСЛЕДНИЙ ШАГ</b>\n"
    f"{DIVIDER}\n"
    "Все проверки пройдены. Напиши менеджеру — он выдаст твой подарок 👇"
)
GIFT_ALREADY_GIVEN = (
    "👑 <b>ПОДАРОК УЖЕ У ТЕБЯ</b>\n"
    f"{DIVIDER}\n"
    "Ты прошёл розыгрыш до конца. Спасибо за участие в <b>ZETA GIFT</b>!"
)
GIFT_GIVEN_CONFIRMED = (
    "🎉 <b>ПОДАРОК ВЫДАН!</b>\n"
    f"{DIVIDER}\n"
    "Поздравляем — ты забрал свой NFT-подарок.\n"
    "Спасибо за участие в <b>ZETA GIFT</b>!"
)


# ---------------- уведомление менеджера ----------------

def manager_notify(mention: str, nft_number: int) -> str:
    return (
        "🔔 <b>НОВЫЙ ПОЛУЧАТЕЛЬ</b>\n"
        f"{DIVIDER}\n"
        f"👤 {mention}\n"
        f"🎁 Подарок: <b>№{nft_number}</b>\n"
        "<blockquote>Все шаги пройдены. Выдай подарок и нажми «ВЫДАНО».</blockquote>"
    )


def given_marked(mention: str) -> str:
    return f"✅ <b>ВЫДАНО</b>\n{DIVIDER}\n{mention} получил подарок."


def given_by_someone_else(mention: str) -> str:
    return f"✅ {mention} — подарок уже отмечен выданным."


WAITING_LIST_EMPTY = f"💤 <b>ОЧЕРЕДЬ ПУСТА</b>\n{DIVIDER}\nСейчас никто не ждёт подарок."
GIVEN_USAGE = (
    "📝 <b>ОТМЕТКА ВЫДАЧИ</b>\n"
    f"{DIVIDER}\n"
    "Пришли ID или @username пользователя, которому выдал подарок:"
)
GIVEN_NOT_FOUND = "⚠️ Не нашёл такого пользователя. Проверь ID или @username."


def given_wrong_status(mention: str, status: str) -> str:
    return (
        "⚠️ <b>НЕЛЬЗЯ ОТМЕТИТЬ</b>\n"
        f"{DIVIDER}\n"
        f"У {mention} статус «{escape(str(status))}», а не «ждёт менеджера».\n"
        "Возможно, подарок уже выдан или это не тот человек."
    )


# ---------------- приём скриншотов ----------------

STEP1_ALBUM_REJECTED = "📸 Нужен только <b>один</b> скриншот — пришли, пожалуйста, одно фото 🙏"
ALREADY_IN_REVIEW = (
    "⏳ <b>УЖЕ НА ПРОВЕРКЕ</b>\n"
    "Скриншот отправлен модераторам — жди результата, новые не нужны."
)
PHOTO_NOT_NEEDED = "🙂 Сейчас скриншот не требуется."

SCREENSHOT_SENT_STEP1 = (
    "⏳ <b>СКРИНШОТ ОТПРАВЛЕН НА ПРОВЕРКУ</b>\n"
    f"{DIVIDER}\n"
    "Модераторы уже проверяют. Ответ придёт сюда — обычно это занимает меньше минуты."
)
SCREENSHOTS_SENT_STEP2 = (
    "⏳ <b>10 СКРИНШОТОВ НА ПРОВЕРКЕ</b>\n"
    f"{DIVIDER}\n"
    "Модераторы уже проверяют. Ответ придёт сюда — обычно это занимает меньше минуты."
)

DUPLICATE_SCREENSHOT = (
    "⚠️ <b>ДУБЛИКАТ НЕ ЗАСЧИТАН</b>\n"
    "Этот скриншот уже был отправлен ранее — повторные скрины не принимаются.\n"
    "Пришли свежий скриншот 📸"
)

MODERATION_FORWARD_FAILED = (
    "⚠️ <b>ТЕХНИЧЕСКАЯ ЗАМИНКА</b>\n"
    "Не получилось отправить скриншот на проверку. Пришли его ещё раз, пожалуйста."
)


def progress_bar(count: int, required: int) -> str:
    """Текстовый прогресс-бар, например ▰▰▰▱▱▱▱▱▱▱."""
    required = max(required, 1)
    filled = max(0, min(count, required))
    return "▰" * filled + "▱" * (required - filled)


def step2_progress(count: int, required: int) -> str:
    return (
        f"📸 <b>СКРИНШОТ ЗАСЧИТАН</b> · <b>{count}/{required}</b>\n"
        f"{progress_bar(count, required)}"
    )


def step2_duplicate(count: int, required: int) -> str:
    return (
        "⚠️ <b>ДУБЛИКАТ НЕ ЗАСЧИТАН</b>\n"
        "Этот скриншот уже был принят — повторно он не считается.\n"
        "Пришли другой скриншот 📸\n\n"
        f"📸 Принято <b>{count}/{required}</b>\n"
        f"{progress_bar(count, required)}"
    )


def step2_album_summary(count: int, required: int, duplicates: int = 0) -> str:
    missing = max(required - count, 0)
    lines = [
        f"📸 <b>АЛЬБОМ ПРИНЯТ</b> · <b>{count}/{required}</b>",
        progress_bar(count, required),
    ]
    if duplicates:
        lines.append(f"⚠️ Дубликатов не засчитано: <b>{duplicates}</b>")
    if missing:
        lines.append(f"Осталось прислать ещё <b>{missing}</b> — можно альбомом или по одному.")
    return "\n".join(lines)


# ---------------- проверка подписок ----------------

SUBSCRIBE_ALERT = "Подпишись на все каналы!"
ALL_SUBSCRIBED_ALERT = "Все подписки на месте! 🎉"


def not_subscribed_list(names: list[str]) -> str:
    joined = "\n".join(f"• {escape(n)}" for n in names)
    return (
        "🚫 <b>ПОДПИСКА НЕ НАЙДЕНА</b>\n"
        f"{DIVIDER}\n"
        f"Ты ещё не подписан на:\n{joined}"
    )


# ---------------- выдача заданий ----------------

def step1_task(text: str, deadline: str | None = None) -> str:
    deadline_line = f"\n⏰ Дедлайн: <b>{escape(deadline)}</b>" if deadline else ""
    return (
        "🎬 <b>ШАГ 1 ИЗ 3</b> · <i>Комментарий</i>\n"
        f"{DIVIDER}\n"
        "<blockquote>В течение <b>5 минут</b> напиши этот текст в ответ на чужой комментарий "
        "под видео в TikTok, с которого ты перешёл:</blockquote>\n\n"
        f"📝 <b>Твой текст:</b>\n<b>«{escape(text)}»</b>"
        f"{deadline_line}\n"
        f"{DIVIDER}\n"
        "📸 Сделай скриншот своего комментария и пришли его сюда."
    )


def step2_task(text: str, deadline: str | None = None) -> str:
    deadline_line = f"\n⏰ Дедлайн: <b>{escape(deadline)}</b>" if deadline else ""
    return (
        "🎬 <b>ШАГ 2 ИЗ 3</b> · <i>10 комментариев</i>\n"
        f"{DIVIDER}\n"
        "<blockquote>В течение <b>20 минут</b> напиши этот текст под <b>10 разными видео</b> "
        "в TikTok.</blockquote>\n\n"
        f"📝 <b>Твой текст:</b>\n<b>«{escape(text)}»</b>"
        f"{deadline_line}\n"
        f"{DIVIDER}\n"
        "📸 Присылай скриншоты по одному — как только наберётся 10, я отправлю их на проверку.\n"
        "⚠️ Повторные скрины не засчитываются."
    )


STEP3_SPONSORS = (
    "📢 <b>ШАГ 3 ИЗ 3</b> · <i>Финальный рывок</i>\n"
    f"{DIVIDER}\n"
    "<blockquote>Осталось совсем немного: подпишись на каналы ниже, затем нажми "
    "<b>«ПРОВЕРИТЬ ПОДПИСКИ»</b> — и получишь инструкцию, как забрать подарок.</blockquote>\n"
    "👑 <b>Подарок уже ждёт тебя.</b>"
)

TASK_TIMEOUT = (
    "⌛ <b>ВРЕМЯ ВЫШЛО</b>\n"
    f"{DIVIDER}\n"
    "Предыдущее задание аннулировано. Не переживай — вот новое 👇"
)


# ---------------- подписи в группе модерации ----------------

def moderation_caption_step1(mention: str, task_text: str) -> str:
    return (
        "📥 <b>ПРОВЕРКА · ШАГ 1</b>\n"
        f"{DIVIDER}\n"
        f"👤 {mention}\n"
        "📝 Текст:\n"
        f"<blockquote>«{escape(task_text)}»</blockquote>"
    )


def moderation_caption_step2(mention: str, task_text: str, photo_count: int) -> str:
    return (
        "📥 <b>ПРОВЕРКА · ШАГ 2</b>\n"
        f"{DIVIDER}\n"
        f"👤 {mention}\n"
        f"📸 Скриншотов: <b>{photo_count}</b>\n"
        "📝 Текст:\n"
        f"<blockquote>«{escape(task_text)}»</blockquote>"
    )


# ---------------- решение модерации ----------------

STEP1_APPROVED = (
    "✅ <b>ШАГ 1 ПРОЙДЕН</b>\n"
    f"{DIVIDER}\n"
    "Скриншот принят модератором. Сейчас придёт шаг 2 — держи темп!"
)
STEP2_APPROVED = (
    "✅ <b>ШАГ 2 ПРОЙДЕН</b>\n"
    f"{DIVIDER}\n"
    "Десять скриншотов приняты. Остался последний шаг до подарка!"
)


def rejected_locked(max_attempts: int, lockout_hours: int) -> str:
    return (
        "🔒 <b>ЗАДАНИЕ ОТКЛОНЕНО</b>\n"
        f"{DIVIDER}\n"
        f"Лимит попыток исчерпан: <b>{max_attempts}</b>.\n"
        f"Доступ к розыгрышу заблокирован на <b>{lockout_hours} ч</b>."
    )


def rejected_retry(attempts_left: int) -> str:
    return (
        "❌ <b>ЗАДАНИЕ ОТКЛОНЕНО</b>\n"
        f"{DIVIDER}\n"
        f"Осталось попыток: <b>{attempts_left}</b>\n\n"
        "<blockquote>Проверь: на скриншоте должен быть виден именно тот текст комментария, "
        "что был выдан — слово в слово. Скрин должен быть свежим, под нужным видео, "
        "а не старым фото.</blockquote>\n"
        "🔥 <b>Новое задание уже летит ниже 👇</b>"
    )


# ---------------- модератор нажал кнопку ----------------

NOT_A_MODERATOR = "Ты не модератор."
ALREADY_HANDLED = "Уже обработано другим модератором."
MOD_APPROVED_ALERT = "Принято ✅"
MOD_REJECTED_ALERT = "Отклонено ❌"


# ---------------- подарок (кубик бросается в начале, сразу после «Начать») ----------------

ALL_CHECKS_PASSED = (
    "🎉 <b>ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ</b>\n"
    f"{DIVIDER}\n"
    "<blockquote>Ты прошёл все три шага. Осталось получить заслуженный NFT-подарок.</blockquote>"
)


def gift_assigned(name: str, description: str, number: int | None = None) -> str:
    # number — номер грани кубика (1–6), а не номер коллекционного экземпляра,
    # поэтому пишем «подарок №N», чтобы не путать с реальным #123 у NFT.
    lot = f" · подарок №{number}" if number is not None else ""
    return (
        "✅ <b>Успешно, вы успели!</b>\n"
        "Вам выпал подарок\n\n"
        f"<blockquote>🎁 <b>ZETA GIFT</b>{lot}\n"
        f"<b>{escape(name)}</b>\n"
        f"{escape(description)}</blockquote>\n\n"
        "💎 Осталось выполнить 3 простых шага.\n"
        "Жми <b>«ПОЕХАЛИ»</b> 👇"
    )


def gift_assigned_fallback(value: int) -> str:
    return (
        "✅ <b>Успешно, вы успели!</b>\n"
        "Вам выпал подарок\n\n"
        f"<blockquote>🎁 <b>ZETA GIFT</b>\n<b>Подарок №{value}</b></blockquote>\n\n"
        "💎 Осталось выполнить 3 простых шага.\n"
        "Жми <b>«ПОЕХАЛИ»</b> 👇"
    )


def reviews_card(total: int, given: int) -> str:
    return (
        "⭐ <b>ОТЗЫВЫ УЧАСТНИКОВ</b>\n"
        f"{DIVIDER}\n"
        f"👥 Участников: <b>{total}</b>\n"
        f"🎁 Подарков выдано: <b>{given}</b>\n\n"
        "<blockquote>Здесь совсем скоро появятся отзывы первых победителей.\n"
        "Забери свой подарок и напиши свой отзыв!</blockquote>\n"
        "Жми <b>«🎲 БРОСИТЬ КУБИК»</b> 👇"
    )


def manager_instructions(price_stars: int) -> str:
    return (
        "💎 <b>ПОЛУЧЕНИЕ ПОДАРКА</b>\n"
        f"{DIVIDER}\n"
        "<blockquote>Нажми кнопку ниже — откроется чат с менеджером с уже готовым сообщением. "
        f"Отправь его и переведи комиссию <b>{price_stars} Stars</b> ⭐</blockquote>\n"
        "После этого менеджер выдаст твой подарок."
    )
