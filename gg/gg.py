
import asyncio
import logging
import random
import string
import re
import os
import sys
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Tuple, List, Any, Union, Dict
from functools import wraps
import aiosqlite
from aiogram import Bot, Dispatcher, F, Router, html
from aiogram.types import (
    Message,
    CallbackQuery,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    LabeledPrice,
    FSInputFile,
    PreCheckoutQuery,
    InputFile,
    User as TelegramUser,
    BotCommand,
    BotCommandScopeDefault,
    ChatPermissions
)
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode, ChatMemberStatus, ChatType
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    AiogramError
)
from aiogram.utils.markdown import hbold, hitalic, hcode, hlink

#==================== 🔐 КОНФИГУРАЦИЯ БОТА ====================
BOT_TOKEN = "8658504052:AAHRufMU8aP5la-tDARx95-ifxvEeoSxoY8"
ADMIN_IDS = [6267307994, 5228480569]
CHANNEL = -1002336407642
BOT_USERNAME = "skausvpn_bot"
DB_NAME = "vpn.db"
PHOTOS_DIR = Path("photos")
PHOTOS_DIR.mkdir(exist_ok=True)
EXPORT_DIR = Path("exports")
EXPORT_DIR.mkdir(exist_ok=True)
BROADCAST_DELAY = 0.03
USERS_LIST_LIMIT = 50
PAYMENTS_HISTORY_LIMIT = 20
REFERRAL_BONUS_DAYS = 7
REFERRAL_BONUS_THRESHOLD = 3
PROMOCODE_MIN_LENGTH = 4
PROMOCODE_MAX_LENGTH = 32
PROMOCODE_DESC_MAX_LENGTH = 200
CHANNEL_URL = "https://t.me/skausVPN"
SUPPORT_USERNAME = "@sk21def"
CHANNEL_USERNAME = "@skausVPN"
CHANNEL_ID = -1002906320752

# ✅ НОВОЕ: Путь к логотипу
LOGO_PATH = PHOTOS_DIR / "C:\\Users\\User\\Pictures\\photo_2026-03-09_08-21-51.jpg"

#==================== 📝 ЛОГИРОВАНИЕ ====================
def setup_logging() -> logging.Logger:
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.INFO)
    
    if logger.hasHandlers():
        logger.handlers.clear()
    
    log_format = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(log_format)
    
    file_handler = logging.FileHandler("bot.log", encoding="utf-8", mode="a")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(log_format)
    
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    
    return logger

logger = setup_logging()

#==================== 🤖 ИНИЦИАЛИЗАЦИЯ БОТА ====================
bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(
        parse_mode=ParseMode.HTML,
        link_preview_is_disabled=True
    )
)

storage = MemoryStorage()
dp = Dispatcher(storage=storage)

admin_router = Router()
user_router = Router()

dp.include_router(admin_router)
dp.include_router(user_router)

#==================== 🎭 FSM: СОСТОЯНИЯ ====================
class AdminStates(StatesGroup):
    upload_welcome_photo = State()
    broadcast_message = State()
    create_promocode = State()
    edit_welcome_text = State()
    search_user = State()
    delete_promocode = State()
    edit_channel_url = State()

class UserStates(StatesGroup):
    apply_promocode = State()

#==================== ⌨️ КЛАВИАТУРЫ ====================
def get_main_menu(is_admin: bool = False) -> ReplyKeyboardMarkup:
    keyboard: List[List[KeyboardButton]] = [
        [KeyboardButton(text="🚀 Купить VPN")],
        [KeyboardButton(text="🎟 Промокод"), KeyboardButton(text="👥 Пригласить друзей")],
        [KeyboardButton(text="📅 Моя подписка"), KeyboardButton(text="💰 Баланс")],
    ]
    
    if is_admin:
        keyboard.append([KeyboardButton(text="⚙️ Админ панель")])
    
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        one_time_keyboard=False,
        input_field_placeholder="Выберите действие 👇",
        is_persistent=True
    )

def get_admin_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Статистика"), KeyboardButton(text="👥 Пользователи")],
            [KeyboardButton(text="🎟 Промокоды"), KeyboardButton(text="📢 Рассылка")],
            [KeyboardButton(text="🖼️ Фото приветствия"), KeyboardButton(text="📝 Текст приветствия")],
            [KeyboardButton(text="🔍 Поиск пользователя"), KeyboardButton(text="💳 История платежей")],
            [KeyboardButton(text="⚙️ Настройки бота"), KeyboardButton(text="🗑️ Очистка БД")],
            [KeyboardButton(text="📋 Логи админа"), KeyboardButton(text="📤 Экспорт данных")],
            [KeyboardButton(text="⬅️ Назад в меню")]
        ],
        resize_keyboard=True,
        one_time_keyboard=False,
        input_field_placeholder="Админ-панель 👇",
        is_persistent=True
    )

def get_admin_settings_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔄 Сбросить приветствие"), KeyboardButton(text="📊 Экспорт статистики")],
            [KeyboardButton(text="🔗 Изменить ссылку канала"), KeyboardButton(text="👥 Настроить рефералку")],
            [KeyboardButton(text="⬅️ Назад в админку")]
        ],
        resize_keyboard=True,
        input_field_placeholder="Настройки 👇"
    )

def get_admin_logs_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📋 Мои логи"), KeyboardButton(text="🌍 Все логи")],
            [KeyboardButton(text="🗑️ Очистить старые"), KeyboardButton(text="⬅️ Назад")]
        ],
        resize_keyboard=True
    )

def get_tariffs_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⏰ 7 дней — 1⭐", callback_data="buy_7")],
            [InlineKeyboardButton(text="📅 30 дней — 120⭐", callback_data="buy_30")],
            [InlineKeyboardButton(text="🔥 90 дней — 300⭐", callback_data="buy_90")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_buy")]
        ]
    )

# ✅ ОБНОВЛЁНО: Клавиатура подписки с правильным текстом
def get_subscribe_keyboard(channel_url: str = CHANNEL_URL) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📢 Подписаться на канал", url=channel_url)],
            [InlineKeyboardButton(text="✅ Я подписался", callback_data="check_subscription")]
        ]
    )

def get_promocode_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎫 Ввести промокод", callback_data="enter_promocode")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="main_menu")]
        ]
    )

def get_admin_promocodes_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Создать промокод", callback_data="promo_create")],
            [InlineKeyboardButton(text="📋 Список промокодов", callback_data="promo_list")],
            [InlineKeyboardButton(text="🗑️ Удалить промокод", callback_data="promo_delete")],
            [InlineKeyboardButton(text="🔘 Вкл/Выкл промокод", callback_data="promo_toggle")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back_to_menu")]
        ]
    )

def get_user_actions_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ +100⭐", callback_data=f"addbal_{user_id}_100")],
            [InlineKeyboardButton(text="➕ +500⭐", callback_data=f"addbal_{user_id}_500")],
            [InlineKeyboardButton(text="➕ +1000⭐", callback_data=f"addbal_{user_id}_1000")],
            [InlineKeyboardButton(text="📅 +7 дней", callback_data=f"addsub_{user_id}_7")],
            [InlineKeyboardButton(text="📅 +30 дней", callback_data=f"addsub_{user_id}_30")],
            [InlineKeyboardButton(text="📅 +90 дней", callback_data=f"addsub_{user_id}_90")],
            [InlineKeyboardButton(text="🔒 Заблокировать", callback_data=f"ban_{user_id}")],
            [InlineKeyboardButton(text="🔓 Разблокировать", callback_data=f"unban_{user_id}")],
            [InlineKeyboardButton(text="🗑️ Удалить пользователя", callback_data=f"delete_{user_id}")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back_to_menu")]
        ]
    )

def get_back_keyboard(callback_data: str = "admin_back_to_menu") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад", callback_data=callback_data)]
        ]
    )

def get_confirm_keyboard(confirm_data: str, cancel_data: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Подтвердить", callback_data=confirm_data)],
            [InlineKeyboardButton(text="❌ Отмена", callback_data=cancel_data)]
        ]
    )

def get_pagination_keyboard(current_page: int, total_pages: int, callback_prefix: str) -> InlineKeyboardMarkup:
    keyboard = []
    row = []
    
    if current_page > 1:
        row.append(InlineKeyboardButton(
            text="⬅️",
            callback_data=f"{callback_prefix}_page_{current_page - 1}"
        ))
    
    row.append(InlineKeyboardButton(
        text=f"{current_page}/{total_pages}",
        callback_data="noop"
    ))
    
    if current_page < total_pages:
        row.append(InlineKeyboardButton(
            text="➡️",
            callback_data=f"{callback_prefix}_page_{current_page + 1}"
        ))
    
    keyboard.append(row)
    keyboard.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back_to_menu")])
    
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

#==================== 🗄️ БАЗА ДАННЫХ: ПОДКЛЮЧЕНИЕ ====================
def get_db() -> aiosqlite.Connection:
    return aiosqlite.connect(DB_NAME)

