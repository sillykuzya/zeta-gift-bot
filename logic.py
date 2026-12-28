import asyncio
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from aiogram import Bot
from aiogram.types import FSInputFile, InputMediaPhoto
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter

import config
import db
import keyboards
import replies
import scheduler

log = logging.getLogger(__name__)


async def send_message_safe(bot: Bot, chat_id: int, text: str, **kwargs):
    """Отправка сообщения, которая не роняет вызывающий код: ловит ошибки (например,
    пользователь заблокировал бота) и один раз повторяет при флуд-контроле Telegram.
    Возвращает Message или None."""
    for attempt in range(2):
        try:
            return await bot.send_message(chat_id, text, **kwargs)
        except TelegramRetryAfter as e:
            if attempt == 0:
                await asyncio.sleep(e.retry_after + 1)
                continue
            log.warning("Флуд-контроль при отправке в %s: %s", chat_id, e)
        except Exception:
            log.exception("Не удалось отправить сообщение в чат %s", chat_id)
        return None
    return None


def _deadline(seconds: int) -> str:
    """Локальное время дедлайна для текста задания."""
    return (datetime.now() + timedelta(seconds=seconds)).strftime("%H:%M")


# ---------------- ПРИВЕТСТВИЕ (баннер) ----------------

def _welcome_photo():
    """Источник картинки для приветствия: file_id из WELCOME_IMAGE или локальный баннер."""
    if config.WELCOME_IMAGE:
        return config.WELCOME_IMAGE
    local_path = os.path.join(config.ASSETS_DIR, "welcome.png")
    if os.path.isfile(local_path):
        return FSInputFile(local_path)
    return None


async def send_welcome(bot: Bot, chat_id: int):
    """Отправляет премиум-баннер с приветствием. Если картинки нет или Telegram её
    не принял — gracefully откатывается на обычное текстовое сообщение."""
    photo = _welcome_photo()
    if photo is not None:
        for attempt in range(2):
            try:
                return await bot.send_photo(
                    chat_id, photo, caption=replies.WELCOME,
                    reply_markup=keyboards.start_kb(), parse_mode="HTML",
                )
            except TelegramRetryAfter as e:
                if attempt == 0:
                    await asyncio.sleep(e.retry_after + 1)
                    continue
                log.warning("Флуд-контроль при отправке баннера в %s: %s", chat_id, e)
            except Exception:
                log.warning("Не удалось отправить баннер приветствия в %s — отправляю текст", chat_id, exc_info=True)
                break
    await send_message_safe(bot, chat_id, replies.WELCOME, reply_markup=keyboards.start_kb())


def user_mention(user_id: int, username: str | None) -> str:
    return f"@{username}" if username else f"<a href='tg://user?id={user_id}'>{user_id}</a>"


def manager_deeplink(username: str, nft_number: int) -> str:
    text = f"Я выиграл подарок номер {nft_number}"
    return f"https://t.me/{username}?text={quote(text)}"


# ---------------- ПОДАРОК (бросок кубика сразу после «Начать») ----------------

def _gift_photo(nft, number: int):
    """Картинка подарка: file_id/ссылка из админки, а если пусто — локальный ассет."""
    if nft["image_url"]:
        return nft["image_url"]
    local_path = os.path.join(config.ASSETS_DIR, f"gift_{number}.png")
    if os.path.isfile(local_path):
        return FSInputFile(local_path)
    return None


async def assign_gift(bot: Bot, user_id: int, chat_id: int):
    dice_msg = await bot.send_dice(chat_id, emoji="🎲")
    await asyncio.sleep(4)
    value = dice_msg.dice.value
    await db.set_nft_number(user_id, value)
    await db.set_status(user_id, config.STATUS_GIFT_ASSIGNED)
    nft = await db.get_nft(value)
    kb = keyboards.continue_kb()

    if nft:
        # Карточка подарка и текст — одним сообщением: фото с подписью и кнопкой
        # «ПОЕХАЛИ». После нажатия кнопка убирается, карточка остаётся трофеем.
        text = replies.gift_assigned(nft["name"], nft["description"], number=value)
        photo = _gift_photo(nft, value)
        sent_photo = False
        if photo is not None:
            for attempt in range(2):
                try:
                    await bot.send_photo(
                        chat_id, photo, caption=text, parse_mode="HTML", reply_markup=kb,
                    )
                    sent_photo = True
                    break
                except TelegramRetryAfter as e:
                    if attempt == 0:
                        await asyncio.sleep(e.retry_after + 1)
                        continue
                    log.warning("Флуд-контроль при отправке карточки подарка №%s: %s", value, e)
                except Exception:
                    # например, битый file_id/ссылка в админке — не роняем бросок кубика
                    log.warning(
                        "Не удалось отправить карточку подарка №%s с подписью — отправляю текстом",
                        value, exc_info=True,
                    )
                    break
        if not sent_photo:
            await send_message_safe(bot, chat_id, text, parse_mode="HTML", reply_markup=kb)
    else:
        await send_message_safe(bot, chat_id, replies.gift_assigned_fallback(value), reply_markup=kb)


