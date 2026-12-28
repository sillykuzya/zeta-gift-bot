import asyncio
import logging
import weakref

from aiogram import BaseMiddleware, Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery

import config
import db
import logic
import keyboards
import replies

log = logging.getLogger(__name__)

router = Router(name="user")

# WeakValueDictionary: лок удаляется, как только никто его не использует — словарь не растёт
_user_locks: "weakref.WeakValueDictionary[int, asyncio.Lock]" = weakref.WeakValueDictionary()
# Какой media_group_id уже получил предупреждение (ограничено по размеру)
_last_step1_album_warned: dict[int, str] = {}
_last_review_album_warned: dict[int, str] = {}
_ALBUM_WARNED_MAX = 5000


def _lock_for(user_id: int) -> asyncio.Lock:
    """Одна блокировка на пользователя — не даёт двум почти одновременным фото
    (например, если случайно отправить два скрина подряд на шаге 1) обогнать
    друг друга и оба проскочить проверку статуса до того, как первое обновит БД."""
    lock = _user_locks.get(user_id)
    if lock is None:
        lock = asyncio.Lock()
        _user_locks[user_id] = lock
    return lock


def _first_time(store: dict[int, str], user_id: int, media_group_id: str) -> bool:
    """True — для этого альбома уведомление ещё не отправлялось (и запоминает его).
    Словарь ограничен по размеру, чтобы не расти бесконечно."""
    if store.get(user_id) == media_group_id:
        return False
    if user_id not in store and len(store) >= _ALBUM_WARNED_MAX:
        store.pop(next(iter(store)))
    store[user_id] = media_group_id
    return True


class BanMiddleware(BaseMiddleware):
    """Не пускает заблокированных пользователей дальше /start: ни фото, ни кнопки.
    Заодно обновляет @username, если пользователь сменил его после /start."""

    async def __call__(self, handler, event, data):
        from_user = getattr(event, "from_user", None)
        if from_user is not None:
            banned = await db.touch_user_and_check_banned(from_user.id, from_user.username)
            if banned:
                if isinstance(event, CallbackQuery):
                    await event.answer(replies.BANNED, show_alert=True)
                elif isinstance(event, Message):
                    await event.answer(replies.BANNED)
                return
        return await handler(event, data)


router.message.middleware(BanMiddleware())
router.callback_query.middleware(BanMiddleware())


async def _try_delete(message: Message):
    try:
        await message.delete()
    except Exception:
        pass


@router.message(CommandStart(), F.chat.type == "private")
async def cmd_start(message: Message):
    user_id = message.from_user.id
    username = message.from_user.username

    if await db.is_banned(user_id):
        await message.answer(replies.BANNED)
        return

    await db.create_user_if_not_exists(user_id, username)

    user = await db.get_user(user_id)
    status = user["status"]

    if status == config.STATUS_LOCKED or await db.is_locked(user_id):
        if await db.is_locked(user_id):
            await message.answer(replies.LOCKED_ON_START)
            return
        # срок блокировки истёк — снимаем её и начинаем задания заново
        await db.unlock_user(user_id)
        user = await db.get_user(user_id)
        status = user["status"]

    if status == config.STATUS_NEW:
        await logic.send_welcome(message.bot, message.chat.id)
    elif status == config.STATUS_ROLLING:
        await message.answer(replies.ROLLING_REMINDER)
    elif status == config.STATUS_GIFT_ASSIGNED:
        await message.answer(replies.GIFT_ASSIGNED_REMINDER, reply_markup=keyboards.continue_kb())
    elif status == config.STATUS_STEP1_TASK:
        await message.answer(replies.active_task_reminder(user["task_text"]))
    elif status == config.STATUS_STEP2_TASK:
        count = len(await db.get_task_photos(user_id))
        await message.answer(replies.active_task_reminder(user["task_text"], photo_count=count))
    elif status in (config.STATUS_STEP1_REVIEW, config.STATUS_STEP2_REVIEW):
        await message.answer(replies.REVIEW_WAIT)
    elif status == config.STATUS_STEP3_SPONSORS:
        sponsors = await db.list_sponsors(active_only=True)
        await message.answer(replies.SPONSORS_REMINDER, reply_markup=keyboards.sponsors_kb(sponsors))
    elif status == config.STATUS_AWAITING_MANAGER:
        link = logic.manager_deeplink(config.MANAGER_USERNAME, user["nft_number"])
        await message.answer(replies.AWAITING_MANAGER_REMINDER, reply_markup=keyboards.manager_kb(link))
    elif status == config.STATUS_GIFT_GIVEN:
        if user_id in config.ADMIN_IDS:
            # админу после выдачи даём кнопку пройти розыгрыш заново (для тестов)
            await message.answer(replies.GIFT_ALREADY_GIVEN, reply_markup=keyboards.restart_kb())
        else:
            await message.answer(replies.GIFT_ALREADY_GIVEN)


@router.callback_query(F.data == "show_reviews")
async def cb_show_reviews(callback: CallbackQuery):
    """Кнопка «Посмотреть отзывы», когда внешняя ссылка REVIEWS_URL не задана:
    показываем карточку с реальными цифрами и приглашением забрать подарок."""
    await callback.answer()
    stats = await db.get_stats()
    given = next((cnt for label, cnt in stats["funnel"] if label == "Получили подарок"), 0)
    await callback.message.answer(
        replies.reviews_card(stats["total"], given),
        parse_mode="HTML",
        reply_markup=keyboards.roll_kb(),
    )