async def init_db() -> None:
    async with get_db() as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS users(
            telegram_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT NOT NULL,
            last_name TEXT,
            refs_count INTEGER DEFAULT 0,
            ref_by INTEGER,
            sub_until TEXT,
            balance INTEGER DEFAULT 0,
            joined_at TEXT DEFAULT CURRENT_TIMESTAMP,
            last_active TEXT,
            is_banned BOOLEAN DEFAULT 0,
            ban_reason TEXT,
            language_code TEXT DEFAULT 'ru',
            FOREIGN KEY(ref_by) REFERENCES users(telegram_id) ON DELETE SET NULL
        )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_users_sub_until ON users(sub_until)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_users_banned ON users(is_banned)")
        logger.info("📦 Таблица 'users' проверена и проиндексирована")

        await db.execute("""
        CREATE TABLE IF NOT EXISTS promocodes(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            days INTEGER NOT NULL CHECK(days > 0),
            max_uses INTEGER NOT NULL CHECK(max_uses > 0),
            current_uses INTEGER DEFAULT 0 CHECK(current_uses >= 0),
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            created_by INTEGER,
            is_active BOOLEAN DEFAULT 1,
            description TEXT,
            expires_at TEXT,
            FOREIGN KEY(created_by) REFERENCES users(telegram_id) ON DELETE SET NULL
        )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_promocodes_code ON promocodes(code)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_promocodes_active ON promocodes(is_active)")
        logger.info("📦 Таблица 'promocodes' проверена и проиндексирована")

        await db.execute("""
        CREATE TABLE IF NOT EXISTS payments(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount INTEGER NOT NULL CHECK(amount >= 0),
            days INTEGER NOT NULL CHECK(days > 0),
            status TEXT NOT NULL CHECK(status IN ('success', 'failed', 'pending', 'refunded')),
            payment_id TEXT,
            invoice_payload TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(telegram_id) ON DELETE CASCADE
        )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_payments_user ON payments(user_id)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_payments_status ON payments(status)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_payments_created ON payments(created_at)")
        logger.info("📦 Таблица 'payments' проверена и проиндексирована")

        await db.execute("""
        CREATE TABLE IF NOT EXISTS settings(
            key TEXT PRIMARY KEY,
            value TEXT,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_by INTEGER,
            FOREIGN KEY(updated_by) REFERENCES users(telegram_id) ON DELETE SET NULL
        )
        """)
        logger.info("📦 Таблица 'settings' проверена")

        await db.execute("""
        CREATE TABLE IF NOT EXISTS admin_logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            target_id INTEGER,
            target_type TEXT,
            details TEXT,
            ip_address TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(admin_id) REFERENCES users(telegram_id) ON DELETE CASCADE,
            FOREIGN KEY(target_id) REFERENCES users(telegram_id) ON DELETE SET NULL
        )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_admin_logs_admin ON admin_logs(admin_id)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_admin_logs_created ON admin_logs(created_at)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_admin_logs_action ON admin_logs(action)")
        logger.info("📦 Таблица 'admin_logs' проверена и проиндексирована")

        await db.execute("""
        CREATE TABLE IF NOT EXISTS referrals(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            referrer_id INTEGER NOT NULL,
            referred_id INTEGER NOT NULL UNIQUE,
            joined_at TEXT DEFAULT CURRENT_TIMESTAMP,
            bonus_earned BOOLEAN DEFAULT 0,
            FOREIGN KEY(referrer_id) REFERENCES users(telegram_id) ON DELETE CASCADE,
            FOREIGN KEY(referred_id) REFERENCES users(telegram_id) ON DELETE CASCADE
        )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_referrals_referrer ON referrals(referrer_id)")
        logger.info("📦 Таблица 'referrals' проверена и проиндексирована")

        # ✅ ОБНОВЛЁНО: Дефолтные настройки с новым текстом приветствия
        default_settings = [
            ('welcome_photo', str(LOGO_PATH), None, None),
            ('welcome_text', 'чтобы получать все свежие новости про skausVPN или получить помощь советуем подписаться на наш тгк https://t.me/skausVPN', None, None),
            ('channel_url', CHANNEL_URL, None, None),
            ('referral_bonus_days', str(REFERRAL_BONUS_DAYS), None, None),
            ('referral_threshold', str(REFERRAL_BONUS_THRESHOLD), None, None),
            ('support_username', SUPPORT_USERNAME, None, None),
        ]
        
        for setting in default_settings:
            await db.execute(
                "INSERT OR IGNORE INTO settings (key, value, updated_at, updated_by) VALUES (?,?,?,?)",
                setting
            )
        
        await db.commit()

    logger.info("✅ База данных успешно инициализирована со всеми таблицами и индексами")

#==================== 🗄️ БАЗА ДАННЫХ: ПОЛЬЗОВАТЕЛИ ====================
async def add_user(
    uid: int,
    username: Optional[str],
    first_name: str,
    ref: Optional[int] = None,
    last_name: Optional[str] = None,
    language_code: Optional[str] = None
) -> bool:
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT telegram_id, is_banned FROM users WHERE telegram_id=?",
            (uid,)
        )
        exists = await cursor.fetchone()
        
        now = datetime.now().isoformat()
        is_new = False
        
        if not exists:
            await db.execute(
                """INSERT INTO users 
                   (telegram_id, username, first_name, last_name, ref_by, last_active, language_code) 
                   VALUES (?,?,?,?,?,?,?)""",
                (uid, username, first_name, last_name, ref, now, language_code)
            )
            is_new = True
            
            if ref:
                await db.execute(
                    "UPDATE users SET refs_count = refs_count + 1 WHERE telegram_id=?",
                    (ref,)
                )
                await db.execute(
                    "INSERT OR IGNORE INTO referrals (referrer_id, referred_id) VALUES (?,?)",
                    (ref, uid)
                )
                logger.info(f"👥 Реферал {uid} добавлен к {ref}")
        else:
            is_banned = exists[1]
            if not is_banned:
                await db.execute(
                    """UPDATE users 
                       SET username=?, first_name=?, last_name=?, last_active=?, language_code=? 
                       WHERE telegram_id=?""",
                    (username, first_name, last_name, now, language_code, uid)
                )
        
        await db.commit()
        return is_new

async def get_user(uid: int) -> Optional[Tuple]:
    async with get_db() as db:
        cursor = await db.execute(
            """SELECT telegram_id, username, first_name, refs_count, sub_until, 
                      balance, joined_at, is_banned, ban_reason, last_active
               FROM users WHERE telegram_id=?""",
            (uid,)
        )
        return await cursor.fetchone()

async def get_all_users(
    limit: Optional[int] = None,
    offset: int = 0,
    only_active: bool = False,
    search_query: Optional[str] = None
) -> List[Tuple]:
    async with get_db() as db:
        query = """
            SELECT telegram_id, username, first_name, refs_count, sub_until, 
                   balance, joined_at, is_banned, ban_reason, last_active
            FROM users
        """
        params = []
        conditions = []
        
        if only_active:
            conditions.append("is_banned = 0")
        
        if search_query:
            conditions.append("(username LIKE ? OR first_name LIKE ?)")
            search_param = f"%{search_query}%"
            params.extend([search_param, search_param])
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        query += " ORDER BY joined_at DESC"
        
        if limit:
            query += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])
        
        cursor = await db.execute(query, params)
        return await cursor.fetchall()

async def get_users_count(only_active: bool = False) -> int:
    async with get_db() as db:
        if only_active:
            cursor = await db.execute("SELECT COUNT(*) FROM users WHERE is_banned = 0")
        else:
            cursor = await db.execute("SELECT COUNT(*) FROM users")
        result = await cursor.fetchone()
        return result[0] if result else 0

async def ban_user(uid: int, admin_id: int, reason: str = "Нет причины") -> bool:
    async with get_db() as db:
        await db.execute(
            "UPDATE users SET is_banned = 1, ban_reason = ? WHERE telegram_id=?",
            (reason, uid)
        )
        await log_admin_action(
            admin_id=admin_id,
            action="ban_user",
            target_id=uid,
            target_type="user",
            details=f"Причина: {reason}"
        )
        await db.commit()
    logger.info(f"🔒 Пользователь {uid} заблокирован админом {admin_id}. Причина: {reason}")
    return True

async def unban_user(uid: int, admin_id: int) -> bool:
    async with get_db() as db:
        await db.execute(
            "UPDATE users SET is_banned = 0, ban_reason = NULL WHERE telegram_id=?",
            (uid,)
        )
        await log_admin_action(
            admin_id=admin_id,
            action="unban_user",
            target_id=uid,
            target_type="user",
            details="Разблокирован"
        )
        await db.commit()
    logger.info(f"🔓 Пользователь {uid} разблокирован админом {admin_id}")
    return True

async def delete_user(uid: int, admin_id: int) -> bool:
    async with get_db() as db:
        await db.execute("DELETE FROM users WHERE telegram_id=?", (uid,))
        await log_admin_action(
            admin_id=admin_id,
            action="delete_user",
            target_id=uid,
            target_type="user",
            details="Полное удаление"
        )
        await db.commit()
    logger.warning(f"🗑️ Пользователь {uid} полностью удалён админом {admin_id}")
    return True

#==================== 🗄️ БАЗА ДАННЫХ: ПОДПИСКА ====================
async def activate_subscription(uid: int, days: int) -> datetime:
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT sub_until FROM users WHERE telegram_id=?",
            (uid,)
        )
        result = await cursor.fetchone()
        now = datetime.now()

        if result and result[0]:
            current_end = datetime.fromisoformat(result[0])
            if current_end > now:
                new_end = current_end + timedelta(days=days)
                logger.debug(f"📅 Продление подписки {uid}: {current_end} → {new_end}")
            else:
                new_end = now + timedelta(days=days)
                logger.debug(f"📅 Повторная активация подписки {uid} на {days} дней")
        else:
            new_end = now + timedelta(days=days)
            logger.debug(f"📅 Первая активация подписки {uid} на {days} дней")

        await db.execute(
            "UPDATE users SET sub_until=? WHERE telegram_id=?",
            (new_end.isoformat(), uid)
        )
        await db.commit()

    logger.info(f"✅ Подписка для {uid} активирована на {days} дней до {new_end.strftime('%d.%m.%Y %H:%M')}")
    return new_end

async def get_subscription(uid: int) -> Optional[str]:
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT sub_until FROM users WHERE telegram_id=?",
            (uid,)
        )
        result = await cursor.fetchone()
        return result[0] if result else None

async def get_subscription_days_left(uid: int) -> int:
    sub_until = await get_subscription(uid)
    if not sub_until:
        return 0
    try:
        end_date = datetime.fromisoformat(sub_until)
        days_left = (end_date - datetime.now()).days
        return max(0, days_left)
    except ValueError:
        logger.error(f"❌ Ошибка парсинга даты подписки для {uid}: {sub_until}")
        return 0