# ---------------- ВЫДАЧА ЗАДАНИЙ ----------------

async def issue_step1_task(bot: Bot, user_id: int):
    text = await db.random_task_text(1)
    await db.set_task(user_id, config.STATUS_STEP1_TASK, text)
    # таймер ставим в любом случае, даже если отправка не удалась (юзер заблокировал бота)
    await send_message_safe(bot, user_id, replies.step1_task(text, _deadline(config.STEP1_TIMEOUT)))
    scheduler.schedule_once(f"task:{user_id}", config.STEP1_TIMEOUT, handle_task_timeout, bot, user_id, 1)


async def issue_step2_task(bot: Bot, user_id: int):
    text = await db.random_task_text(2)
    await db.set_task(user_id, config.STATUS_STEP2_TASK, text)
    await send_message_safe(bot, user_id, replies.step2_task(text, _deadline(config.STEP2_TIMEOUT)))
    scheduler.schedule_once(f"task:{user_id}", config.STEP2_TIMEOUT, handle_task_timeout, bot, user_id, 2)


async def issue_sponsors_step(bot: Bot, user_id: int):
    await db.set_status(user_id, config.STATUS_STEP3_SPONSORS)
    sponsors = await db.list_sponsors(active_only=True)
    if not sponsors:
        # Спонсоров нет — пропускаем шаг
        await finish_sponsors_step(bot, user_id, user_id)
        return
    await send_message_safe(
        bot, user_id, replies.STEP3_SPONSORS, reply_markup=keyboards.sponsors_kb(sponsors),
    )


# ---------------- ПРИЁМ СКРИНШОТОВ ----------------

async def submit_step1_photo(
    bot: Bot, user_id: int, username: str | None, file_id: str, file_unique_id: str | None = None
):
    user = await db.get_user(user_id)
    if file_unique_id and not await db.claim_screenshot(file_unique_id, user_id, 1):
        await send_message_safe(bot, user_id, replies.DUPLICATE_SCREENSHOT)
        return
    scheduler.cancel_job(f"task:{user_id}")
    await db.set_status(user_id, config.STATUS_STEP1_REVIEW)
    item_id = await db.create_moderation_item(user_id, 1, user["task_text"], [file_id])
    caption = replies.moderation_caption_step1(user_mention(user_id, username), user["task_text"])
    try:
        msg = await bot.send_photo(
            config.MODERATION_GROUP_ID, file_id, caption=caption,
            reply_markup=keyboards.moderation_kb(item_id), parse_mode="HTML",
        )
    except Exception:
        log.exception("Не удалось отправить скриншот модераторам (шаг 1, user %s)", user_id)
        await db.set_moderation_status(item_id, "error", None)
        await revert_to_task(bot, user_id, 1, user["task_text"])
        return
    await db.set_moderation_messages(item_id, [msg.message_id], msg.message_id)
    await db.confirm_screenshots(user_id)
    scheduler.schedule_once(f"mod:{item_id}", config.MODERATION_TIMEOUT, handle_moderation_timeout, bot, item_id)
    await send_message_safe(bot, user_id, replies.SCREENSHOT_SENT_STEP1)


async def revert_to_task(bot: Bot, user_id: int, step: int, task_text: str):
    """Откатывает пользователя обратно к заданию, если отправка модераторам не удалась
    (например, неверный MODERATION_GROUP_ID) — иначе он навсегда застрянет в 'на проверке'."""
    timeout = config.STEP1_TIMEOUT if step == 1 else config.STEP2_TIMEOUT
    # скрины так и не попали к модераторам — разрешаем отправить их повторно
    await db.release_unconfirmed_screenshots(user_id)
    await db.set_task(user_id, config.STATUS_STEP1_TASK if step == 1 else config.STATUS_STEP2_TASK, task_text)
    scheduler.schedule_once(f"task:{user_id}", timeout, handle_task_timeout, bot, user_id, step)
    await send_message_safe(bot, user_id, replies.MODERATION_FORWARD_FAILED)


