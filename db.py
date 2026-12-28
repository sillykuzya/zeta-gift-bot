import json
from datetime import datetime, timedelta, timezone

import asyncpg

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id BIGINT PRIMARY KEY,
    username TEXT,
    status TEXT NOT NULL DEFAULT 'new',
    task_text TEXT,
    task_photos JSONB NOT NULL DEFAULT '[]',
    task_started_at TIMESTAMPTZ,
    attempts_step1 INT NOT NULL DEFAULT 0,
    attempts_step2 INT NOT NULL DEFAULT 0,
    locked_until TIMESTAMPTZ,
    nft_number INT,
    gift_given_by BIGINT,
    gift_given_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS used_screenshots (
    file_unique_id TEXT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    step INT NOT NULL,
    confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS sponsors (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    chat_ref TEXT NOT NULL,   -- @username или ID канала, используется для get_chat_member
    url TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS nft_gifts (
    number INT PRIMARY KEY CHECK (number BETWEEN 1 AND 6),
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    image_url TEXT
);

CREATE TABLE IF NOT EXISTS moderators (
    user_id BIGINT PRIMARY KEY,
    added_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS bans (
    user_id BIGINT PRIMARY KEY,
    reason TEXT,
    banned_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS moderation_queue (
    id SERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL,
    step INT NOT NULL,
    required_text TEXT NOT NULL,
    photos JSONB NOT NULL,
    group_message_ids JSONB NOT NULL DEFAULT '[]',
    control_message_id BIGINT,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_by BIGINT,
    decided_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS task_texts (
    id SERIAL PRIMARY KEY,
    step INT NOT NULL,
    text TEXT NOT NULL
);
"""

DEFAULT_STEP1_TEXTS = [
    "Это просто огонь 🔥",
    "Вау, невероятно!",
    "Класс, беру на заметку",
]
DEFAULT_STEP2_TEXTS = [
    "Топ контент 🔥",
    "Очень круто!",
    "Подписался, жду ещё",
]

# Простые миграции для уже существующих баз (CREATE TABLE IF NOT EXISTS новые колонки не добавит)
MIGRATIONS = [
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS gift_given_by BIGINT",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS gift_given_at TIMESTAMPTZ",
]

pool: asyncpg.Pool | None = None


async def create_pool(dsn: str) -> asyncpg.Pool:
    global pool
    pool = await asyncpg.create_pool(
        dsn=dsn,
        min_size=1,
        max_size=10,
        command_timeout=30,
        statement_cache_size=0,
    )
    return pool


async def close_pool():
    global pool
    if pool is not None:
        await pool.close()
        pool = None


async def init_db():
    async with pool.acquire() as conn:
        await conn.execute(SCHEMA)
        for migration in MIGRATIONS:
            await conn.execute(migration)
        count = await conn.fetchval("SELECT count(*) FROM task_texts")
        if count == 0:
            for t in DEFAULT_STEP1_TEXTS:
                await conn.execute("INSERT INTO task_texts (step, text) VALUES (1, $1)", t)
            for t in DEFAULT_STEP2_TEXTS:
                await conn.execute("INSERT INTO task_texts (step, text) VALUES (2, $1)", t)


# ---------------- USERS ----------------

async def get_user(user_id: int):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM users WHERE user_id=$1", user_id)


async def get_user_by_username(username: str):
    username = username.lstrip("@")
    # экранируем спецсимволы LIKE (%, _, \), чтобы «a_b» не матчил «axb»
    escaped = username.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            "SELECT * FROM users WHERE username ILIKE $1 ESCAPE '\\'", escaped
        )


async def resolve_user_id(identifier: str) -> int | None:
    """Принимает числовой ID или @username (или username без @) — возвращает user_id или None."""
    identifier = identifier.strip()
    if identifier.lstrip("-").isdigit():
        return int(identifier)
    row = await get_user_by_username(identifier)
    return row["user_id"] if row else None


async def users_with_status(status: str):
    async with pool.acquire() as conn:
        return await conn.fetch(
            "SELECT user_id, username, nft_number FROM users WHERE status=$1 ORDER BY created_at", status
        )


async def create_user_if_not_exists(user_id: int, username: str | None):
    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO users (user_id, username) VALUES ($1, $2)
               ON CONFLICT (user_id) DO UPDATE SET username=$2""",
            user_id, username,
        )


async def set_status(user_id: int, status: str):
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET status=$1 WHERE user_id=$2", status, user_id)


async def touch_user_and_check_banned(user_id: int, username: str | None) -> bool:
    """Одним запросом обновляет @username (если изменился) и проверяет бан.
    Middleware вызывается на каждый апдейт (в альбоме — на каждое фото),
    поэтому один roundtrip к БД вместо двух заметно ускоряет приём альбомов."""
    async with pool.acquire() as conn:
        return await conn.fetchval(
            """WITH updated AS (
                   UPDATE users SET username=$2
                   WHERE user_id=$1 AND username IS DISTINCT FROM $2
               )
               SELECT EXISTS(SELECT 1 FROM bans WHERE user_id=$1)""",
            user_id, username,
        )


async def transition_status(user_id: int, from_status: str, to_status: str) -> bool:
    """Атомарно меняет статус, только если он сейчас равен from_status.
    Возвращает True, если переход выполнен (защищает от двойных кликов и гонок)."""
    async with pool.acquire() as conn:
        val = await conn.fetchval(
            "UPDATE users SET status=$2 WHERE user_id=$1 AND status=$3 RETURNING 1",
            user_id, to_status, from_status,
        )
        return val is not None


async def get_users_by_statuses(statuses: list[str]):
    async with pool.acquire() as conn:
        return await conn.fetch(
            "SELECT * FROM users WHERE status = ANY($1::text[])", statuses
        )


async def set_task(user_id: int, status: str, task_text: str):
    async with pool.acquire() as conn:
        await conn.execute(
            """UPDATE users SET status=$1, task_text=$2, task_photos='[]',
               task_started_at=now() WHERE user_id=$3""",
            status, task_text, user_id,
        )


async def append_task_photos(user_id: int, file_ids: list[str]) -> int:
    """Атомарно добавляет file_id в task_photos (одним UPDATE), возвращает новое количество фото."""
    async with pool.acquire() as conn:
        val = await conn.fetchval(
            """UPDATE users SET task_photos = task_photos || $2::jsonb
               WHERE user_id=$1 RETURNING jsonb_array_length(task_photos)""",
            user_id, json.dumps(file_ids),
        )
        return val or 0


async def append_task_photo(user_id: int, file_id: str) -> int:
    """Добавляет один file_id в task_photos, возвращает новое количество фото."""
    return await append_task_photos(user_id, [file_id])


async def get_task_photos(user_id: int) -> list[str]:
    async with pool.acquire() as conn:
        val = await conn.fetchval("SELECT task_photos FROM users WHERE user_id=$1", user_id)
        return json.loads(val) if val else []


async def clear_task_photos(user_id: int):
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET task_photos='[]' WHERE user_id=$1", user_id)


async def bump_attempts(user_id: int, step: int) -> int:
    col = "attempts_step1" if step == 1 else "attempts_step2"
    async with pool.acquire() as conn:
        return await conn.fetchval(
            f"UPDATE users SET {col} = {col} + 1 WHERE user_id=$1 RETURNING {col}", user_id
        )


async def reset_attempts(user_id: int, step: int):
    col = "attempts_step1" if step == 1 else "attempts_step2"
    async with pool.acquire() as conn:
        await conn.execute(f"UPDATE users SET {col}=0 WHERE user_id=$1", user_id)


async def lock_user(user_id: int, hours: int):
    until = datetime.now(timezone.utc) + timedelta(hours=hours)
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE users SET status='locked', locked_until=$1 WHERE user_id=$2", until, user_id
        )


async def is_locked(user_id: int) -> bool:
    async with pool.acquire() as conn:
        until = await conn.fetchval("SELECT locked_until FROM users WHERE user_id=$1", user_id)
        if until and until > datetime.now(timezone.utc):
            return True
        return False


async def mark_gift_given_db(user_id: int, manager_id: int | None) -> bool:
    """Атомарно отмечает выдачу подарка и запоминает, кто её оформил."""
    async with pool.acquire() as conn:
        val = await conn.fetchval(
            """UPDATE users SET status='gift_given', gift_given_by=$2, gift_given_at=now()
               WHERE user_id=$1 AND status='awaiting_manager' RETURNING 1""",
            user_id, manager_id,
        )
        return val is not None


async def reset_user_for_restart(user_id: int):
    """Полный сброс участия для повторного прохождения (кнопка у админа после выдачи).
    Чистит прогресс, подарок, отметку выдачи и антифрод-скриншоты пользователя."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                """UPDATE users SET status='new', task_text=NULL, task_photos='[]',
                   task_started_at=NULL, attempts_step1=0, attempts_step2=0,
                   locked_until=NULL, nft_number=NULL, gift_given_by=NULL, gift_given_at=NULL
                   WHERE user_id=$1""",
                user_id,
            )
            await conn.execute("DELETE FROM used_screenshots WHERE user_id=$1", user_id)


async def unlock_user(user_id: int):
    """Снимает истёкшую блокировку: сбрасывает попытки и возвращает к началу заданий
    (подарок уже определён, статус gift_assigned)."""
    async with pool.acquire() as conn:
        await conn.execute(
            """UPDATE users SET status='gift_assigned', locked_until=NULL,
               attempts_step1=0, attempts_step2=0, task_text=NULL, task_photos='[]'
               WHERE user_id=$1""",
            user_id,
        )


async def set_nft_number(user_id: int, number: int):
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET nft_number=$1 WHERE user_id=$2", number, user_id)


# ---------------- BANS ----------------

async def ban_user(user_id: int, reason: str | None):
    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO bans (user_id, reason) VALUES ($1, $2)
               ON CONFLICT (user_id) DO UPDATE SET reason=$2, banned_at=now()""",
            user_id, reason,
        )


async def unban_user(user_id: int):
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM bans WHERE user_id=$1", user_id)


async def is_banned(user_id: int) -> bool:
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT 1 FROM bans WHERE user_id=$1", user_id)
        return row is not None


async def list_bans():
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM bans ORDER BY banned_at DESC")


# ---------------- SPONSORS ----------------

async def add_sponsor(name: str, chat_ref: str, url: str):
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO sponsors (name, chat_ref, url) VALUES ($1, $2, $3)", name, chat_ref, url
        )


async def remove_sponsor(sponsor_id: int):
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM sponsors WHERE id=$1", sponsor_id)


async def list_sponsors(active_only: bool = True):
    async with pool.acquire() as conn:
        if active_only:
            return await conn.fetch("SELECT * FROM sponsors WHERE active=TRUE ORDER BY id")
        return await conn.fetch("SELECT * FROM sponsors ORDER BY id")


async def get_sponsor(sponsor_id: int):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM sponsors WHERE id=$1", sponsor_id)


async def set_sponsor_active(sponsor_id: int, active: bool):
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE sponsors SET active=$2 WHERE id=$1", sponsor_id, active
        )


