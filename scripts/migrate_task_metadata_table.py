#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
任务元数据表迁移脚本
用于创建或修复 task_metadata 表，解决 "no such table: task_metadata" 错误
"""

import os
import sys
import sqlite3
import logging
from pathlib import Path

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.database_migrator import DatabaseMigrator

logger = logging.getLogger(__name__)


def setup_logging():
    """配置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def find_database_files(data_dir: str) -> list:
    """
    查找所有数据库文件
    
    Args:
        data_dir: 数据目录路径
        
    Returns:
        数据库文件路径列表
    """
    db_files = []
    
    if not os.path.exists(data_dir):
        logger.warning(f"数据目录不存在: {data_dir}")
        return db_files
    
    for file in os.listdir(data_dir):
        if file.endswith(".db"):
            db_files.append(os.path.join(data_dir, file))
    
    return db_files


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
        # 检查表是否已存在
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='task_metadata'")
        if cursor.fetchone():
            logger.info(f"任务元数据表已存在: {db_path}")
            conn.close()
            return True
        
        # 创建任务元数据表
        cursor.execute('''
            CREATE TABLE task_metadata (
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
            CREATE INDEX idx_task_metadata_status 
            ON task_metadata(status, scheduled_time)
        ''')
        cursor.execute('''
            CREATE INDEX idx_task_metadata_account 
            ON task_metadata(account_id, status)
        ''')
        cursor.execute('''
            CREATE INDEX idx_task_metadata_scheduled 
            ON task_metadata(scheduled_time)
        ''')
        
        conn.commit()
        logger.info(f"任务元数据表创建成功: {db_path}")
        return True
        
    except Exception as e:
        logger.error(f"创建任务元数据表失败: {db_path}, 错误: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()


def check_table_structure(db_path: str) -> dict:
    """
    检查表结构
    
    Args:
        db_path: 数据库文件路径
        
    Returns:
        表结构信息
    """
    if not os.path.exists(db_path):
        return {"exists": False, "error": "文件不存在"}
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # 检查表是否存在
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='task_metadata'")
        table_exists = cursor.fetchone() is not None
        
        if not table_exists:
            conn.close()
            return {"exists": False}
        
        # 获取表结构
        cursor.execute("PRAGMA table_info(task_metadata)")
        columns = cursor.fetchall()
        
        # 获取索引信息
        cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='task_metadata'")
        indexes = [row[0] for row in cursor.fetchall()]
        
        conn.close()
        
        return {
            "exists": True,
            "column_count": len(columns),
            "columns": [col[1] for col in columns],  # 列名
            "index_count": len(indexes),
            "indexes": indexes
        }
        
    except Exception as e:
        logger.error(f"检查表结构失败: {db_path}, 错误: {e}")
        return {"exists": False, "error": str(e)}


def migrate_single_database(db_path: str) -> dict:
    """
    迁移单个数据库
    
    Args:
        db_path: 数据库文件路径
        
    Returns:
        迁移结果
    """
    result = {
        "database": db_path,
        "table_exists_before": False,
        "table_exists_after": False,
        "migration_success": False,
        "error": None
    }
    
    try:
        # 检查迁移前的状态
        before_check = check_table_structure(db_path)
        result["table_exists_before"] = before_check.get("exists", False)
        
        if result["table_exists_before"]:
            logger.info(f"数据库 {db_path} 已包含任务元数据表，跳过迁移")
            result["table_exists_after"] = True
            result["migration_success"] = True
            return result
        
        # 执行迁移
        logger.info(f"开始迁移数据库: {db_path}")
        
        # 使用 DatabaseMigrator 创建表
        success = DatabaseMigrator.create_task_metadata_table(db_path)
        
        if success:
            # 检查迁移后的状态
            after_check = check_table_structure(db_path)
            result["table_exists_after"] = after_check.get("exists", False)
            result["migration_success"] = success
            
            if result["table_exists_after"]:
                logger.info(f"数据库迁移成功: {db_path}")
            else:
                logger.error(f"数据库迁移后表未创建: {db_path}")
                result["error"] = "迁移后表未创建"
        else:
            logger.error(f"数据库迁移失败: {db_path}")
            result["error"] = "迁移失败"
            
    except Exception as e:
        logger.error(f"迁移数据库时发生异常: {db_path}, 错误: {e}")
        result["error"] = str(e)
    
    return result


def migrate_all_databases(config_dir: str = "config") -> dict:
    """
    迁移所有数据库
    
    Args:
        config_dir: 配置目录路径
        
    Returns:
        迁移结果汇总
    """
    results = {
        "total": 0,
        "success": 0,
        "failed": 0,
        "skipped": 0,
        "details": []
    }
    
    # 查找数据目录
    data_dir = os.path.join(config_dir, "../data")
    if not os.path.exists(data_dir):
        # 尝试其他可能的位置
        data_dir = "data"
        if not os.path.exists(data_dir):
            logger.error(f"数据目录不存在: {data_dir}")
            return results
    
    # 查找数据库文件
    db_files = find_database_files(data_dir)
    results["total"] = len(db_files)
    
    if not db_files:
        logger.info("未找到数据库文件")
        return results
    
    logger.info(f"找到 {len(db_files)} 个数据库文件")
    
    for db_file in db_files:
        result = migrate_single_database(db_file)
        results["details"].append(result)
        
        if result["migration_success"]:
            if result["table_exists_before"]:
                results["skipped"] += 1
            else:
                results["success"] += 1
        else:
            results["failed"] += 1
    
    return results


def print_results(results: dict):
    """打印迁移结果"""
    print("\n" + "="*60)
    print("任务元数据表迁移结果")
    print("="*60)
    print(f"总计数据库: {results['total']}")
    print(f"成功迁移: {results['success']}")
    print(f"迁移失败: {results['failed']}")
    print(f"跳过（已存在）: {results['skipped']}")
    
    if results["failed"] > 0:
        print("\n失败的数据库:")
        for detail in results["details"]:
            if not detail["migration_success"]:
                print(f"  - {detail['database']}: {detail.get('error', '未知错误')}")
    
    if results["success"] > 0:
        print("\n成功迁移的数据库:")
        for detail in results["details"]:
            if detail["migration_success"] and not detail["table_exists_before"]:
                print(f"  - {detail['database']}")
    
    print("="*60)


def main():
    """主函数"""
    setup_logging()
    
    print("开始迁移任务元数据表...")
    
    # 获取配置目录
    config_dir = "config"
    if len(sys.argv) > 1:
        config_dir = sys.argv[1]
    
    logger.info(f"使用配置目录: {config_dir}")
    
    # 执行迁移
    results = migrate_all_databases(config_dir)
    
    # 打印结果
    print_results(results)
    
    # 返回退出码
    if results["failed"] > 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()