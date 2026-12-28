import asyncio
import logging
from html import escape
from logging.handlers import RotatingFileHandler

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ErrorEvent

import config
import db
import logic
from scheduler import scheduler
from handlers import user as user_handlers
from handlers import moderation as moderation_handlers
from handlers import admin as admin_handlers
from handlers import manager as manager_handlers

LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
# В консоль — только предупреждения и ошибки, чтобы не засорять терминал.
# Подробные INFO-логи пишутся в bot.log с ротацией (5 МБ × 3 файла).
_root = logging.getLogger()
_root.setLevel(logging.INFO)
_console = logging.StreamHandler()
_console.setLevel(logging.WARNING)
_console.setFormatter(logging.Formatter(LOG_FORMAT))
_root.addHandler(_console)
try:
    _file_handler = RotatingFileHandler("bot.log", maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
    _file_handler.setLevel(logging.INFO)
    _file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    _root.addHandler(_file_handler)
except OSError:
    pass
# самые шумные логгеры библиотек — в файл, но не в консоль
for _noisy in ("aiogram.event", "aiohttp.access"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)
log = logging.getLogger(__name__)


_bot: Bot | None = None


async def on_error(event: ErrorEvent):
    """Глобальный обработчик ошибок: логирует исключение и уведомляет админов,
    чтобы апдейт не «проваливался» молча."""
    log.error("Необработанная ошибка при обработке апдейта", exc_info=event.exception)
    bot = getattr(event.update, "bot", None) or _bot
    if bot is None:
        return True
    text = f"⚠️ Ошибка в боте: <b>{escape(type(event.exception).__name__)}</b>\n{escape(str(event.exception))[:3500]}"
    for admin_id in config.ADMIN_IDS:
        await logic.send_message_safe(bot, admin_id, text, parse_mode="HTML")
    return True


async def notify_admins_startup(bot: Bot):
    for admin_id in config.ADMIN_IDS:
        await logic.send_message_safe(bot, admin_id, "✅ Бот запущен и готов к работе.")


async def main():
    if config.BOT_TOKEN == "PUT_YOUR_TOKEN_HERE":
        raise RuntimeError("Задай BOT_TOKEN через переменную окружения")

    global _bot
    bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    _bot = bot
    dp = Dispatcher(storage=MemoryStorage())
    dp.errors.register(on_error)

    await db.create_pool(config.DB_DSN)
    await db.init_db()
    log.info("База данных готова")

    # Порядок важен: admin — самый специфичный (фильтр по ADMIN_IDS),
    # manager — команда /given (ADMIN_IDS или MANAGER_IDS),
    # moderation — обрабатывает mod:*, user — всё остальное (/start, фото, check_subs)
    dp.include_router(admin_handlers.router)
    dp.include_router(manager_handlers.router)
    dp.include_router(moderation_handlers.router)
    dp.include_router(user_handlers.router)

    scheduler.start()
    log.info("Планировщик запущен")

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        try:
            await logic.recover_on_startup(bot)
        except Exception:
            log.exception("Ошибка восстановления после перезапуска")
        await notify_admins_startup(bot)
        log.info("Бот запущен, начинаю polling…")
        await dp.start_polling(bot)
    finally:
        log.info("Останавливаюсь…")
        try:
            scheduler.shutdown(wait=False)
        except Exception:
            pass
        await bot.session.close()
        await db.close_pool()
        log.info("Остановлено")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        log.info("Остановлено")