# ---------------- NFT ----------------

async def upsert_nft(number: int, name: str, description: str, image_url: str | None):
    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO nft_gifts (number, name, description, image_url)
               VALUES ($1, $2, $3, $4)
               ON CONFLICT (number) DO UPDATE SET name=$2, description=$3, image_url=$4""",
            number, name, description, image_url,
        )


async def remove_nft(number: int):
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM nft_gifts WHERE number=$1", number)


async def get_nft(number: int):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM nft_gifts WHERE number=$1", number)


async def list_nft():
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM nft_gifts ORDER BY number")


# ---------------- MODERATORS ----------------

async def add_moderator(user_id: int):
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO moderators (user_id) VALUES ($1) ON CONFLICT DO NOTHING", user_id
        )


async def remove_moderator(user_id: int):
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM moderators WHERE user_id=$1", user_id)


async def list_moderators():
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM moderators ORDER BY added_at")


async def is_moderator(user_id: int) -> bool:
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT 1 FROM moderators WHERE user_id=$1", user_id)
        return row is not None


# ---------------- MODERATION QUEUE ----------------

async def create_moderation_item(user_id: int, step: int, required_text: str, photos: list[str]) -> int:
    async with pool.acquire() as conn:
        return await conn.fetchval(
            """INSERT INTO moderation_queue (user_id, step, required_text, photos)
               VALUES ($1, $2, $3, $4) RETURNING id""",
            user_id, step, required_text, json.dumps(photos),
        )


async def set_moderation_messages(item_id: int, group_message_ids: list[int], control_message_id: int):
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE moderation_queue SET group_message_ids=$1, control_message_id=$2 WHERE id=$3",
            json.dumps(group_message_ids), control_message_id, item_id,
        )


async def get_moderation_item(item_id: int):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM moderation_queue WHERE id=$1", item_id)


async def set_moderation_status(item_id: int, status: str, decided_by: int | None):
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE moderation_queue SET status=$1, decided_by=$2, decided_at=now() WHERE id=$3",
            status, decided_by, item_id,
        )


async def claim_moderation_item(item_id: int, status: str, decided_by: int | None) -> bool:
    """Атомарно забирает заявку в работу: меняет статус только если она ещё pending.
    Возвращает True, если именно этот вызов вынес решение (защита от гонки кнопки и таймера)."""
    async with pool.acquire() as conn:
        val = await conn.fetchval(
            """UPDATE moderation_queue SET status=$1, decided_by=$2, decided_at=now()
               WHERE id=$3 AND status='pending' RETURNING 1""",
            status, decided_by, item_id,
        )
        return val is not None


async def list_pending_moderation():
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM moderation_queue WHERE status='pending'")


# ---------------- АНТИФРОД: УНИКАЛЬНОСТЬ СКРИНШОТОВ ----------------

async def claim_screenshot(file_unique_id: str, user_id: int, step: int) -> bool:
    """Пытается «застолбить» скриншот за пользователем.
    False — этот скриншот уже сдавался (повторно или другим пользователем)."""
    async with pool.acquire() as conn:
        val = await conn.fetchval(
            """INSERT INTO used_screenshots (file_unique_id, user_id, step)
               VALUES ($1, $2, $3) ON CONFLICT (file_unique_id) DO NOTHING RETURNING 1""",
            file_unique_id, user_id, step,
        )
        return val is not None


async def claim_screenshots_batch(file_unique_ids: list[str], user_id: int, step: int) -> set[str]:
    """Пакетно «столбит» скриншоты за пользователем одним запросом.
    Возвращает множество тех file_unique_id, которые приняты впервые (не дубликаты)."""
    if not file_unique_ids:
        return set()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """INSERT INTO used_screenshots (file_unique_id, user_id, step)
               SELECT * FROM unnest($1::text[], $2::bigint[], $3::int[])
               ON CONFLICT (file_unique_id) DO NOTHING
               RETURNING file_unique_id""",
            file_unique_ids, [user_id] * len(file_unique_ids), [step] * len(file_unique_ids),
        )
    return {r["file_unique_id"] for r in rows}


async def confirm_screenshots(user_id: int):
    """Заявка успешно ушла модераторам — скрины пользователя считаются использованными."""
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE used_screenshots SET confirmed=TRUE WHERE user_id=$1 AND confirmed=FALSE",
            user_id,
        )


async def release_unconfirmed_screenshots(user_id: int):
    """Отправка модераторам не удалась / заявка потерялась — снимаем «столбики»,
    чтобы пользователь мог переслать те же скрины."""
    async with pool.acquire() as conn:
        await conn.execute(
            "DELETE FROM used_screenshots WHERE user_id=$1 AND confirmed=FALSE", user_id
        )


async def get_review_users_without_pending(statuses: list[str]):
    """Пользователи со статусом «на проверке», для которых нет активной заявки в очереди
    (например, бот упал между сменой статуса и созданием заявки)."""
    async with pool.acquire() as conn:
        return await conn.fetch(
            """SELECT u.user_id, u.status, u.task_text FROM users u
               WHERE u.status = ANY($1::text[])
                 AND NOT EXISTS (
                     SELECT 1 FROM moderation_queue m
                     WHERE m.user_id = u.user_id AND m.status = 'pending'
                 )""",
            statuses,
        )


async def get_pending_moderation_older_than(seconds: int):
    async with pool.acquire() as conn:
        return await conn.fetch(
            """SELECT * FROM moderation_queue
               WHERE status='pending' AND created_at < now() - ($1 || ' seconds')::interval""",
            str(seconds),
        )


# ---------------- TASK TEXTS ----------------

async def add_task_text(step: int, text: str):
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO task_texts (step, text) VALUES ($1, $2)", step, text)


async def remove_task_text(text_id: int):
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM task_texts WHERE id=$1", text_id)


async def list_task_texts(step: int):
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM task_texts WHERE step=$1 ORDER BY id", step)


async def random_task_text(step: int) -> str:
    async with pool.acquire() as conn:
        val = await conn.fetchval(
            "SELECT text FROM task_texts WHERE step=$1 ORDER BY random() LIMIT 1", step
        )
        return val or "Круто!"


# ---------------- STATS ----------------

async def get_stats():
    async with pool.acquire() as conn:
        total = await conn.fetchval("SELECT count(*) FROM users")
        by_status = await conn.fetch(
            "SELECT status, count(*) AS cnt FROM users GROUP BY status ORDER BY cnt DESC"
        )
        approved = await conn.fetchval(
            "SELECT count(*) FROM moderation_queue WHERE status='approved'"
        )
        rejected = await conn.fetchval(
            "SELECT count(*) FROM moderation_queue WHERE status='rejected'"
        )
        top = await conn.fetch(
            """SELECT user_id, username,
                      (attempts_step1 + attempts_step2) AS attempts,
                      status
               FROM users
               ORDER BY (CASE status
                   WHEN 'gift_given' THEN 6
                   WHEN 'awaiting_manager' THEN 5
                   WHEN 'step3_sponsors' THEN 4
                   WHEN 'step2_pending_review' THEN 3
                   WHEN 'step2_pending_task' THEN 2
                   ELSE 1 END) DESC
               LIMIT 10"""
        )
        new_today = await conn.fetchval(
            "SELECT count(*) FROM users WHERE created_at > now() - interval '1 day'"
        )
        new_week = await conn.fetchval(
            "SELECT count(*) FROM users WHERE created_at > now() - interval '7 days'"
        )
        by_manager = await conn.fetch(
            """SELECT u.gift_given_by AS manager_id, m.username AS manager_username,
                      count(*) AS cnt
               FROM users u
               LEFT JOIN users m ON m.user_id = u.gift_given_by
               WHERE u.status='gift_given'
               GROUP BY u.gift_given_by, m.username
               ORDER BY cnt DESC"""
        )

        counts = {row["status"]: row["cnt"] for row in by_status}

        def stage(*statuses: str) -> int:
            return sum(counts.get(s, 0) for s in statuses)

        funnel = [
            ("Зарегистрировались (/start)", total),
            ("Нажали «Начать» (бросили кубик)", stage(
                "gift_assigned", "step1_pending_task", "step1_pending_review",
                "step2_pending_task", "step2_pending_review", "step3_sponsors",
                "awaiting_manager", "gift_given", "locked",
            )),
            ("Прошли шаг 1", stage(
                "step2_pending_task", "step2_pending_review", "step3_sponsors",
                "awaiting_manager", "gift_given",
            )),
            ("Прошли шаг 2", stage(
                "step3_sponsors", "awaiting_manager", "gift_given",
            )),
            ("Прошли спонсоров (ждут менеджера)", stage(
                "awaiting_manager", "gift_given",
            )),
            ("Получили подарок", stage("gift_given")),
        ]
        return {
            "total": total,
            "by_status": by_status,
            "approved": approved,
            "rejected": rejected,
            "top": top,
            "new_today": new_today,
            "new_week": new_week,
            "by_manager": by_manager,
            "funnel": funnel,
        }


async def all_user_ids(filter_status: str | None = None):
    async with pool.acquire() as conn:
        if filter_status:
            rows = await conn.fetch("SELECT user_id FROM users WHERE status=$1", filter_status)
        else:
            rows = await conn.fetch("SELECT user_id FROM users")
        return [r["user_id"] for r in rows]
