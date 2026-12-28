import asyncio
import json
from datetime import datetime, timezone
from html import escape

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

import config
import db
import keyboards
import logic
import replies
from states import SponsorStates, NFTStates, ModeratorStates, BroadcastStates, BanStates, TaskTextStates

router = Router(name="admin")
# Весь роутер доступен только администраторам из config.ADMIN_IDS
router.message.filter(lambda message: message.from_user.id in config.ADMIN_IDS)
router.callback_query.filter(lambda c: c.from_user.id in config.ADMIN_IDS)


def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS


@router.message(Command("admin"))
async def cmd_admin(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer("⚙️ <b>Админ-панель</b>", reply_markup=keyboards.admin_main_kb())


@router.callback_query(F.data == "adm:waiting")
async def cb_admin_waiting(callback: CallbackQuery):
    """Список тех, кто ждёт выдачи подарка: у каждого своя кнопка «✅ ВЫДАНО»,
    чтобы не вводить /waiting и /given вручную."""
    if not is_admin(callback.from_user.id):
        return await callback.answer()
    await callback.answer()
    users = await db.users_with_status(config.STATUS_AWAITING_MANAGER)
    if not users:
        await callback.message.edit_text(
            "🎁 <b>ЖДУТ ВЫДАЧИ</b>\n\nСейчас никто не ждёт подарок.",
            reply_markup=keyboards.back_kb(),
            parse_mode="HTML",
        )
        return
    await callback.message.edit_text(
        f"🎁 <b>ЖДУТ ВЫДАЧИ</b> · <b>{len(users)}</b>\n"
        "Нажми «✅ ВЫДАНО» под карточкой получателя.",
        reply_markup=keyboards.back_kb(),
        parse_mode="HTML",
    )
    for u in users:
        mention = logic.user_mention(u["user_id"], u["username"])
        await callback.message.answer(
            replies.manager_notify(mention, u["nft_number"]),
            parse_mode="HTML",
            reply_markup=keyboards.given_kb(u["user_id"]),
        )


@router.callback_query(F.data == "adm:main")
async def cb_admin_main(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return await callback.answer()
    await state.clear()
    await callback.message.edit_text("⚙️ <b>Админ-панель</b>", reply_markup=keyboards.admin_main_kb())
    await callback.answer()


# ==================== СПОНСОРЫ ====================

@router.callback_query(F.data == "adm:sponsors")
async def cb_sponsors_menu(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer()
    await callback.message.edit_text("📢 <b>Спонсоры</b>", reply_markup=keyboards.sponsors_menu_kb())
    await callback.answer()


@router.callback_query(F.data == "adm:sponsors:list")
async def cb_sponsors_list(callback: CallbackQuery):
    sponsors = await db.list_sponsors(active_only=False)
    if not sponsors:
        text = "Список спонсоров пуст."
    else:
        lines = []
        for s in sponsors:
            mark = "✅" if s["active"] else "⛔"
            name = escape(s["name"])
            url = escape(s["url"])
            chat_ref = escape(str(s["chat_ref"]))
            lines.append(f"{mark} • {name} — {url} (chat_ref: {chat_ref})")
        text = "\n".join(lines)
    await callback.message.edit_text(text, reply_markup=keyboards.back_kb("adm:sponsors"), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "adm:sponsors:toggle")
async def cb_sponsors_toggle_menu(callback: CallbackQuery):
    sponsors = await db.list_sponsors(active_only=False)
    if not sponsors:
        await callback.answer("Список пуст.", show_alert=True)
        return
    await callback.message.edit_text(
        "Нажми на спонсора, чтобы включить/выключить его:",
        reply_markup=keyboards.sponsors_toggle_kb(sponsors),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:sponsors:toggle:"))
async def cb_sponsors_toggle(callback: CallbackQuery):
    sponsor_id = int(callback.data.split(":")[-1])
    sponsor = await db.get_sponsor(sponsor_id)
    if sponsor is None:
        await callback.answer("Спонсор не найден.", show_alert=True)
        return
    new_active = not sponsor["active"]
    await db.set_sponsor_active(sponsor_id, new_active)
    await callback.answer("Включён ✅" if new_active else "Выключен ⛔")
    sponsors = await db.list_sponsors(active_only=False)
    await callback.message.edit_text(
        "Нажми на спонсора, чтобы включить/выключить его:",
        reply_markup=keyboards.sponsors_toggle_kb(sponsors),
    )


@router.callback_query(F.data == "adm:sponsors:test")
async def cb_sponsors_test(callback: CallbackQuery):
    """Проверяет, что бот видит канал и является в нём администратором."""
    await callback.answer("Проверяю…")
    sponsors = await db.list_sponsors(active_only=False)
    if not sponsors:
        await callback.message.edit_text("Список спонсоров пуст.", reply_markup=keyboards.back_kb("adm:sponsors"))
        return
    lines = []
    for s in sponsors:
        name = escape(s["name"])
        try:
            chat = await callback.bot.get_chat(s["chat_ref"])
            member = await callback.bot.get_chat_member(s["chat_ref"], callback.bot.id)
            status = member.status
            if status in ("administrator", "creator"):
                lines.append(f"✅ {name} — бот админ (chat_id: {chat.id})")
            else:
                lines.append(f"⚠️ {name} — бот не админ (статус: {status}), проверка подписки может не работать")
        except Exception as e:
            lines.append(f"❌ {name} — ошибка: {escape(type(e).__name__)}: {escape(str(e))[:200]}")
    await callback.message.edit_text(
        "🧪 <b>Проверка каналов спонсоров</b>\n\n" + "\n".join(lines),
        reply_markup=keyboards.back_kb("adm:sponsors"),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "adm:sponsors:add")
async def cb_sponsors_add(callback: CallbackQuery, state: FSMContext):
    await state.set_state(SponsorStates.waiting_name)
    await callback.message.edit_text("Введи название канала-спонсора:")
    await callback.answer()


@router.message(SponsorStates.waiting_name)
async def sponsor_name_input(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(SponsorStates.waiting_chat_ref)
    await message.answer(
        "Введи chat_ref для проверки подписки — @username канала или его числовой ID "
        "(бот должен быть администратором этого канала):"
    )


@router.message(SponsorStates.waiting_chat_ref)
async def sponsor_chatref_input(message: Message, state: FSMContext):
    await state.update_data(chat_ref=message.text.strip())
    await state.set_state(SponsorStates.waiting_url)
    await message.answer("Введи ссылку на канал для кнопки-приглашения:")


@router.message(SponsorStates.waiting_url)
async def sponsor_url_input(message: Message, state: FSMContext):
    data = await state.get_data()
    await db.add_sponsor(data["name"], data["chat_ref"], message.text.strip())
    await state.clear()
    await message.answer("✅ Спонсор добавлен.", reply_markup=keyboards.sponsors_menu_kb())


@router.callback_query(F.data == "adm:sponsors:del")
async def cb_sponsors_del_menu(callback: CallbackQuery):
    sponsors = await db.list_sponsors(active_only=False)
    if not sponsors:
        await callback.answer("Список пуст.", show_alert=True)
        return
    await callback.message.edit_text("Выбери спонсора для удаления:", reply_markup=keyboards.sponsors_delete_kb(sponsors))
    await callback.answer()


@router.callback_query(F.data.startswith("adm:sponsors:del:"))
async def cb_sponsors_del_confirm(callback: CallbackQuery):
    sponsor_id = int(callback.data.split(":")[-1])
    await db.remove_sponsor(sponsor_id)
    await callback.answer("Удалено.")
    sponsors = await db.list_sponsors(active_only=False)
    if sponsors:
        await callback.message.edit_text("Выбери спонсора для удаления:", reply_markup=keyboards.sponsors_delete_kb(sponsors))
    else:
        await callback.message.edit_text("📢 <b>Спонсоры</b>", reply_markup=keyboards.sponsors_menu_kb())


# ==================== NFT ====================

@router.callback_query(F.data == "adm:nft")
async def cb_nft_menu(callback: CallbackQuery):
    await callback.message.edit_text("🎁 <b>NFT-подарки</b>", reply_markup=keyboards.nft_menu_kb())
    await callback.answer()


@router.callback_query(F.data == "adm:nft:list")
async def cb_nft_list(callback: CallbackQuery):
    items = await db.list_nft()
    if not items:
        text = "NFT ещё не добавлены."
    else:
        text = "\n".join(
            f"{n['number']}. {escape(n['name'])} — {escape(n['description'])}" for n in items
        )
    await callback.message.edit_text(text, reply_markup=keyboards.back_kb("adm:nft"), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "adm:nft:add")
async def cb_nft_add(callback: CallbackQuery):
    await callback.message.edit_text("Выбери номер (1–6), которому назначить подарок:", reply_markup=keyboards.nft_numbers_kb("adm:nft:setnum"))
    await callback.answer()


@router.callback_query(F.data.startswith("adm:nft:setnum:"))
async def cb_nft_setnum(callback: CallbackQuery, state: FSMContext):
    number = int(callback.data.split(":")[-1])
    await state.update_data(number=number)
    await state.set_state(NFTStates.waiting_name)
    await callback.message.edit_text(f"Номер {number}. Введи название подарка:")
    await callback.answer()


@router.message(NFTStates.waiting_name)
async def nft_name_input(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(NFTStates.waiting_description)
    await message.answer("Введи описание подарка:")


@router.message(NFTStates.waiting_description)
async def nft_description_input(message: Message, state: FSMContext):
    await state.update_data(description=message.text)
    await state.set_state(NFTStates.waiting_image)
    await message.answer(
        "Пришли <b>картинку подарка</b>: просто отправь фото (рекомендуется) или ссылку на изображение.\n"
        "Если картинка не нужна — отправь «-».",
        parse_mode="HTML",
    )


@router.message(NFTStates.waiting_image, F.photo)
async def nft_image_photo(message: Message, state: FSMContext):
    """Картинка загружается прямо в чат с ботом: сохраняем Telegram file_id
    (хостинг не нужен, файл живёт на серверах Telegram)."""
    await _save_nft_with_image(message, state, message.photo[-1].file_id)


@router.message(NFTStates.waiting_image, F.text)
async def nft_image_text(message: Message, state: FSMContext):
    text = message.text.strip()
    image_url = None if text == "-" else text
    await _save_nft_with_image(message, state, image_url)


@router.message(NFTStates.waiting_image)
async def nft_image_invalid(message: Message, state: FSMContext):
    await message.answer("Нужно фото или ссылка на изображение. Пришли ещё раз (или «-» — без картинки):")


async def _save_nft_with_image(message: Message, state: FSMContext, image_url: str | None):
    data = await state.get_data()
    await db.upsert_nft(data["number"], data["name"], data["description"], image_url)
    await state.clear()
    suffix = "с картинкой" if image_url else "без картинки"
    await message.answer(f"✅ NFT №{data['number']} сохранён ({suffix}).", reply_markup=keyboards.nft_menu_kb())


@router.callback_query(F.data == "adm:nft:del")
async def cb_nft_del_menu(callback: CallbackQuery):
    await callback.message.edit_text("Выбери номер для удаления:", reply_markup=keyboards.nft_numbers_kb("adm:nft:delnum"))
    await callback.answer()


@router.callback_query(F.data.startswith("adm:nft:delnum:"))
async def cb_nft_delnum(callback: CallbackQuery):
    number = int(callback.data.split(":")[-1])
    await db.remove_nft(number)
    await callback.answer("Удалено.")
    await callback.message.edit_text("🎁 <b>NFT-подарки</b>", reply_markup=keyboards.nft_menu_kb())


# ==================== МОДЕРАТОРЫ ====================

@router.callback_query(F.data == "adm:mods")
async def cb_mods_menu(callback: CallbackQuery):
    await callback.message.edit_text("👮 <b>Модераторы</b>", reply_markup=keyboards.mods_menu_kb())
    await callback.answer()


@router.callback_query(F.data == "adm:mods:list")
async def cb_mods_list(callback: CallbackQuery):
    mods = await db.list_moderators()
    text = "\n".join(f"• {m['user_id']}" for m in mods) if mods else "Модераторов нет."
    await callback.message.edit_text(text, reply_markup=keyboards.back_kb("adm:mods"))
    await callback.answer()


@router.callback_query(F.data == "adm:mods:add")
async def cb_mods_add(callback: CallbackQuery, state: FSMContext):
    await state.set_state(ModeratorStates.waiting_id)
    await callback.message.edit_text("Пришли Telegram ID или @username пользователя, которого сделать модератором:")
    await callback.answer()


@router.message(ModeratorStates.waiting_id)
async def mods_id_input(message: Message, state: FSMContext):
    uid = await db.resolve_user_id(message.text)
    if uid is None:
        await message.answer("Не нашёл такого пользователя. Пришли числовой ID или @username (у username сработает, только если человек уже писал боту):")
        return
    await db.add_moderator(uid)
    await state.clear()
    await message.answer("✅ Модератор добавлен.", reply_markup=keyboards.mods_menu_kb())


@router.callback_query(F.data == "adm:mods:del")
async def cb_mods_del_menu(callback: CallbackQuery):
    mods = await db.list_moderators()
    if not mods:
        await callback.answer("Список пуст.", show_alert=True)
        return
    await callback.message.edit_text("Выбери модератора для удаления:", reply_markup=keyboards.mods_delete_kb(mods))
    await callback.answer()


@router.callback_query(F.data.startswith("adm:mods:del:"))
async def cb_mods_del_confirm(callback: CallbackQuery):
    uid = int(callback.data.split(":")[-1])
    await db.remove_moderator(uid)
    await callback.answer("Удалено.")
    await callback.message.edit_text("👮 <b>Модераторы</b>", reply_markup=keyboards.mods_menu_kb())


# ==================== СТАТИСТИКА ====================

@router.callback_query(F.data == "adm:stats")
async def cb_stats(callback: CallbackQuery):
    s = await db.get_stats()
    lines = [
        f"👥 Всего пользователей: <b>{s['total']}</b>",
        f"🆕 За сегодня: {s['new_today']} · за неделю: {s['new_week']}",
        "",
        "📈 <b>Воронка:</b>",
    ]
    total = s["total"] or 1
    for label, cnt in s["funnel"]:
        pct = round(cnt / total * 100) if s["total"] else 0
        lines.append(f"• {escape(label)}: <b>{cnt}</b> ({pct}%)")

    lines.append("")
    lines.append("📌 По статусам:")
    for row in s["by_status"]:
        lines.append(f"• {escape(str(row['status']))}: {row['cnt']}")

    lines.append("")
    lines.append(f"✅ Одобрено модерацией: {s['approved']}")
    lines.append(f"❌ Отклонено модерацией: {s['rejected']}")

    lines.append("")
    lines.append("🎁 <b>Выдача подарков менеджерами:</b>")
    if s["by_manager"]:
        for m in s["by_manager"]:
            if m["manager_id"] is None:
                who = "авто/неизвестно"
            else:
                who = logic.user_mention(m["manager_id"], m["manager_username"])
            lines.append(f"• {who} — {m['cnt']}")
    else:
        lines.append("• пока никто не выдавал")

    lines.append("")
    lines.append("🏆 Топ активных:")
    for u in s["top"]:
        uname = f"@{escape(u['username'])}" if u["username"] else str(u["user_id"])
        lines.append(f"• {uname} — {u['status']}")
    await callback.message.edit_text("\n".join(lines), reply_markup=keyboards.back_kb("adm:main"), parse_mode="HTML")
    await callback.answer()


# ==================== ОЧЕРЕДЬ МОДЕРАЦИИ ====================

@router.callback_query(F.data == "adm:queue")
async def cb_queue(callback: CallbackQuery):
    pending = await db.list_pending_moderation()
    if not pending:
        text = "🧾 Очередь модерации пуста."
    else:
        now = datetime.now(timezone.utc)
        lines = [f"🧾 <b>На модерации: {len(pending)}</b>", ""]
        for item in pending[:30]:
            user = await db.get_user(item["user_id"])
            mention = logic.user_mention(item["user_id"], user["username"] if user else None)
            elapsed = int((now - item["created_at"]).total_seconds())
            left = max(0, config.MODERATION_TIMEOUT - elapsed)
            photos_count = len(json.loads(item["photos"])) if item["photos"] else 0
            lines.append(
                f"• #{item['id']} — {mention}, шаг {item['step']}, "
                f"фото: {photos_count}, автоодобрение через {left} сек"
            )
        if len(pending) > 30:
            lines.append(f"\n…и ещё {len(pending) - 30}")
        text = "\n".join(lines)
    await callback.message.edit_text(text, reply_markup=keyboards.back_kb("adm:main"), parse_mode="HTML")
    await callback.answer()


# ==================== РАССЫЛКА ====================

@router.callback_query(F.data == "adm:broadcast")
async def cb_broadcast_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(BroadcastStates.waiting_text)
    await callback.message.edit_text("Введи текст рассылки (поддерживается HTML-форматирование):")
    await callback.answer()


@router.message(BroadcastStates.waiting_text)
async def broadcast_text_input(message: Message, state: FSMContext):
    if not message.text:
        await message.answer("Пришли текст рассылки обычным сообщением (без фото/файлов):")
        return
    await state.update_data(text=message.html_text)
    await state.set_state(BroadcastStates.waiting_confirm)
    await message.answer("Кому отправить?", reply_markup=keyboards.broadcast_filter_kb())


@router.callback_query(F.data.startswith("adm:broadcast:filter:"), BroadcastStates.waiting_confirm)
async def broadcast_send(callback: CallbackQuery, state: FSMContext):
    filter_value = callback.data.split(":")[-1]
    data = await state.get_data()
    text = data.get("text", "")
    await state.clear()
    if not text:
        await callback.answer("Текст рассылки потерян, начни заново.", show_alert=True)
        return

    status_filter = None if filter_value == "all" else filter_value
    user_ids = await db.all_user_ids(status_filter)
    total = len(user_ids)
    await callback.message.edit_text(f"🚀 Рассылка запущена, получателей: {total}")
    await callback.answer()

    sent, failed = 0, 0
    for i, uid in enumerate(user_ids, start=1):
        msg = await logic.send_message_safe(callback.bot, uid, text, parse_mode="HTML")
        if msg is not None:
            sent += 1
        else:
            failed += 1
        await asyncio.sleep(0.05)  # анти-флуд
        if i % 25 == 0 and i < total:
            try:
                await callback.message.edit_text(
                    f"🚀 Рассылка: {i}/{total} · ✅ {sent} · ❌ {failed}"
                )
            except Exception:
                pass
    await callback.message.edit_text(
        f"✅ Рассылка завершена. Успешно: {sent}, ошибок: {failed} из {total}"
    )


# ==================== БАН-ЛИСТ ====================

@router.callback_query(F.data == "adm:bans")
async def cb_bans_menu(callback: CallbackQuery):
    await callback.message.edit_text("🚫 <b>Бан-лист</b>", reply_markup=keyboards.bans_menu_kb())
    await callback.answer()


@router.callback_query(F.data == "adm:bans:list")
async def cb_bans_list(callback: CallbackQuery):
    bans = await db.list_bans()
    text = (
        "\n".join(f"• {b['user_id']} — {escape(b['reason']) if b['reason'] else 'без причины'}" for b in bans)
        if bans else "Бан-лист пуст."
    )
    await callback.message.edit_text(text, reply_markup=keyboards.back_kb("adm:bans"), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "adm:bans:add")
async def cb_bans_add(callback: CallbackQuery, state: FSMContext):
    await state.set_state(BanStates.waiting_id)
    await callback.message.edit_text("Пришли Telegram ID или @username пользователя для блокировки:")
    await callback.answer()


@router.message(BanStates.waiting_id)
async def ban_id_input(message: Message, state: FSMContext):
    uid = await db.resolve_user_id(message.text)
    if uid is None:
        await message.answer("Не нашёл такого пользователя. Пришли числовой ID или @username (у username сработает, только если человек уже писал боту):")
        return
    await state.update_data(uid=uid)
    await state.set_state(BanStates.waiting_reason)
    await message.answer("Причина блокировки (или «-» если без причины):")


@router.message(BanStates.waiting_reason)
async def ban_reason_input(message: Message, state: FSMContext):
    data = await state.get_data()
    reason = None if message.text.strip() == "-" else message.text.strip()
    await db.ban_user(data["uid"], reason)
    await state.clear()
    await message.answer("✅ Пользователь заблокирован.", reply_markup=keyboards.bans_menu_kb())


@router.callback_query(F.data == "adm:bans:del")
async def cb_bans_unban_menu(callback: CallbackQuery):
    bans = await db.list_bans()
    if not bans:
        await callback.answer("Список пуст.", show_alert=True)
        return
    await callback.message.edit_text("Выбери, кого разблокировать:", reply_markup=keyboards.bans_unban_kb(bans))
    await callback.answer()


@router.callback_query(F.data.startswith("adm:bans:del:"))
async def cb_bans_unban_confirm(callback: CallbackQuery):
    uid = int(callback.data.split(":")[-1])
    await db.unban_user(uid)
    await callback.answer("Разблокирован.")
    await callback.message.edit_text("🚫 <b>Бан-лист</b>", reply_markup=keyboards.bans_menu_kb())


# ==================== ТЕКСТЫ ЗАДАНИЙ ====================

@router.callback_query(F.data == "adm:texts")
async def cb_texts_menu(callback: CallbackQuery):
    await callback.message.edit_text(
        "📝 <b>Тексты заданий</b>\nВыбери шаг, чтобы посмотреть/изменить список фраз:",
        reply_markup=keyboards.texts_menu_kb(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:texts:step:"))
async def cb_texts_step(callback: CallbackQuery):
    step = int(callback.data.split(":")[-1])
    texts = await db.list_task_texts(step)
    await callback.message.edit_text(
        f"Фразы для шага {step} (нажми, чтобы удалить):",
        reply_markup=keyboards.texts_list_kb(step, texts),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:texts:add:"))
async def cb_texts_add(callback: CallbackQuery, state: FSMContext):
    step = int(callback.data.split(":")[-1])
    await state.update_data(step=step)
    await state.set_state(TaskTextStates.waiting_text)
    await callback.message.edit_text(f"Введи новую фразу для шага {step}:")
    await callback.answer()


@router.message(TaskTextStates.waiting_text)
async def texts_add_input(message: Message, state: FSMContext):
    data = await state.get_data()
    await db.add_task_text(data["step"], message.text)
    await state.clear()
    texts = await db.list_task_texts(data["step"])
    await message.answer(
        f"✅ Добавлено. Фразы для шага {data['step']}:",
        reply_markup=keyboards.texts_list_kb(data["step"], texts),
    )


@router.callback_query(F.data.startswith("adm:texts:del:"))
async def cb_texts_del(callback: CallbackQuery):
    _, _, _, text_id, step = callback.data.split(":")
    await db.remove_task_text(int(text_id))
    await callback.answer("Удалено.")
    texts = await db.list_task_texts(int(step))
    await callback.message.edit_text(
        f"Фразы для шага {step} (нажми, чтобы удалить):",
        reply_markup=keyboards.texts_list_kb(int(step), texts),
    )
