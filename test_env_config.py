#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
环境变量配置测试
验证DeepSeek API密钥是否正确加载
"""

import os
import sys
import logging

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.services.deepseek_service import DeepSeekService

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_environment_variables():
    """测试环境变量"""
    print("=" * 80)
    print("环境变量配置测试")
    print("=" * 80)
    
    # 1. 检查.env文件
    print("\n[步骤1] 检查.env文件...")
    env_path = ".env"
    if os.path.exists(env_path):
        print(f"  [OK] .env文件存在: {env_path}")
        with open(env_path, 'r', encoding='utf-8') as f:
            content = f.read()
            print(f"      文件内容:")
            for line in content.split('\n'):
                if line.strip() and not line.strip().startswith('#'):
                    print(f"        {line}")
    else:
        print(f"  [FAIL] .env文件不存在: {env_path}")
    
    # 2. 检查环境变量
    print("\n[步骤2] 检查环境变量...")
    deepseek_key = os.getenv("DEEPSEEK_API_KEY")
    if deepseek_key:
        print(f"  [OK] DEEPSEEK_API_KEY环境变量已设置")
        print(f"      密钥长度: {len(deepseek_key)} 字符")
        print(f"      密钥前缀: {deepseek_key[:10]}...")
    else:
        print(f"  [FAIL] DEEPSEEK_API_KEY环境变量未设置")
        
    timezone = os.getenv("TIMEZONE")
    if timezone:
        print(f"  [OK] TIMEZONE环境变量: {timezone}")
    else:
        print(f"  [WARN] TIMEZONE环境变量未设置")
        
    mcp_url = os.getenv("MCP_SERVER_URL")
    if mcp_url:
        print(f"  [OK] MCP_SERVER_URL环境变量: {mcp_url}")
    else:
        print(f"  [WARN] MCP_SERVER_URL环境变量未设置")
    
    # 3. 测试DeepSeek服务初始化
    print("\n[步骤3] 测试DeepSeek服务初始化...")
    try:
        service = DeepSeekService()
        if service.api_key:
            print(f"  [OK] DeepSeek服务初始化成功")
            print(f"      API密钥已加载: {service.api_key[:10]}...")
        else:
            print(f"  [FAIL] DeepSeek服务初始化失败: API密钥为空")
    except Exception as e:
        print(f"  [FAIL] DeepSeek服务初始化异常: {e}")
    
    # 4. 测试API状态检查
    print("\n[步骤4] 测试DeepSeek API状态检查...")
    try:
        if service.api_key:
            print(f"  正在检查API状态...")
            api_status = service.check_api_status()
            if api_status:
                print(f"  [OK] DeepSeek API状态检查成功")
            else:
                print(f"  [FAIL] DeepSeek API状态检查失败")
        else:
            print(f"  [SKIP] API密钥未设置，跳过状态检查")
    except Exception as e:
        print(f"  [FAIL] API状态检查异常: {e}")
    
    # 5. 测试回复生成（降级模式）
    print("\n[步骤5] 测试回复生成（降级模式）...")
    try:
        if service.api_key:
            print(f"  正在生成测试回复...")
            test_prompt = "你好，请用中文回复。"
            response = service.generate_response(test_prompt)
            if response and "抱歉" not in response:
                print(f"  [OK] 回复生成成功")
                print(f"      回复长度: {len(response)} 字符")
                print(f"      回复预览: {response[:100]}...")
            else:
                print(f"  [WARN] 回复生成降级模式")
                print(f"      回复内容: {response}")
        else:
            print(f"  [SKIP] API密钥未设置，跳过回复生成")
    except Exception as e:
        print(f"  [FAIL] 回复生成异常: {e}")
    
    print("\n" + "=" * 80)
    print("测试完成")
    print("=" * 80)

if __name__ == "__main__":
    test_environment_variables()