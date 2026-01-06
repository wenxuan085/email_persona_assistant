#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试回复内容生成
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent
sys.path.append(str(PROJECT_ROOT / "src"))

# 从数据库中获取subject
import sqlite3
db_path = PROJECT_ROOT / "data" / "email_history.db"
conn = sqlite3.connect(str(db_path))
cursor = conn.cursor()

cursor.execute("SELECT subject FROM reply_queue WHERE id = 1")
task = cursor.fetchone()

if task:
    subject = task[0]
    print(f"原始subject: {subject}")
    print(f"subject类型: {type(subject)}")
    print(f"subject长度: {len(subject)}")
    
    # 尝试解码
    try:
        subject_decoded = subject
        print(f"subject解码成功: {subject_decoded[:50]}...")
    except Exception as e:
        print(f"subject解码失败: {e}")
        # 尝试使用不同的编码
        try:
            subject_decoded = subject.encode('latin-1').decode('utf-8')
            print(f"使用latin-1->utf-8解码: {subject_decoded[:50]}...")
        except Exception as e2:
            print(f"latin-1->utf-8解码也失败: {e2}")
            subject_decoded = "解码失败"
    
    # 生成回复内容
    reply_content = f"""您好，

感谢您的邮件。

主题：{subject_decoded}

我已经收到您的邮件，并会尽快处理。如果您有任何紧急问题，请随时联系我。

祝好，
邮件助手

[自动回复 - 队列处理]"""
    
    print(f"\n生成的回复内容:")
    print(f"reply_content类型: {type(reply_content)}")
    print(f"reply_content长度: {len(reply_content)}")
    print(f"reply_content[:100]: {reply_content[:100]}")
    
    # 检查reply_content是否为空
    if reply_content:
        print(f"reply_content不为空")
    else:
        print(f"reply_content为空")
        
    # 检查reply_content[:500]
    print(f"reply_content[:500]长度: {len(reply_content[:500])}")
    
else:
    print("未找到任务")

conn.close()