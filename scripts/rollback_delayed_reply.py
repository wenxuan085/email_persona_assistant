#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
延时回复系统回滚脚本
用于回滚延时回复系统到传统队列系统
"""

import os
import sys
import json
import sqlite3
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.append(str(project_root))

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class DelayedReplyRollback:
    """延时回复系统回滚器"""
    
    def __init__(self, config_dir: str = "config", data_dir: str = "data"):
        """
        初始化回滚器
        
        Args:
            config_dir: 配置文件目录
            data_dir: 数据目录
        """
        self.project_root = Path(__file__).parent.parent
        self.config_dir = Path(config_dir)
        self.data_dir = Path(data_dir)
        
        # 确保目录存在
        self.config_dir.mkdir(exist_ok=True)
        self.data_dir.mkdir(exist_ok=True)
        
        logger.info(f"回滚器初始化完成，配置目录: {self.config_dir}，数据目录: {self.data_dir}")
    
    def analyze_current_state(self) -> Dict[str, Any]:
        """分析当前系统状态"""
        logger.info("分析当前系统状态...")
        
        analysis = {
            "timestamp": datetime.now().isoformat(),
            "delayed_reply_system": {
                "database_exists": False,
                "task_count": 0,
                "tasks_by_status": {},
                "pending_tasks": 0,
                "scheduled_tasks": 0
            },
            "legacy_queues": {
                "exists": False,
                "queue_count": 0,
                "queues": []
            },
            "config_files": {
                "delayed_reply_config_exists": False,
                "service_config_has_delayed_reply": False
            },
            "backups": {
                "available": False,
                "backup_count": 0,
                "latest_backup": None
            }
        }
        
        try:
            # 检查延时回复系统数据库
            delayed_reply_db = self.data_dir / "delayed_reply_system.db"
            if delayed_reply_db.exists():
                analysis["delayed_reply_system"]["database_exists"] = True
                
                try:
                    conn = sqlite3.connect(delayed_reply_db)
                    cursor = conn.cursor()
                    
                    # 统计任务
                    cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks")
                    task_count = cursor.fetchone()[0]
                    analysis["delayed_reply_system"]["task_count"] = task_count
                    
                    # 按状态统计
                    cursor.execute("SELECT status, COUNT(*) FROM delayed_reply_tasks GROUP BY status")
                    for status, count in cursor.fetchall():
                        analysis["delayed_reply_system"]["tasks_by_status"][status] = count
                    
                    # 待处理任务
                    cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks WHERE status = 'pending'")
                    analysis["delayed_reply_system"]["pending_tasks"] = cursor.fetchone()[0]
                    
                    # 已调度任务
                    cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks WHERE status = 'scheduled'")
                    analysis["delayed_reply_system"]["scheduled_tasks"] = cursor.fetchone()[0]
                    
                    conn.close()
                    
                except Exception as e:
                    logger.error(f"分析延时回复数据库失败: {e}")
            
            # 检查传统队列
            queue_dbs = list(self.data_dir.glob("*_queue.db"))
            if queue_dbs:
                analysis["legacy_queues"]["exists"] = True
                analysis["legacy_queues"]["queue_count"] = len(queue_dbs)
                
                for db_file in queue_dbs:
                    queue_info = {
                        "name": db_file.stem.replace("_queue", ""),
                        "size": 0,
                        "path": str(db_file)
                    }
                    
                    try:
                        conn = sqlite3.connect(db_file)
                        cursor = conn.cursor()
                        
                        cursor.execute("SELECT COUNT(*) FROM queue_items")
                        queue_info["size"] = cursor.fetchone()[0]
                        
                        conn.close()
                        
                    except Exception as e:
                        logger.error(f"分析队列数据库 {db_file} 失败: {e}")
                    
                    analysis["legacy_queues"]["queues"].append(queue_info)
            
            # 检查配置文件
            delayed_reply_config = self.config_dir / "delayed_reply_config.json"
            analysis["config_files"]["delayed_reply_config_exists"] = delayed_reply_config.exists()
            
            service_config = self.config_dir / "service_config.json"
            if service_config.exists():
                try:
                    with open(service_config, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                    
                    analysis["config_files"]["service_config_has_delayed_reply"] = "delayed_reply" in config
                    
                except Exception as e:
                    logger.error(f"读取服务配置失败: {e}")
            
            # 检查备份
            backups_dir = self.data_dir / "backups"
            if backups_dir.exists():
                backup_dirs = list(backups_dir.glob("delayed_reply_backup_*"))
                if backup_dirs:
                    analysis["backups"]["available"] = True
                    analysis["backups"]["backup_count"] = len(backup_dirs)
                    
                    # 按时间排序，获取最新的备份
                    backup_dirs.sort(reverse=True)
                    analysis["backups"]["latest_backup"] = backup_dirs[0].name
            
            logger.info("系统状态分析完成")
            
        except Exception as e:
            logger.error(f"分析系统状态失败: {e}")
        
        return analysis
    
    def rollback_to_legacy_queue(self, backup_timestamp: str = None, dry_run: bool = True) -> Dict[str, Any]:
        """回滚到传统队列系统"""
        logger.info(f"开始回滚到传统队列系统 (dry_run={dry_run})...")
        
        rollback_report = {
            "timestamp": datetime.now().isoformat(),
            "dry_run": dry_run,
            "backup_used": backup_timestamp,
            "tasks_rolled_back": 0,
            "tasks_failed": 0,
            "queues_created": [],
            "configs_updated": [],
            "errors": []
        }
        
        try:
            # 1. 查找备份
            backups_dir = self.data_dir / "backups"
            
            if not backups_dir.exists():
                logger.error("❌ 备份目录不存在")
                rollback_report["errors"].append("备份目录不存在")
                return rollback_report
            
            if backup_timestamp:
                backup_dir = backups_dir / f"delayed_reply_backup_{backup_timestamp}"
            else:
                # 查找最新的备份
                backup_dirs = list(backups_dir.glob("delayed_reply_backup_*"))
                if not backup_dirs:
                    logger.error("❌ 未找到备份文件")
                    rollback_report["errors"].append("未找到备份文件")
                    return rollback_report
                
                backup_dirs.sort(reverse=True)
                backup_dir = backup_dirs[0]
            
            if not backup_dir.exists():
                logger.error(f"❌ 备份目录不存在: {backup_dir}")
                rollback_report["errors"].append(f"备份目录不存在: {backup_dir}")
                return rollback_report
            
            logger.info(f"使用备份: {backup_dir.name}")
            rollback_report["backup_used"] = backup_dir.name
            
            if not dry_run:
                # 2. 恢复数据库文件
                for db_file in backup_dir.glob("*.db"):
                    if db_file.is_file():
                        target_file = self.data_dir / db_file.name
                        import shutil
                        shutil.copy2(db_file, target_file)
                        logger.info(f"  恢复数据库: {db_file.name}")
                
                # 3. 恢复配置文件
                config_backup_dir = backup_dir / "config"
                if config_backup_dir.exists():
                    for config_file in config_backup_dir.glob("*.json"):
                        if config_file.is_file():
                            target_file = self.config_dir / config_file.name
                            shutil.copy2(config_file, target_file)
                            logger.info(f"  恢复配置文件: {config_file.name}")
                            rollback_report["configs_updated"].append(config_file.name)
            
            # 4. 迁移延时回复任务回队列（如果需要）
            delayed_reply_db = self.data_dir / "delayed_reply_system.db"
            if delayed_reply_db.exists() and not dry_run:
                try:
                    tasks_migrated = self._migrate_tasks_to_queues()
                    rollback_report["tasks_rolled_back"] = tasks_migrated["success"]
                    rollback_report["tasks_failed"] = tasks_migrated["failed"]
                    
                    for queue_info in tasks_migrated["queues"]:
                        rollback_report["queues_created"].append(queue_info)
                    
                except Exception as e:
                    logger.error(f"迁移任务回队列失败: {e}")
                    rollback_report["errors"].append(f"迁移任务回队列失败: {str(e)}")
            
            # 5. 清理延时回复系统文件
            if not dry_run:
                self._cleanup_delayed_reply_system()
            
            logger.info(f"回滚完成: {rollback_report['tasks_rolled_back']} 个任务已回滚")
            
        except Exception as e:
            logger.error(f"回滚过程中发生错误: {e}")
            rollback_report["errors"].append(f"回滚过程失败: {str(e)}")
        
        # 保存回滚报告
        self._save_rollback_report(rollback_report)
        
        return rollback_report
    
    def _migrate_tasks_to_queues(self) -> Dict[str, Any]:
        """将延时回复任务迁移回传统队列"""
        logger.info("迁移延时回复任务回传统队列...")
        
        migration_result = {
            "success": 0,
            "failed": 0,
            "queues": []
        }
        
        try:
            delayed_reply_db = self.data_dir / "delayed_reply_system.db"
            if not delayed_reply_db.exists():
                logger.warning("延时回复数据库不存在，无需迁移")
                return migration_result
            
            conn = sqlite3.connect(delayed_reply_db)
            cursor = conn.cursor()
            
            # 获取待处理的延时回复任务
            cursor.execute("""
                SELECT task_id, email_id, sender_email, subject, body, 
                       received_time, priority, scheduled_time, created_at
                FROM delayed_reply_tasks 
                WHERE status IN ('pending', 'scheduled')
                ORDER BY priority ASC, scheduled_time ASC
            """)
            
            tasks = cursor.fetchall()
            
            # 按发件人分组任务
            tasks_by_sender = {}
            for task in tasks:
                task_id, email_id, sender_email, subject, body, received_time, priority, scheduled_time, created_at = task
                
                if sender_email not in tasks_by_sender:
                    tasks_by_sender[sender_email] = []
                
                tasks_by_sender[sender_email].append({
                    "task_id": task_id,
                    "email_id": email_id,
                    "subject": subject,
                    "body": body,
                    "received_time": received_time,
                    "priority": priority,
                    "scheduled_time": scheduled_time,
                    "created_at": created_at
                })
            
            # 为每个发件人创建队列
            for sender_email, sender_tasks in tasks_by_sender.items():
                # 创建队列数据库文件名
                queue_name = f"{sender_email.replace('@', '_').replace('.', '_')}_queue"
                queue_db = self.data_dir / f"{queue_name}.db"
                
                try:
                    # 创建队列数据库
                    queue_conn = sqlite3.connect(queue_db)
                    queue_cursor = queue_conn.cursor()
                    
                    # 创建队列表（如果不存在）
                    queue_cursor.execute("""
                        CREATE TABLE IF NOT EXISTS queue_items (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            email_id TEXT,
                            sender_email TEXT NOT NULL,
                            subject TEXT,
                            body TEXT,
                            received_time TEXT,
                            priority INTEGER DEFAULT 2,
                            status TEXT DEFAULT 'pending',
                            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                            updated_at TEXT,
                            processed_at TEXT,
                            error_message TEXT
                        )
                    """)
                    
                    # 迁移任务
                    migrated_count = 0
                    for task in sender_tasks:
                        try:
                            # 插入到队列
                            queue_cursor.execute("""
                                INSERT INTO queue_items 
                                (email_id, sender_email, subject, body, received_time, priority, created_at)
                                VALUES (?, ?, ?, ?, ?, ?, ?)
                            """, (
                                task["email_id"],
                                sender_email,
                                task["subject"],
                                task["body"],
                                task["received_time"],
                                task["priority"],
                                task["created_at"]
                            ))
                            
                            migrated_count += 1
                            
                        except Exception as e:
                            logger.error(f"迁移任务 {task['task_id']} 失败: {e}")
                            migration_result["failed"] += 1
                    
                    queue_conn.commit()
                    queue_conn.close()
                    
                    migration_result["success"] += migrated_count
                    
                    migration_result["queues"].append({
                        "queue": queue_name,
                        "sender": sender_email,
                        "tasks_migrated": migrated_count
                    })
                    
                    logger.info(f"  队列 {queue_name}: {migrated_count} 个任务已迁移")
                    
                except Exception as e:
                    logger.error(f"创建队列 {queue_name} 失败: {e}")
                    migration_result["failed"] += len(sender_tasks)
            
            conn.close()
            
        except Exception as e:
            logger.error(f"迁移任务回队列失败: {e}")
            migration_result["failed"] = len(tasks) if 'tasks' in locals() else 0
        
        return migration_result
    
    def _cleanup_delayed_reply_system(self):
        """清理延时回复系统文件"""
        logger.info("清理延时回复系统文件...")
        
        try:
            # 删除延时回复数据库
            delayed_reply_db = self.data_dir / "delayed_reply_system.db"
            if delayed_reply_db.exists():
                delayed_reply_db.unlink()
                logger.info("  删除延时回复数据库")
            
            # 删除延时回复配置文件
            delayed_reply_config = self.config_dir / "delayed_reply_config.json"
            if delayed_reply_config.exists():
                delayed_reply_config.unlink()
                logger.info("  删除延时回复配置文件")
            
            # 从服务配置中移除延时回复配置
            service_config = self.config_dir / "service_config.json"
            if service_config.exists():
                try:
                    with open(service_config, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                    
                    if "delayed_reply" in config:
                        del config["delayed_reply"]
                        
                        with open(service_config, 'w', encoding='utf-8') as f:
                            json.dump(config, f, indent=2, ensure_ascii=False)
                        
                        logger.info("  从服务配置中移除延时回复配置")
                        
                except Exception as e:
                    logger.error(f"  更新服务配置失败: {e}")
            
            # 删除监控数据
            metrics_dir = self.data_dir / "delayed_reply_metrics"
            if metrics_dir.exists():
                import shutil
                shutil.rmtree(metrics_dir)
                logger.info("  删除监控数据目录")
            
            logger.info("✅ 延时回复系统文件清理完成")
            
        except Exception as e:
            logger.error(f"❌ 清理延时回复系统文件失败: {e}")
    
    def _save_rollback_report(self, report: Dict[str, Any]):
        """保存回滚报告"""
        report_dir = self.data_dir / "rollback_reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        
        report_file = report_dir / f"delayed_reply_rollback_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        try:
            with open(report_file, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            
            logger.info(f"回滚报告已保存: {report_file}")
            
        except Exception as e:
            logger.error(f"保存回滚报告失败: {e}")
    
    def verify_rollback(self) -> Dict[str, Any]:
        """验证回滚结果"""
        logger.info("验证回滚结果...")
        
        verification = {
            "timestamp": datetime.now().isoformat(),
            "delayed_reply_system_exists": False,
            "legacy_queues_exist": False,
            "queue_count": 0,
            "total_queue_items": 0,
            "config_clean": False,
            "issues": [],
            "status": "unknown"
        }
        
        try:
            # 检查延时回复系统是否还存在
            delayed_reply_db = self.data_dir / "delayed_reply_system.db"
            verification["delayed_reply_system_exists"] = delayed_reply_db.exists()
            
            # 检查传统队列
            queue_dbs = list(self.data_dir.glob("*_queue.db"))
            if queue_dbs:
                verification["legacy_queues_exist"] = True
                verification["queue_count"] = len(queue_dbs)
                
                # 统计队列项总数
                total_items = 0
                for db_file in queue_dbs:
                    try:
                        conn = sqlite3.connect(db_file)
                        cursor = conn.cursor()
                        
                        cursor.execute("SELECT COUNT(*) FROM queue_items")
                        total_items += cursor.fetchone()[0]
                        
                        conn.close()
                        
                    except Exception as e:
                        logger.error(f"统计队列 {db_file} 失败: {e}")
                
                verification["total_queue_items"] = total_items
            
            # 检查配置文件
            delayed_reply_config = self.config_dir / "delayed_reply_config.json"
            service_config = self.config_dir / "service_config.json"
            
            config_clean = True
            
            # 检查延时回复配置文件是否已删除
            if delayed_reply_config.exists():
                config_clean = False
                verification["issues"].append("延时回复配置文件仍然存在")
            
            # 检查服务配置中是否还有延时回复配置
            if service_config.exists():
                try:
                    with open(service_config, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                    
                    if "delayed_reply" in config:
                        config_clean = False
                        verification["issues"].append("服务配置中仍然包含延时回复配置")
                        
                except Exception as e:
                    logger.error(f"读取服务配置失败: {e}")
                    verification["issues"].append(f"读取服务配置失败: {str(e)}")
            
            verification["config_clean"] = config_clean
            
            # 确定状态
            if (not verification["delayed_reply_system_exists"] and
                verification["legacy_queues_exist"] and
                verification["config_clean"]):
                verification["status"] = "success"
            elif verification["delayed_reply_system_exists"]:
                verification["status"] = "partial"
            else:
                verification["status"] = "failed"
            
            logger.info(f"验证完成: 状态: {verification['status']}")
            
        except Exception as e:
            logger.error(f"验证回滚结果失败: {e}")
            verification["issues"].append(f"验证过程失败: {str(e)}")
        
        return verification


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="延时回复系统回滚工具")
    parser.add_argument("--config-dir", default="config", help="配置文件目录")
    parser.add_argument("--data-dir", default="data", help="数据目录")
    parser.add_argument("--analyze", action="store_true", help="分析当前系统状态")
    parser.add_argument("--rollback", action="store_true", help="执行回滚")
    parser.add_argument("--backup-timestamp", help="指定备份时间戳进行回滚")
    parser.add_argument("--dry-run", action="store_true", help="模拟回滚（不实际执行）")
    parser.add_argument("--verify", action="store_true", help="验证回滚结果")
    
    args = parser.parse_args()
    
    rollback = DelayedReplyRollback(args.config_dir, args.data_dir)
    
    if args.analyze:
        analysis = rollback.analyze_current_state()
        print(json.dumps(analysis, indent=2, ensure_ascii=False))
    
    if args.rollback:
        report = rollback.rollback_to_legacy_queue(args.backup_timestamp, args.dry_run)
        print(json.dumps(report, indent=2, ensure_ascii=False))
    
    if args.verify:
        verification = rollback.verify_rollback()
        print(json.dumps(verification, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()