@router.callback_query(F.data == "start_game")
async def cb_start_game(callback: CallbackQuery):
    user_id = callback.from_user.id
    # атомарный переход new -> rolling: двойной клик не бросит кубик дважды
    if not await db.transition_status(user_id, config.STATUS_NEW, config.STATUS_ROLLING):
        await callback.answer()
        return
    await callback.answer()
    chat_id = callback.message.chat.id
    await _try_delete(callback.message)
    try:
        await logic.assign_gift(callback.bot, user_id, chat_id)
    except Exception:
        log.exception("Ошибка броска кубика (user %s)", user_id)
        await db.set_status(user_id, config.STATUS_NEW)
        await logic.send_message_safe(callback.bot, chat_id, replies.GIFT_ROLL_FAILED)


@router.callback_query(F.data == "begin_tasks")
async def cb_begin_tasks(callback: CallbackQuery):
    user_id = callback.from_user.id
    # атомарный переход: повторный клик не выдаст два задания
    if not await db.transition_status(
        user_id, config.STATUS_GIFT_ASSIGNED, config.STATUS_STEP1_TASK
    ):
        await callback.answer()
        return
    await callback.answer()
    if callback.message.photo:
        # карточка-трофей отправлена фото с подписью — не удаляем её, просто убираем кнопку
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
    else:
        await _try_delete(callback.message)
    await logic.issue_step1_task(callback.bot, user_id)


@router.message(F.chat.type == "private", F.content_type == "photo")
async def handle_photo(message: Message):
    user_id = message.from_user.id
    username = message.from_user.username
    file_id = message.photo[-1].file_id
    file_unique_id = message.photo[-1].file_unique_id

    async with _lock_for(user_id):
        user = await db.get_user(user_id)
        if user is None:
            return

        if user["status"] == config.STATUS_STEP1_TASK:
            if message.media_group_id:
                # на шаге 1 нужен ровно один скриншот — альбом целиком отклоняем,
                # предупреждаем один раз на альбом, а не на каждое фото в нём
                if _first_time(_last_step1_album_warned, user_id, message.media_group_id):
                    await message.answer(replies.STEP1_ALBUM_REJECTED)
                return
            await logic.submit_step1_photo(
                message.bot, user_id, username, file_id, file_unique_id=file_unique_id
            )
        elif user["status"] == config.STATUS_STEP2_TASK:
            if message.media_group_id:
                # часть альбома — копим в памяти, обработаем весь альбом одним пакетом
                # после короткой паузы тишины и пришлём одну сводку
                logic.buffer_step2_album_photo(
                    message.bot, user_id, message.media_group_id, file_id, file_unique_id=file_unique_id
                )
            else:
                await logic.append_step2_photo(
                    message.bot, user_id, username, file_id, file_unique_id=file_unique_id
                )
        elif user["status"] in (config.STATUS_STEP1_REVIEW, config.STATUS_STEP2_REVIEW):
            # лишние фото из альбома (например, 11+ штук) — отвечаем один раз на альбом
            if message.media_group_id and not _first_time(
                _last_review_album_warned, user_id, message.media_group_id
            ):
                return
            await message.answer(replies.ALREADY_IN_REVIEW)
        else:
            await message.answer(replies.PHOTO_NOT_NEEDED)


@router.callback_query(F.data == "admin_restart")
async def cb_admin_restart(callback: CallbackQuery):
    """Кнопка «НАЧАТЬ ЗАНОВО» под сообщением «подарок уже у тебя» — только для админов."""
    if callback.from_user.id not in config.ADMIN_IDS:
        await callback.answer()
        return
    user_id = callback.from_user.id
    async with _lock_for(user_id):
        user = await db.get_user(user_id)
        if user is None or user["status"] != config.STATUS_GIFT_GIVEN:
            await callback.answer("Уже сброшено")
            return
        await callback.answer("Начинаем заново 🔄")
        await db.create_user_if_not_exists(user_id, callback.from_user.username)
        chat_id = callback.message.chat.id
        await _try_delete(callback.message)
        await logic.restart_participation(callback.bot, user_id, chat_id)


@router.callback_query(F.data == "check_subs")
async def cb_check_subs(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = await db.get_user(user_id)
    if user is None or user["status"] != config.STATUS_STEP3_SPONSORS:
        # шаг уже пройден (например, клик по старому сообщению) — не дублируем уведомления
        await callback.answer()
        return
    not_subscribed = await logic.check_subscriptions(callback.bot, user_id)
    if not_subscribed:
        await callback.answer(replies.SUBSCRIBE_ALERT, show_alert=True)
        await callback.message.answer(replies.not_subscribed_list(not_subscribed))
        return

    # finish_sponsors_step сам атомарно меняет статус: если параллельный клик
    # уже успел это сделать, второй ничего не отправит
    ok = await logic.finish_sponsors_step(callback.bot, user_id, callback.message.chat.id)
    await callback.answer(replies.ALL_SUBSCRIBED_ALERT if ok else replies.ALREADY_HANDLED)
    if ok:
        await _try_delete(callback.message)
