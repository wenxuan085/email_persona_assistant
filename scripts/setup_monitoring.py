#!/usr/bin/env python3
"""
延时回复功能监控设置脚本

功能：
1. 初始化监控数据库
2. 配置告警规则
3. 设置监控仪表板
4. 启动监控服务
5. 验证监控配置

使用方法：
python scripts/setup_monitoring.py --init
python scripts/setup_monitoring.py --start
python scripts/setup_monitoring.py --status
"""

import os
import sys
import argparse
import json
import sqlite3
import time
from pathlib import Path
from datetime import datetime, timedelta

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.utils.logger import setup_logger

logger = setup_logger("setup_monitoring")


class MonitoringSetup:
    """监控设置类"""
    
    def __init__(self):
        self.project_root = project_root
        self.config_dir = self.project_root / "config"
        self.data_dir = self.project_root / "data"
        self.logs_dir = self.project_root / "logs"
        
        # 监控配置文件路径
        self.monitoring_config_path = self.config_dir / "monitoring_config.json"
        self.delayed_reply_config_path = self.config_dir / "delayed_reply_config.json"
        
        # 监控数据库路径
        self.monitoring_db_path = self.data_dir / "monitoring.db"
        self.alerts_db_path = self.data_dir / "alerts.db"
        
    def load_config(self) -> dict:
        """加载监控配置"""
        try:
            with open(self.monitoring_config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"加载监控配置失败: {e}")
            return {}
    
    def init_database(self) -> bool:
        """初始化监控数据库"""
        logger.info("=== 初始化监控数据库 ===")
        
        try:
            # 创建监控数据库
            conn = sqlite3.connect(self.monitoring_db_path)
            cursor = conn.cursor()
            
            # 创建指标表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    metric_name TEXT NOT NULL,
                    metric_value REAL NOT NULL,
                    metric_type TEXT NOT NULL,
                    tags TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建索引
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_metrics_timestamp ON metrics(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_metrics_name ON metrics(metric_name)')
            
            # 创建告警表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_id TEXT NOT NULL,
                    alert_name TEXT NOT NULL,
                    description TEXT,
                    severity TEXT NOT NULL,
                    status TEXT NOT NULL,
                    metric_name TEXT,
                    metric_value REAL,
                    threshold REAL,
                    condition TEXT,
                    triggered_at DATETIME NOT NULL,
                    resolved_at DATETIME,
                    acknowledged_at DATETIME,
                    acknowledged_by TEXT,
                    notes TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建告警索引
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_alert_id ON alerts(alert_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_severity ON alerts(severity)')
            
            # 创建系统状态表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS system_status (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    component TEXT NOT NULL,
                    status TEXT NOT NULL,
                    health_score INTEGER,
                    last_check DATETIME NOT NULL,
                    details TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建性能指标表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS performance_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    component TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    duration_ms REAL NOT NULL,
                    success BOOLEAN NOT NULL,
                    error_message TEXT,
                    metadata TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建报告表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    report_type TEXT NOT NULL,
                    period_start DATETIME NOT NULL,
                    period_end DATETIME NOT NULL,
                    generated_at DATETIME NOT NULL,
                    file_path TEXT,
                    summary TEXT,
                    metrics_summary TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.commit()
            conn.close()
            
            logger.info(f"✓ 监控数据库初始化完成: {self.monitoring_db_path}")
            
            # 初始化告警数据库
            self.init_alerts_database()
            
            return True
            
        except Exception as e:
            logger.error(f"初始化监控数据库失败: {e}")
            return False
    
    def init_alerts_database(self) -> bool:
        """初始化告警数据库"""
        try:
            conn = sqlite3.connect(self.alerts_db_path)
            cursor = conn.cursor()
            
            # 创建告警规则表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS alert_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rule_id TEXT NOT NULL UNIQUE,
                    rule_name TEXT NOT NULL,
                    description TEXT,
                    metric_name TEXT NOT NULL,
                    condition TEXT NOT NULL,
                    threshold REAL NOT NULL,
                    severity TEXT NOT NULL,
                    cooldown_minutes INTEGER NOT NULL,
                    enabled BOOLEAN NOT NULL DEFAULT 1,
                    last_triggered DATETIME,
                    trigger_count INTEGER DEFAULT 0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建告警历史表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS alert_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rule_id TEXT NOT NULL,
                    alert_id TEXT NOT NULL,
                    metric_value REAL NOT NULL,
                    threshold REAL NOT NULL,
                    triggered_at DATETIME NOT NULL,
                    resolved_at DATETIME,
                    status TEXT NOT NULL,
                    notification_sent BOOLEAN DEFAULT 0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建索引
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alert_rules_rule_id ON alert_rules(rule_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alert_history_alert_id ON alert_history(alert_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alert_history_rule_id ON alert_history(rule_id)')
            
            conn.commit()
            conn.close()
            
            logger.info(f"✓ 告警数据库初始化完成: {self.alerts_db_path}")
            return True
            
        except Exception as e:
            logger.error(f"初始化告警数据库失败: {e}")
            return False
    
    def setup_alert_rules(self) -> bool:
        """设置告警规则"""
        logger.info("=== 设置告警规则 ===")
        
        config = self.load_config()
        if not config:
            return False
        
        alert_rules = config.get("monitoring", {}).get("alerting", {}).get("rules", [])
        
        if not alert_rules:
            logger.warning("⚠ 配置文件中未找到告警规则")
            return True
        
        try:
            conn = sqlite3.connect(self.alerts_db_path)
            cursor = conn.cursor()
            
            # 清空现有规则
            cursor.execute("DELETE FROM alert_rules")
            
            # 插入新规则
            for rule in alert_rules:
                cursor.execute('''
                    INSERT INTO alert_rules 
                    (rule_id, rule_name, description, metric_name, condition, threshold, severity, cooldown_minutes, enabled)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    rule.get("id"),
                    rule.get("name"),
                    rule.get("description"),
                    rule.get("metric"),
                    rule.get("condition"),
                    rule.get("threshold"),
                    rule.get("severity"),
                    rule.get("cooldown_minutes", 30),
                    1 if rule.get("enabled", True) else 0
                ))
            
            conn.commit()
            conn.close()
            
            logger.info(f"✓ 已设置 {len(alert_rules)} 条告警规则")
            return True
            
        except Exception as e:
            logger.error(f"设置告警规则失败: {e}")
            return False
    
    def setup_monitoring_service(self) -> bool:
        """设置监控服务"""
        logger.info("=== 设置监控服务 ===")
        
        # 检查监控配置文件
        if not self.monitoring_config_path.exists():
            logger.error(f"✗ 监控配置文件不存在: {self.monitoring_config_path}")
            return False
        
        # 检查延时回复监控器
        monitor_script = self.project_root / "src" / "core" / "delayed_reply_monitor.py"
        if not monitor_script.exists():
            logger.error(f"✗ 监控器脚本不存在: {monitor_script}")
            return False
        
        # 创建监控服务配置文件
        service_config = {
            "monitoring_service": {
                "enabled": True,
                "config_file": str(self.monitoring_config_path),
                "database_file": str(self.monitoring_db_path),
                "alerts_database_file": str(self.alerts_db_path),
                "check_interval": 60,
                "log_file": str(self.logs_dir / "monitoring_service.log"),
                "pid_file": str(self.data_dir / "monitoring_service.pid")
            }
        }
        
        service_config_path = self.config_dir / "monitoring_service.json"
        try:
            with open(service_config_path, 'w', encoding='utf-8') as f:
                json.dump(service_config, f, indent=2, ensure_ascii=False)
            logger.info(f"✓ 监控服务配置文件创建完成: {service_config_path}")
        except Exception as e:
            logger.error(f"创建监控服务配置文件失败: {e}")
            return False
        
        # 创建启动脚本
        self.create_startup_scripts()
        
        return True
    
    def create_startup_scripts(self) -> None:
        """创建启动脚本"""
        # Windows启动脚本
        windows_script = self.project_root / "scripts" / "start_monitoring.bat"
        windows_content = """@echo off
echo Starting Monitoring Service...
cd /d "%~dp0.."
python src/core/delayed_reply_monitor.py --config config/monitoring_service.json
pause
"""
        
        try:
            with open(windows_script, 'w', encoding='utf-8') as f:
                f.write(windows_content)
            logger.info(f"✓ Windows启动脚本创建完成: {windows_script}")
        except Exception as e:
            logger.warning(f"⚠ 创建Windows启动脚本失败: {e}")
        
        # Linux启动脚本
        linux_script = self.project_root / "scripts" / "start_monitoring.sh"
        linux_content = """#!/bin/bash
echo "Starting Monitoring Service..."
cd "$(dirname "$0")/.."
python src/core/delayed_reply_monitor.py --config config/monitoring_service.json
"""
        
        try:
            with open(linux_script, 'w', encoding='utf-8') as f:
                f.write(linux_content)
            # 设置执行权限
            import stat
            linux_script.chmod(linux_script.stat().st_mode | stat.S_IEXEC)
            logger.info(f"✓ Linux启动脚本创建完成: {linux_script}")
        except Exception as e:
            logger.warning(f"⚠ 创建Linux启动脚本失败: {e}")
    
    def setup_dashboard(self) -> bool:
        """设置监控仪表板"""
        logger.info("=== 设置监控仪表板 ===")
        
        config = self.load_config()
        if not config:
            return False
        
        dashboard_config = config.get("monitoring", {}).get("dashboard", {})
        
        if not dashboard_config.get("enabled", True):
            logger.info("仪表板功能已禁用，跳过设置")
            return True
        
        # 创建仪表板配置文件
        dashboard_data = {
            "dashboard": {
                "title": "延时回复系统监控仪表板",
                "version": "1.0.0",
                "last_updated": datetime.now().isoformat(),
                "widgets": dashboard_config.get("widgets", []),
                "settings": {
                    "refresh_interval": dashboard_config.get("refresh_interval", 30),
                    "theme": dashboard_config.get("theme", "dark"),
                    "timezone": "Asia/Shanghai"
                }
            }
        }
        
        dashboard_config_path = self.config_dir / "dashboard_config.json"
        try:
            with open(dashboard_config_path, 'w', encoding='utf-8') as f:
                json.dump(dashboard_data, f, indent=2, ensure_ascii=False)
            logger.info(f"✓ 仪表板配置文件创建完成: {dashboard_config_path}")
        except Exception as e:
            logger.error(f"创建仪表板配置文件失败: {e}")
            return False
        
        # 创建Web仪表板目录
        web_dashboard_dir = self.project_root / "src" / "web" / "static" / "dashboard"
        web_dashboard_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建仪表板HTML文件
        dashboard_html = web_dashboard_dir / "index.html"
        html_content = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>延时回复系统监控仪表板</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.8.1/font/bootstrap-icons.css" rel="stylesheet">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        body { background-color: #1a1a1a; color: #f8f9fa; }
        .card { background-color: #2d2d2d; border: 1px solid #444; }
        .card-header { background-color: #3d3d3d; border-bottom: 1px solid #444; }
        .status-healthy { color: #28a745; }
        .status-warning { color: #ffc107; }
        .status-critical { color: #dc3545; }
        .metric-value { font-size: 1.5rem; font-weight: bold; }
        .metric-label { color: #aaa; font-size: 0.9rem; }
    </style>
</head>
<body>
    <div class="container-fluid py-3">
        <div class="row mb-3">
            <div class="col">
                <h1><i class="bi bi-graph-up"></i> 延时回复系统监控仪表板</h1>
                <p class="text-muted">实时监控系统状态和性能指标</p>
            </div>
            <div class="col-auto">
                <div class="d-flex align-items-center">
                    <span class="me-2">最后更新:</span>
                    <span id="last-updated">--:--:--</span>
                    <button class="btn btn-sm btn-outline-secondary ms-3" onclick="refreshDashboard()">
                        <i class="bi bi-arrow-clockwise"></i> 刷新
                    </button>
                </div>
            </div>
        </div>
        
        <div class="row" id="dashboard-widgets">
            <!-- 动态加载仪表板组件 -->
            <div class="col-12 text-center py-5">
                <div class="spinner-border text-primary" role="status">
                    <span class="visually-hidden">加载中...</span>
                </div>
                <p class="mt-2">正在加载仪表板...</p>
            </div>
        </div>
        
        <div class="row mt-4">
            <div class="col-12">
                <div class="card">
                    <div class="card-header">
                        <h5 class="mb-0"><i class="bi bi-clock-history"></i> 系统状态概览</h5>
                    </div>
                    <div class="card-body">
                        <div class="row" id="system-status">
                            <!-- 系统状态信息动态加载 -->
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        // 仪表板JavaScript代码
        const dashboardConfigUrl = '/api/dashboard/config';
        const metricsUrl = '/api/metrics/recent';
        const alertsUrl = '/api/alerts/active';
        
        async function loadDashboard() {
            try {
                // 加载配置
                const configResponse = await fetch(dashboardConfigUrl);
                const config = await configResponse.json();
                
                // 加载数据
                const metricsResponse = await fetch(metricsUrl);
                const metrics = await metricsResponse.json();
                
                const alertsResponse = await fetch(alertsUrl);
                const alerts = await alertsResponse.json();
                
                // 更新界面
                updateDashboard(config, metrics, alerts);
                updateLastUpdated();
                
            } catch (error) {
                console.error('加载仪表板失败:', error);
                document.getElementById('dashboard-widgets').innerHTML = 
                    '<div class="col-12"><div class="alert alert-danger">加载仪表板失败: ' + error.message + '</div></div>';
            }
        }
        
        function updateDashboard(config, metrics, alerts) {
            // 这里实现具体的仪表板更新逻辑
            console.log('仪表板数据:', { config, metrics, alerts });
            
            // 更新系统状态
            updateSystemStatus(metrics, alerts);
        }
        
        function updateSystemStatus(metrics, alerts) {
            const systemStatusDiv = document.getElementById('system-status');
            if (!systemStatusDiv) return;
            
            // 简单的系统状态显示
            let html = '';
            
            // 系统健康状态
            const healthyComponents = metrics.filter(m => m.metric_name === 'component_health' && m.metric_value === 1).length;
            const totalComponents = metrics.filter(m => m.metric_name === 'component_health').length;
            const healthPercentage = totalComponents > 0 ? Math.round((healthyComponents / totalComponents) * 100) : 100;
            
            html += `
                <div class="col-md-3">
                    <div class="card h-100">
                        <div class="card-body text-center">
                            <h5><i class="bi bi-heart-pulse"></i> 系统健康</h5>
                            <div class="metric-value ${healthPercentage >= 80 ? 'status-healthy' : healthPercentage >= 60 ? 'status-warning' : 'status-critical'}">
                                ${healthPercentage}%
                            </div>
                            <div class="metric-label">${healthyComponents}/${totalComponents} 个组件正常</div>
                        </div>
                    </div>
                </div>
            `;
            
            // 队列状态
            const queueSize = metrics.find(m => m.metric_name === 'queue_size')?.metric_value || 0;
            const queueStatus = queueSize < 50 ? '健康' : queueSize < 100 ? '警告' : '危险';
            const queueStatusClass = queueSize < 50 ? 'status-healthy' : queueSize < 100 ? 'status-warning' : 'status-critical';
            
            html += `
                <div class="col-md-3">
                    <div class="card h-100">
                        <div class="card-body text-center">
                            <h5><i class="bi bi-list-task"></i> 队列状态</h5>
                            <div class="metric-value ${queueStatusClass}">
                                ${queueSize}
                            </div>
                            <div class="metric-label">${queueStatus}</div>
                        </div>
                    </div>
                </div>
            `;
            
            // 错误率
            const errorRate = metrics.find(m => m.metric_name === 'error_rate')?.metric_value || 0;
            const errorRatePercent = (errorRate * 100).toFixed(1);
            const errorStatus = errorRate < 0.05 ? '健康' : errorRate < 0.1 ? '警告' : '危险';
            const errorStatusClass = errorRate < 0.05 ? 'status-healthy' : errorRate < 0.1 ? 'status-warning' : 'status-critical';
            
            html += `
                <div class="col-md-3">
                    <div class="card h-100">
                        <div class="card-body text-center">
                            <h5><i class="bi bi-exclamation-triangle"></i> 错误率</h5>
                            <div class="metric-value ${errorStatusClass}">
                                ${errorRatePercent}%
                            </div>
                            <div class="metric-label">${errorStatus}</div>
                        </div>
                    </div>
                </div>
            `;
            
            // 活跃告警
            const activeAlerts = alerts.filter(a => a.status === 'active').length;
            const alertStatus = activeAlerts === 0 ? '正常' : activeAlerts <= 3 ? '警告' : '危险';
            const alertStatusClass = activeAlerts === 0 ? 'status-healthy' : activeAlerts <= 3 ? 'status-warning' : 'status-critical';
            
            html += `
                <div class="col-md-3">
                    <div class="card h-100">
                        <div class="card-body text-center">
                            <h5><i class="bi bi-bell"></i> 活跃告警</h5>
                            <div class="metric-value ${alertStatusClass}">
                                ${activeAlerts}
                            </div>
                            <div class="metric-label">${alertStatus}</div>
                        </div>
                    </div>
                </div>
            `;
            
            systemStatusDiv.innerHTML = html;
        }
        
        function updateLastUpdated() {
            const now = new Date();
            const timeString = now.toLocaleTimeString('zh-CN');
            document.getElementById('last-updated').textContent = timeString;
        }
        
        function refreshDashboard() {
            document.getElementById('dashboard-widgets').innerHTML =
                '<div class="col-12 text-center py-3"><div class="spinner-border text-primary" role="status"></div><p class="mt-2">刷新中...</p></div>';
            loadDashboard();
        }
        
        // 页面加载时初始化
        document.addEventListener('DOMContentLoaded', function() {
            loadDashboard();
            // 每30秒自动刷新
            setInterval(loadDashboard, 30000);
        });
        
        function refreshDashboard() {
            document.getElementById('dashboard-widgets').innerHTML =
                '<div class="col-12 text-center py-3"><div class="spinner-border text-primary" role="status"></div><p class="mt-2">刷新中...</p></div>';
            loadDashboard();
        }
    </script>
</body>
</html>
"""
        
        try:
            with open(dashboard_html, 'w', encoding='utf-8') as f:
                f.write(html_content)
            logger.info(f"✓ 仪表板HTML文件创建完成: {dashboard_html}")
        except Exception as e:
            logger.error(f"创建仪表板HTML文件失败: {e}")
            return False
        
        return True
    
    def validate_monitoring_setup(self) -> bool:
        """验证监控设置"""
        logger.info("=== 验证监控设置 ===")
        
        validations = []
        
        # 验证配置文件
        config_files = [
            self.monitoring_config_path,
            self.config_dir / "monitoring_service.json",
            self.config_dir / "dashboard_config.json",
        ]
        
        for config_file in config_files:
            if config_file.exists():
                try:
                    with open(config_file, 'r', encoding='utf-8') as f:
                        json.load(f)
                    logger.info(f"✓ 配置文件验证通过: {config_file.name}")
                    validations.append(True)
                except Exception as e:
                    logger.error(f"✗ 配置文件验证失败: {config_file.name} - {e}")
                    validations.append(False)
            else:
                logger.warning(f"⚠ 配置文件不存在: {config_file.name}")
                validations.append(False)
        
        # 验证数据库文件
        db_files = [self.monitoring_db_path, self.alerts_db_path]
        
        for db_file in db_files:
            if db_file.exists():
                try:
                    conn = sqlite3.connect(db_file)
                    cursor = conn.cursor()
                    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                    tables = cursor.fetchall()
                    conn.close()
                    
                    if tables:
                        logger.info(f"✓ 数据库验证通过: {db_file.name} ({len(tables)} 张表)")
                        validations.append(True)
                    else:
                        logger.warning(f"⚠ 数据库为空: {db_file.name}")
                        validations.append(False)
                except Exception as e:
                    logger.error(f"✗ 数据库验证失败: {db_file.name} - {e}")
                    validations.append(False)
            else:
                logger.warning(f"⚠ 数据库文件不存在: {db_file.name}")
                validations.append(False)
        
        # 验证监控器脚本
        monitor_script = self.project_root / "src" / "core" / "delayed_reply_monitor.py"
        if monitor_script.exists():
            logger.info(f"✓ 监控器脚本存在: {monitor_script}")
            validations.append(True)
        else:
            logger.error(f"✗ 监控器脚本不存在: {monitor_script}")
            validations.append(False)
        
        return all(validations)
    
    def setup(self) -> bool:
        """执行完整监控设置流程"""
        logger.info("开始设置延时回复功能监控系统")
        
        steps = [
            ("初始化监控数据库", self.init_database),
            ("设置告警规则", self.setup_alert_rules),
            ("设置监控服务", self.setup_monitoring_service),
            ("设置监控仪表板", self.setup_dashboard),
            ("验证监控设置", self.validate_monitoring_setup),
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
            logger.info("监控设置成功完成!")
            logger.info(f"{'='*50}")
            logger.info("监控系统已成功设置并配置完成。")
            logger.info("")
            logger.info("下一步操作:")
            logger.info("1. 启动监控服务: python scripts/start_monitoring.bat (Windows)")
            logger.info("2. 或: bash scripts/start_monitoring.sh (Linux/Mac)")
            logger.info("3. 访问监控仪表板: http://localhost:5000/dashboard")
            logger.info("4. 查看监控状态: python src/core/delayed_reply_monitor.py --status")
        else:
            logger.error(f"\n{'='*50}")
            logger.error("监控设置失败!")
            logger.error(f"{'='*50}")
            logger.error("请检查上述错误信息并修复问题后重试。")
        
        return success
    
    def start_monitoring(self) -> bool:
        """启动监控服务"""
        logger.info("=== 启动监控服务 ===")
        
        monitor_script = self.project_root / "src" / "core" / "delayed_reply_monitor.py"
        if not monitor_script.exists():
            logger.error(f"监控器脚本不存在: {monitor_script}")
            return False
        
        try:
            import subprocess
            import sys
            
            # 在后台启动监控服务
            cmd = [sys.executable, str(monitor_script), "--daemon"]
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8'
            )
            
            # 等待几秒检查是否启动成功
            time.sleep(3)
            
            if process.poll() is None:
                logger.info("✓ 监控服务启动成功 (PID: {})".format(process.pid))
                
                # 保存PID文件
                pid_file = self.data_dir / "monitoring_service.pid"
                with open(pid_file, 'w', encoding='utf-8') as f:
                    f.write(str(process.pid))
                
                return True
            else:
                stdout, stderr = process.communicate()
                logger.error(f"✗ 监控服务启动失败")
                if stderr:
                    logger.error(f"错误输出: {stderr}")
                return False
                
        except Exception as e:
            logger.error(f"启动监控服务异常: {e}")
            return False
    
    def check_status(self) -> bool:
        """检查监控状态"""
        logger.info("=== 检查监控状态 ===")
        
        status_checks = []
        
        # 检查配置文件
        if self.monitoring_config_path.exists():
            logger.info("✓ 监控配置文件存在")
            status_checks.append(True)
        else:
            logger.error("✗ 监控配置文件不存在")
            status_checks.append(False)
        
        # 检查数据库文件
        if self.monitoring_db_path.exists():
            try:
                conn = sqlite3.connect(self.monitoring_db_path)
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM metrics")
                metric_count = cursor.fetchone()[0]
                conn.close()
                logger.info(f"✓ 监控数据库存在 ({metric_count} 条指标记录)")
                status_checks.append(True)
            except Exception as e:
                logger.error(f"✗ 监控数据库检查失败: {e}")
                status_checks.append(False)
        else:
            logger.error("✗ 监控数据库不存在")
            status_checks.append(False)
        
        # 检查告警数据库
        if self.alerts_db_path.exists():
            try:
                conn = sqlite3.connect(self.alerts_db_path)
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM alert_rules")
                rule_count = cursor.fetchone()[0]
                conn.close()
                logger.info(f"✓ 告警数据库存在 ({rule_count} 条告警规则)")
                status_checks.append(True)
            except Exception as e:
                logger.error(f"✗ 告警数据库检查失败: {e}")
                status_checks.append(False)
        else:
            logger.error("✗ 告警数据库不存在")
            status_checks.append(False)
        
        # 检查PID文件
        pid_file = self.data_dir / "monitoring_service.pid"
        if pid_file.exists():
            try:
                with open(pid_file, 'r', encoding='utf-8') as f:
                    pid = int(f.read().strip())
                
                import psutil
                if psutil.pid_exists(pid):
                    logger.info(f"✓ 监控服务正在运行 (PID: {pid})")
                    status_checks.append(True)
                else:
                    logger.warning(f"⚠ 监控服务PID存在但进程未运行 (PID: {pid})")
                    status_checks.append(False)
            except Exception as e:
                logger.error(f"✗ 检查监控服务进程失败: {e}")
                status_checks.append(False)
        else:
            logger.warning("⚠ 监控服务未运行 (PID文件不存在)")
            status_checks.append(False)
        
        return all(status_checks)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="延时回复功能监控设置脚本")
    parser.add_argument(
        "--init",
        action="store_true",
        help="初始化监控系统"
    )
    parser.add_argument(
        "--start",
        action="store_true",
        help="启动监控服务"
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="检查监控状态"
    )
    parser.add_argument(
        "--setup",
        action="store_true",
        help="执行完整监控设置（包括初始化、配置和启动）"
    )
    
    args = parser.parse_args()
    
    setup = MonitoringSetup()
    
    if args.init:
        # 只初始化
        success = setup.init_database() and setup.setup_alert_rules()
        return 0 if success else 1
    
    elif args.start:
        # 只启动
        success = setup.start_monitoring()
        return 0 if success else 1
    
    elif args.status:
        # 检查状态
        success = setup.check_status()
        return 0 if success else 1
    
    elif args.setup:
        # 完整设置
        success = setup.setup()
        if success:
            logger.info("\n正在启动监控服务...")
            success = setup.start_monitoring()
        return 0 if success else 1
    
    else:
        # 默认执行完整设置
        logger.info("未指定参数，执行完整监控设置")
        success = setup.setup()
        return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())