#!/usr/bin/env python3
import json
import sys
import os

def validate_json_file(filepath):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            json.load(f)
        return True, None
    except json.JSONDecodeError as e:
        return False, f"JSON解析错误: {e}"
    except Exception as e:
        return False, f"文件读取错误: {e}"

def main():
    config_files = [
        'config/accounts.json',
        'config/service_config.json',
        'config/persona.json',
        'config/outlook_config.json',
        'config/festivals.json',
        'config/triggers.json'
    ]
    
    all_valid = True
    print("正在验证配置文件格式...")
    print("=" * 50)
    
    for filepath in config_files:
        if not os.path.exists(filepath):
            print(f"{filepath}: [ERROR] 文件不存在")
            all_valid = False
            continue
            
        valid, error = validate_json_file(filepath)
        if valid:
            print(f"{filepath}: [OK] 格式有效")
        else:
            print(f"{filepath}: [ERROR] 格式错误 - {error}")
            all_valid = False
    
    print("=" * 50)
    
    # 检查senders.txt
    senders_file = 'config/senders.txt'
    if os.path.exists(senders_file):
        print(f"{senders_file}: [OK] 文件存在（文本文件）")
    else:
        print(f"{senders_file}: [ERROR] 文件不存在")
        all_valid = False
    
    print("=" * 50)
    
    if all_valid:
        print("所有配置文件检查通过！")
        sys.exit(0)
    else:
        print("部分配置文件存在问题，请修复。")
        sys.exit(1)

if __name__ == "__main__":
    main()