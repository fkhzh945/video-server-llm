import os
import aiosqlite
import logging
from typing import Optional, Dict, Any

# 配置日志
logger = logging.getLogger(__name__)

# 获取数据库URL
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./video_llm.db")

# 从URL中提取数据库文件路径
db_path = DATABASE_URL.replace("sqlite:///", "")


async def init_db():
    """初始化数据库"""
    async with aiosqlite.connect(db_path) as db:
        # 创建历史记录表
        await db.execute('''
        CREATE TABLE IF NOT EXISTS conversation_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            conversation_id INTEGER,
            user_query TEXT NOT NULL,
            llm_response TEXT,
            tool_calls TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # conversation_id列已在CREATE TABLE语句中定义，无需额外添加
        
        # 创建用户表
        await db.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT,
            full_name TEXT,
            disabled BOOLEAN DEFAULT FALSE,
            hashed_password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        await db.commit()
        
        # 初始化默认用户
        await init_default_users(db)


async def save_conversation(user_id: str, user_query: str, llm_response: Optional[str] = None, tool_calls: Optional[str] = None, conversation_id: Optional[int] = None):
    """保存对话历史
    
    Args:
        user_id: 用户ID
        user_query: 用户查询内容
        llm_response: LLM响应内容
        tool_calls: 工具调用信息
        conversation_id: 会话ID，如果为None则创建新会话，否则使用现有会话ID
    
    Returns:
        int: 会话ID（conversation_id）
    """
    try:
        logger.info(f"尝试保存对话历史，用户ID: {user_id}, 会话ID: {conversation_id}, 查询长度: {len(user_query)}")
        async with aiosqlite.connect(db_path) as db:
            logger.debug(f"成功连接到数据库: {db_path}")
            
            # 如果提供了conversation_id，使用该ID创建新记录（不更新旧记录）
            if conversation_id is not None:
                # 直接插入新记录，保持相同的conversation_id
                await db.execute(
                    "INSERT INTO conversation_history (user_id, conversation_id, user_query, llm_response, tool_calls) VALUES (?, ?, ?, ?, ?)",
                    (user_id, conversation_id, user_query, llm_response, tool_calls)
                )
                logger.info(f"保存新的对话记录，用户ID: {user_id}, 会话ID: {conversation_id}")
            else:
                # 没有提供conversation_id，创建新会话
                # 首先插入记录，使用NULL作为conversation_id
                await db.execute(
                    "INSERT INTO conversation_history (user_id, user_query, llm_response, tool_calls) VALUES (?, ?, ?, ?)",
                    (user_id, user_query, llm_response, tool_calls)
                )
                
                # 获取刚插入的记录ID
                async with db.execute("SELECT last_insert_rowid()") as cursor:
                    result = await cursor.fetchone()
                    last_id = result[0] if result else None
                
                # 使用记录ID作为conversation_id更新该记录
                await db.execute(
                    "UPDATE conversation_history SET conversation_id = ? WHERE id = ?",
                    (last_id, last_id)
                )
                
                # 将新生成的ID设为conversation_id
                conversation_id = last_id
                logger.info(f"创建新会话，用户ID: {user_id}, 生成的会话ID: {conversation_id}")
            
            await db.commit()
            
            # 如果conversation_id仍为None（理论上不应该发生），获取最后插入的ID
            if conversation_id is None:
                async with db.execute("SELECT last_insert_rowid()") as cursor:
                    result = await cursor.fetchone()
                    conversation_id = result[0] if result else None
            
            return conversation_id
                
    except Exception as e:
        logger.error(f"保存对话历史失败，用户ID: {user_id}, 会话ID: {conversation_id}, 错误: {str(e)}", exc_info=True)
        raise


async def get_conversation_history(user_id: str, limit: int = 10):
    """获取对话历史列表，按会话数量限制返回
    
    Args:
        user_id: 用户ID
        limit: 返回的会话数量限制
    
    Returns:
        List[Dict]: 对话历史记录列表，每个会话只返回一条最新消息记录，包含必要字段
    """
    async with aiosqlite.connect(db_path) as db:
        try:
            logger.info(f"查询用户的对话历史列表，用户ID: {user_id}, 会话限制: {limit}")
            
            # 查询每个会话的最新一条消息，只返回必要的字段
            # 使用子查询获取每个会话的最新消息记录
            query = """
            SELECT 
                ch.id, 
                ch.conversation_id, 
                ch.user_query, 
                ch.created_at 
            FROM conversation_history ch
            WHERE ch.id IN (
                SELECT id
                FROM conversation_history
                WHERE user_id = ?
                GROUP BY conversation_id
                HAVING created_at = MAX(created_at)
                ORDER BY created_at DESC
                LIMIT ?
            )
            ORDER BY ch.created_at DESC
            """
            
            async with db.execute(query, (user_id, limit)) as cursor:
                columns = [desc[0] for desc in cursor.description]
                result = []
                async for row in cursor:
                    result.append(dict(zip(columns, row)))
                
                logger.info(f"成功获取对话历史列表，用户ID: {user_id}, 返回会话数: {len(result)}")
                return result
        except Exception as e:
            logger.error(f"获取对话历史列表失败，用户ID: {user_id}, 错误: {str(e)}", exc_info=True)
            raise

async def get_conversation_messages(user_id: str, conversation_id: int):
    """获取特定会话的所有消息记录
    
    Args:
        user_id: 用户ID
        conversation_id: 会话ID
    
    Returns:
        List[Dict]: 指定会话的所有消息记录，按时间顺序排列
    """
    async with aiosqlite.connect(db_path) as db:
        try:
            logger.info(f"查询特定会话的所有消息，用户ID: {user_id}, 会话ID: {conversation_id}")
            
            # 查询特定会话的所有消息，按创建时间升序排列
            query = """
            SELECT * 
            FROM conversation_history 
            WHERE user_id = ? AND conversation_id = ?
            ORDER BY created_at DSC
            """
            
            async with db.execute(query, (user_id, conversation_id)) as cursor:
                columns = [desc[0] for desc in cursor.description]
                result = []
                async for row in cursor:
                    result.append(dict(zip(columns, row)))
                
                logger.info(f"成功获取会话消息，用户ID: {user_id}, 会话ID: {conversation_id}, 消息数: {len(result)}")
                return result
        except Exception as e:
            logger.error(f"获取会话消息失败，用户ID: {user_id}, 会话ID: {conversation_id}, 错误: {str(e)}", exc_info=True)
            raise

async def init_default_users(db):
    """初始化默认用户"""
    # 检查是否已有用户
    async with db.execute("SELECT COUNT(*) FROM users") as cursor:
        result = await cursor.fetchone()
        if result[0] > 0:
            return
    
    # 导入密码哈希函数
    from app.services.auth_service import get_password_hash
    
    # 添加默认用户（密码都是：secret）
    # 使用当前配置的加密方案生成密码哈希
    default_users = [
        ("admin", "admin@example.com", "系统管理员", False, get_password_hash("secret")),
        ("user", "user@example.com", "普通用户", False, get_password_hash("secret"))
    ]
    
    await db.executemany(
        "INSERT INTO users (username, email, full_name, disabled, hashed_password) VALUES (?, ?, ?, ?, ?)",
        default_users
    )
    print("已使用pbkdf2_sha256方案初始化默认用户密码哈希")
    await db.commit()


async def get_user_by_username(username: str):
    """根据用户名获取用户信息"""
    async with aiosqlite.connect(db_path) as db:
        async with db.execute("SELECT * FROM users WHERE username = ?", (username,)) as cursor:
            columns = [desc[0] for desc in cursor.description]
            row = await cursor.fetchone()
            if row:
                return dict(zip(columns, row))
            return None


async def save_user(user_data: Dict[str, Any]):
    """保存用户信息"""
    async with aiosqlite.connect(db_path) as db:
        # 检查用户是否已存在
        existing_user = await get_user_by_username(user_data.get("username"))
        if existing_user:
            # 更新用户信息
            await db.execute('''
            UPDATE users SET email = ?, full_name = ?, disabled = ?, hashed_password = ?, updated_at = CURRENT_TIMESTAMP
            WHERE username = ?
            ''', (
                user_data.get("email"),
                user_data.get("full_name"),
                user_data.get("disabled", False),
                user_data.get("hashed_password"),
                user_data.get("username")
            ))
        else:
            # 创建新用户
            await db.execute('''
            INSERT INTO users (username, email, full_name, disabled, hashed_password)
            VALUES (?, ?, ?, ?, ?)
            ''', (
                user_data.get("username"),
                user_data.get("email"),
                user_data.get("full_name"),
                user_data.get("disabled", False),
                user_data.get("hashed_password")
            ))
        await db.commit()


async def get_all_users():
    """获取所有用户信息"""
    async with aiosqlite.connect(db_path) as db:
        async with db.execute("SELECT * FROM users") as cursor:
            columns = [desc[0] for desc in cursor.description]
            result = []
            async for row in cursor:
                result.append(dict(zip(columns, row)))
            return result


async def delete_conversation(conversation_id: int, user_id: str):
    """删除指定的对话历史记录"""
    async with aiosqlite.connect(db_path) as db:
        # 确保只删除用户自己的对话
        async with db.execute(
            "DELETE FROM conversation_history WHERE id = ? AND user_id = ?",
            (conversation_id, user_id)
        ) as cursor:
            await db.commit()
            return cursor.rowcount > 0  # 返回是否成功删除


async def delete_all_conversations(user_id: str):
    """删除用户的所有对话历史记录"""
    async with aiosqlite.connect(db_path) as db:
        async with db.execute(
            "DELETE FROM conversation_history WHERE user_id = ?",
            (user_id,)
        ) as cursor:
            deleted_count = cursor.rowcount
            await db.commit()
            return deleted_count


async def get_conversation_by_id(conversation_id: int, user_id: str):
    """根据会话ID获取对话历史记录列表"""
    try:
        async with aiosqlite.connect(db_path) as db:
            # 使用conversation_id而不是id来查询，并且返回所有相关记录
            async with db.execute(
                "SELECT * FROM conversation_history WHERE conversation_id = ? AND user_id = ? ORDER BY created_at ASC",
                (conversation_id, user_id)
            ) as cursor:
                columns = [desc[0] for desc in cursor.description]
                result = []
                async for row in cursor:
                    result.append(dict(zip(columns, row)))
                
                # 如果找到了记录，返回整个对话历史列表
                if result:
                    logger.info(f"成功获取会话历史，会话ID: {conversation_id}, 记录数: {len(result)}")
                    return result
                
                # 如果没有找到记录，返回None
                logger.warning(f"未找到会话历史，会话ID: {conversation_id}, 用户ID: {user_id}")
                return None
    except Exception as e:
        logger.error(f"获取会话历史失败，会话ID: {conversation_id}, 用户ID: {user_id}, 错误: {str(e)}", exc_info=True)
        raise