# ---------------- АЛЬБОМ ШАГА 2 (пакетная обработка) ----------------
# Альбом приходит несколькими апдейтами подряд. Копим фото в памяти и после
# ALBUM_BATCH_DELAY секунд тишины обрабатываем весь альбом одним пакетом: так
# медленные запросы к БД не растягивают приём на десятки секунд, а сводка не
# успевает показать «9/10», пока последнее фото ещё в очереди на обработку.

_album_buffers: dict[tuple[int, str], list[tuple[str, str | None]]] = {}
_album_tasks: dict[tuple[int, str], asyncio.Task] = {}


def buffer_step2_album_photo(
    bot: Bot, user_id: int, media_group_id: str, file_id: str, file_unique_id: str | None = None,
):
    """Добавляет фото альбома в буфер и перезапускает таймер тишины."""
    key = (user_id, media_group_id)
    _album_buffers.setdefault(key, []).append((file_id, file_unique_id))
    old = _album_tasks.get(key)
    if old and not old.done():
        old.cancel()
    _album_tasks[key] = asyncio.create_task(_album_batch_worker(bot, user_id, media_group_id))


async def _album_batch_worker(bot: Bot, user_id: int, media_group_id: str):
    key = (user_id, media_group_id)
    try:
        await asyncio.sleep(config.ALBUM_BATCH_DELAY)
    except asyncio.CancelledError:
        return  # пришло ещё фото — таймер перезапущен
    photos = _album_buffers.pop(key, [])
    _album_tasks.pop(key, None)
    if not photos:
        return
    try:
        await process_step2_album(bot, user_id, photos)
    except Exception:
        log.exception("Ошибка пакетной обработки альбома (user %s)", user_id)
        await db.release_unconfirmed_screenshots(user_id)


async def process_step2_album(bot: Bot, user_id: int, photos: list[tuple[str, str | None]]):
    """Обрабатывает весь альбом одним пакетом: одна проверка пользователя, один
    batch-запрос антифрода и один атомарный UPDATE task_photos."""
    user = await db.get_user(user_id)
    if user is None or user["status"] != config.STATUS_STEP2_TASK:
        return  # задание уже сдано/сброшено — лишние фото из альбома игнорируем

    unique_ids = [uid for _, uid in photos if uid]
    accepted = await db.claim_screenshots_batch(unique_ids, user_id, 2)
    new_file_ids: list[str] = []
    duplicates = 0
    used: set[str] = set()
    for file_id, uid in photos:
        if uid is None:
            new_file_ids.append(file_id)
            continue
        if uid in used or uid not in accepted:
            duplicates += 1  # тот же скриншот уже принимался — не засчитываем
            continue
        used.add(uid)
        new_file_ids.append(file_id)

    log.info(
        "Альбом шага 2 (user %s): получено %s фото, новых %s, дубликатов %s",
        user_id, len(photos), len(new_file_ids), duplicates,
    )
    if new_file_ids:
        count = await db.append_task_photos(user_id, new_file_ids)
    else:
        count = len(await db.get_task_photos(user_id))
    if count < config.STEP2_REQUIRED_SCREENSHOTS:
        await send_message_safe(
            bot, user_id,
            replies.step2_album_summary(count, config.STEP2_REQUIRED_SCREENSHOTS, duplicates=duplicates),
        )
        return
    await _submit_step2(bot, user_id, user["username"])


