"""
database.py — Работа с базой данных SQLite
"""

import sqlite3
import json
import logging
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from contextlib import contextmanager
from pathlib import Path

logger = logging.getLogger(__name__)

# Путь к базе данных
DB_PATH = Path(__file__).parent / "duel_bot.db"


@contextmanager
def get_connection():
    """Контекстный менеджер для подключения к БД"""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    """Создает все таблицы и индексы"""
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # Таблица игроков с полем collection_pack
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS players (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                last_name TEXT,
                wins INTEGER DEFAULT 0,
                losses INTEGER DEFAULT 0,
                draws INTEGER DEFAULT 0,
                total_games INTEGER DEFAULT 0,
                collection_pack TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Проверяем, есть ли колонка collection_pack (для обновления существующей БД)
        cursor.execute("PRAGMA table_info(players)")
        columns = [col[1] for col in cursor.fetchall()]
        if "collection_pack" not in columns:
            cursor.execute("ALTER TABLE players ADD COLUMN collection_pack TEXT")
            logger.info("✅ Добавлена колонка collection_pack в таблицу players")
        
        # Таблица дуэлей
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS duels (
                duel_id TEXT PRIMARY KEY,
                duel_number INTEGER UNIQUE,
                player1_id INTEGER,
                player2_id INTEGER,
                winner_id INTEGER,
                player1_cards TEXT,
                player2_cards TEXT,
                player1_slots TEXT,
                player2_slots TEXT,
                score TEXT,
                chat_id INTEGER,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                finished_at TIMESTAMP,
                FOREIGN KEY (player1_id) REFERENCES players (user_id),
                FOREIGN KEY (player2_id) REFERENCES players (user_id),
                FOREIGN KEY (winner_id) REFERENCES players (user_id)
            )
        """)
        
        # Проверяем наличие колонки duel_number
        cursor.execute("PRAGMA table_info(duels)")
        columns = [col[1] for col in cursor.fetchall()]
        if "duel_number" not in columns:
            cursor.execute("ALTER TABLE duels ADD COLUMN duel_number INTEGER UNIQUE")
            logger.info("✅ Добавлена колонка duel_number в таблицу duels")
        
        # Таблица коллекции карт (каталог)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cards_catalog (
                card_id TEXT PRIMARY KEY,
                card_type TEXT,
                name TEXT,
                display_name TEXT,
                emoji TEXT,
                rarity TEXT,
                is_available BOOLEAN DEFAULT 1
            )
        """)
        
        # Таблица коллекции игрока
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS player_collection (
                user_id INTEGER,
                card_id TEXT,
                quantity INTEGER DEFAULT 1,
                obtained_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_favorite BOOLEAN DEFAULT 0,
                PRIMARY KEY (user_id, card_id),
                FOREIGN KEY (user_id) REFERENCES players (user_id),
                FOREIGN KEY (card_id) REFERENCES cards_catalog (card_id)
            )
        """)
        
        # Индексы для ускорения запросов
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_duels_player1 ON duels(player1_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_duels_player2 ON duels(player2_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_duels_winner ON duels(winner_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_duels_started ON duels(started_at)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_collection_user ON player_collection(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_collection_card ON player_collection(card_id)")
        
        conn.commit()
        logger.info("✅ База данных инициализирована")
        
        # Заполняем каталог карт если пусто
        _init_cards_catalog(cursor)


def _init_cards_catalog(cursor):
    """Заполняет каталог карт начальными данными"""
    
    cursor.execute("SELECT COUNT(*) as count FROM cards_catalog")
    count = cursor.fetchone()["count"]
    
    if count > 0:
        return
    
    cards = [
        # Камни
        {"card_id": "rock_1", "card_type": "rock", "name": "rock_design1", "display_name": "🗿 Камень 1", "emoji": "🗿", "rarity": "common"},
        {"card_id": "rock_2", "card_type": "rock", "name": "rock_design2", "display_name": "🗿 Камень 2", "emoji": "🗿", "rarity": "common"},
        {"card_id": "rock_3", "card_type": "rock", "name": "rock_design3", "display_name": "🗿 Камень 3", "emoji": "🗿", "rarity": "rare"},
        
        # Бумага
        {"card_id": "paper_1", "card_type": "paper", "name": "paper_design1", "display_name": "📄 Бумага 1", "emoji": "📄", "rarity": "common"},
        {"card_id": "paper_2", "card_type": "paper", "name": "paper_design2", "display_name": "📄 Бумага 2", "emoji": "📄", "rarity": "common"},
        {"card_id": "paper_3", "card_type": "paper", "name": "paper_design3", "display_name": "📄 Бумага 3", "emoji": "📄", "rarity": "rare"},
        
        # Ножницы
        {"card_id": "scissors_1", "card_type": "scissors", "name": "scissors_design1", "display_name": "✂️ Ножницы 1", "emoji": "✂️", "rarity": "common"},
        {"card_id": "scissors_2", "card_type": "scissors", "name": "scissors_design2", "display_name": "✂️ Ножницы 2", "emoji": "✂️", "rarity": "common"},
        {"card_id": "scissors_3", "card_type": "scissors", "name": "scissors_design3", "display_name": "✂️ Ножницы 3", "emoji": "✂️", "rarity": "rare"},
        
        # Легендарные карты
        {"card_id": "gold_rock", "card_type": "rock", "name": "gold_rock", "display_name": "🌟 Золотой Камень", "emoji": "🌟", "rarity": "legendary"},
        {"card_id": "gold_paper", "card_type": "paper", "name": "gold_paper", "display_name": "🌟 Золотая Бумага", "emoji": "🌟", "rarity": "legendary"},
        {"card_id": "gold_scissors", "card_type": "scissors", "name": "gold_scissors", "display_name": "🌟 Золотые Ножницы", "emoji": "🌟", "rarity": "legendary"},
    ]
    
    for card in cards:
        cursor.execute("""
            INSERT OR IGNORE INTO cards_catalog 
            (card_id, card_type, name, display_name, emoji, rarity)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            card["card_id"],
            card["card_type"],
            card["name"],
            card["display_name"],
            card["emoji"],
            card["rarity"]
        ))
    
    cursor.connection.commit()
    logger.info(f"✅ Каталог карт заполнен ({len(cards)} карт)")