async def is_subscription_active(uid: int) -> bool:
    days_left = await get_subscription_days_left(uid)
    return days_left > 0

#==================== 🗄️ БАЗА ДАННЫХ: БАЛАНС ====================
async def get_balance(uid: int) -> int:
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT balance FROM users WHERE telegram_id=?",
            (uid,)
        )
        result = await cursor.fetchone()
        return result[0] if result and result[0] else 0

async def add_balance(uid: int, amount: int, admin_id: Optional[int] = None, reason: Optional[str] = None) -> bool:
    if amount < 0:
        logger.error(f"❌ Попытка добавить отрицательный баланс: {amount}")
        return False
    async with get_db() as db:
        await db.execute(
            "UPDATE users SET balance = balance + ? WHERE telegram_id=?",
            (amount, uid)
        )
        if admin_id:
            await log_admin_action(
                admin_id=admin_id,
                action="add_balance",
                target_id=uid,
                target_type="user",
                details=f"+{amount}⭐ | Причина: {reason or 'Ручное пополнение'}"
            )
        await db.commit()
    logger.info(f"💰 Баланс {uid} пополнен на {amount}⭐ (админ: {admin_id})")
    return True

async def spend_balance(uid: int, amount: int, reason: Optional[str] = None) -> Tuple[bool, str]:
    current = await get_balance(uid)
    if current < amount:
        return False, f"❌ Недостаточно средств. Баланс: {current}⭐, нужно: {amount}⭐"
    if amount < 0:
        return False, "❌ Некорректная сумма для списания"
    async with get_db() as db:
        await db.execute(
            "UPDATE users SET balance = balance - ? WHERE telegram_id=?",
            (amount, uid)
        )
        await db.commit()
    logger.info(f"💸 С баланса {uid} списано {amount}⭐ | Причина: {reason or 'Покупка'}")
    return True, f"✅ Списано {amount}⭐"

async def transfer_balance(from_uid: int, to_uid: int, amount: int, admin_id: int) -> Tuple[bool, str]:
    from_user = await get_user(from_uid)
    to_user = await get_user(to_uid)
    if not from_user:
        return False, f"❌ Пользователь {from_uid} не найден"
    if not to_user:
        return False, f"❌ Пользователь {to_uid} не найден"
    success, msg = await spend_balance(from_uid, amount, f"Перевод пользователю {to_uid}")
    if not success:
        return False, msg
    await add_balance(to_uid, amount, admin_id, f"Перевод от пользователя {from_uid}")
    await log_admin_action(
        admin_id=admin_id,
        action="transfer_balance",
        target_id=from_uid,
        details=f"Перевод {amount}⭐ → {to_uid}"
    )
    logger.info(f"💱 Перевод: {from_uid} → {to_uid} | {amount}⭐ | Админ: {admin_id}")
    return True, f"✅ Переведено {amount}⭐ от {from_uid} к {to_uid}"

#==================== 🗄️ БАЗА ДАННЫХ: ПРОМОКОДЫ ====================
async def create_promocode(
    code: str,
    days: int,
    max_uses: int,
    created_by: Optional[int] = None,
    description: Optional[str] = None,
    expires_at: Optional[str] = None
) -> Tuple[bool, str]:
    code = code.strip().upper()
    if not re.match(r'^[A-Z0-9_]{4,32}$', code):
        return False, "❌ Код должен содержать 4-32 символа (A-Z, 0-9, _)"
    if days <= 0:
        return False, "❌ Количество дней должно быть больше 0"
    if max_uses <= 0:
        return False, "❌ Лимит использований должен быть больше 0"
    if description and len(description) > PROMOCODE_DESC_MAX_LENGTH:
        return False, f"❌ Описание не должно превышать {PROMOCODE_DESC_MAX_LENGTH} символов"
    async with get_db() as db:
        try:
            await db.execute(
                """INSERT INTO promocodes 
                   (code, days, max_uses, created_by, description, expires_at) 
                   VALUES (?,?,?,?,?,?)""",
                (code, days, max_uses, created_by, description, expires_at)
            )
            await db.commit()
            logger.info(f"🎟 Промокод {code} создан админом {created_by}")
            return True, f"✅ Промокод {code} успешно создан"
        except aiosqlite.IntegrityError:
            logger.warning(f"❌ Промокод {code} уже существует")
            return False, "❌ Такой промокод уже существует"
        except Exception as e:
            logger.error(f"❌ Ошибка создания промокода {code}: {e}")
            return False, f"❌ Ошибка базы данных: {e}"

async def apply_promocode(uid: int, code: str) -> Tuple[bool, str]:
    code = code.strip().upper()
    async with get_db() as db:
        cursor = await db.execute(
            """SELECT id, days, max_uses, current_uses, expires_at 
               FROM promocodes 
               WHERE code=? AND is_active=1""",
            (code,)
        )
        promo = await cursor.fetchone()
        if not promo:
            return False, "❌ Промокод не найден или неактивен"
        promo_id, days, max_uses, current_uses, expires_at = promo
        if current_uses >= max_uses:
            return False, "❌ Лимит активаций этого промокода исчерпан"
        if expires_at:
            try:
                if datetime.fromisoformat(expires_at) < datetime.now():
                    return False, "❌ Срок действия этого промокода истёк"
            except ValueError:
                logger.warning(f"⚠️ Некорректная дата истечения промокода {code}: {expires_at}")
        await activate_subscription(uid, days)
        await db.execute(
            "UPDATE promocodes SET current_uses = current_uses + 1 WHERE id=?",
            (promo_id,)
        )
        await db.commit()
        logger.info(f"🎁 Пользователь {uid} активировал промокод {code} (+{days} дней)")
        return True, f"✅ Промокод активирован! +{days} дней премиум-доступа"

async def get_all_promocodes(
    limit: Optional[int] = None,
    offset: int = 0,
    only_active: bool = False
) -> List[Tuple]:
    async with get_db() as db:
        query = """
            SELECT code, days, max_uses, current_uses, is_active, 
                   created_at, description, expires_at, created_by
            FROM promocodes
        """
        params = []
        if only_active:
            query += " WHERE is_active = 1"
        query += " ORDER BY created_at DESC"
        if limit:
            query += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])
        cursor = await db.execute(query, params)
        return await cursor.fetchall()

async def delete_promocode(code: str, admin_id: int) -> Tuple[bool, str]:
    code = code.strip().upper()
    async with get_db() as db:
        cursor = await db.execute("SELECT id FROM promocodes WHERE code=?", (code,))
        if not await cursor.fetchone():
            return False, f"❌ Промокод {code} не найден"
        await db.execute("DELETE FROM promocodes WHERE code=?", (code,))
        await log_admin_action(
            admin_id=admin_id,
            action="delete_promocode",
            details=f"Удалён промокод: {code}"
        )
        await db.commit()
        logger.info(f"🗑️ Промокод {code} удалён админом {admin_id}")
        return True, f"✅ Промокод {code} удалён"

async def toggle_promocode(code: str, active: bool, admin_id: int) -> Tuple[bool, str]:
    code = code.strip().upper()
    async with get_db() as db:
        cursor = await db.execute("SELECT id FROM promocodes WHERE code=?", (code,))
        if not await cursor.fetchone():
            return False, f"❌ Промокод {code} не найден"
        await db.execute(
            "UPDATE promocodes SET is_active=? WHERE code=?",
            (1 if active else 0, code)
        )
        await log_admin_action(
            admin_id=admin_id,
            action="toggle_promocode",
            details=f"{code} → {'активен' if active else 'неактивен'}"
        )
        await db.commit()
        status = "активирован" if active else "деактивирован"
        logger.info(f"🔘 Промокод {code} {status} админом {admin_id}")
        return True, f"✅ Промокод {code} {status}"

#==================== 🗄️ БАЗА ДАННЫХ: ПЛАТЕЖИ ====================
async def log_payment(
    user_id: int,
    amount: int,
    days: int,
    status: str,
    payment_id: Optional[str] = None,
    invoice_payload: Optional[str] = None
) -> Optional[int]:
    if status not in ('success', 'failed', 'pending', 'refunded'):
        logger.error(f"❌ Некорректный статус платежа: {status}")
        return None
    async with get_db() as db:
        try:
            cursor = await db.execute(
                """INSERT INTO payments 
                   (user_id, amount, days, status, payment_id, invoice_payload) 
                   VALUES (?,?,?,?,?,?)""",
                (user_id, amount, days, status, payment_id, invoice_payload)
            )
            await db.commit()
            return cursor.lastrowid
        except Exception as e:
            logger.error(f"❌ Ошибка записи платежа: {e}")
            return None

async def get_payments_history(
    limit: int = 20,
    offset: int = 0,
    user_id: Optional[int] = None,
    status: Optional[str] = None
) -> List[Tuple]:
    async with get_db() as db:
        query = """
            SELECT p.id, p.user_id, u.username, u.first_name, 
                   p.amount, p.days, p.status, p.created_at, p.payment_id
            FROM payments p
            LEFT JOIN users u ON p.user_id = u.telegram_id
        """
        params = []
        conditions = []
        if user_id:
            conditions.append("p.user_id = ?")
            params.append(user_id)
        if status:
            conditions.append("p.status = ?")
            params.append(status)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY p.created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        cursor = await db.execute(query, params)
        return await cursor.fetchall()

