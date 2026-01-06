# 一次性测试和修复脚本清理计划

## 清理原则
1. 保留核心测试框架（tests/目录下的正规测试）
2. 删除一次性验证脚本
3. 删除已完成的迁移脚本
4. 删除临时修复脚本
5. 保留仍在使用的监控和工具脚本

## 需要删除的文件清单

### 根目录测试文件（一次性脚本）
1. `test_account_fix.py` - 账户修复测试
2. `test_all_fixes_integration.py` - 所有修复集成测试
3. `test_backward_compatibility.py` - 向后兼容性测试
4. `test_cooldown_mechanism.py` - 冷却机制测试
5. `test_email_count_verification.py` - 邮件计数验证测试
6. `test_final_verification.py` - 最终验证测试
7. `test_fix_email_handler.py` - 邮件处理器修复测试
8. `test_fix_verification_fixed.py` - 修复验证测试（修复版）
9. `test_fix_verification.py` - 修复验证测试
10. `test_interruption_fix.py` - 中断修复测试
11. `test_logging_verification.py` - 日志验证测试
12. `test_mcp_connection.py` - MCP连接测试
13. `test_mcp_memory_function.py` - MCP内存功能测试
14. `test_original_error_scenario.py` - 原始错误场景测试
15. `test_outlook_fix_simple.py` - Outlook修复简单测试
16. `test_outlook_fix.py` - Outlook修复测试
17. `test_persona_fix_verification.py` - 人设修复验证
18. `test_persona_fix.py` - 人设修复测试
19. `test_persona_reply_verification.py` - 人设回复验证
20. `test_persona_selection.py` - 人设选择测试
21. `test_queue_manager_fix.py` - 队列管理器修复测试
22. `test_queue_manager_simple.py` - 队列管理器简单测试
23. `test_random_delay_calculation.py` - 随机延迟计算测试
24. `test_random_delay_integration.py` - 随机延迟集成测试
25. `test_salutation_integration.py` - 称呼集成测试
26. `test_scheduler_integration.py` - 调度器集成测试
27. `test_senders_file_path_fix_verification.py` - 发件人文件路径修复验证
28. `test_simple_fix.py` - 简单修复测试
29. `test_simplified_migration.py` - 简化模型迁移测试
30. `test_smart_salutation.py` - 智能称呼测试
31. `test_subject_fix_verification.py` - 主题修复验证
32. `test_subject_fix.py` - 主题修复测试
33. `test_timestamp_fix.py` - 时间戳修复测试

### scripts目录脚本
1. `scripts/migrate_configs.py` - 配置迁移脚本（已完成使命）
2. `scripts/migrate_to_delayed_reply.py` - 延时回复迁移脚本（已完成使命）
3. `scripts/migrate_to_simplified_model.py` - 简化模型迁移脚本（已完成使命）
4. `scripts/migrate_to_user_oriented.py` - 用户导向迁移脚本（已完成使命）
5. `scripts/simple_integration_test.py` - 简单集成测试（一次性测试）
6. `scripts/test_config_extension.py` - 配置扩展测试（一次性测试）
7. `scripts/test_delayed_reply_integration.py` - 延时回复集成测试（一次性测试）
8. `scripts/test_delayed_reply_phase2.py` - 延时回复第二阶段测试（一次性测试）
9. `scripts/test_outlook_com.py` - Outlook.com测试（一次性测试）

### 其他一次性文件
1. `config/rollback_simplified_migration.py` - 简化模型回滚脚本（已完成使命）
2. `mock_mcp_server.py` - 模拟MCP服务器（一次性测试工具）

## 需要保留的文件

### 根目录保留文件
1. `test_api_endpoints.py` - API端点测试（仍在使用的功能测试）
2. `test_frontend_persona_function.py` - 前端人设功能测试（仍在使用的功能测试）
3. `check_logs.py` - 日志检查工具（仍在使用的工具）
4. `reproduce_error.py` - 错误重现工具（仍在使用的工具）
5. `validate_configs.py` - 配置验证工具（仍在使用的工具）
6. `tests/`目录下的所有正规测试文件

### scripts目录保留文件
1. `scripts/check_environment.py` - 环境检查脚本（仍在使用的工具）
2. `scripts/config_manager.py` - 配置管理器（仍在使用的工具）
3. `scripts/deploy_delayed_reply.py` - 延时回复部署（仍在使用的部署脚本）
4. `scripts/export_config.py` - 配置导出（仍在使用的工具）
5. `scripts/full_deploy_delayed_reply.py` - 完整延时回复部署（仍在使用的部署脚本）
6. `scripts/import_config.py` - 配置导入（仍在使用的工具）
7. `scripts/monitor_frontend_simplification.py` - 前端简化监控（仍在使用的监控脚本）
8. `scripts/rollback_delayed_reply.py` - 延时回复回滚（仍在使用的回滚脚本）
9. `scripts/setup_monitoring.py` - 监控设置（仍在使用的工具）
10. `scripts/verify_delayed_reply_system.py` - 延时回复系统验证（仍在使用的验证工具）
11. `scripts/install_service.bat` - 服务安装脚本（仍在使用的部署脚本）
12. `scripts/setup_oauth.bat` - OAuth设置脚本（仍在使用的部署脚本）
13. `scripts/uninstall_service.bat` - 服务卸载脚本（仍在使用的部署脚本）

## 清理后项目结构概述
清理后，项目将更加整洁，只保留：
1. 核心源代码（src/目录）
2. 正规测试框架（tests/目录）
3. 仍在使用的工具和监控脚本
4. 配置文件和文档
5. 部署和运维脚本

## 执行计划
1. 首先备份项目（可选）
2. 按清单逐个删除文件
3. 验证删除后项目功能完整性
4. 更新TODO列表和清理计划状态

## 风险控制
1. 删除前确认文件确实是一次性脚本
2. 保留所有仍在使用的核心功能测试
3. 确保删除操作不会影响Web服务运行
4. 保留所有部署和运维相关脚本