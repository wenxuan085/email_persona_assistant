#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
延时回复系统部署脚本
用于部署和配置延时回复系统
"""

import os
import sys
import json
import shutil
import sqlite3
from pathlib import Path
from datetime import datetime
import logging

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.append(str(project_root))

from src.core.delayed_reply_scheduler import DelayedReplyScheduler
from src.core.delayed_reply_integrator import DelayedReplyIntegrator
from src.core.delayed_reply_monitor import DelayedReplyMonitor

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class DelayedReplyDeployer:
    """延时回复系统部署器"""
    
    def __init__(self, config_dir: str = "config", data_dir: str = "data"):
        """
        初始化部署器
        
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
        
        logger.info(f"部署器初始化完成，配置目录: {self.config_dir}，数据目录: {self.data_dir}")
    
    def check_prerequisites(self) -> bool:
        """检查部署前提条件"""
        logger.info("检查部署前提条件...")
        
        prerequisites = {
            "config_directory_exists": self.config_dir.exists(),
            "data_directory_exists": self.data_dir.exists(),
            "requirements_installed": self._check_requirements(),
            "database_writable": self._check_database_writable(),
            "config_files_exist": self._check_config_files()
        }
        
        all_met = all(prerequisites.values())
        
        logger.info("前提条件检查结果:")
        for key, value in prerequisites.items():
            status = "✅" if value else "❌"
            logger.info(f"  {status} {key}: {value}")
        
        if not all_met:
            logger.warning("部分前提条件未满足，部署可能失败")
        
        return all_met
    
    def _check_requirements(self) -> bool:
        """检查Python包依赖"""
        try:
            import apscheduler
            import psutil
            import sqlite3
            return True
        except ImportError as e:
            logger.error(f"缺少依赖包: {e}")
            return False
    
    def _check_database_writable(self) -> bool:
        """检查数据库是否可写"""
        try:
            test_db = self.data_dir / "test_writable.db"
            conn = sqlite3.connect(test_db)
            conn.execute("CREATE TABLE test (id INTEGER)")
            conn.execute("DROP TABLE test")
            conn.close()
            test_db.unlink(missing_ok=True)
            return True
        except Exception as e:
            logger.error(f"数据库不可写: {e}")
            return False
    
    def _check_config_files(self) -> bool:
        """检查必要的配置文件"""
        required_files = [
            self.config_dir / "service_config.json",
            self.config_dir / "deepseek_config.json"
        ]
        
        for file in required_files:
            if not file.exists():
                logger.warning(f"配置文件不存在: {file}")
                return False
        
        return True
    
    def deploy_system(self, backup: bool = True) -> bool:
        """部署延时回复系统"""
        logger.info("开始部署延时回复系统...")
        
        try:
            # 1. 备份现有系统（如果启用）
            if backup:
                self._backup_existing_system()
            
            # 2. 创建数据库表
            self._create_database_tables()
            
            # 3. 更新配置文件
            self._update_config_files()
            
            # 4. 测试系统组件
            test_passed = self._test_system_components()
            
            if test_passed:
                logger.info("✅ 延时回复系统部署成功")
                self._generate_deployment_report(success=True)
                return True
            else:
                logger.error("❌ 系统测试失败，部署未完成")
                self._generate_deployment_report(success=False)
                return False
                
        except Exception as e:
            logger.error(f"❌ 部署过程中发生错误: {e}")
            self._generate_deployment_report(success=False, error=str(e))
            return False
    
    def _backup_existing_system(self):
        """备份现有系统"""
        logger.info("备份现有系统...")
        
        backup_dir = self.data_dir / "backups" / f"delayed_reply_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        backup_dir.mkdir(parents=True, exist_ok=True)
        
        # 备份数据库文件
        db_files = list(self.data_dir.glob("*.db"))
        for db_file in db_files:
            if db_file.is_file():
                backup_file = backup_dir / db_file.name
                shutil.copy2(db_file, backup_file)
                logger.info(f"  备份数据库: {db_file.name}")
        
        # 备份配置文件
        config_backup_dir = backup_dir / "config"
        config_backup_dir.mkdir(exist_ok=True)
        
        config_files = list(self.config_dir.glob("*.json"))
        for config_file in config_files:
            if config_file.is_file():
                backup_file = config_backup_dir / config_file.name
                shutil.copy2(config_file, backup_file)
                logger.info(f"  备份配置文件: {config_file.name}")
        
        logger.info(f"✅ 备份完成，备份目录: {backup_dir}")
    
    def _create_database_tables(self):
        """创建数据库表"""
        logger.info("创建延时回复系统数据库表...")
        
        # 主数据库路径
        main_db = self.data_dir / "email_history.db"
        
        # 创建延时回复专用数据库
        delayed_reply_db = self.data_dir / "delayed_reply_system.db"
        
        try:
            # 连接到数据库
            conn = sqlite3.connect(delayed_reply_db)
            cursor = conn.cursor()
            
            # 创建任务表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS delayed_reply_tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT UNIQUE NOT NULL,
                    email_id TEXT,
                    sender_email TEXT NOT NULL,
                    subject TEXT,
                    body TEXT,
                    received_time TEXT,
                    scheduled_time TEXT NOT NULL,
                    priority INTEGER DEFAULT 1,
                    status TEXT DEFAULT 'pending',
                    decision_model_result TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT,
                    started_at TEXT,
                    completed_at TEXT,
                    cancelled_at TEXT,
                    rescheduled_at TEXT,
                    reply_content TEXT,
                    error_message TEXT
                )
            """)
            
            # 创建日志表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS delayed_reply_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    level TEXT NOT NULL,
                    message TEXT NOT NULL,
                    timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (task_id) REFERENCES delayed_reply_tasks (task_id) ON DELETE CASCADE
                )
            """)
            
            # 创建指标表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS delayed_reply_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    metrics_json TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # 创建告警表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS delayed_reply_alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    level TEXT NOT NULL,
                    type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    metric TEXT,
                    value REAL,
                    threshold REAL,
                    timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
                    acknowledged BOOLEAN DEFAULT FALSE
                )
            """)
            
            # 创建索引
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status ON delayed_reply_tasks(status)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_scheduled ON delayed_reply_tasks(scheduled_time)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_sender ON delayed_reply_tasks(sender_email)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_logs_task_id ON delayed_reply_logs(task_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON delayed_reply_logs(timestamp)")
            
            conn.commit()
            conn.close()
            
            logger.info(f"✅ 数据库表创建完成: {delayed_reply_db}")
            
        except Exception as e:
            logger.error(f"❌ 创建数据库表失败: {e}")
            raise
    
    def _update_config_files(self):
        """更新配置文件"""
        logger.info("更新配置文件...")
        
        # 更新服务配置文件
        service_config_path = self.config_dir / "service_config.json"
        if service_config_path.exists():
            try:
                with open(service_config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                
                # 添加延时回复配置
                if "delayed_reply" not in config:
                    config["delayed_reply"] = {
                        "enabled": True,
                        "scheduler_interval": 60,
                        "max_retries": 3,
                        "retry_delay": 300,
                        "enable_monitoring": True,
                        "monitoring_interval": 60,
                        "alert_thresholds": {
                            "pending_tasks": 100,
                            "failed_tasks_24h": 10,
                            "avg_processing_time": 300,
                            "memory_usage_mb": 500
                        }
                    }
                
                with open(service_config_path, 'w', encoding='utf-8') as f:
                    json.dump(config, f, indent=2, ensure_ascii=False)
                
                logger.info("✅ 服务配置文件已更新")
                
            except Exception as e:
                logger.error(f"❌ 更新服务配置文件失败: {e}")
        
        # 创建延时回复专用配置文件
        delayed_reply_config_path = self.config_dir / "delayed_reply_config.json"
        if not delayed_reply_config_path.exists():
            default_config = {
                "version": "1.0",
                "deployed_at": datetime.now().isoformat(),
                "database": {
                    "path": str(self.data_dir / "delayed_reply_system.db"),
                    "type": "sqlite"
                },
                "scheduler": {
                    "jobstore": "sqlite",
                    "executor": "threadpool",
                    "timezone": "Asia/Shanghai",
                    "misfire_grace_time": 300,
                    "coalesce": True,
                    "max_instances": 3
                },
                "decision_model": {
                    "enabled": True,
                    "model": "multi_factor",
                    "factors": ["content", "sender", "time", "persona_schedule"],
                    "weights": {
                        "content": 0.3,
                        "sender": 0.25,
                        "time": 0.25,
                        "persona_schedule": 0.2
                    }
                },
                "queue": {
                    "max_size": 1000,
                    "priority_levels": 3,
                    "default_priority": 2
                },
                "monitoring": {
                    "enabled": True,
                    "interval": 60,
                    "metrics_retention_days": 30,
                    "alerts_retention_days": 90
                }
            }
            
            try:
                with open(delayed_reply_config_path, 'w', encoding='utf-8') as f:
                    json.dump(default_config, f, indent=2, ensure_ascii=False)
                
                logger.info("✅ 延时回复配置文件已创建")
                
            except Exception as e:
                logger.error(f"❌ 创建延时回复配置文件失败: {e}")
    
    def _test_system_components(self) -> bool:
        """测试系统组件"""
        logger.info("测试系统组件...")
        
        tests = {
            "database_connection": False,
            "scheduler_initialization": False,
            "integrator_initialization": False,
            "monitor_initialization": False
        }
        
        try:
            # 测试数据库连接
            db_path = self.data_dir / "delayed_reply_system.db"
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = cursor.fetchall()
            conn.close()
            
            if len(tables) >= 4:  # 至少应该有4个表
                tests["database_connection"] = True
                logger.info("  ✅ 数据库连接测试通过")
            else:
                logger.warning("  ⚠️ 数据库表数量不足")
        
        except Exception as e:
            logger.error(f"  ❌ 数据库连接测试失败: {e}")
        
        try:
            # 测试调度器初始化
            scheduler = DelayedReplyScheduler(str(db_path), str(self.config_dir))
            tests["scheduler_initialization"] = True
            logger.info("  ✅ 调度器初始化测试通过")
        except Exception as e:
            logger.error(f"  ❌ 调度器初始化测试失败: {e}")
        
        try:
            # 测试集成器初始化
            integrator = DelayedReplyIntegrator(
                db_path=str(db_path),
                config_dir=str(self.config_dir),
                persona_engine=None,  # 测试时不传入实际引擎
                memory_manager=None,
                deepseek_service=None,
                outlook_service=None,
                account_id="test"
            )
            tests["integrator_initialization"] = True
            logger.info("  ✅ 集成器初始化测试通过")
        except Exception as e:
            logger.error(f"  ❌ 集成器初始化测试失败: {e}")
        
        try:
            # 测试监控器初始化
            monitor = DelayedReplyMonitor(str(db_path), str(self.config_dir))
            tests["monitor_initialization"] = True
            logger.info("  ✅ 监控器初始化测试通过")
        except Exception as e:
            logger.error(f"  ❌ 监控器初始化测试失败: {e}")
        
        # 汇总测试结果
        passed_tests = sum(tests.values())
        total_tests = len(tests)
        
        logger.info(f"测试结果: {passed_tests}/{total_tests} 通过")
        
        return passed_tests >= 3  # 至少通过3个测试
    
    def _generate_deployment_report(self, success: bool, error: str = None):
        """生成部署报告"""
        report = {
            "timestamp": datetime.now().isoformat(),
            "success": success,
            "config_dir": str(self.config_dir),
            "data_dir": str(self.data_dir),
            "error": error,
            "system_info": self._get_system_info()
        }
        
        report_file = self.data_dir / "deployment_reports" / f"delayed_reply_deployment_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        report_file.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            with open(report_file, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            
            logger.info(f"部署报告已保存: {report_file}")
            
        except Exception as e:
            logger.error(f"保存部署报告失败: {e}")
    
    def _get_system_info(self) -> dict:
        """获取系统信息"""
        import platform
        import sys
        
        return {
            "python_version": sys.version,
            "platform": platform.platform(),
            "processor": platform.processor(),
            "system": platform.system(),
            "release": platform.release()
        }
    
    def rollback_deployment(self, backup_timestamp: str = None) -> bool:
        """回滚部署"""
        logger.info("开始回滚延时回复系统部署...")
        
        try:
            backups_dir = self.data_dir / "backups"
            
            if not backups_dir.exists():
                logger.error("❌ 备份目录不存在，无法回滚")
                return False
            
            # 查找最新的备份
            if backup_timestamp:
                backup_dir = backups_dir / f"delayed_reply_backup_{backup_timestamp}"
            else:
                backup_dirs = list(backups_dir.glob("delayed_reply_backup_*"))
                if not backup_dirs:
                    logger.error("❌ 未找到备份文件")
                    return False
                
                backup_dirs.sort(reverse=True)
                backup_dir = backup_dirs[0]
            
            if not backup_dir.exists():
                logger.error(f"❌ 备份目录不存在: {backup_dir}")
                return False
            
            logger.info(f"使用备份进行回滚: {backup_dir}")
            
            # 恢复数据库文件
            for db_file in backup_dir.glob("*.db"):
                if db_file.is_file():
                    target_file = self.data_dir / db_file.name
                    shutil.copy2(db_file, target_file)
                    logger.info(f"  恢复数据库: {db_file.name}")
            
            # 恢复配置文件
            config_backup_dir = backup_dir / "config"
            if config_backup_dir.exists():
                for config_file in config_backup_dir.glob("*.json"):
                    if config_file.is_file():
                        target_file = self.config_dir / config_file.name
                        shutil.copy2(config_file, target_file)
                        logger.info(f"  恢复配置文件: {config_file.name}")
            
            # 删除延时回复系统数据库
            delayed_reply_db = self.data_dir / "delayed_reply_system.db"
            if delayed_reply_db.exists():
                delayed_reply_db.unlink()
                logger.info("  删除延时回复系统数据库")
            
            # 删除延时回复配置文件
            delayed_reply_config = self.config_dir / "delayed_reply_config.json"
            if delayed_reply_config.exists():
                delayed_reply_config.unlink()
                logger.info("  删除延时回复配置文件")
            
            # 从服务配置中移除延时回复配置
            service_config_path = self.config_dir / "service_config.json"
            if service_config_path.exists():
                try:
                    with open(service_config_path, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                    
                    if "delayed_reply" in config:
                        del config["delayed_reply"]
                        
                        with open(service_config_path, 'w', encoding='utf-8') as f:
                            json.dump(config, f, indent=2, ensure_ascii=False)
                        
                        logger.info("  从服务配置中移除延时回复配置")
                        
                except Exception as e:
                    logger.error(f"  更新服务配置失败: {e}")
            
            logger.info("✅ 回滚完成")
            return True
            
        except Exception as e:
            logger.error(f"❌ 回滚过程中发生错误: {e}")
            return False


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="延时回复系统部署工具")
    parser.add_argument("--config-dir", default="config", help="配置文件目录")
    parser.add_argument("--data-dir", default="data", help="数据目录")
    parser.add_argument("--no-backup", action="store_true", help="不备份现有系统")
    parser.add_argument("--rollback", action="store_true", help="回滚部署")
    parser.add_argument("--backup-timestamp", help="指定备份时间戳进行回滚")
    parser.add_argument("--check-only", action="store_true", help="仅检查前提条件")
    
    args = parser.parse_args()
    
    deployer = DelayedReplyDeployer(args.config_dir, args.data_dir)
    
    if args.check_only:
        deployer.check_prerequisites()
        return
    
    if args.rollback:
        success = deployer.rollback_deployment(args.backup_timestamp)
        sys.exit(0 if success else 1)
    else:
        success = deployer.deploy_system(backup=not args.no_backup)
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()