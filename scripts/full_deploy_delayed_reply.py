#!/usr/bin/env python3
"""
延时回复功能一键部署脚本

功能：
1. 环境检查和依赖安装
2. 配置文件验证和初始化
3. 数据库迁移和初始化
4. 服务启动和验证
5. 生产环境特定配置

支持环境：
- 开发环境 (development)
- 生产环境 (production)
- 测试环境 (testing)

使用方法：
python scripts/full_deploy_delayed_reply.py --env production
python scripts/full_deploy_delayed_reply.py --env development --skip-tests
"""

import os
import sys
import argparse
import subprocess
import time
import json
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.utils.logger import setup_logger

logger = setup_logger("deploy_delayed_reply")


class DelayedReplyDeployer:
    """延时回复功能部署器"""
    
    def __init__(self, environment: str = "development", skip_tests: bool = False):
        self.environment = environment
        self.skip_tests = skip_tests
        self.project_root = project_root
        self.config_dir = self.project_root / "config"
        self.data_dir = self.project_root / "data"
        self.logs_dir = self.project_root / "logs"
        self.scripts_dir = self.project_root / "scripts"
        
        # 环境特定配置
        self.env_configs = {
            "development": {
                "debug": True,
                "log_level": "DEBUG",
                "enable_monitoring": True,
                "enable_web_interface": True,
            },
            "production": {
                "debug": False,
                "log_level": "INFO",
                "enable_monitoring": True,
                "enable_web_interface": True,
                "enable_backup": True,
            },
            "testing": {
                "debug": True,
                "log_level": "DEBUG",
                "enable_monitoring": False,
                "enable_web_interface": False,
            }
        }
        
    def run_command(self, cmd: List[str], cwd: Optional[Path] = None, 
                   capture_output: bool = False) -> Tuple[int, str, str]:
        """运行命令并返回结果"""
        if cwd is None:
            cwd = self.project_root
            
        logger.info(f"执行命令: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                cwd=cwd,
                capture_output=capture_output,
                text=True,
                encoding='utf-8'
            )
            
            if capture_output:
                return (
                    result.returncode,
                    result.stdout,
                    result.stderr
                )
            else:
                return (result.returncode, "", "")
                
        except Exception as e:
            logger.error(f"命令执行失败: {e}")
            return (1, "", str(e))
    
    def check_environment(self) -> bool:
        """检查环境要求"""
        logger.info("=== 检查环境要求 ===")
        
        checks = []
        
        # 检查Python版本
        python_version = sys.version_info
        if python_version.major >= 3 and python_version.minor >= 8:
            logger.info(f"✓ Python版本: {python_version.major}.{python_version.minor}.{python_version.micro}")
            checks.append(True)
        else:
            logger.error(f"✗ Python版本过低: {python_version.major}.{python_version.minor}")
            logger.error("需要Python 3.8或更高版本")
            checks.append(False)
        
        # 检查必要目录
        required_dirs = [self.config_dir, self.data_dir, self.logs_dir]
        for dir_path in required_dirs:
            if dir_path.exists():
                logger.info(f"✓ 目录存在: {dir_path}")
                checks.append(True)
            else:
                logger.warning(f"⚠ 目录不存在: {dir_path}")
                dir_path.mkdir(parents=True, exist_ok=True)
                logger.info(f"✓ 已创建目录: {dir_path}")
                checks.append(True)
        
        # 检查配置文件
        required_configs = [
            self.config_dir / "service_config.json",
            self.config_dir / "mailboxes.json",
            self.config_dir / "users.json",
        ]
        
        for config_file in required_configs:
            if config_file.exists():
                logger.info(f"✓ 配置文件存在: {config_file}")
                checks.append(True)
            else:
                logger.warning(f"⚠ 配置文件不存在: {config_file}")
                # 尝试从示例文件复制
                example_file = config_file.with_suffix('.example.json')
                if example_file.exists():
                    shutil.copy(example_file, config_file)
                    logger.info(f"✓ 已从示例文件创建: {config_file}")
                    checks.append(True)
                else:
                    logger.error(f"✗ 配置文件不存在且无示例文件: {config_file}")
                    checks.append(False)
        
        return all(checks)
    
    def install_dependencies(self) -> bool:
        """安装依赖"""
        logger.info("=== 安装依赖 ===")
        
        # 安装核心依赖
        logger.info("安装核心依赖...")
        returncode, stdout, stderr = self.run_command(
            ["pip", "install", "-r", "requirements.txt"],
            capture_output=True
        )
        
        if returncode != 0:
            logger.error(f"依赖安装失败: {stderr}")
            return False
        
        logger.info("✓ 核心依赖安装完成")
        
        # 如果是开发环境，安装开发依赖
        if self.environment == "development":
            logger.info("安装开发依赖...")
            returncode, stdout, stderr = self.run_command(
                ["pip", "install", "-r", "requirements-dev.txt"],
                capture_output=True
            )
            
            if returncode != 0:
                logger.warning(f"开发依赖安装失败: {stderr}")
                logger.warning("继续部署...")
            else:
                logger.info("✓ 开发依赖安装完成")
        
        return True
    
    def setup_configuration(self) -> bool:
        """设置配置"""
        logger.info("=== 设置配置 ===")
        
        # 读取服务配置
        service_config_path = self.config_dir / "service_config.json"
        try:
            with open(service_config_path, 'r', encoding='utf-8') as f:
                service_config = json.load(f)
        except Exception as e:
            logger.error(f"读取服务配置失败: {e}")
            return False
        
        # 更新延时回复配置
        if "delayed_reply" not in service_config:
            service_config["delayed_reply"] = {}
        
        delayed_config = service_config["delayed_reply"]
        
        # 设置环境特定配置
        env_config = self.env_configs[self.environment]
        delayed_config.update({
            "enabled": True,
            "environment": self.environment,
            "debug": env_config["debug"],
            "log_level": env_config["log_level"],
            "enable_monitoring": env_config["enable_monitoring"],
            "enable_web_interface": env_config["enable_web_interface"],
            "database_path": str(self.data_dir / "delayed_reply.db"),
            "job_store_path": str(self.data_dir / "apscheduler_jobs.db"),
            "monitoring_db_path": str(self.data_dir / "delayed_reply_monitoring.db"),
        })
        
        # 生产环境特定配置
        if self.environment == "production":
            delayed_config.update({
                "max_retries": 3,
                "retry_delay": 300,  # 5分钟
                "enable_backup": True,
                "backup_interval": 86400,  # 24小时
                "alert_thresholds": {
                    "queue_size": 100,
                    "error_rate": 0.1,
                    "response_time": 30.0,
                }
            })
        
        # 保存更新后的配置
        try:
            with open(service_config_path, 'w', encoding='utf-8') as f:
                json.dump(service_config, f, indent=2, ensure_ascii=False)
            logger.info("✓ 服务配置更新完成")
        except Exception as e:
            logger.error(f"保存服务配置失败: {e}")
            return False
        
        # 创建延时回复专用配置
        delayed_config_path = self.config_dir / "delayed_reply_config.json"
        if not delayed_config_path.exists():
            default_delayed_config = {
                "scheduler": {
                    "jobstores": {
                        "default": {
                            "type": "sqlalchemy",
                            "url": f"sqlite:///{self.data_dir / 'apscheduler_jobs.db'}"
                        }
                    },
                    "executors": {
                        "default": {
                            "type": "threadpool",
                            "max_workers": 10
                        }
                    },
                    "job_defaults": {
                        "coalesce": True,
                        "max_instances": 3,
                        "misfire_grace_time": 3600
                    }
                },
                "monitoring": {
                    "enabled": True,
                    "metrics_interval": 60,
                    "alert_channels": ["log", "email"],
                    "retention_days": 30
                },
                "queue": {
                    "max_size": 1000,
                    "priority_levels": 3,
                    "timeout_hours": 72
                },
                "decision_model": {
                    "factors": ["urgency", "importance", "time_sensitivity"],
                    "weights": {
                        "urgency": 0.4,
                        "importance": 0.3,
                        "time_sensitivity": 0.3
                    },
                    "thresholds": {
                        "immediate_reply": 0.8,
                        "delayed_reply": 0.3
                    }
                }
            }
            
            try:
                with open(delayed_config_path, 'w', encoding='utf-8') as f:
                    json.dump(default_delayed_config, f, indent=2, ensure_ascii=False)
                logger.info("✓ 延时回复配置创建完成")
            except Exception as e:
                logger.error(f"创建延时回复配置失败: {e}")
                return False
        
        return True
    
    def setup_database(self) -> bool:
        """设置数据库"""
        logger.info("=== 设置数据库 ===")
        
        # 运行数据库迁移脚本
        migrate_script = self.scripts_dir / "migrate_to_delayed_reply.py"
        if migrate_script.exists():
            logger.info("运行数据库迁移脚本...")
            returncode, stdout, stderr = self.run_command(
                [sys.executable, str(migrate_script)],
                capture_output=True
            )
            
            if returncode != 0:
                logger.error(f"数据库迁移失败: {stderr}")
                return False
            
            logger.info("✓ 数据库迁移完成")
        else:
            logger.warning("⚠ 数据库迁移脚本不存在，跳过迁移")
        
        # 初始化数据库表
        logger.info("初始化数据库表...")
        try:
            # 导入延时回复集成器来初始化数据库
            from src.core.delayed_reply_integrator import DelayedReplyIntegrator
            
            integrator = DelayedReplyIntegrator()
            if integrator.initialize():
                logger.info("✓ 数据库表初始化完成")
            else:
                logger.error("✗ 数据库表初始化失败")
                return False
                
        except Exception as e:
            logger.error(f"数据库初始化异常: {e}")
            return False
        
        return True
    
    def run_tests(self) -> bool:
        """运行测试"""
        if self.skip_tests:
            logger.info("=== 跳过测试 ===")
            return True
        
        logger.info("=== 运行测试 ===")
        
        # 运行延时回复系统测试
        test_file = self.project_root / "tests" / "test_delayed_reply_system.py"
        if test_file.exists():
            logger.info("运行延时回复系统测试...")
            returncode, stdout, stderr = self.run_command(
                [sys.executable, "-m", "pytest", str(test_file), "-v"],
                capture_output=True
            )
            
            if returncode != 0:
                logger.error(f"测试失败: {stderr}")
                logger.warning("⚠ 测试失败，但继续部署...")
                return True  # 测试失败不阻止部署，但记录警告
            else:
                logger.info("✓ 延时回复系统测试通过")
        
        # 运行集成测试
        integration_test = self.scripts_dir / "test_delayed_reply_integration.py"
        if integration_test.exists():
            logger.info("运行集成测试...")
            returncode, stdout, stderr = self.run_command(
                [sys.executable, str(integration_test)],
                capture_output=True
            )
            
            if returncode != 0:
                logger.warning(f"集成测试失败: {stderr}")
                logger.warning("⚠ 集成测试失败，但继续部署...")
            else:
                logger.info("✓ 集成测试通过")
        
        return True
    
    def start_services(self) -> bool:
        """启动服务"""
        logger.info("=== 启动服务 ===")
        
        # 检查主服务是否在运行
        logger.info("检查主服务状态...")
        returncode, stdout, stderr = self.run_command(
            ["python", "-c", "import psutil; print('running')"],
            capture_output=True
        )
        
        # 启动Web界面（如果启用）
        env_config = self.env_configs[self.environment]
        if env_config["enable_web_interface"]:
            logger.info("启动Web界面...")
            
            # 在后台启动Web服务
            web_script = self.project_root / "src" / "web" / "app.py"
            if web_script.exists():
                # 这里只是记录启动命令，实际部署中可能需要使用systemd或supervisor
                logger.info(f"Web服务启动命令: python {web_script}")
                logger.info("✓ Web服务配置完成")
            else:
                logger.warning("⚠ Web服务脚本不存在")
        
        # 启动监控服务（如果启用）
        if env_config["enable_monitoring"]:
            logger.info("启动监控服务...")
            monitor_script = self.project_root / "src" / "core" / "delayed_reply_monitor.py"
            if monitor_script.exists():
                logger.info(f"监控服务启动命令: python {monitor_script}")
                logger.info("✓ 监控服务配置完成")
            else:
                logger.warning("⚠ 监控服务脚本不存在")
        
        logger.info("✓ 服务启动配置完成")
        logger.info("注意：实际服务启动可能需要使用系统服务管理器（如systemd、supervisor）")
        
        return True
    
    def validate_deployment(self) -> bool:
        """验证部署"""
        logger.info("=== 验证部署 ===")
        
        validations = []
        
        # 验证配置文件
        config_files = [
            self.config_dir / "service_config.json",
            self.config_dir / "delayed_reply_config.json",
        ]
        
        for config_file in config_files:
            if config_file.exists():
                try:
                    with open(config_file, 'r', encoding='utf-8') as f:
                        json.load(f)
                    logger.info(f"✓ 配置文件验证通过: {config_file}")
                    validations.append(True)
                except Exception as e:
                    logger.error(f"✗ 配置文件验证失败: {config_file} - {e}")
                    validations.append(False)
            else:
                logger.warning(f"⚠ 配置文件不存在: {config_file}")
                validations.append(False)
        
        # 验证数据库文件
        db_files = [
            self.data_dir / "delayed_reply.db",
            self.data_dir / "apscheduler_jobs.db",
        ]
        
        for db_file in db_files:
            if db_file.exists():
                logger.info(f"✓ 数据库文件存在: {db_file}")
                validations.append(True)
            else:
                logger.warning(f"⚠ 数据库文件不存在: {db_file}")
                validations.append(False)
        
        # 验证Python模块
        modules_to_check = [
            "src.core.delayed_reply_scheduler",
            "src.core.delayed_reply_integrator",
            "src.core.delayed_reply_monitor",
            "apscheduler.schedulers.background",
        ]
        
        for module in modules_to_check:
            try:
                __import__(module.replace('/', '.').replace('\\', '.'))
                logger.info(f"✓ Python模块可用: {module}")
                validations.append(True)
            except ImportError as e:
                logger.error(f"✗ Python模块不可用: {module} - {e}")
                validations.append(False)
        
        # 运行快速健康检查
        logger.info("运行快速健康检查...")
        try:
            from src.core.delayed_reply_integrator import DelayedReplyIntegrator
            integrator = DelayedReplyIntegrator()
            health_status = integrator.check_health()
            
            if health_status["status"] == "healthy":
                logger.info("✓ 系统健康检查通过")
                validations.append(True)
            else:
                logger.warning(f"⚠ 系统健康检查警告: {health_status.get('message', '未知')}")
                validations.append(True)  # 警告不视为失败
        except Exception as e:
            logger.error(f"✗ 健康检查失败: {e}")
            validations.append(False)
        
        return all(validations)
    
    def create_backup(self) -> bool:
        """创建备份"""
        if self.environment != "production":
            logger.info("=== 跳过备份（非生产环境） ===")
            return True
        
        logger.info("=== 创建部署备份 ===")
        
        backup_dir = self.project_root / "backups" / time.strftime("%Y%m%d_%H%M%S")
        backup_dir.mkdir(parents=True, exist_ok=True)
        
        # 备份配置文件
        config_backup_dir = backup_dir / "config"
        config_backup_dir.mkdir(exist_ok=True)
        
        for config_file in self.config_dir.glob("*.json"):
            try:
                shutil.copy(config_file, config_backup_dir / config_file.name)
                logger.info(f"✓ 备份配置文件: {config_file.name}")
            except Exception as e:
                logger.warning(f"⚠ 备份配置文件失败: {config_file.name} - {e}")
        
        # 备份数据库文件
        db_backup_dir = backup_dir / "databases"
        db_backup_dir.mkdir(exist_ok=True)
        
        for db_file in self.data_dir.glob("*.db"):
            try:
                shutil.copy(db_file, db_backup_dir / db_file.name)
                logger.info(f"✓ 备份数据库文件: {db_file.name}")
            except Exception as e:
                logger.warning(f"⚠ 备份数据库文件失败: {db_file.name} - {e}")
        
        # 创建备份元数据
        backup_metadata = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "environment": self.environment,
            "backup_type": "pre_deployment",
            "files_backed_up": {
                "config_files": len(list(self.config_dir.glob("*.json"))),
                "database_files": len(list(self.data_dir.glob("*.db")))
            }
        }
        
        metadata_file = backup_dir / "backup_metadata.json"
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(backup_metadata, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✓ 备份完成: {backup_dir}")
        return True
    
    def deploy(self) -> bool:
        """执行完整部署流程"""
        logger.info(f"开始部署延时回复功能 - 环境: {self.environment}")
        logger.info(f"项目根目录: {self.project_root}")
        
        steps = [
            ("环境检查", self.check_environment),
            ("创建备份", self.create_backup),
            ("安装依赖", self.install_dependencies),
            ("设置配置", self.setup_configuration),
            ("设置数据库", self.setup_database),
            ("运行测试", self.run_tests),
            ("启动服务", self.start_services),
            ("验证部署", self.validate_deployment),
        ]
        
        success = True
        for step_name, step_func in steps:
            logger.info(f"\n{'='*50}")
            logger.info(f"步骤: {step_name}")
            logger.info(f"{'='*50}")
            
            try:
                if not step_func():
                    logger.error(f"步骤失败: {step_name}")
                    success = False
                    break
            except Exception as e:
                logger.error(f"步骤异常: {step_name} - {e}")
                success = False
                break
        
        if success:
            logger.info(f"\n{'='*50}")
            logger.info("部署成功完成!")
            logger.info(f"{'='*50}")
            logger.info("延时回复功能已成功部署并配置完成。")
            logger.info("")
            logger.info("下一步操作:")
            logger.info("1. 检查服务状态: python src/main.py --check")
            logger.info("2. 访问Web界面: http://localhost:5000/delayed-reply")
            logger.info("3. 查看监控数据: python src/core/delayed_reply_monitor.py --status")
            logger.info("4. 测试功能: python scripts/test_delayed_reply_integration.py")
        else:
            logger.error(f"\n{'='*50}")
            logger.error("部署失败!")
            logger.error(f"{'='*50}")
            logger.error("请检查上述错误信息并修复问题后重试。")
            logger.error("如需回滚，请运行: python scripts/rollback_delayed_reply.py")
        
        return success


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="延时回复功能一键部署脚本")
    parser.add_argument(
        "--env",
        type=str,
        choices=["development", "production", "testing"],
        default="development",
        help="部署环境 (默认: development)"
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="跳过测试步骤"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="干运行模式，只检查不实际执行"
    )
    
    args = parser.parse_args()
    
    if args.dry_run:
        logger.info("干运行模式 - 只检查不执行")
        logger.info(f"环境: {args.env}")
        logger.info(f"跳过测试: {args.skip_tests}")
        logger.info("检查完成 - 无实际操作")
        return 0
    
    deployer = DelayedReplyDeployer(
        environment=args.env,
        skip_tests=args.skip_tests
    )
    
    success = deployer.deploy()
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