async def _submit_step2(bot: Bot, user_id: int, username: str | None):
    """Отправляет накопленные 10 скриншотов на модерацию.
    Статус меняется атомарно, поэтому параллельный вызов не создаст вторую заявку."""
    user = await db.get_user(user_id)
    if user is None or user["status"] != config.STATUS_STEP2_TASK:
        return
    photos = (await db.get_task_photos(user_id))[: config.STEP2_REQUIRED_SCREENSHOTS]
    if len(photos) < config.STEP2_REQUIRED_SCREENSHOTS:
        return
    if not await db.transition_status(user_id, config.STATUS_STEP2_TASK, config.STATUS_STEP2_REVIEW):
        return
    scheduler.cancel_job(f"task:{user_id}")
    item_id = await db.create_moderation_item(user_id, 2, user["task_text"], photos)

    media = [InputMediaPhoto(media=p) for p in photos]
    caption = replies.moderation_caption_step2(user_mention(user_id, username), user["task_text"], len(photos))
    try:
        sent = await bot.send_media_group(config.MODERATION_GROUP_ID, media)
        control = await bot.send_message(
            config.MODERATION_GROUP_ID, caption,
            reply_markup=keyboards.moderation_kb(item_id), parse_mode="HTML",
        )
    except Exception:
        log.exception("Не удалось отправить скриншоты модераторам (шаг 2, user %s)", user_id)
        await db.set_moderation_status(item_id, "error", None)
        await revert_to_task(bot, user_id, 2, user["task_text"])
        return
    group_ids = [m.message_id for m in sent] + [control.message_id]
    await db.set_moderation_messages(item_id, group_ids, control.message_id)
    await db.confirm_screenshots(user_id)
    scheduler.schedule_once(f"mod:{item_id}", config.MODERATION_TIMEOUT, handle_moderation_timeout, bot, item_id)
    await send_message_safe(bot, user_id, replies.SCREENSHOTS_SENT_STEP2)


async def append_step2_photo(
    bot: Bot, user_id: int, username: str | None, file_id: str,
    file_unique_id: str | None = None, notify_progress: bool = True,
):
    user = await db.get_user(user_id)
    if user is None or user["status"] != config.STATUS_STEP2_TASK:
        return  # задание уже сдано/сброшено — лишние фото игнорируем

    if file_unique_id and not await db.claim_screenshot(file_unique_id, user_id, 2):
        # тот же скриншот уже принимался (сейчас или раньше) — не засчитываем
        if notify_progress:
            count = len(await db.get_task_photos(user_id))
            await send_message_safe(
                bot, user_id, replies.step2_duplicate(count, config.STEP2_REQUIRED_SCREENSHOTS)
            )
        return

    count = await db.append_task_photo(user_id, file_id)
    if count < config.STEP2_REQUIRED_SCREENSHOTS:
        if notify_progress:
            await send_message_safe(
                bot, user_id, replies.step2_progress(count, config.STEP2_REQUIRED_SCREENSHOTS)
            )
        return
    await _submit_step2(bot, user_id, username)


# ---------------- РЕШЕНИЕ МОДЕРАЦИИ ----------------

async def _delete_moderation_messages(bot: Bot, item):
    group_ids = json.loads(item["group_message_ids"]) if item["group_message_ids"] else []
    for mid in group_ids:
        try:
            await bot.delete_message(config.MODERATION_GROUP_ID, mid)
        except TelegramBadRequest:
            pass
    if item["control_message_id"]:
        try:
            await bot.delete_message(config.MODERATION_GROUP_ID, item["control_message_id"])
        except TelegramBadRequest:
            pass


async def process_moderation_decision(bot: Bot, item_id: int, approved: bool, moderator_id: int | None):
    item = await db.get_moderation_item(item_id)
    if item is None or item["status"] != "pending":
        return  # уже обработано (модератор нажал раньше таймера или наоборот)

    user_id = item["user_id"]
    step = item["step"]
    expected_status = config.STATUS_STEP1_REVIEW if step == 1 else config.STATUS_STEP2_REVIEW
    user = await db.get_user(user_id)
    if user is None or user["status"] != expected_status:
        # заявка устарела: пользователь уже не на этом шаге (например, старая «висящая»
        # заявка из БД, а пользователь начинал заново) — не одобряем и не отклоняем
        if await db.claim_moderation_item(item_id, "error", moderator_id):
            scheduler.cancel_job(f"mod:{item_id}")
            await _delete_moderation_messages(bot, item)
        return

    # Атомарно забираем заявку: только один из одновременных вызовов
    # (кнопка модератора / таймаут) продолжит обработку
    if not await db.claim_moderation_item(item_id, "approved" if approved else "rejected", moderator_id):
        return

    scheduler.cancel_job(f"mod:{item_id}")
    await _delete_moderation_messages(bot, item)

    if approved:
        await db.reset_attempts(user_id, step)
        if step == 1:
            await send_message_safe(bot, user_id, replies.STEP1_APPROVED)
            await issue_step2_task(bot, user_id)
        else:
            await send_message_safe(bot, user_id, replies.STEP2_APPROVED)
            await issue_sponsors_step(bot, user_id)
    else:
        attempts = await db.bump_attempts(user_id, step)
        if attempts >= config.MAX_ATTEMPTS:
            await db.lock_user(user_id, config.LOCKOUT_HOURS)
            await send_message_safe(
                bot, user_id, replies.rejected_locked(config.MAX_ATTEMPTS, config.LOCKOUT_HOURS)
            )
        else:
            left = config.MAX_ATTEMPTS - attempts
            await send_message_safe(bot, user_id, replies.rejected_retry(left))
            if step == 1:
                await issue_step1_task(bot, user_id)
            else:
                await issue_step2_task(bot, user_id)


