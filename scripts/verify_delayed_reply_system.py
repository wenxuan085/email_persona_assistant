#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
延时回复系统验证脚本
用于快速验证延时回复系统的完整功能
"""

import os
import sys
import json
import time
import sqlite3
import logging
from pathlib import Path
from datetime import datetime, timedelta

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.append(str(project_root))

from src.core.delayed_reply_scheduler import DelayedReplyScheduler
from src.core.delayed_reply_integrator import DelayedReplyIntegrator
from src.core.delayed_reply_monitor import DelayedReplyMonitor

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class DelayedReplySystemVerifier:
    """延时回复系统验证器"""
    
    def __init__(self, config_dir: str = "config", data_dir: str = "data"):
        """
        初始化验证器
        
        Args:
            config_dir: 配置文件目录
            data_dir: 数据目录
        """
        self.config_dir = Path(config_dir)
        self.data_dir = Path(data_dir)
        
        # 主要数据库路径
        self.main_db = self.data_dir / "delayed_reply_system.db"
        
        logger.info(f"系统验证器初始化完成")
        logger.info(f"配置目录: {self.config_dir}")
        logger.info(f"数据目录: {self.data_dir}")
        logger.info(f"主数据库: {self.main_db}")
    
    def verify_system_health(self) -> Dict[str, Any]:
        """验证系统健康状态"""
        logger.info("验证系统健康状态...")
        
        health_report = {
            "timestamp": datetime.now().isoformat(),
            "system_components": {},
            "database_status": {},
            "config_status": {},
            "overall_health": "unknown",
            "issues": [],
            "recommendations": []
        }
        
        try:
            # 1. 检查数据库
            db_status = self._check_database()
            health_report["database_status"] = db_status
            
            if not db_status["exists"]:
                health_report["issues"].append("主数据库不存在")
                health_report["recommendations"].append("运行部署脚本创建数据库")
            
            # 2. 检查配置文件
            config_status = self._check_config_files()
            health_report["config_status"] = config_status
            
            missing_configs = [k for k, v in config_status.items() if not v["exists"]]
            if missing_configs:
                health_report["issues"].append(f"缺少配置文件: {missing_configs}")
            
            # 3. 检查系统组件
            components_status = self._check_system_components()
            health_report["system_components"] = components_status
            
            failed_components = [k for k, v in components_status.items() if not v["healthy"]]
            if failed_components:
                health_report["issues"].append(f"组件异常: {failed_components}")
            
            # 4. 检查任务状态
            if db_status["exists"]:
                task_status = self._check_task_status()
                health_report["task_status"] = task_status
                
                if task_status["pending_tasks"] > 100:
                    health_report["issues"].append(f"待处理任务过多: {task_status['pending_tasks']}")
                    health_report["recommendations"].append("检查任务处理逻辑")
                
                if task_status["failed_tasks_24h"] > 10:
                    health_report["issues"].append(f"24小时内失败任务过多: {task_status['failed_tasks_24h']}")
                    health_report["recommendations"].append("检查错误处理机制")
            
            # 5. 确定总体健康状态
            if not health_report["issues"]:
                health_report["overall_health"] = "healthy"
                logger.info("✅ 系统健康状态: 健康")
            elif len(health_report["issues"]) <= 2:
                health_report["overall_health"] = "warning"
                logger.warning("⚠️ 系统健康状态: 警告")
            else:
                health_report["overall_health"] = "critical"
                logger.error("❌ 系统健康状态: 严重")
            
            logger.info(f"发现 {len(health_report['issues'])} 个问题，{len(health_report['recommendations'])} 条建议")
            
        except Exception as e:
            logger.error(f"验证系统健康状态失败: {e}")
            health_report["issues"].append(f"验证过程失败: {str(e)}")
            health_report["overall_health"] = "error"
        
        return health_report
    
    def _check_database(self) -> Dict[str, Any]:
        """检查数据库状态"""
        status = {
            "exists": False,
            "tables": [],
            "table_count": 0,
            "connection_ok": False,
            "size_mb": 0
        }
        
        try:
            if self.main_db.exists():
                status["exists"] = True
                status["size_mb"] = round(self.main_db.stat().st_size / (1024 * 1024), 2)
                
                # 测试数据库连接
                conn = sqlite3.connect(self.main_db)
                cursor = conn.cursor()
                
                # 获取所有表
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = [row[0] for row in cursor.fetchall()]
                status["tables"] = tables
                status["table_count"] = len(tables)
                
                # 检查关键表是否存在
                required_tables = ["delayed_reply_tasks", "delayed_reply_logs", "delayed_reply_metrics"]
                missing_tables = [t for t in required_tables if t not in tables]
                
                if missing_tables:
                    status["missing_tables"] = missing_tables
                
                conn.close()
                status["connection_ok"] = True
                
                logger.info(f"  数据库检查: 存在，{len(tables)} 个表，{status['size_mb']} MB")
            else:
                logger.warning("  数据库检查: 不存在")
        
        except Exception as e:
            logger.error(f"  数据库检查失败: {e}")
            status["error"] = str(e)
        
        return status
    
    def _check_config_files(self) -> Dict[str, Any]:
        """检查配置文件"""
        configs = {
            "delayed_reply_config": {
                "path": str(self.config_dir / "delayed_reply_config.json"),
                "exists": False,
                "valid": False
            },
            "service_config": {
                "path": str(self.config_dir / "service_config.json"),
                "exists": False,
                "has_delayed_reply": False
            }
        }
        
        try:
            # 检查延时回复配置文件
            delayed_reply_config = self.config_dir / "delayed_reply_config.json"
            if delayed_reply_config.exists():
                configs["delayed_reply_config"]["exists"] = True
                
                try:
                    with open(delayed_reply_config, 'r', encoding='utf-8') as f:
                        config_data = json.load(f)
                    
                    configs["delayed_reply_config"]["valid"] = True
                    configs["delayed_reply_config"]["version"] = config_data.get("version", "unknown")
                    
                except Exception as e:
                    logger.error(f"  解析延时回复配置文件失败: {e}")
            
            # 检查服务配置文件
            service_config = self.config_dir / "service_config.json"
            if service_config.exists():
                configs["service_config"]["exists"] = True
                
                try:
                    with open(service_config, 'r', encoding='utf-8') as f:
                        service_data = json.load(f)
                    
                    configs["service_config"]["has_delayed_reply"] = "delayed_reply" in service_data
                    
                except Exception as e:
                    logger.error(f"  解析服务配置文件失败: {e}")
        
        except Exception as e:
            logger.error(f"  检查配置文件失败: {e}")
        
        return configs
    
    def _check_system_components(self) -> Dict[str, Any]:
        """检查系统组件"""
        components = {
            "scheduler": {"healthy": False, "error": None},
            "monitor": {"healthy": False, "error": None},
            "integrator": {"healthy": False, "error": None}
        }
        
        try:
            # 检查调度器
            try:
                scheduler = DelayedReplyScheduler(str(self.main_db), str(self.config_dir))
                components["scheduler"]["healthy"] = True
                logger.info("  调度器检查: 正常")
            except Exception as e:
                components["scheduler"]["error"] = str(e)
                logger.error(f"  调度器检查失败: {e}")
            
            # 检查监控器
            try:
                monitor = DelayedReplyMonitor(str(self.main_db), str(self.config_dir))
                components["monitor"]["healthy"] = True
                logger.info("  监控器检查: 正常")
            except Exception as e:
                components["monitor"]["error"] = str(e)
                logger.error(f"  监控器检查失败: {e}")
            
            # 检查集成器（使用模拟对象）
            try:
                from unittest.mock import Mock
                
                mock_persona_engine = Mock()
                mock_memory_manager = Mock()
                mock_deepseek_service = Mock()
                mock_outlook_service = Mock()
                
                integrator = DelayedReplyIntegrator(
                    db_path=str(self.main_db),
                    config_dir=str(self.config_dir),
                    persona_engine=mock_persona_engine,
                    memory_manager=mock_memory_manager,
                    deepseek_service=mock_deepseek_service,
                    outlook_service=mock_outlook_service,
                    account_id="verification"
                )
                components["integrator"]["healthy"] = True
                logger.info("  集成器检查: 正常")
            except Exception as e:
                components["integrator"]["error"] = str(e)
                logger.error(f"  集成器检查失败: {e}")
        
        except Exception as e:
            logger.error(f"  检查系统组件失败: {e}")
        
        return components
    
    def _check_task_status(self) -> Dict[str, Any]:
        """检查任务状态"""
        status = {
            "total_tasks": 0,
            "pending_tasks": 0,
            "scheduled_tasks": 0,
            "processing_tasks": 0,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "failed_tasks_24h": 0,
            "oldest_pending_task": None,
            "newest_task": None
        }
        
        try:
            conn = sqlite3.connect(self.main_db)
            cursor = conn.cursor()
            
            # 统计任务总数
            cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks")
            status["total_tasks"] = cursor.fetchone()[0]
            
            # 按状态统计
            cursor.execute("SELECT status, COUNT(*) FROM delayed_reply_tasks GROUP BY status")
            for task_status, count in cursor.fetchall():
                if task_status == "pending":
                    status["pending_tasks"] = count
                elif task_status == "scheduled":
                    status["scheduled_tasks"] = count
                elif task_status == "processing":
                    status["processing_tasks"] = count
                elif task_status == "completed":
                    status["completed_tasks"] = count
                elif task_status == "failed":
                    status["failed_tasks"] = count
            
            # 统计24小时内失败的任务
            twenty_four_hours_ago = (datetime.now() - timedelta(hours=24)).isoformat()
            cursor.execute("""
                SELECT COUNT(*) FROM delayed_reply_tasks 
                WHERE status = 'failed' AND created_at > ?
            """, (twenty_four_hours_ago,))
            status["failed_tasks_24h"] = cursor.fetchone()[0]
            
            # 获取最旧的待处理任务
            cursor.execute("""
                SELECT MIN(created_at) FROM delayed_reply_tasks 
                WHERE status = 'pending'
            """)
            oldest = cursor.fetchone()[0]
            status["oldest_pending_task"] = oldest
            
            # 获取最新的任务
            cursor.execute("SELECT MAX(created_at) FROM delayed_reply_tasks")
            newest = cursor.fetchone()[0]
            status["newest_task"] = newest
            
            conn.close()
            
            logger.info(f"  任务状态检查: 总计 {status['total_tasks']} 个任务")
            logger.info(f"    待处理: {status['pending_tasks']}, 已调度: {status['scheduled_tasks']}")
            logger.info(f"    处理中: {status['processing_tasks']}, 已完成: {status['completed_tasks']}")
            logger.info(f"    失败: {status['failed_tasks']} (24小时内: {status['failed_tasks_24h']})")
        
        except Exception as e:
            logger.error(f"  检查任务状态失败: {e}")
            status["error"] = str(e)
        
        return status
    
    def run_quick_test(self) -> Dict[str, Any]:
        """运行快速测试"""
        logger.info("运行快速测试...")
        
        test_report = {
            "timestamp": datetime.now().isoformat(),
            "test_steps": {},
            "success": False,
            "errors": []
        }
        
        try:
            # 1. 初始化调度器
            scheduler = DelayedReplyScheduler(str(self.main_db), str(self.config_dir))
            test_report["test_steps"]["scheduler_init"] = True
            logger.info("  ✅ 调度器初始化成功")
            
            # 2. 创建测试任务
            test_email = {
                "email_id": f"quick_test_{int(time.time())}",
                "sender_email": "quick.test@example.com",
                "subject": "快速测试邮件",
                "body": "这是快速测试邮件内容，用于验证系统基本功能。",
                "received_time": datetime.now().isoformat(),
                "priority": 2
            }
            
            schedule_time = datetime.now() + timedelta(minutes=2)
            task_id = scheduler.schedule_delayed_reply(
                email_data=test_email,
                schedule_time=schedule_time,
                priority=test_email["priority"]
            )
            
            if task_id:
                test_report["test_steps"]["task_scheduled"] = True
                test_report["task_id"] = task_id
                logger.info(f"  ✅ 任务调度成功: {task_id}")
            else:
                test_report["errors"].append("任务调度失败")
                logger.error("  ❌ 任务调度失败")
                return test_report
            
            # 3. 验证任务存在
            conn = sqlite3.connect(self.main_db)
            cursor = conn.cursor()
            
            cursor.execute("SELECT status FROM delayed_reply_tasks WHERE task_id = ?", (task_id,))
            task_status = cursor.fetchone()
            
            if task_status:
                test_report["test_steps"]["task_verified"] = True
                test_report["task_status"] = task_status[0]
                logger.info(f"  ✅ 任务验证成功，状态: {task_status[0]}")
            else:
                test_report["errors"].append("任务验证失败")
                logger.error("  ❌ 任务验证失败")
            
            conn.close()
            
            # 4. 测试监控功能
            monitor = DelayedReplyMonitor(str(self.main_db), str(self.config_dir))
            metrics = monitor.collect_metrics()
            
            if metrics:
                test_report["test_steps"]["monitoring_working"] = True
                test_report["metrics_count"] = len(metrics)
                logger.info(f"  ✅ 监控功能正常，收集到 {len(metrics)} 个指标")
            
            # 5. 清理测试任务（可选）
            # 在实际系统中，任务会被正常执行，这里我们只是测试
            
            # 汇总结果
            all_steps_passed = all(test_report["test_steps"].values())
            test_report["success"] = all_steps_passed
            
            if all_steps_passed:
                logger.info("🎉 快速测试通过！")
            else:
                failed_steps = [k for k, v in test_report["test_steps"].items() if not v]
                logger.error(f"❌ 快速测试失败，失败步骤: {failed_steps}")
            
        except Exception as e:
            logger.error(f"❌ 快速测试过程中发生错误: {e}")
            test_report["errors"].append(str(e))
        
        return test_report


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="延时回复系统验证工具")
    parser.add_argument("--config-dir", default="config", help="配置文件目录")
    parser.add_argument("--data-dir", default="data", help="数据目录")
    parser.add_argument("--health", action="store_true", help="检查系统健康状态")
    parser.add_argument("--quick-test", action="store_true", help="运行快速测试")
    parser.add_argument("--full", action="store_true", help="运行完整验证（健康检查 + 快速测试）")
    
    args = parser.parse_args()
    
    verifier = DelayedReplySystemVerifier(args.config_dir, args.data_dir)
    
    if args.full or (not args.health and not args.quick_test):
        # 默认运行完整验证
        args.health = True
        args.quick_test = True
    
    if args.health:
        print("\n" + "="*60)
        print("系统健康检查")
        print("="*60)
        health_report = verifier.verify_system_health()
        print(json.dumps(health_report, indent=2, ensure_ascii=False))
        
        if health_report["overall_health"] == "critical":
            print("\n❌ 系统健康状态: 严重 - 需要立即处理！")
            sys.exit(1)
        elif health_report["overall_health"] == "warning":
            print("\n⚠️ 系统健康状态: 警告 - 建议检查")
            sys.exit(0)
        else:
            print("\n✅ 系统健康状态: 良好")
            sys.exit(0)
    
    if args.quick_test:
        print("\n" + "="*60)
        print("快速测试")
        print("="*60)
        test_report = verifier.run_quick_test()
        print(json.dumps(test_report, indent=2, ensure_ascii=False))
        
        if test_report["success"]:
            print("\n✅ 快速测试通过！")
            sys.exit(0)
        else:
            print("\n❌ 快速测试失败")
            sys.exit(1)


if __name__ == "__main__":
    main()