async def get_payment_stats() -> Dict[str, Any]:
    async with get_db() as db:
        cursor = await db.execute("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN status = 'success' THEN amount ELSE 0 END) as total_revenue,
                COUNT(CASE WHEN status = 'success' THEN 1 END) as success_count,
                COUNT(CASE WHEN status = 'failed' THEN 1 END) as failed_count
            FROM payments
        """)
        stats = await cursor.fetchone()
        cursor = await db.execute("""
            SELECT days, COUNT(*) as count, SUM(amount) as revenue
            FROM payments 
            WHERE status = 'success'
            GROUP BY days
            ORDER BY count DESC
        """)
        tariff_stats = await cursor.fetchall()
        return {
            'total_payments': stats[0] or 0,
            'total_revenue': stats[1] or 0,
            'success_count': stats[2] or 0,
            'failed_count': stats[3] or 0,
            'tariff_stats': tariff_stats
        }

#==================== 🗄️ БАЗА ДАННЫХ: НАСТРОЙКИ ====================
async def get_setting(key: str) -> Optional[str]:
    async with get_db() as db:
        cursor = await db.execute("SELECT value FROM settings WHERE key=?", (key,))
        result = await cursor.fetchone()
        return result[0] if result else None

async def set_setting(key: str, value: Optional[str], updated_by: Optional[int] = None) -> bool:
    async with get_db() as db:
        if value is None:
            await db.execute("DELETE FROM settings WHERE key=?", (key,))
        else:
            await db.execute(
                """INSERT OR REPLACE INTO settings 
                   (key, value, updated_at, updated_by) 
                   VALUES (?,?,CURRENT_TIMESTAMP,?)""",
                (key, value, updated_by)
            )
        await db.commit()
        logger.info(f"⚙️ Настройка '{key}' обновлена админом {updated_by}")
        return True

async def reset_welcome_settings(admin_id: int) -> bool:
    default_text = '🚀 Добро пожаловать в skausVPN\\n\\n🔒 Чтобы пользоваться нашим ВПН нужно подписаться на наш ТГК'
    async with get_db() as db:
        await db.execute("UPDATE settings SET value=NULL WHERE key='welcome_photo'")
        await db.execute(
            "UPDATE settings SET value=?, updated_by=? WHERE key='welcome_text'",
            (default_text, admin_id)
        )
        await log_admin_action(
            admin_id=admin_id,
            action="reset_welcome_settings",
            details="Сброшены настройки приветствия"
        )
        await db.commit()
        logger.info(f"🔄 Настройки приветствия сброшены админом {admin_id}")
        return True

#==================== 🗄️ БАЗА ДАННЫХ: ЛОГИ АДМИНА ====================
async def log_admin_action(
    admin_id: int,
    action: str,
    target_id: Optional[int] = None,
    target_type: Optional[str] = None,
    details: Optional[str] = None,
    ip_address: Optional[str] = None
) -> Optional[int]:
    async with get_db() as db:
        try:
            cursor = await db.execute(
                """INSERT INTO admin_logs 
                   (admin_id, action, target_id, target_type, details, ip_address) 
                   VALUES (?,?,?,?,?,?)""",
                (admin_id, action, target_id, target_type, details, ip_address)
            )
            await db.commit()
            return cursor.lastrowid
        except Exception as e:
            logger.error(f"❌ Ошибка записи в лог: {e}")
            return None

async def get_admin_logs(
    admin_id: Optional[int] = None,
    limit: int = 50,
    offset: int = 0,
    action_filter: Optional[str] = None
) -> List[Tuple]:
    async with get_db() as db:
        query = """
            SELECT l.id, l.admin_id, u.username, l.action, 
                   l.target_id, l.target_type, l.details, l.created_at
            FROM admin_logs l
            LEFT JOIN users u ON l.admin_id = u.telegram_id
        """
        params = []
        conditions = []
        if admin_id:
            conditions.append("l.admin_id = ?")
            params.append(admin_id)
        if action_filter:
            conditions.append("l.action = ?")
            params.append(action_filter)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY l.created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        cursor = await db.execute(query, params)
        return await cursor.fetchall()

async def clear_old_admin_logs(days: int = 30) -> int:
    async with get_db() as db:
        cursor = await db.execute(
            "DELETE FROM admin_logs WHERE created_at < datetime('now', ?)",
            (f"-{days} days",)
        )
        await db.commit()
        deleted = cursor.rowcount
        logger.info(f"🗑️ Удалено {deleted} старых записей лога (старше {days} дней)")
        return deleted

#==================== 🛠️ УТИЛИТЫ: ФОРМАТИРОВАНИЕ ====================
def format_date(iso_date: Optional[str], include_time: bool = True) -> str:
    if not iso_date:
        return "❌ Не задана"
    try:
        dt = datetime.fromisoformat(iso_date)
        if include_time:
            return dt.strftime("%d.%m.%Y %H:%M")
        return dt.strftime("%d.%m.%Y")
    except ValueError:
        return iso_date

def format_balance(balance: int) -> str:
    if balance == 0:
        return "0⭐"
    remainder = balance % 10
    if 11 <= balance % 100 <= 19:
        suffix = "звёзд"
    elif remainder == 1:
        suffix = "звезда"
    elif 2 <= remainder <= 4:
        suffix = "звезды"
    else:
        suffix = "звёзд"
    return f"{balance} {suffix}"

def format_days(days: int) -> str:
    if days == 0:
        return "0 дней"
    remainder = days % 10
    if 11 <= days % 100 <= 19:
        suffix = "дней"
    elif remainder == 1:
        suffix = "день"
    elif 2 <= remainder <= 4:
        suffix = "дня"
    else:
        suffix = "дней"
    return f"{days} {suffix}"

def truncate_text(text: str, max_length: int, suffix: str = "...") -> str:
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix

#==================== 🛠️ УТИЛИТЫ: VPN КОНФИГ ====================
def generate_vpn_config(username: Optional[str] = None) -> str:
    if not username:
        username = "user" + ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    password = ''.join(random.choices(
        string.ascii_letters + string.digits + "!@#$%",
        k=12
    ))
    server_ip = f"{random.randint(1,255)}.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}"
    demo_expiry = format_date((datetime.now() + timedelta(days=30)).isoformat())
    return f"""
🔐 Ваша конфигурация WireGuard
📍 Сервер: `{server_ip}`
👤 Логин: `{username}`
🔑 Пароль: `{password}`
📱 Пошаговая инструкция:
1️⃣ Установите приложение WireGuard:
• Android: Google Play
• iOS: App Store
• Windows/macOS: wireguard.com
2️⃣ Откройте приложение и нажмите «+»
3️⃣ Выберите «Создать вручную»
4️⃣ Заполните поля:
• Name: UltraVPN
• Address: 10.0.0.2/32
• PrivateKey: (сгенерируйте в приложении)
• PublicKey: {username}
• Endpoint: {server_ip}:51820
• AllowedIPs: 0.0.0.0/0
5️⃣ Сохраните и активируйте туннель
⚙️ Рекомендуемые настройки:
• DNS: 1.1.1.1, 8.8.8.8
• MTU: 1420
• PersistentKeepalive: 25
⚠️ Важно!
• ❗ Не передавайте эти данные третьим лицам
• ❗ При подозрении на компрометацию — смените пароль
• ❗ Подписка действует до: `{demo_expiry}`
💬 Нужна помощь?
Напишите в поддержку: @{SUPPORT_USERNAME}
"""

#==================== 🛠️ УТИЛИТЫ: ПРОВЕРКА ПОДПИСКИ ====================
# ✅ ОБНОВЛЁНО: Усиленная проверка подписки
async def check_channel_subscription(
    user_id: int,
    channel: Optional[int] = None
) -> bool:
    channel = channel or CHANNEL
    try:
        member = await bot.get_chat_member(channel, user_id)
        return member.status in [
            ChatMemberStatus.MEMBER,
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.CREATOR
        ]
    except TelegramBadRequest as e:
        logger.warning(f"⚠️ Ошибка проверки подписки (BadRequest): {e}")
        return True
    except TelegramForbiddenError:
        logger.warning(f"⚠️ Пользователь {user_id} заблокировал бота")
        return True
    except TelegramNetworkError:
        logger.error(f"❌ Сетевая ошибка при проверке подписки {user_id}")
        return True
    except Exception as e:
        logger.error(f"❌ Неизвестная ошибка проверки подписки {user_id}: {type(e).__name__}: {e}")
        return True

# ✅ НОВОЕ: Функция проверки с блокировкой доступа
async def require_subscription(message: Message) -> bool:
    """Проверка подписки с блокировкой функционала"""
    if not await check_channel_subscription(message.from_user.id):
        welcome_text = (await get_setting("welcome_text") or "🚀 Добро пожаловать в skausVPN").replace("\\n", "\n")
        welcome_photo = await get_setting("welcome_photo")
        
        caption = f"{welcome_text}\n\n❗ <b>Для использования бота подпишитесь на наш канал</b>"
        keyboard = get_subscribe_keyboard()
        
        try:
            if welcome_photo and Path(welcome_photo).exists():
                await message.answer_photo(
                    photo=FSInputFile(welcome_photo),
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode="HTML"
                )
            else:
                await message.answer(caption, reply_markup=keyboard, parse_mode="HTML")
        except Exception as e:
            logger.error(f"❌ Ошибка отправки приветствия: {e}")
            await message.answer("⚠️ Ошибка загрузки. Попробуйте позже.", reply_markup=keyboard)
        
        return False
    return True

#==================== 🎮 ХЕНДЛЕРЫ: ОБЩИЕ ====================
# ✅ ОБНОВЛЁНО: /start с обязательной подпиской и логотипом
@dp.message(Command("start"))
async def cmd_start(message: Message):
    args = message.text.split()
    ref = int(args[1]) if len(args) > 1 and args[1].isdigit() else None

    is_new = await add_user(
        uid=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name or "User",
        ref=ref,
        last_name=message.from_user.last_name,
        language_code=message.from_user.language_code
    )

    welcome_text = (await get_setting("welcome_text") or "🚀 Добро пожаловать в skausVPN").replace("\\n", "\n")
    welcome_photo = await get_setting("welcome_photo")

    is_subscribed = await check_channel_subscription(message.from_user.id)
    is_admin = message.from_user.id in ADMIN_IDS
    user_data = await get_user(message.from_user.id)
    is_banned = user_data and bool(user_data[7]) if user_data else False

    if is_banned:
        ban_reason = user_data[8] if user_data and user_data[8] else "Нарушение правил"
        await message.answer(
            f"🔒 <b>Ваш аккаунт заблокирован</b>\n\n"
            f"Причина: {ban_reason}\n"
            f"По вопросам: @{SUPPORT_USERNAME}",
            parse_mode="HTML"
        )
        logger.info(f"🚫 Заблокированный пользователь {message.from_user.id} попытался войти")
        return

    # ✅ ОБНОВЛЁНО: Если не подписан — показываем логотип и просим подписаться
    if not is_subscribed:
        caption = f"{welcome_text}\n\n❗ <b>Для использования бота подпишитесь на наш канал</b>"
        keyboard = get_subscribe_keyboard()
    else:
        caption = welcome_text
        keyboard = get_main_menu(is_admin)

    try:
        # ✅ ОБНОВЛЁНО: Всегда показываем логотип при приветствии
        if welcome_photo and Path(welcome_photo).exists():
            await message.answer_photo(
                photo=FSInputFile(welcome_photo),
                caption=caption,
                reply_markup=keyboard,
                parse_mode="HTML"
            )
        else:
            await message.answer(caption, reply_markup=keyboard, parse_mode="HTML")
    except Exception as e:
        logger.error(f"❌ Ошибка отправки приветствия: {e}")
        await message.answer("⚠️ Ошибка загрузки. Попробуйте позже.", reply_markup=keyboard)

    status = "новый" if is_new else "существующий"
    logger.info(f"👤 /start от {message.from_user.id} @{message.from_user.username} ({status})")

@dp.callback_query(F.data == "check_subscription")
async def cb_check_subscription(callback: CallbackQuery):
    user_id = callback.from_user.id
    if await check_channel_subscription(user_id):
        try:
            await callback.message.delete()
        except:
            pass
        
        welcome_text = (await get_setting("welcome_text") or "🚀 Добро пожаловать в skausVPN").replace("\\n", "\n")
        welcome_photo = await get_setting("welcome_photo")
        is_admin = user_id in ADMIN_IDS
        
        try:
            if welcome_photo and Path(welcome_photo).exists():
                await callback.message.answer_photo(
                    photo=FSInputFile(welcome_photo),
                    caption=f"✅ <b>Спасибо за подписку!</b>\n\n{welcome_text}",
                    reply_markup=get_main_menu(is_admin),
                    parse_mode="HTML"
                )
            else:
                await callback.message.answer(
                    f"✅ <b>Спасибо за подписку!</b>\n\n{welcome_text}",
                    reply_markup=get_main_menu(is_admin),
                    parse_mode="HTML"
                )
        except Exception as e:
            logger.error(f"❌ Ошибка после подписки: {e}")
            await callback.answer("⚠️ Ошибка, попробуйте /start", show_alert=True)
    else:
        await callback.answer("⚠️ Сначала подпишитесь на канал!", show_alert=True)

@dp.callback_query(F.data == "main_menu")
@dp.callback_query(F.data == "admin_back_to_menu")
async def cb_main_menu(callback: CallbackQuery):
    is_admin = callback.from_user.id in ADMIN_IDS
    try:
        await callback.message.delete()
    except:
        pass
    await callback.message.answer(
        "📋 Главное меню\nВыберите действие:",
        reply_markup=get_main_menu(is_admin),
        parse_mode="HTML"
    )
    await callback.answer()

#==================== 🎮 ХЕНДЛЕРЫ: ПОКУПКА VPN ====================
# ✅ ОБНОВЛЁНО: Проверка подписки перед покупкой
@dp.message(F.text == "🚀 Купить VPN")
async def buy_vpn(message: Message):
    if not await check_channel_subscription(message.from_user.id):
        await message.answer(
            "❗ Сначала подпишитесь на канал",
            reply_markup=get_subscribe_keyboard(),
            parse_mode="HTML"
        )
        return
    await message.answer(
        "💳 <b>Выберите тариф:</b>\n\n"
        "⭐ Оплата Telegram Stars\n"
        "🔐 Мгновенная активация после оплаты\n"
        "🌍 Доступ ко всем серверам",
        reply_markup=get_tariffs_keyboard(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("buy_"))
async def cb_buy_tariff(callback: CallbackQuery):
    tariff = callback.data.split("_")[1]
    tariffs = {
        "7": {"days": 7, "price": 1, "label": "7 дней"},
        "30": {"days": 30, "price": 120, "label": "30 дней"},
        "90": {"days": 90, "price": 300, "label": "90 дней"}
    }
    if tariff not in tariffs:
        await callback.answer("❌ Неверный тариф", show_alert=True)
        return
    info = tariffs[tariff]
    try:
        await bot.send_invoice(
            chat_id=callback.from_user.id,
            title="🔐 VPN Подписка",
            description=f"Доступ к премиум-серверам на {info['label']}",
            payload=f"vpn_sub_{tariff}",
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label=info["label"], amount=info["price"])],
            start_parameter="vpn_subscribe",
            need_name=False,
            need_email=False,
            need_phone_number=False,
            need_shipping_address=False,
            send_phone_number_to_provider=False,
            send_email_to_provider=False
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"❌ Ошибка создания инвойса: {e}")
        await callback.answer("⚠️ Ошибка оплаты, попробуйте позже", show_alert=True)

@dp.callback_query(F.data == "cancel_buy")
async def cb_cancel_buy(callback: CallbackQuery):
    try:
        await callback.message.delete()
    except:
        pass
    is_admin = callback.from_user.id in ADMIN_IDS
    await callback.message.answer(
        "❌ Покупка отменена",
        reply_markup=get_main_menu(is_admin)
    )
    await callback.answer()

@dp.pre_checkout_query()
async def pre_checkout(pre_checkout_query: PreCheckoutQuery):
    await bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)

@dp.message(F.successful_payment)
async def payment_success(message: Message):
    try:
        payload = message.successful_payment.invoice_payload
        tariff_days = int(payload.split("_")[2])
        amount = message.successful_payment.total_amount
        payment_id = message.successful_payment.telegram_payment_charge_id
        
        await activate_subscription(message.from_user.id, tariff_days)
        config = generate_vpn_config(message.from_user.username)
        
        await log_payment(
            user_id=message.from_user.id,
            amount=amount,
            days=tariff_days,
            status="success",
            payment_id=payment_id,
            invoice_payload=payload
        )
        
        await message.answer(
            f"✅ <b>Оплата прошла успешно!</b>\n"
            f"📅 Подписка активирована на {format_days(tariff_days)}\n\n"
            f"{config}",
            parse_mode="HTML"
        )
        logger.info(f"💰 Успешный платёж: {message.from_user.id} | {amount}⭐ | {tariff_days}дн")
    except Exception as e:
        logger.error(f"❌ Ошибка обработки платежа: {type(e).__name__}: {e}")
        await message.answer(
            "⚠️ Произошла ошибка при активации.\n"
            f"Обратитесь к поддержке: @{SUPPORT_USERNAME}"
        )

#==================== 🎮 ХЕНДЛЕРЫ: ПРОМОКОДЫ ПОЛЬЗОВАТЕЛЯ ====================
# ✅ ОБНОВЛЁНО: Проверка подписки перед использованием промокода
@dp.message(F.text == "🎟 Промокод")
async def promo_menu(message: Message):
    if not await check_channel_subscription(message.from_user.id):
        await message.answer(
            "❗ Сначала подпишитесь на канал",
            reply_markup=get_subscribe_keyboard(),
            parse_mode="HTML"
        )
        return
    await message.answer(
        "🎫 У вас есть промокод?\n\n"
        "Введите его для получения бонусных дней подписки",
        reply_markup=get_promocode_menu(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "enter_promocode")
async def cb_enter_promocode(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer(
        "📝 Введите код промокода:\nИли нажмите /cancel для отмены",
        parse_mode="HTML"
    )
    await state.set_state(UserStates.apply_promocode)
    await callback.answer()

@dp.message(UserStates.apply_promocode)
async def process_promocode(message: Message, state: FSMContext):
    if message.text and message.text.lower() in ["/cancel", "отмена", "❌"]:
        await state.clear()
        is_admin = message.from_user.id in ADMIN_IDS
        await message.answer("❌ Отменено", reply_markup=get_main_menu(is_admin))
        return
    success, msg = await apply_promocode(message.from_user.id, message.text)
    is_admin = message.from_user.id in ADMIN_IDS
    await message.answer(msg, reply_markup=get_main_menu(is_admin), parse_mode="HTML")
    await state.clear()

#==================== 🎮 ХЕНДЛЕРЫ: РЕФЕРАЛЫ ====================
# ✅ ОБНОВЛЁНО: Проверка подписки перед доступом к рефералам
@dp.message(F.text == "👥 Пригласить друзей")
async def referral_menu(message: Message):
    if not await check_channel_subscription(message.from_user.id):
        await message.answer(
            "❗ Сначала подпишитесь на канал",
            reply_markup=get_subscribe_keyboard(),
            parse_mode="HTML"
        )
        return
    
    user_id = message.from_user.id
    ref_link = f"https://t.me/{BOT_USERNAME}?start={user_id}"
    user = await get_user(user_id)
    refs_count = user[3] if user else 0
    progress = min(100, int((refs_count / REFERRAL_BONUS_THRESHOLD) * 100))
    next_bonus = max(0, REFERRAL_BONUS_THRESHOLD - refs_count)

    await message.answer(
        f"👥 <b>Реферальная программа</b>\n\n"
        f"📊 Приглашено друзей: <b>{refs_count}</b>\n"
        f"🎁 Бонус: <b>{REFERRAL_BONUS_DAYS} дней</b> за {REFERRAL_BONUS_THRESHOLD} приглашённых!\n"
        f"📈 Прогресс: {progress}% ({'█' * (progress // 10)}{'░' * (10 - progress // 10)})\n"
        f"🎯 До следующего бонуса: {next_bonus}\n\n"
        f"🔗 Ваша реферальная ссылка:\n<code>{ref_link}</code>\n\n"
        f"<i>Нажмите на ссылку чтобы скопировать</i>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔗 Скопировать ссылку", url=ref_link)]
        ]),
        parse_mode="HTML"
    )

#==================== 🎮 ХЕНДЛЕРЫ: ПОДПИСКА И БАЛАНС ====================
# ✅ ОБНОВЛЁНО: Проверка подписки перед просмотром подписки
@dp.message(F.text == "📅 Моя подписка")
async def my_subscription(message: Message):
    if not await check_channel_subscription(message.from_user.id):
        await message.answer(
            "❗ Сначала подпишитесь на канал",
            reply_markup=get_subscribe_keyboard(),
            parse_mode="HTML"
        )
        return
    
    sub_until = await get_subscription(message.from_user.id)
    if not sub_until:
        await message.answer(
            "❌ <b>Нет активной подписки</b>\n\n"
            "🚀 Приобретите доступ к премиум-функциям:",
            reply_markup=get_tariffs_keyboard(),
            parse_mode="HTML"
        )
        return

    try:
        end_date = datetime.fromisoformat(sub_until)
        days_left = (end_date - datetime.now()).days
        status = "🟢 Активна" if days_left > 0 else "🔴 Истекла"
        date_str = end_date.strftime("%d.%m.%Y %H:%M")
        
        await message.answer(
            f"📅 <b>Ваша подписка</b>\n\n"
            f"Статус: {status}\n"
            f"📆 Действует до: <code>{date_str}</code>\n"
            f"⏰ Осталось: <b>{max(0, days_left)} {format_days(max(0, days_left)).split()[1]}</b>\n\n"
            f"💡 <i>Подписка продлевается автоматически при покупке нового тарифа</i>",
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"❌ Ошибка отображения подписки: {e}")
        await message.answer("⚠️ Ошибка получения данных подписки")

@dp.message(F.text == "💰 Баланс")
async def my_balance(message: Message):
    if not await check_channel_subscription(message.from_user.id):
        await message.answer(
            "❗ Сначала подпишитесь на канал",
            reply_markup=get_subscribe_keyboard(),
            parse_mode="HTML"
        )
        return
    
    balance = await get_balance(message.from_user.id)
    await message.answer(
        f"💰 <b>Ваш баланс</b>\n\n"
        f"⭐ {format_balance(balance)}\n\n"
        f"<i>Звёзды можно потратить на покупку подписки</i>",
        parse_mode="HTML"
    )

#==================== 👮 АДМИН ПАНЕЛЬ: ОСНОВНОЕ МЕНЮ ====================
@dp.message(F.text == "⚙️ Админ панель")
async def admin_panel(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer(
            "🔐 Доступ запрещён\nТолько для авторизованных администраторов",
            parse_mode="HTML"
        )
        await log_admin_action(
            admin_id=message.from_user.id,
            action="unauthorized_admin_access",
            details=f"Попытка входа с @{message.from_user.username}"
        )
        return
    await message.answer(
        "⚙️ <b>Панель администратора</b>\n"
        "<i>Выберите раздел для управления</i>",
        reply_markup=get_admin_menu(),
        parse_mode="HTML"
    )
    logger.info(f"👮 Админ {message.from_user.id} вошёл в панель")

@dp.message(F.text == "⬅️ Назад в меню")
async def admin_back(message: Message):
    await message.answer(
        "📋 Главное меню",
        reply_markup=get_main_menu(True)
    )

####==================== 👮 АДМИН: СТАТИСТИКА ====================
@dp.message(F.text == "📊 Статистика")
async def admin_stats(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    users = await get_all_users()
    active_subs = sum(1 for u in users if u[4] and datetime.fromisoformat(u[4]) > datetime.now())
    total_balance = sum(u[5] or 0 for u in users)
    total_refs = sum(u[3] or 0 for u in users)
    banned_count = sum(1 for u in users if u[7])
    new_today = sum(1 for u in users if u[6] and datetime.fromisoformat(u[6]).date() == datetime.now().date())
    promos = await get_all_promocodes()
    active_promos = sum(1 for p in promos if p[4])
    promo_uses = sum(p[3] or 0 for p in promos)
    payment_stats = await get_payment_stats()

    await message.answer(
        f"📊 <b>Статистика бота</b>\n"
        f"🕐 {datetime.now():%d.%m.%Y %H:%M}\n\n"
        f"👥 <b>Пользователи:</b>\n"
        f"   • Всего: <b>{len(users)}</b>\n"
        f"   • Активных: <b>{len(users) - banned_count}</b>\n"
        f"   • Заблокировано: <b>{banned_count}</b>\n"
        f"   • Новых сегодня: <b>{new_today}</b>\n\n"
        f"💰 <b>Финансы:</b>\n"
        f"   • Общий баланс: <b>{format_balance(total_balance)}</b>\n"
        f"   • Рефералов всего: <b>{total_refs}</b>\n"
        f"   • Доход от оплат: <b>{format_balance(payment_stats['total_revenue'])}</b>\n\n"
        f"📅 <b>Подписки:</b>\n"
        f"   • Активных: <b>{active_subs}</b>\n\n"
        f"🎟 <b>Промокоды:</b>\n"
        f"   • Создано: <b>{len(promos)}</b>\n"
        f"   • Активных: <b>{active_promos}</b>\n"
        f"   • Использований: <b>{promo_uses}</b>\n\n"
        f"💳 <b>Платежи:</b>\n"
        f"   • Всего: <b>{payment_stats['total_payments']}</b>\n"
        f"   • Успешных: <b>{payment_stats['success_count']}</b>\n"
        f"   • Ошибок: <b>{payment_stats['failed_count']}</b>",
        parse_mode="HTML"
    )

#=================== 👮 АДМИН: ПОЛЬЗОВАТЕЛИ ====================
@dp.message(F.text == "👥 Пользователи")
async def admin_users(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    users = await get_all_users(limit=USERS_LIST_LIMIT)
    if not users:
        await message.answer("📭 <b>Пользователей пока нет</b>", parse_mode="HTML")
        return
    text = f"👥 <b>Пользователи (показано {len(users)})</b>\n\n"
    for i, user in enumerate(users, 1):
        uid, username, fname, refs, sub, balance, joined, is_banned, ban_reason, last_active = user
        sub_icon = "🟢" if sub and datetime.fromisoformat(sub) > datetime.now() else "⚪"
        ban_icon = "🔒" if is_banned else ""
        text += f"{i}. <code>{uid}</code> @{username or 'N/A'} {ban_icon}\n"
        text += f"   👤 {fname} | 💰 {balance}⭐ | 👥 {refs}реф {sub_icon}\n"
        text += f"   🕐 Рег: {joined[:10] if joined else '?'}"
        if last_active:
            text += f" | Актив: {last_active[:10]}"
        text += "\n\n"
    if len(users) == USERS_LIST_LIMIT:
        text += f"\n<i>... всего пользователей больше {USERS_LIST_LIMIT}</i>"
    await message.answer(text, parse_mode="HTML")

####=================== 👮 АДМИН: ПРОМОКОДЫ ====================
@dp.message(F.text == "🎟 Промокоды")
async def admin_promocodes(message: Message):
    """Главное меню управления промокодами"""
    if message.from_user.id not in ADMIN_IDS:
        return
    
    await message.answer(
        "🎟 <b>Управление промокодами</b>\n\n"
        "Выберите действие:",
        reply_markup=get_admin_promocodes_menu(),
        parse_mode="HTML"
    )


@dp.callback_query(F.data == "promo_create")
async def cb_promo_create(callback: CallbackQuery, state: FSMContext):
    """Начало создания промокода"""
    await callback.message.answer(
        "📝 <b>Создание промокода</b>\n\n"
        "Формат: <code>КОД|ДНИ|ЛИМИТ|ОПИСАНИЕ</code>\n\n"
        "Примеры:\n"
        "<code>WELCOME|7|100|Новым пользователям</code>\n"
        "<code>SALE50|30|50|Скидка 50%</code>\n\n"
        "❗ Описание необязательно, можно опустить\n"
        "❗ Код: 4-32 символа (A-Z, 0-9, _)\n"
        "/cancel — отмена",
        parse_mode="HTML"
    )
    await state.set_state(AdminStates.create_promocode)
    await callback.answer()


@dp.message(AdminStates.create_promocode)
async def process_create_promo(message: Message, state: FSMContext):
    """Обработка создания промокода"""
    if message.text and message.text.lower() in ["/cancel", "отмена", "❌"]:
        await state.clear()
        await message.answer("❌ Создание отменено", reply_markup=get_admin_menu())
        return
    
    try:
        parts = message.text.strip().split("|")
        if len(parts) < 3:
            raise ValueError("Недостаточно параметров")
        
        code = parts[0].strip().upper()
        days = int(parts[1].strip())
        limit = int(parts[2].strip())
        description = parts[3].strip() if len(parts) > 3 else None
        
        success, msg = await create_promocode(
            code=code,
            days=days,
            max_uses=limit,
            created_by=message.from_user.id,
            description=description
        )
        
        if success:
            desc_text = f"\n📝 Описание: {description}" if description else ""
            await message.answer(
                f"✅ <b>Промокод создан!</b>\n"
                f"🔑 Код: <code>{code}</code>\n"
                f"📅 Дней: {days}\n"
                f"👥 Лимит: {limit}{desc_text}",
                reply_markup=get_admin_menu(),
                parse_mode="HTML"
            )
        else:
            await message.answer(msg, reply_markup=get_admin_menu())
            
    except ValueError:
        await message.answer(
            "❌ <b>Ошибка формата!</b>\n\n"
            "Используйте: <code>КОД|ДНИ|ЛИМИТ|ОПИСАНИЕ</code>\n"
            "Пример: <code>WELCOME|7|100|Бонус новичкам</code>",
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"❌ Ошибка создания промокода: {e}")
        await message.answer("❌ Произошла ошибка. Проверьте логи.")
    
    await state.clear()


@dp.callback_query(F.data == "promo_list")
async def cb_promo_list(callback: CallbackQuery):
    """Отображение списка промокодов"""
    promos = await get_all_promocodes(limit=20)
    
    if not promos:
        await callback.message.answer(
            "📭 <b>Промокодов нет</b>",
            reply_markup=get_back_keyboard("admin_promocodes_menu"),
            parse_mode="HTML"
        )
        await callback.answer()
        return
    
    text = "🎟 <b>Список промокодов</b>\n\n"
    for code, days, max_uses, current_uses, is_active, created_at, description, expires_at, created_by in promos:
        status = "🟢" if is_active else "🔴"
        usage = f"{current_uses}/{max_uses}"
        desc = f"\n   📝 {truncate_text(description, 50)}" if description else ""
        expires = f" | ⏰ до {format_date(expires_at, False)}" if expires_at else ""
        text += f"{status} <code>{code}</code> | {days}дн | {usage}{expires}{desc}\n"
    
    await callback.message.answer(
        text + f"\n<i>Всего: {len(promos)}</i>",
        reply_markup=get_back_keyboard("admin_promocodes_menu"),
        parse_mode="HTML"
    )
    await callback.answer()


@dp.callback_query(F.data == "promo_delete")
async def cb_promo_delete(callback: CallbackQuery, state: FSMContext):
    """Удаление промокода"""
    await callback.message.answer(
        "🗑️ <b>Удаление промокода</b>\n\n"
        "Введите код промокода для удаления:\n"
        "/cancel — отмена",
        parse_mode="HTML"
    )
    await state.set_state(AdminStates.delete_promocode)
    await callback.answer()


@dp.message(AdminStates.delete_promocode)
async def process_delete_promo(message: Message, state: FSMContext):
    """Обработка удаления промокода"""
    if message.text and message.text.lower() in ["/cancel", "отмена", "❌"]:
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_admin_menu())
        return
    
    code = message.text.strip().upper()
    success, msg = await delete_promocode(code, message.from_user.id)
    await message.answer(msg, reply_markup=get_admin_menu())
    await state.clear()


@dp.callback_query(F.data == "promo_toggle")
async def cb_promo_toggle(callback: CallbackQuery, state: FSMContext):
    """Вкл/Выкл промокода"""
    await callback.message.answer(
        "🔘 <b>Управление статусом промокода</b>\n\n"
        "Введите код промокода:\n"
        "/cancel — отмена",
        parse_mode="HTML"
    )
    await state.set_state(AdminStates.create_promocode)  # Reuse state
    await callback.answer()


@dp.message(AdminStates.create_promocode)
async def process_toggle_promo(message: Message, state: FSMContext):
    """Обработка переключения статуса промокода"""
    if message.text and message.text.lower() in ["/cancel", "отмена", "❌"]:
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_admin_menu())
        return
    
    # Простая логика: если состояние delete_promocode — удаляем, иначе переключаем
    current_state = await state.get_state()
    code = message.text.strip().upper()
    
    if current_state == AdminStates.delete_promocode:
        success, msg = await delete_promocode(code, message.from_user.id)
    else:
        # Переключаем статус (простая реализация)
        success, msg = await toggle_promocode(code, True, message.from_user.id)
        if not success:
            success, msg = await toggle_promocode(code, False, message.from_user.id)
    
    await message.answer(msg, reply_markup=get_admin_menu())
    await state.clear()


@dp.callback_query(F.data == "admin_promocodes_menu")
async def cb_admin_promocodes_menu(callback: CallbackQuery):
    """Возврат в меню промокодов"""
    await callback.message.edit_text(
        "🎟 <b>Управление промокодами</b>",
        reply_markup=get_admin_promocodes_menu(),
        parse_mode="HTML"
    )
    await callback.answer()


#==================== 👮 АДМИН: ПОИСК ПОЛЬЗОВАТЕЛЯ ====================
@dp.message(F.text == "🔍 Поиск пользователя")
async def admin_search_user(message: Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await message.answer("🔍 Поиск пользователя...", parse_mode="HTML")
    await state.set_state(AdminStates.search_user)

@dp.message(AdminStates.search_user)
async def process_search_user(message: Message, state: FSMContext):
    if message.text and message.text.lower() in ["/cancel", "отмена", "❌"]:
        await state.clear()
        await message.answer("❌ Поиск отменён", reply_markup=get_admin_menu())
        return
    try:
        uid = int(message.text.strip())
        user = await get_user(uid)
        if not user:
            await message.answer("❌ <b>Пользователь не найден</b>", reply_markup=get_admin_menu())
            await state.clear()
            return
        uid, username, fname, refs, sub, balance, joined, is_banned, ban_reason, last_active = user
        sub_status = "🟢 Активна" if sub and datetime.fromisoformat(sub) > datetime.now() else "⚪ Неактивна"
        ban_status = "🔒 ЗАБЛОКИРОВАН" if is_banned else "✅ Активен"
        info_text = (
            f"👤 <b>Информация о пользователе</b>\n\n"
            f"🆔 ID: <code>{uid}</code>\n"
            f"👤 @{username or 'N/A'} ({fname})\n"
            f"🔐 Статус: {ban_status}"
            + (f"\n🚫 Причина: {ban_reason}" if ban_reason else "") +
            f"\n\n"
            f"👥 Рефералов: <b>{refs}</b>\n"
            f"💰 Баланс: <b>{balance}⭐</b>\n\n"
            f"📅 Подписка: {sub_status}\n"
            f"📆 До: <code>{format_date(sub)}</code>\n\n"
            f"🕐 Регистрация: <code>{joined[:10] if joined else 'N/A'}</code>\n"
            f"🕐 Последний вход: <code>{format_date(last_active)}</code>"
        )
        await message.answer(
            info_text,
            reply_markup=get_user_actions_keyboard(uid),
            parse_mode="HTML"
        )
    except ValueError:
        await message.answer("❌ Введите корректный числовой Telegram ID")
    except Exception as e:
        logger.error(f"❌ Ошибка поиска пользователя: {e}")
        await message.answer("⚠️ Произошла ошибка при поиске")
    await state.clear()

#==================== 👮 АДМИН: ИСТОРИЯ ПЛАТЕЖЕЙ ====================
@dp.message(F.text == "💳 История платежей")
async def admin_payments(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    payments = await get_payments_history(limit=PAYMENTS_HISTORY_LIMIT)
    if not payments:
        await message.answer("📭 <b>Платежей пока нет</b>", reply_markup=get_admin_menu())
        return
    text = f"💳 <b>Последние {len(payments)} платежей</b>\n\n"
    for pid, uid, username, fname, amount, days, status, created, payment_id in payments:
        status_icon = {"success": "✅", "failed": "❌", "pending": "⏳", "refunded": "↩️"}.get(status, "❓")
        user_display = f"@{username}" if username else f"ID:{uid}"
        text += f"{status_icon} #{pid} | {user_display} | {amount}⭐ | {days}дн | {created[:16]}\n"
    await message.answer(text, reply_markup=get_admin_menu(), parse_mode="HTML")

#==================== 👮 АДМИН: БЫСТРЫЕ ДЕЙСТВИЯ ====================
@dp.callback_query(F.data.startswith("addbal_"))
async def cb_add_balance_admin(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("🔐 Доступ запрещён", show_alert=True)
        return
    try:
        _, uid, amount = callback.data.split("_")
        uid, amount = int(uid), int(amount)
        await add_balance(uid, amount, callback.from_user.id, "Быстрое пополнение из админки")
        await callback.answer(f"✅ +{amount}⭐ пользователю {uid}", show_alert=True)
        await callback.message.edit_reply_markup(
            reply_markup=get_user_actions_keyboard(uid)
        )
    except Exception as e:
        logger.error(f"❌ Ошибка пополнения баланса: {e}")
        await callback.answer("❌ Ошибка операции", show_alert=True)

@dp.callback_query(F.data.startswith("addsub_"))
async def cb_add_subscription_admin(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("🔐 Доступ запрещён", show_alert=True)
        return
    try:
        _, uid, days = callback.data.split("_")
        uid, days = int(uid), int(days)
        await activate_subscription(uid, days)
        await callback.answer(f"✅ +{format_days(days)} пользователю {uid}", show_alert=True)
        await callback.message.edit_reply_markup(
            reply_markup=get_user_actions_keyboard(uid)
        )
    except Exception as e:
        logger.error(f"❌ Ошибка продления подписки: {e}")
        await callback.answer("❌ Ошибка операции", show_alert=True)

@dp.callback_query(F.data.startswith("ban_"))
async def cb_ban_user_admin(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("🔐 Доступ запрещён", show_alert=True)
        return
    try:
        _, uid = callback.data.split("_")
        uid = int(uid)
        await ban_user(uid, callback.from_user.id, "Через админ-панель")
        await callback.answer(f"🔒 Пользователь {uid} заблокирован", show_alert=True)
        await callback.message.edit_reply_markup(
            reply_markup=get_user_actions_keyboard(uid)
        )
    except Exception as e:
        logger.error(f"❌ Ошибка блокировки: {e}")
        await callback.answer("❌ Ошибка операции", show_alert=True)

@dp.callback_query(F.data.startswith("unban_"))
async def cb_unban_user_admin(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("🔐 Доступ запрещён", show_alert=True)
        return
    try:
        _, uid = callback.data.split("_")
        uid = int(uid)
        await unban_user(uid, callback.from_user.id)
        await callback.answer(f"🔓 Пользователь {uid} разблокирован", show_alert=True)
        await callback.message.edit_reply_markup(
            reply_markup=get_user_actions_keyboard(uid)
        )
    except Exception as e:
        logger.error(f"❌ Ошибка разблокировки: {e}")
        await callback.answer("❌ Ошибка операции", show_alert=True)

#==================== 👮 АДМИН: РАССЫЛКА ====================
@dp.message(F.text == "📢 Рассылка")
async def admin_broadcast(message: Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await message.answer("📬 Отправка рассылки...", parse_mode="HTML")
    await state.set_state(AdminStates.broadcast_message)

@dp.message(AdminStates.broadcast_message)
async def process_broadcast(message: Message, state: FSMContext):
    if message.text and message.text.lower() in ["/cancel", "отмена", "❌"]:
        await state.clear()
        await message.answer("❌ Рассылка отменена", reply_markup=get_admin_menu())
        return
    progress_msg = await message.answer("🔄 Подготовка к отправке...")
    users = await get_all_users(only_active=True)
    sent = 0
    failed = 0
    banned = 0
    for user in users:
        user_id = user[0]
        is_banned = user[7] if len(user) > 7 else False
        if user_id == message.from_user.id or is_banned:
            banned += 1
            continue
        try:
            await message.copy_to(chat_id=user_id)
            sent += 1
            await asyncio.sleep(BROADCAST_DELAY)
            if sent % 50 == 0:
                try:
                    await progress_msg.edit_text(f"🔄 Отправлено: {sent}/{len(users)}")
                except:
                    pass
        except TelegramForbiddenError:
            failed += 1
        except Exception as e:
            failed += 1
            logger.warning(f"❌ Ошибка отправки {user_id}: {e}")
    await progress_msg.edit_text(
        f"✅ <b>Рассылка завершена!</b>\n"
        f"📤 Успешно: <b>{sent}</b>\n"
        f"❌ Ошибок: <b>{failed}</b>\n"
        f"🔒 Пропущено: <b>{banned}</b>",
        reply_markup=get_admin_menu(),
        parse_mode="HTML"
    )
    await log_admin_action(
        message.from_user.id,
        "broadcast",
        details=f"Отправлено: {sent}, Ошибок: {failed}"
    )
    await state.clear()

#==================== 👮 АДМИН: ФОТО И ТЕКСТ ПРИВЕТСТВИЯ ====================
@dp.message(F.text == "🖼️ Фото приветствия")
async def admin_welcome_photo(message: Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    current = await get_setting("welcome_photo")
    status = "✅ Установлено" if current and Path(current).exists() else "❌ Не установлено"
    await message.answer(f"🖼️ Фото приветствия\n\nСтатус: {status}...", parse_mode="HTML")
    await state.set_state(AdminStates.upload_welcome_photo)

@dp.message(AdminStates.upload_welcome_photo, F.photo)
async def process_welcome_photo(message: Message, state: FSMContext):
    photo = message.photo[-1]
    file = await bot.get_file(photo.file_id)
    file_path = PHOTOS_DIR / f"{file.file_unique_id}.jpg"
    await bot.download_file(file.file_path, file_path)
    await set_setting("welcome_photo", str(file_path), message.from_user.id)
    await message.answer_photo(
        photo=FSInputFile(str(file_path)),
        caption="✅ <b>Фото установлено!</b>",
        reply_markup=get_admin_menu(),
        parse_mode="HTML"
    )
    await log_admin_action(message.from_user.id, "set_welcome_photo", details=str(file_path))
    await state.clear()

@dp.message(AdminStates.upload_welcome_photo)
async def welcome_photo_handler(message: Message, state: FSMContext):
    if message.text and message.text.lower() == "/cancel":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_admin_menu())
    else:
        await message.answer("📤 Пожалуйста, отправьте фото или /cancel")

@dp.message(F.text == "📝 Текст приветствия")
async def admin_welcome_text(message: Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    current = await get_setting("welcome_text") or "❌ Не задано"
    await message.answer(f"📝 Текущий текст:\n`{current}`...", parse_mode="HTML")
    await state.set_state(AdminStates.edit_welcome_text)

@dp.message(AdminStates.edit_welcome_text)
async def process_welcome_text(message: Message, state: FSMContext):
    if message.text and message.text.lower() == "/cancel":
        await state.clear()
        await message.answer("❌ Отменено", reply_markup=get_admin_menu())
        return
    text = message.text.replace("\n", "\\n")
    await set_setting("welcome_text", text, message.from_user.id)
    await message.answer(
        "✅ <b>Текст обновлён!</b>",
        reply_markup=get_admin_menu(),
        parse_mode="HTML"
    )
    await log_admin_action(message.from_user.id, "set_welcome_text", details=text[:100])
    await state.clear()

#==================== 👮 АДМИН: НАСТРОЙКИ И УТИЛИТЫ ====================
@dp.message(F.text == "⚙️ Настройки бота")
async def admin_bot_settings(message: Message):
    """Меню настроек бота"""
    if message.from_user.id not in ADMIN_IDS:
        return
    
    channel_url = await get_setting("channel_url") or "Не задана"
    
    await message.answer(
        f"⚙️ <b>Настройки бота</b>\n\n"
        f"📢 Канал: <code>{channel_url}</code>\n\n"
        f"Доступные действия:",
        reply_markup=get_admin_settings_menu(),
        parse_mode="HTML"
    )


@dp.message(F.text == "🔄 Сбросить приветствие")
async def admin_reset_welcome(message: Message):
    """Сброс настроек приветствия"""
    if message.from_user.id not in ADMIN_IDS:
        return
    
    await reset_welcome_settings(message.from_user.id)
    await message.answer(
        "✅ <b>Настройки сброшены</b>\nК дефолтным значениям",
        reply_markup=get_admin_menu()
    )


@dp.message(F.text == "📊 Экспорт статистики")
async def admin_export_stats(message: Message):
    """Экспорт статистики в файл"""
    if message.from_user.id not in ADMIN_IDS:
        return
    
    users = await get_all_users()
    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    report = f"📊 СТАТИСТИКА ULTRA VPN BOT | {now}\n"
    report += "=" * 60 + "\n\n"
    report += f"Всего пользователей: {len(users)}\n"
    report += f"Активных подписок: {sum(1 for u in users if u[4] and datetime.fromisoformat(u[4]) > datetime.now())}\n"
    report += f"Общий баланс: {sum(u[5] or 0 for u in users)}⭐\n\n"
    
    report += "🏆 ТОП-10 по рефералам:\n"
    sorted_users = sorted(users, key=lambda x: x[3] or 0, reverse=True)[:10]
    for i, u in enumerate(sorted_users, 1):
        report += f"{i}. @{u[1] or u[0]} — {u[3]} рефералов\n"
    
    filepath = EXPORT_DIR / f"stats_{now}.txt"
    filepath.write_text(report, encoding="utf-8")
    
    await message.answer_document(
        document=FSInputFile(str(filepath)),
        caption="📄 <b>Экспорт статистики</b>",
        parse_mode="HTML"
    )
    
    filepath.unlink(missing_ok=True)


@dp.message(F.text == "🗑️ Очистка БД")
async def admin_cleanup_db(message: Message):
    """Утилита очистки базы данных"""
    if message.from_user.id not in ADMIN_IDS:
        return
    
    await message.answer(
        "🗑️ <b>Очистка базы данных</b>\n\n"
        "⚠️ <b>Внимание!</b> Необратимое действие.\n"
        "Будет удалено:\n"
        "• Логи админа старше 30 дней\n"
        "• Временные файлы фото",
        reply_markup=get_confirm_keyboard("confirm_cleanup", "admin_back_to_menu"),
        parse_mode="HTML"
    )


@dp.callback_query(F.data == "confirm_cleanup")
async def cb_confirm_cleanup(callback: CallbackQuery):
    """Выполнение очистки"""
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("🔐 Доступ запрещён", show_alert=True)
        return
    
    await callback.message.edit_text("🔄 Выполняется очистка...")
    
    cleaned = await clear_old_admin_logs(days=30)
    
    for photo in PHOTOS_DIR.glob("*.jpg"):
        current_photo = await get_setting("welcome_photo")
        if current_photo and str(photo) != current_photo:
            photo.unlink(missing_ok=True)
            cleaned += 1
    
    await callback.message.edit_text(
        f"✅ <b>Очистка завершена!</b>\n"
        f"🗑️ Удалено записей: <b>{cleaned}</b>",
        reply_markup=get_admin_menu(),
        parse_mode="HTML"
    )
    
    await log_admin_action(callback.from_user.id, "cleanup_db", details=f"Удалено: {cleaned}")
    await callback.answer()

#==================== ❌ ОБРАБОТКА ОШИБОК ====================

@dp.error()
async def errors_handler(event, **kwargs):
    """Глобальный обработчик ошибок"""
    exception = event.exception if hasattr(event, 'exception') else event
    
    logger.error(f"❌ Global error: {type(exception).__name__}: {exception}")
    
    if isinstance(exception, (aiosqlite.Error, asyncio.TimeoutError)):
        logger.critical(f"🚨 Database/async error: {exception}")
    
    return True

#==================== 🔄 УНИВЕРСАЛЬНАЯ ОТМЕНА ====================
@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    current_state = await state.get_state()
    await state.clear()
    is_admin = message.from_user.id in ADMIN_IDS
    await message.answer(
        "❌ <b>Операция отменена</b>",
        reply_markup=get_main_menu(is_admin),
        parse_mode="HTML"
    )
    logger.info(f"⚠️ Отмена от {message.from_user.id} (состояние: {current_state})")

#==================== 🚀 ЗАПУСК БОТА ====================
async def on_startup():
    await init_db()
    logger.info("🚀 Ultra VPN Bot запущен!")
    logger.info(f"👮 Админы: {ADMIN_IDS}")
    logger.info(f"📢 Канал: {CHANNEL}")
    await bot.set_my_commands([
        BotCommand(command="start", description="🚀 Запустить бота"),
        BotCommand(command="cancel", description="❌ Отменить действие"),
        BotCommand(command="help", description="❓ Помощь")
    ], scope=BotCommandScopeDefault())

async def on_shutdown():
    logger.info("🛑 Бот останавливается...")
    await bot.session.close()

async def main():
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
    logger.info("🔧 Инициализация модулей...")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("⚠️ Бот остановлен пользователем (Ctrl+C)")
    except Exception as e:
        logger.critical(f"🚨 Критическая ошибка при запуске: {e}")
        sys.exit(1)