# ---------------- ТАЙМАУТЫ ----------------

async def handle_task_timeout(bot: Bot, user_id: int, step: int):
    user = await db.get_user(user_id)
    if user is None:
        return
    expected = config.STATUS_STEP1_TASK if step == 1 else config.STATUS_STEP2_TASK
    if user["status"] != expected:
        return  # уже сдал или продвинулся дальше
    await send_message_safe(bot, user_id, replies.TASK_TIMEOUT)
    if step == 1:
        await issue_step1_task(bot, user_id)
    else:
        await issue_step2_task(bot, user_id)


async def handle_moderation_timeout(bot: Bot, item_id: int):
    await process_moderation_decision(bot, item_id, approved=True, moderator_id=None)


# ---------------- СПОНСОРЫ ----------------

async def check_subscriptions(bot: Bot, user_id: int) -> list[str]:
    """Возвращает список названий каналов, на которые пользователь НЕ подписан."""
    sponsors = await db.list_sponsors(active_only=True)
    not_subscribed = []
    for s in sponsors:
        try:
            member = await bot.get_chat_member(s["chat_ref"], user_id)
            if member.status not in ("member", "administrator", "creator"):
                not_subscribed.append(s["name"])
        except TelegramBadRequest:
            not_subscribed.append(s["name"])
    return not_subscribed


async def finish_sponsors_step(bot: Bot, user_id: int, chat_id: int) -> bool:
    """Все проверки пройдены — кубик уже был брошен в начале, здесь только связь с менеджером.
    Статус меняется атомарно (step3_sponsors -> awaiting_manager), поэтому повторные
    нажатия «Проверить подписки» не приводят к дублям уведомлений менеджерам."""
    if not await db.transition_status(
        user_id, config.STATUS_STEP3_SPONSORS, config.STATUS_AWAITING_MANAGER
    ):
        return False
    await send_message_safe(bot, chat_id, replies.ALL_CHECKS_PASSED)
    await send_manager_instructions(bot, user_id, chat_id)
    await notify_managers(bot, user_id)
    return True


async def send_manager_instructions(bot: Bot, user_id: int, chat_id: int):
    user = await db.get_user(user_id)
    link = manager_deeplink(config.MANAGER_USERNAME, user["nft_number"])
    await send_message_safe(
        bot,
        chat_id,
        replies.manager_instructions(config.GIFT_PRICE_STARS),
        parse_mode="HTML",
        reply_markup=keyboards.manager_kb(link),
    )


async def notify_managers(bot: Bot, user_id: int):
    """Шлёт всем менеджерам/админам карточку с кнопкой «Выдано» — не нужно искать ID вручную."""
    user = await db.get_user(user_id)
    mention = user_mention(user_id, user["username"])
    text = replies.manager_notify(mention, user["nft_number"])
    # Карточку с кнопкой «ВЫДАНО» получают и менеджеры, и админы (без дублей):
    # достаточно одного нажатия из любого чата, команды вводить не нужно.
    recipients = config.MANAGER_IDS | config.ADMIN_IDS
    for recipient_id in sorted(recipients):
        await send_message_safe(
            bot, recipient_id, text, parse_mode="HTML", reply_markup=keyboards.given_kb(user_id)
        )