# ==================== РАБОТА С ИГРОКАМИ ====================

def get_or_create_player(user_id: int, username: str = None, first_name: str = None, last_name: str = None) -> Dict:
    """Получает игрока из БД или создает нового."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM players WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        
        if row:
            updates = []
            params = []
            if username and row["username"] != username:
                updates.append("username = ?")
                params.append(username)
            if first_name and row["first_name"] != first_name:
                updates.append("first_name = ?")
                params.append(first_name)
            if last_name and row["last_name"] != last_name:
                updates.append("last_name = ?")
                params.append(last_name)
            
            if updates:
                updates.append("updated_at = CURRENT_TIMESTAMP")
                params.append(user_id)
                cursor.execute(
                    f"UPDATE players SET {', '.join(updates)} WHERE user_id = ?",
                    params
                )
                conn.commit()
            
            return dict(row)
        
        cursor.execute("""
            INSERT INTO players (user_id, username, first_name, last_name)
            VALUES (?, ?, ?, ?)
        """, (user_id, username, first_name, last_name))
        conn.commit()
        
        _give_starting_collection(cursor, user_id)
        
        cursor.execute("SELECT * FROM players WHERE user_id = ?", (user_id,))
        logger.info(f"✅ Создан новый игрок: {user_id}")
        return dict(cursor.fetchone())


def _give_starting_collection(cursor, user_id: int):
    """Выдает стартовую коллекцию карт новому игроку"""
    starting_cards = ["rock_1", "rock_2", "paper_1", "paper_2", "scissors_1", "scissors_2"]
    
    for card_id in starting_cards:
        cursor.execute("""
            INSERT OR IGNORE INTO player_collection (user_id, card_id, quantity)
            VALUES (?, ?, 1)
        """, (user_id, card_id))
    
    cursor.connection.commit()
    logger.info(f"🎴 Стартовая коллекция выдана игроку {user_id}")


def update_player_stats(user_id: int, result: str):
    """Обновляет статистику игрока. result: 'win', 'loss', 'draw'"""
    field_map = {'win': 'wins', 'loss': 'losses', 'draw': 'draws'}
    field = field_map.get(result)
    if not field:
        return
    
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"""
            UPDATE players 
            SET {field} = {field} + 1,
                total_games = total_games + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
        """, (user_id,))
        conn.commit()


def get_player_stats(user_id: int) -> Optional[Dict]:
    """Получает статистику игрока"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM players WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def get_top_players(limit: int = 10) -> List[Dict]:
    """Получает топ игроков по количеству побед"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM players 
            WHERE total_games > 0
            ORDER BY wins DESC, total_games ASC
            LIMIT ?
        """, (limit,))
        return [dict(row) for row in cursor.fetchall()]


