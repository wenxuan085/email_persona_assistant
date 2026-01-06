#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库迁移器
负责处理数据库表结构的版本迁移
"""

import sqlite3
import logging
import os
from typing import List, Optional, Dict
from datetime import datetime

logger = logging.getLogger(__name__)


class DatabaseMigrator:
    """数据库迁移器"""
    
    @staticmethod
    def migrate_reply_queue(db_path: str) -> bool:
        """
        迁移reply_queue表，添加延时回复相关字段
        
        Args:
            db_path: 数据库文件路径
            
        Returns:
            是否迁移成功
        """
        if not os.path.exists(db_path):
            logger.warning(f"数据库文件不存在: {db_path}")
            return False
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            # 检查表结构
            cursor.execute("PRAGMA table_info(reply_queue)")
            columns = [col[1] for col in cursor.fetchall()]
            
            # 添加缺失的列
            new_columns = [
                ("reply_strategy", "TEXT DEFAULT 'ai_scheduled'"),
                ("urgency_score", "REAL DEFAULT 0.0"),
                ("sender_importance", "INTEGER DEFAULT 1"),
                ("reassessment_count", "INTEGER DEFAULT 0"),
                ("last_reassessment_time", "DATETIME"),
                ("next_check_time", "DATETIME"),
                ("temp_reply_count", "INTEGER DEFAULT 0"),
                ("context_json", "TEXT"),
                ("decision_factors_json", "TEXT")
            ]
            
            for col_name, col_type in new_columns:
                if col_name not in columns:
                    cursor.execute(f"ALTER TABLE reply_queue ADD COLUMN {col_name} {col_type}")
                    logger.info(f"已添加列: {col_name}")
            
            # 创建复合索引（如果不存在）
            cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='idx_reply_queue_composite'")
            if not cursor.fetchone():
                cursor.execute('''
                    CREATE INDEX idx_reply_queue_composite 
                    ON reply_queue(status, scheduled_reply_time, urgency_score)
                ''')
                logger.info("已创建复合索引: idx_reply_queue_composite")
            
            conn.commit()
            logger.info(f"数据库迁移完成: {db_path}")
            return True
            
        except Exception as e:
            logger.error(f"数据库迁移失败: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    @staticmethod
    def create_reply_strategy_log_table(db_path: str) -> bool:
        """
        创建回复策略日志表
        
        Args:
            db_path: 数据库文件路径
            
        Returns:
            是否创建成功
        """
        if not os.path.exists(db_path):
            logger.warning(f"数据库文件不存在: {db_path}")
            return False
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            # 创建回复策略日志表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS reply_strategy_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    queue_id INTEGER NOT NULL,
                    strategy_type TEXT NOT NULL,  -- 'initial', 'reassessment', 'promotion', 'interruption'
                    decision_time DATETIME NOT NULL,
                    scheduled_time DATETIME NOT NULL,
                    original_scheduled_time DATETIME,
                    urgency_score REAL,
                    priority INTEGER,
                    factors_json TEXT,
                    ai_response TEXT,
                    triggered_by TEXT,  -- 'new_email', 'timeout', 'manual'
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (queue_id) REFERENCES reply_queue(id) ON DELETE CASCADE
                )
            ''')
            
            # 创建索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_reply_strategy_log_queue 
                ON reply_strategy_log(queue_id, decision_time)
            ''')
            
            conn.commit()
            logger.info("回复策略日志表创建完成")
            return True
            
        except Exception as e:
            logger.error(f"创建回复策略日志表失败: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    @staticmethod
    def create_sender_importance_table(db_path: str) -> bool:
        """
        创建发件人重要性表（可选）
        
        Args:
            db_path: 数据库文件路径
            
        Returns:
            是否创建成功
        """
        if not os.path.exists(db_path):
            logger.warning(f"数据库文件不存在: {db_path}")
            return False
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            # 创建发件人重要性表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sender_importance (
                    sender_email TEXT PRIMARY KEY,
                    importance_level INTEGER DEFAULT 3,
                    category TEXT,  -- 'friend', 'family', 'work', 'service'
                    last_interaction DATETIME,
                    interaction_count INTEGER DEFAULT 1,
                    auto_learned BOOLEAN DEFAULT TRUE,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_sender_importance_email
                ON sender_importance(sender_email)
            ''')
            
            conn.commit()
            logger.info("发件人重要性表创建完成")
            return True
            
        except Exception as e:
            logger.error(f"创建发件人重要性表失败: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    @staticmethod
    def create_task_metadata_table(db_path: str) -> bool:
        """
        创建任务元数据表
        
        Args:
            db_path: 数据库文件路径
            
        Returns:
            是否创建成功
        """
        if not os.path.exists(db_path):
            logger.warning(f"数据库文件不存在: {db_path}")
            return False
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            # 创建任务元数据表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS task_metadata (
                    task_id TEXT PRIMARY KEY,
                    task_type TEXT NOT NULL,
                    queue_id INTEGER,
                    email_id TEXT,
                    sender_email TEXT,
                    account_id TEXT NOT NULL,
                    priority INTEGER NOT NULL,
                    scheduled_time DATETIME,
                    max_retries INTEGER DEFAULT 3,
                    retry_count INTEGER DEFAULT 0,
                    last_attempt DATETIME,
                    next_retry DATETIME,
                    status TEXT NOT NULL,
                    error_message TEXT,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL
                )
            ''')
            
            # 创建索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_task_metadata_status
                ON task_metadata(status, scheduled_time)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_task_metadata_account
                ON task_metadata(account_id, status)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_task_metadata_scheduled
                ON task_metadata(scheduled_time)
            ''')
            
            conn.commit()
            logger.info("任务元数据表创建完成")
            return True
            
        except Exception as e:
            logger.error(f"创建任务元数据表失败: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    @staticmethod
    def migrate_all_databases(config_dir: str) -> Dict[str, List[str]]:
        """
        迁移所有数据库文件
        
        Args:
            config_dir: 配置文件目录
            
        Returns:
            迁移结果字典
        """
        results = {
            "success": [],
            "failed": [],
            "skipped": []
        }
        
        data_dir = os.path.join(config_dir, "../data")
        if not os.path.exists(data_dir):
            logger.warning(f"数据目录不存在: {data_dir}")
            return results
        
        # 查找所有数据库文件
        db_files = []
        for file in os.listdir(data_dir):
            if file.endswith(".db"):
                db_files.append(os.path.join(data_dir, file))
        
        if not db_files:
            logger.info("未找到数据库文件")
            return results
        
        for db_file in db_files:
            try:
                logger.info(f"开始迁移数据库: {db_file}")
                
                # 迁移reply_queue表
                if not DatabaseMigrator.migrate_reply_queue(db_file):
                    results["failed"].append(f"{db_file}: reply_queue迁移失败")
                    continue
                
                # 创建回复策略日志表
                if not DatabaseMigrator.create_reply_strategy_log_table(db_file):
                    results["failed"].append(f"{db_file}: 回复策略日志表创建失败")
                    continue
                
                # 创建发件人重要性表（可选）
                DatabaseMigrator.create_sender_importance_table(db_file)
                
                # 创建任务元数据表
                if not DatabaseMigrator.create_task_metadata_table(db_file):
                    results["failed"].append(f"{db_file}: 任务元数据表创建失败")
                    continue
                
                results["success"].append(db_file)
                logger.info(f"数据库迁移成功: {db_file}")
                
            except Exception as e:
                error_msg = f"{db_file}: {str(e)}"
                results["failed"].append(error_msg)
                logger.error(f"数据库迁移失败: {error_msg}")
        
        return results
    
    @staticmethod
    def get_database_version(db_path: str) -> Optional[str]:
        """
        获取数据库版本信息
        
        Args:
            db_path: 数据库文件路径
            
        Returns:
            版本号或None
        """
        if not os.path.exists(db_path):
            return None
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            # 检查是否有版本表
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='database_version'")
            if cursor.fetchone():
                cursor.execute("SELECT version FROM database_version ORDER BY created_at DESC LIMIT 1")
                row = cursor.fetchone()
                if row:
                    return row[0]
            
            # 检查reply_queue表结构来判断版本
            cursor.execute("PRAGMA table_info(reply_queue)")
            columns = [col[1] for col in cursor.fetchall()]
            
            # 检查是否有task_metadata表
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='task_metadata'")
            has_task_metadata = cursor.fetchone() is not None
            
            # 如果有延时回复相关字段，则是新版本
            new_columns = ["reply_strategy", "urgency_score", "sender_importance"]
            has_new_columns = any(col in columns for col in new_columns)
            
            if has_task_metadata:
                return "3.0"  # 包含任务元数据表的版本
            elif has_new_columns:
                return "2.0"  # 包含延时回复字段的版本
            else:
                return "1.0"  # 基础版本
                
        except Exception as e:
            logger.error(f"获取数据库版本失败: {e}")
            return None
        finally:
            conn.close()


if __name__ == "__main__":
    # 测试代码
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # 设置日志
    logging.basicConfig(level=logging.INFO)
    
    # 测试数据库迁移
    config_dir = "../../config"
    results = DatabaseMigrator.migrate_all_databases(config_dir)
    
    print("数据库迁移结果:")
    print(f"成功: {len(results['success'])}")
    print(f"失败: {len(results['failed'])}")
    print(f"跳过: {len(results['skipped'])}")
    
    if results["success"]:
        print("\n成功迁移的数据库:")
        for db in results["success"]:
            print(f"  - {db}")
    
    if results["failed"]:
        print("\n迁移失败的数据库:")
        for error in results["failed"]:
            print(f"  - {error}")