async def mark_gift_given(bot: Bot, user_id: int, manager_id: int | None = None) -> tuple[bool, str]:
    """Общая точка отметки выдачи — используется и кнопкой «Выдано», и командой /given.
    Возвращает (успех, текст для того, кто отмечал)."""
    user = await db.get_user(user_id)
    if user is None:
        return False, replies.GIVEN_NOT_FOUND

    mention = user_mention(user_id, user["username"])
    if user["status"] != config.STATUS_AWAITING_MANAGER:
        if user["status"] == config.STATUS_GIFT_GIVEN:
            return False, replies.given_by_someone_else(mention)
        return False, replies.given_wrong_status(mention, user["status"])

    # Атомарный переход: если два менеджера нажали «Выдано» одновременно,
    # успех получит только первый; заодно сохраняем, кто выдал
    if not await db.mark_gift_given_db(user_id, manager_id):
        fresh = await db.get_user(user_id)
        if fresh and fresh["status"] == config.STATUS_GIFT_GIVEN:
            return False, replies.given_by_someone_else(mention)
        return False, replies.given_wrong_status(mention, fresh["status"] if fresh else "?")

    await send_message_safe(bot, user_id, replies.GIFT_GIVEN_CONFIRMED)
    return True, replies.given_marked(mention)


async def restart_participation(bot: Bot, user_id: int, chat_id: int):
    """Сбрасывает участие админа и заново показывает экран выбора подарка."""
    scheduler.cancel_job(f"task:{user_id}")
    await db.reset_user_for_restart(user_id)
    await send_welcome(bot, chat_id)


# ---------------- ВОССТАНОВЛЕНИЕ ПОСЛЕ ПЕРЕЗАПУСКА ----------------

async def recover_on_startup(bot: Bot):
    """Таймеры APScheduler живут в памяти и теряются при перезапуске бота.
    Здесь восстанавливаем всё, что могло «зависнуть»: броски кубика, таймауты
    заданий, ожидающие модерации и статусы «на проверке» без активной заявки."""
    # 1. Прерванный бросок кубика (результат уже потерян) — даём начать заново
    for row in await db.get_users_by_statuses([config.STATUS_ROLLING]):
        await db.set_status(row["user_id"], config.STATUS_NEW)

    # 2. Истёкшие блокировки снимаем сразу, не дожидаясь /start
    for row in await db.get_users_by_statuses([config.STATUS_LOCKED]):
        if not await db.is_locked(row["user_id"]):
            await db.unlock_user(row["user_id"])

    # 3. Таймауты активных заданий — по оставшемуся времени
    now = datetime.now(timezone.utc)
    for row in await db.get_users_by_statuses(
        [config.STATUS_STEP1_TASK, config.STATUS_STEP2_TASK]
    ):
        step = 1 if row["status"] == config.STATUS_STEP1_TASK else 2
        timeout = config.STEP1_TIMEOUT if step == 1 else config.STEP2_TIMEOUT
        started = row["task_started_at"]
        elapsed = (now - started).total_seconds() if started else timeout
        scheduler.schedule_once(
            f"task:{row['user_id']}", max(0, int(timeout - elapsed)),
            handle_task_timeout, bot, row["user_id"], step,
        )

    # 4. Ожидающие модерации — по оставшемуся времени до авто-одобрения.
    # Заявки, чей пользователь уже не на этом шаге (устаревшие), закрываем как error,
    # чтобы автоодобрение не выдало ему задание следующего шага.
    for row in await db.list_pending_moderation():
        user = await db.get_user(row["user_id"])
        expected = config.STATUS_STEP1_REVIEW if row["step"] == 1 else config.STATUS_STEP2_REVIEW
        if user is None or user["status"] != expected:
            await db.claim_moderation_item(row["id"], "error", None)
            continue
        elapsed = (now - row["created_at"]).total_seconds()
        scheduler.schedule_once(
            f"mod:{row['id']}", max(0, int(config.MODERATION_TIMEOUT - elapsed)),
            handle_moderation_timeout, bot, row["id"],
        )

    # 5. Статус «на проверке», но заявки в очереди нет — возвращаем к заданию
    for row in await db.get_review_users_without_pending(
        [config.STATUS_STEP1_REVIEW, config.STATUS_STEP2_REVIEW]
    ):
        step = 1 if row["status"] == config.STATUS_STEP1_REVIEW else 2
        if row["task_text"]:
            await revert_to_task(bot, row["user_id"], step, row["task_text"])

    # 6. Шаг спонсоров, а спонсоров нет — пропускаем
    if not await db.list_sponsors(active_only=True):
        for row in await db.get_users_by_statuses([config.STATUS_STEP3_SPONSORS]):
            await finish_sponsors_step(bot, row["user_id"], row["user_id"])

    log.info("Восстановление после перезапуска завершено")