def get_total_players() -> int:
    """Возвращает общее количество игроков"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM players")
        return cursor.fetchone()["count"]


def get_duel_stats() -> Dict:
    """Возвращает общую статистику дуэлей"""
    with get_connection() as conn:
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) as total FROM duels")
        total = cursor.fetchone()["total"]
        
        cursor.execute("SELECT COUNT(*) as count FROM duels WHERE winner_id = player1_id")
        p1_wins = cursor.fetchone()["count"]
        
        cursor.execute("SELECT COUNT(*) as count FROM duels WHERE winner_id = player2_id")
        p2_wins = cursor.fetchone()["count"]
        
        cursor.execute("SELECT COUNT(*) as count FROM duels WHERE winner_id IS NULL")
        draws = cursor.fetchone()["count"]
        
        return {
            "total": total,
            "player1_wins": p1_wins,
            "player2_wins": p2_wins,
            "draws": draws
        }


# ==================== РАБОТА С КОЛЛЕКЦИЕЙ ====================

def get_all_cards() -> List[Dict]:
    """Возвращает все доступные карты из каталога"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM cards_catalog 
            WHERE is_available = 1
            ORDER BY 
                CASE rarity 
                    WHEN 'common' THEN 1 
                    WHEN 'rare' THEN 2 
                    WHEN 'epic' THEN 3 
                    WHEN 'legendary' THEN 4 
                END,
                card_id
        """)
        return [dict(row) for row in cursor.fetchall()]


def get_player_collection(user_id: int) -> List[Dict]:
    """Возвращает коллекцию карт игрока"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 
                pc.*,
                cc.card_type,
                cc.display_name,
                cc.emoji,
                cc.rarity,
                cc.name
            FROM player_collection pc
            JOIN cards_catalog cc ON pc.card_id = cc.card_id
            WHERE pc.user_id = ?
            ORDER BY 
                CASE cc.rarity 
                    WHEN 'common' THEN 1 
                    WHEN 'rare' THEN 2 
                    WHEN 'epic' THEN 3 
                    WHEN 'legendary' THEN 4 
                END,
                cc.card_id
        """, (user_id,))
        return [dict(row) for row in cursor.fetchall()]


def get_card_by_id(card_id: str) -> Optional[Dict]:
    """Получает информацию о карте по ID"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM cards_catalog WHERE card_id = ?", (card_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def add_card_to_collection(user_id: int, card_id: str, quantity: int = 1) -> bool:
    """Добавляет карту в коллекцию игрока."""
    with get_connection() as conn:
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT quantity FROM player_collection WHERE user_id = ? AND card_id = ?",
            (user_id, card_id)
        )
        row = cursor.fetchone()
        
        if row:
            cursor.execute("""
                UPDATE player_collection 
                SET quantity = quantity + ?,
                    obtained_at = CURRENT_TIMESTAMP
                WHERE user_id = ? AND card_id = ?
            """, (quantity, user_id, card_id))
        else:
            cursor.execute("""
                INSERT INTO player_collection (user_id, card_id, quantity)
                VALUES (?, ?, ?)
            """, (user_id, card_id, quantity))
        
        conn.commit()
        return True


