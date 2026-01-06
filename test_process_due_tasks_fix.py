#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试DelayedReplyIntegrator.process_due_tasks方法修复
"""

import sys
import os
import logging
from datetime import datetime, timedelta

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_process_due_tasks_method():
    """测试process_due_tasks方法是否存在且可调用"""
    try:
        from src.core.delayed_reply_integrator import DelayedReplyIntegrator
        
        logger.info("✅ 成功导入DelayedReplyIntegrator类")
        
        # 创建测试实例（使用模拟数据库路径）
        test_db_path = ":memory:"  # 使用内存数据库进行测试
        integrator = DelayedReplyIntegrator(test_db_path)
        
        logger.info("✅ DelayedReplyIntegrator实例创建成功")
        
        # 检查process_due_tasks方法是否存在
        if hasattr(integrator, 'process_due_tasks'):
            logger.info("✅ process_due_tasks方法存在")
            
            # 检查方法是否可调用
            if callable(integrator.process_due_tasks):
                logger.info("✅ process_due_tasks方法是可调用的")
                
                # 测试方法签名
                import inspect
                sig = inspect.signature(integrator.process_due_tasks)
                params = list(sig.parameters.keys())
                
                logger.info(f"✅ 方法参数: {params}")
                
                # 检查是否有limit参数
                if 'limit' in params:
                    logger.info("✅ 方法包含limit参数")
                    
                    # 尝试调用方法（由于没有实际任务，应该返回0）
                    try:
                        result = integrator.process_due_tasks(limit=5)
                        logger.info(f"✅ 方法调用成功，返回结果: {result}")
                        
                        # 检查返回类型
                        if isinstance(result, int):
                            logger.info("✅ 方法返回整数类型")
                            return True
                        else:
                            logger.error(f"❌ 方法返回类型错误: {type(result)}，期望int")
                            return False
                    except Exception as e:
                        logger.error(f"❌ 方法调用失败: {e}")
                        return False
                else:
                    logger.error("❌ 方法缺少limit参数")
                    return False
            else:
                logger.error("❌ process_due_tasks方法不可调用")
                return False
        else:
            logger.error("❌ process_due_tasks方法不存在")
            return False
            
    except Exception as e:
        logger.error(f"❌ 测试过程中发生异常: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_email_handler_integration():
    """测试email_handler.py中的集成调用"""
    try:
        # 读取email_handler.py文件，检查是否调用了process_due_tasks
        email_handler_path = os.path.join("src", "core", "email_handler.py")
        with open(email_handler_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 检查是否包含对process_due_tasks的调用
        if 'process_due_tasks' in content:
            logger.info("✅ email_handler.py中包含process_due_tasks调用")
            
            # 查找具体的调用位置
            lines = content.split('\n')
            for i, line in enumerate(lines):
                if 'process_due_tasks' in line:
                    logger.info(f"✅ 第{i+1}行: {line.strip()}")
            
            return True
        else:
            logger.error("❌ email_handler.py中未找到process_due_tasks调用")
            return False
            
    except Exception as e:
        logger.error(f"❌ 检查email_handler.py失败: {e}")
        return False

def test_method_signature():
    """测试方法签名是否符合要求"""
    try:
        from src.core.delayed_reply_integrator import DelayedReplyIntegrator
        
        # 获取方法
        method = DelayedReplyIntegrator.process_due_tasks
        
        # 检查方法文档字符串
        if method.__doc__:
            logger.info("✅ 方法有文档字符串")
            # 检查文档中是否包含重要信息
            doc_lower = method.__doc__.lower()
            if 'limit' in doc_lower and 'return' in doc_lower:
                logger.info("✅ 文档字符串包含limit参数和返回说明")
            else:
                logger.warning("⚠️ 文档字符串可能不完整")
        else:
            logger.warning("⚠️ 方法缺少文档字符串")
        
        # 检查方法实现
        import inspect
        source = inspect.getsource(method)
        
        # 检查是否处理了异常
        if 'try:' in source and 'except' in source:
            logger.info("✅ 方法包含异常处理")
        else:
            logger.warning("⚠️ 方法可能缺少异常处理")
        
        # 检查是否调用了task_scheduler
        if 'self.task_scheduler' in source:
            logger.info("✅ 方法使用了task_scheduler组件")
        else:
            logger.warning("⚠️ 方法可能未正确使用task_scheduler")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ 测试方法签名失败: {e}")
        return False

def main():
    """主测试函数"""
    logger.info("=" * 60)
    logger.info("开始测试DelayedReplyIntegrator.process_due_tasks方法修复")
    logger.info("=" * 60)
    
    tests = [
        ("process_due_tasks方法存在性测试", test_process_due_tasks_method),
        ("email_handler集成测试", test_email_handler_integration),
        ("方法签名测试", test_method_signature),
    ]
    
    passed_tests = 0
    total_tests = len(tests)
    
    for test_name, test_func in tests:
        logger.info(f"\n🔍 运行测试: {test_name}")
        try:
            if test_func():
                logger.info(f"✅ {test_name} 通过")
                passed_tests += 1
            else:
                logger.error(f"❌ {test_name} 失败")
        except Exception as e:
            logger.error(f"❌ {test_name} 异常: {e}")
    
    logger.info("\n" + "=" * 60)
    logger.info(f"测试结果: {passed_tests}/{total_tests} 通过")
    
    if passed_tests == total_tests:
        logger.info("🎉 所有测试通过！修复成功。")
        return 0
    else:
        logger.error("💥 部分测试失败，需要进一步检查。")
        return 1

if __name__ == "__main__":
    sys.exit(main())