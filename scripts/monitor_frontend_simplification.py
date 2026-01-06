#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
前端简化计划部署监控脚本

功能：
1. 监控部署状态和进度
2. 检查系统健康状况
3. 验证配置正确性
4. 生成部署报告

使用方法：
python scripts/monitor_frontend_simplification.py --status
python scripts/monitor_frontend_simplification.py --validate
python scripts/monitor_frontend_simplification.py --report
"""

import os
import sys
import json
import argparse
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.utils.logger import setup_logging, get_logger
from src.utils.config_validator_extended import ConfigValidatorExtended

# 初始化日志系统
setup_logging()
logger = get_logger("frontend_simplification_monitor")


class FrontendSimplificationMonitor:
    """前端简化计划部署监控器"""
    
    def __init__(self):
        self.project_root = project_root
        self.config_dir = self.project_root / "config"
        self.data_dir = self.project_root / "data"
        self.logs_dir = self.project_root / "logs"
        
        # 确保目录存在
        self.data_dir.mkdir(exist_ok=True)
        self.logs_dir.mkdir(exist_ok=True)
    
    def check_deployment_status(self) -> Dict[str, Any]:
        """检查部署状态"""
        logger.info("=== 检查部署状态 ===")
        
        status = {
            "timestamp": datetime.now().isoformat(),
            "overall_status": "unknown",
            "phases": [],
            "issues": []
        }
        
        # 检查部署检查清单
        checklist_path = self.project_root / "deployment" / "frontend_simplification_deployment_checklist.md"
        if checklist_path.exists():
            status["phases"].append({
                "name": "部署检查清单",
                "status": "completed",
                "details": "检查清单文档已创建"
            })
        else:
            status["phases"].append({
                "name": "部署检查清单",
                "status": "missing",
                "details": "检查清单文档不存在"
            })
            status["issues"].append("部署检查清单文档缺失")
        
        # 检查数据迁移脚本
        migration_script = self.project_root / "scripts" / "migrate_to_simplified_model.py"
        if migration_script.exists():
            status["phases"].append({
                "name": "数据迁移脚本",
                "status": "ready",
                "details": "迁移脚本已就绪"
            })
        else:
            status["phases"].append({
                "name": "数据迁移脚本",
                "status": "missing",
                "details": "迁移脚本不存在"
            })
            status["issues"].append("数据迁移脚本缺失")
        
        # 检查回滚脚本
        rollback_script = self.config_dir / "rollback_simplified_migration.py"
        if rollback_script.exists():
            status["phases"].append({
                "name": "回滚脚本",
                "status": "ready",
                "details": "回滚脚本已就绪"
            })
        else:
            status["phases"].append({
                "name": "回滚脚本",
                "status": "missing",
                "details": "回滚脚本不存在"
            })
            status["issues"].append("回滚脚本缺失")
        
        # 检查配置文件
        config_files = [
            ("users.json", "用户配置文件"),
            ("mailboxes.json", "邮箱配置文件"),
        ]
        
        for filename, description in config_files:
            config_path = self.config_dir / filename
            if config_path.exists():
                try:
                    with open(config_path, 'r', encoding='utf-8') as f:
                        config_data = json.load(f)
                    
                    # 检查版本
                    version = config_data.get("version", "unknown")
                    schema = config_data.get("schema", "unknown")
                    
                    if version == "3.0" and schema == "simplified_v1":
                        status["phases"].append({
                            "name": f"{description}",
                            "status": "ready",
                            "details": f"版本 {version}, 架构 {schema}"
                        })
                    else:
                        status["phases"].append({
                            "name": f"{description}",
                            "status": "outdated",
                            "details": f"版本 {version}, 需要迁移到 3.0"
                        })
                        status["issues"].append(f"{description} 版本过时")
                        
                except Exception as e:
                    status["phases"].append({
                        "name": f"{description}",
                        "status": "error",
                        "details": f"读取失败: {str(e)}"
                    })
                    status["issues"].append(f"{description} 读取失败")
            else:
                status["phases"].append({
                    "name": f"{description}",
                    "status": "missing",
                    "details": "配置文件不存在"
                })
                status["issues"].append(f"{description} 缺失")
        
        # 检查Web应用
        app_path = self.project_root / "src" / "web" / "app.py"
        if app_path.exists():
            status["phases"].append({
                "name": "Web应用",
                "status": "ready",
                "details": "应用文件存在"
            })
        else:
            status["phases"].append({
                "name": "Web应用",
                "status": "missing",
                "details": "应用文件不存在"
            })
            status["issues"].append("Web应用文件缺失")
        
        # 检查前端模板
        template_files = [
            ("mailboxes.html", "邮箱管理页面"),
            ("layout.html", "布局模板"),
        ]
        
        templates_dir = self.project_root / "src" / "web" / "templates"
        for filename, description in template_files:
            template_path = templates_dir / filename
            if template_path.exists():
                status["phases"].append({
                    "name": f"{description}",
                    "status": "ready",
                    "details": "模板文件存在"
                })
            else:
                status["phases"].append({
                    "name": f"{description}",
                    "status": "missing",
                    "details": "模板文件不存在"
                })
                status["issues"].append(f"{description} 缺失")
        
        # 检查测试文件
        test_file = self.project_root / "test_simplified_migration.py"
        if test_file.exists():
            status["phases"].append({
                "name": "测试文件",
                "status": "ready",
                "details": "测试文件存在"
            })
        else:
            status["phases"].append({
                "name": "测试文件",
                "status": "missing",
                "details": "测试文件不存在"
            })
            status["issues"].append("测试文件缺失")
        
        # 确定整体状态
        if any(phase["status"] in ["error", "missing"] for phase in status["phases"]):
            status["overall_status"] = "not_ready"
        elif any(phase["status"] == "outdated" for phase in status["phases"]):
            status["overall_status"] = "needs_migration"
        else:
            status["overall_status"] = "ready"
        
        # 输出结果
        logger.info(f"部署状态检查完成: {status['overall_status']}")
        for phase in status["phases"]:
            logger.info(f"  {phase['name']}: {phase['status']} - {phase['details']}")
        
        if status["issues"]:
            logger.warning("发现的问题:")
            for issue in status["issues"]:
                logger.warning(f"  - {issue}")
        
        return status
    
    def validate_configurations(self) -> Dict[str, Any]:
        """验证所有配置"""
        logger.info("=== 验证配置 ===")
        
        validation_results = {
            "timestamp": datetime.now().isoformat(),
            "overall_status": "unknown",
            "configs": [],
            "errors": [],
            "warnings": []
        }
        
        try:
            # 使用配置验证器
            validator = ConfigValidatorExtended(str(self.config_dir))
            results = validator.validate_all()
            
            validation_results["overall_status"] = results.get("overall_status", "error")
            validation_results["errors"] = results.get("errors", [])
            validation_results["warnings"] = results.get("warnings", [])
            
            # 检查简化模型特定配置
            self.validate_simplified_model_config(validation_results)
            
            logger.info(f"配置验证完成: {validation_results['overall_status']}")
            logger.info(f"错误数量: {len(validation_results['errors'])}")
            logger.info(f"警告数量: {len(validation_results['warnings'])}")
            
            if validation_results["errors"]:
                logger.error("配置错误:")
                for error in validation_results["errors"]:
                    logger.error(f"  - {error}")
            
            if validation_results["warnings"]:
                logger.warning("配置警告:")
                for warning in validation_results["warnings"]:
                    logger.warning(f"  - {warning}")
            
        except Exception as e:
            logger.error(f"配置验证失败: {e}")
            validation_results["overall_status"] = "error"
            validation_results["errors"].append(f"验证过程异常: {str(e)}")
        
        return validation_results
    
    def validate_simplified_model_config(self, validation_results: Dict[str, Any]) -> None:
        """验证简化模型特定配置"""
        try:
            # 检查mailboxes.json
            mailboxes_path = self.config_dir / "mailboxes.json"
            if mailboxes_path.exists():
                with open(mailboxes_path, 'r', encoding='utf-8') as f:
                    mailboxes_data = json.load(f)
                
                # 检查版本
                version = mailboxes_data.get("version")
                schema = mailboxes_data.get("schema")
                
                if version != "3.0" or schema != "simplified_v1":
                    validation_results["warnings"].append(
                        f"mailboxes.json 版本/架构不匹配: 版本={version}, 架构={schema} (期望: 版本=3.0, 架构=simplified_v1)"
                    )
                
                # 检查邮箱配置
                mailboxes = mailboxes_data.get("mailboxes", [])
                for i, mailbox in enumerate(mailboxes):
                    # 检查必需字段
                    required_fields = ["id", "name", "email", "user_email", "enabled"]
                    for field in required_fields:
                        if field not in mailbox:
                            validation_results["errors"].append(
                                f"邮箱 {mailbox.get('id', f'#{i}')} 缺少必需字段: {field}"
                            )
                    
                    # 检查user_email格式
                    user_email = mailbox.get("user_email", "")
                    if user_email and "@" not in user_email:
                        validation_results["warnings"].append(
                            f"邮箱 {mailbox.get('id', f'#{i}')} 的user_email格式可能不正确: {user_email}"
                        )
                    
                    # 检查persona_file
                    persona_file = mailbox.get("persona_file")
                    if not persona_file:
                        validation_results["warnings"].append(
                            f"邮箱 {mailbox.get('id', f'#{i}')} 未指定人设文件"
                        )
                    else:
                        persona_path = self.config_dir / persona_file
                        if not persona_path.exists():
                            validation_results["warnings"].append(
                                f"邮箱 {mailbox.get('id', f'#{i}')} 的人设文件不存在: {persona_file}"
                            )
            
            # 检查users.json
            users_path = self.config_dir / "users.json"
            if users_path.exists():
                with open(users_path, 'r', encoding='utf-8') as f:
                    users_data = json.load(f)
                
                # 检查版本
                version = users_data.get("version")
                schema = users_data.get("schema")
                
                if version != "3.0" or schema != "simplified_v1":
                    validation_results["warnings"].append(
                        f"users.json 版本/架构不匹配: 版本={version}, 架构={schema} (期望: 版本=3.0, 架构=simplified_v1)"
                    )
                
                # 检查用户配置
                users = users_data.get("users", [])
                for i, user in enumerate(users):
                    # 检查必需字段
                    required_fields = ["id", "name", "email", "enabled"]
                    for field in required_fields:
                        if field not in user:
                            validation_results["errors"].append(
                                f"用户 {user.get('id', f'#{i}')} 缺少必需字段: {field}"
                            )
                    
                    # 检查reply_strategy是否已移除
                    if "reply_strategy" in user:
                        validation_results["warnings"].append(
                            f"用户 {user.get('id', f'#{i}')} 仍包含reply_strategy字段（应已迁移到邮箱配置）"
                        )
        
        except Exception as e:
            validation_results["errors"].append(f"简化模型配置验证失败: {str(e)}")
    
    def check_system_health(self) -> Dict[str, Any]:
        """检查系统健康状况"""
        logger.info("=== 检查系统健康状况 ===")
        
        health_status = {
            "timestamp": datetime.now().isoformat(),
            "overall_health": "unknown",
            "components": [],
            "issues": []
        }
        
        # 检查Web服务
        try:
            import requests
            response = requests.get("http://localhost:5000/api/config/validate", timeout=5)
            if response.status_code == 200:
                health_status["components"].append({
                    "component": "web_service",
                    "status": "healthy",
                    "details": f"Web服务运行正常 (HTTP {response.status_code})"
                })
            else:
                health_status["components"].append({
                    "component": "web_service",
                    "status": "unhealthy",
                    "details": f"Web服务返回错误状态码: {response.status_code}"
                })
                health_status["issues"].append(f"Web服务HTTP状态码: {response.status_code}")
        except Exception as e:
            health_status["components"].append({
                "component": "web_service",
                "status": "error",
                "details": f"无法连接到Web服务: {str(e)}"
            })
            health_status["issues"].append(f"Web服务连接失败: {str(e)}")
        
        # 检查配置文件
        critical_files = ["users.json", "mailboxes.json", "outlook_config.json"]
        missing_files = []
        for filename in critical_files:
            if not (self.config_dir / filename).exists():
                missing_files.append(filename)
        
        if missing_files:
            health_status["components"].append({
                "component": "configuration_files",
                "status": "unhealthy",
                "details": f"缺少 {len(missing_files)} 个关键配置文件"
            })
            health_status["issues"].append(f"缺失文件: {', '.join(missing_files)}")
        else:
            health_status["components"].append({
                "component": "configuration_files",
                "status": "healthy",
                "details": "所有关键配置文件存在"
            })
        
        # 检查日志系统
        if not self.logs_dir.exists():
            health_status["components"].append({
                "component": "log_system",
                "status": "unhealthy",
                "details": "日志目录不存在"
            })
            health_status["issues"].append("日志目录缺失")
        else:
            log_files = list(self.logs_dir.glob("*.log"))
            if not log_files:
                health_status["components"].append({
                    "component": "log_system",
                    "status": "warning",
                    "details": "日志目录存在但无日志文件"
                })
                health_status["issues"].append("无日志文件")
            else:
                health_status["components"].append({
                    "component": "log_system",
                    "status": "healthy",
                    "details": f"日志系统正常 ({len(log_files)} 个日志文件)"
                })
        
        # 计算整体健康状态
        healthy_components = sum(1 for comp in health_status["components"] if comp["status"] == "healthy")
        total_components = len(health_status["components"])
        health_percentage = (healthy_components / total_components) * 100 if total_components > 0 else 0
        
        if health_percentage >= 80:
            health_status["overall_health"] = "healthy"
        elif health_percentage >= 60:
            health_status["overall_health"] = "degraded"
        else:
            health_status["overall_health"] = "unhealthy"
        
        # 输出结果
        logger.info(f"系统健康检查完成: {health_status['overall_health']} ({health_percentage:.1f}%)")
        for component in health_status["components"]:
            logger.info(f"  {component['component']}: {component['status']} - {component['details']}")
        
        if health_status["issues"]:
            logger.warning("系统健康问题:")
            for issue in health_status["issues"]:
                logger.warning(f"  - {issue}")
        
        return health_status
    
    def generate_deployment_report(self) -> Dict[str, Any]:
        """生成部署报告"""
        logger.info("=== 生成部署报告 ===")
        
        report = {
            "generated_at": datetime.now().isoformat(),
            "summary": {},
            "deployment_status": {},
            "config_validation": {},
            "system_health": {},
            "recommendations": []
        }
        
        # 收集数据
        deployment_status = self.check_deployment_status()
        config_validation = self.validate_configurations()
        system_health = self.check_system_health()
        
        # 构建报告
        report["deployment_status"] = {
            "overall_status": deployment_status["overall_status"],
            "phase_count": len(deployment_status["phases"]),
            "issue_count": len(deployment_status["issues"])
        }
        
        report["config_validation"] = {
            "overall_status": config_validation["overall_status"],
            "error_count": len(config_validation["errors"]),
            "warning_count": len(config_validation["warnings"])
        }
        
        report["system_health"] = {
            "overall_health": system_health["overall_health"],
            "component_count": len(system_health["components"]),
            "issue_count": len(system_health["issues"])
        }
        
        # 生成摘要
        report["summary"] = {
            "timestamp": datetime.now().isoformat(),
            "deployment_ready": deployment_status["overall_status"] == "ready",
            "config_valid": config_validation["overall_status"] in ["ok", "healthy"],
            "system_healthy": system_health["overall_health"] == "healthy",
            "total_issues": len(deployment_status["issues"]) + len(config_validation["errors"]) + len(system_health["issues"])
        }
        
        # 生成建议
        recommendations = []
        
        if deployment_status["overall_status"] != "ready":
            recommendations.append({
                "type": "deployment",
                "severity": "high" if deployment_status["overall_status"] == "not_ready" else "medium",
                "message": f"部署状态为 '{deployment_status['overall_status']}'",
                "action": "检查并修复部署准备问题"
            })
        
        if config_validation["overall_status"] not in ["ok", "healthy"]:
            recommendations.append({
                "type": "configuration",
                "severity": "high" if config_validation["overall_status"] == "error" else "medium",
                "message": f"配置验证状态为 '{config_validation['overall_status']}'",
                "action": "运行配置验证并修复发现的问题"
            })
        
        if system_health["overall_health"] != "healthy":
            recommendations.append({
                "type": "system",
                "severity": "high" if system_health["overall_health"] == "unhealthy" else "medium",
                "message": f"系统健康状态为 '{system_health['overall_health']}'",
                "action": "检查并修复系统健康问题"
            })
        
        report["recommendations"] = recommendations
        
        # 输出报告
        logger.info("部署报告生成完成:")
        logger.info(f"  部署状态: {report['deployment_status']['overall_status']}")
        logger.info(f"  配置验证: {report['config_validation']['overall_status']}")
        logger.info(f"  系统健康: {report['system_health']['overall_health']}")
        logger.info(f"  总问题数: {report['summary']['total_issues']}")
        logger.info(f"  建议数量: {len(report['recommendations'])}")
        
        if report["recommendations"]:
            logger.info("建议:")
            for rec in report["recommendations"]:
                logger.info(f"  [{rec['severity'].upper()}] {rec['message']}")
                logger.info(f"     操作: {rec['action']}")
        
        return report
    
    def run_comprehensive_check(self) -> Dict[str, Any]:
        """运行全面检查"""
        logger.info("=== 运行全面检查 ===")
        
        results = {
            "timestamp": datetime.now().isoformat(),
            "checks": []
        }
        
        # 运行所有检查
        deployment_result = self.check_deployment_status()
        results["checks"].append({
            "name": "部署状态检查",
            "status": deployment_result["overall_status"],
            "details": f"{len(deployment_result['phases'])} 个阶段, {len(deployment_result['issues'])} 个问题"
        })
        
        config_result = self.validate_configurations()
        results["checks"].append({
            "name": "配置验证检查",
            "status": config_result["overall_status"],
            "details": f"{len(config_result['errors'])} 个错误, {len(config_result['warnings'])} 个警告"
        })
        
        health_result = self.check_system_health()
        results["checks"].append({
            "name": "系统健康检查",
            "status": health_result["overall_health"],
            "details": f"{len(health_result['components'])} 个组件, {len(health_result['issues'])} 个问题"
        })
        
        # 确定整体状态
        all_ok = all(
            check["status"] in ["ready", "ok", "healthy"]
            for check in results["checks"]
        )
        
        results["overall_status"] = "ready" if all_ok else "needs_attention"
        
        logger.info(f"全面检查完成: {results['overall_status']}")
        for check in results["checks"]:
            logger.info(f"  {check['name']}: {check['status']} - {check['details']}")
        
        return results


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="前端简化计划部署监控脚本")
    parser.add_argument(
        "--status",
        action="store_true",
        help="检查部署状态"
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="验证配置"
    )
    parser.add_argument(
        "--health",
        action="store_true",
        help="检查系统健康"
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="生成部署报告"
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="运行全面检查"
    )
    
    args = parser.parse_args()
    
    monitor = FrontendSimplificationMonitor()
    
    if args.status:
        result = monitor.check_deployment_status()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["overall_status"] == "ready" else 1
    
    elif args.validate:
        result = monitor.validate_configurations()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["overall_status"] in ["ok", "healthy"] else 1
    
    elif args.health:
        result = monitor.check_system_health()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["overall_health"] == "healthy" else 1
    
    elif args.report:
        result = monitor.generate_deployment_report()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["summary"]["total_issues"] == 0 else 1
    
    elif args.full:
        result = monitor.run_comprehensive_check()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["overall_status"] == "ready" else 1
    
    else:
        # 默认运行全面检查
        logger.info("未指定参数，运行全面检查")
        result = monitor.run_comprehensive_check()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["overall_status"] == "ready" else 1


if __name__ == "__main__":
    sys.exit(main())