def toggle_favorite_card(user_id: int, card_id: str) -> bool:
    """Переключает статус 'избранное' для карты."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE player_collection 
            SET is_favorite = NOT is_favorite
            WHERE user_id = ? AND card_id = ?
        """, (user_id, card_id))
        conn.commit()
        return cursor.rowcount > 0


def get_collection_stats(user_id: int) -> Dict:
    """Возвращает статистику коллекции игрока"""
    with get_connection() as conn:
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT COUNT(*) as total FROM player_collection WHERE user_id = ?",
            (user_id,)
        )
        total = cursor.fetchone()["total"]
        
        cursor.execute("""
            SELECT cc.rarity, COUNT(*) as count
            FROM player_collection pc
            JOIN cards_catalog cc ON pc.card_id = cc.card_id
            WHERE pc.user_id = ?
            GROUP BY cc.rarity
        """, (user_id,))
        rarity_stats = {row["rarity"]: row["count"] for row in cursor.fetchall()}
        
        cursor.execute(
            "SELECT COUNT(*) as favorites FROM player_collection WHERE user_id = ? AND is_favorite = 1",
            (user_id,)
        )
        favorites = cursor.fetchone()["favorites"]
        
        return {
            "total": total,
            "rarity": rarity_stats,
            "favorites": favorites
        }


# ==================== КОЛЛЕКЦИЯ И СТИКЕРПАКИ ====================

def update_player_collection_pack(user_id: int, pack_name: str):
    """Обновляет имя стикерпака коллекции игрока"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE players 
            SET collection_pack = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
        """, (pack_name, user_id))
        conn.commit()
        logger.info(f"✅ Обновлен стикерпак коллекции для {user_id}: {pack_name}")


def get_player_collection_pack(user_id: int) -> Optional[str]:
    """Получает имя стикерпака коллекции игрока"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT collection_pack FROM players WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        return row["collection_pack"] if row else None


# ==================== СОХРАНЕНИЕ ДУЭЛЕЙ ====================

def save_duel(duel_id: str, player1_id: int, player2_id: int, winner_id: Optional[int],
              player1_cards: List[Dict], player2_cards: List[Dict],
              player1_slots: List[Dict], player2_slots: List[Dict],
              score: str, chat_id: int, duel_number: int):
    """Сохраняет завершенную дуэль в базу данных."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO duels (
                duel_id, duel_number, player1_id, player2_id, winner_id,
                player1_cards, player2_cards,
                player1_slots, player2_slots,
                score, chat_id, finished_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (
            duel_id,
            duel_number,
            player1_id,
            player2_id,
            winner_id,
            json.dumps(player1_cards, ensure_ascii=False),
            json.dumps(player2_cards, ensure_ascii=False),
            json.dumps(player1_slots, ensure_ascii=False),
            json.dumps(player2_slots, ensure_ascii=False),
            score,
            chat_id
        ))
        conn.commit()
        logger.info(f"✅ Дуэль #{duel_number} ({duel_id}) сохранена в БД")

def get_player_duel_history(user_id: int, limit: int = 10) -> List[Dict]:
    """Получает историю дуэлей игрока с номерами"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 
                duel_id,
                duel_number,
                player1_id,
                player2_id,
                winner_id,
                score,
                started_at,
                finished_at,
                CASE 
                    WHEN winner_id = ? THEN 'win'
                    WHEN winner_id IS NULL THEN 'draw'
                    ELSE 'loss'
                END as result
            FROM duels
            WHERE player1_id = ? OR player2_id = ?
            ORDER BY duel_number DESC
            LIMIT ?
        """, (user_id, user_id, user_id, limit))
        return [dict(row) for row in cursor.fetchall()]


def get_last_duel_number() -> int:
    """Возвращает номер последней дуэли"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT MAX(duel_number) as max FROM duels")
        row = cursor.fetchone()
        return row["max"] if row["max"] else 0

# ==================== СЧЕТЧИК ДУЭЛЕЙ ====================

def get_next_duel_number() -> int:
    """Получает следующий номер дуэли"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM duels")
        count = cursor.fetchone()["count"]
        return count + 1


def get_total_duels() -> int:
    """Возвращает общее количество дуэлей"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM duels")
        return cursor.fetchone()["count"]