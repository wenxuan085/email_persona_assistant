#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试数据库更新
"""

import sqlite3
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).parent
db_path = PROJECT_ROOT / "data" / "email_history.db"

print(f"数据库路径: {db_path}")

conn = sqlite3.connect(str(db_path))
cursor = conn.cursor()

# 获取当前任务状态
cursor.execute("SELECT id, status, reply_content FROM reply_queue WHERE id = 1")
task = cursor.fetchone()

if task:
    task_id, status, reply_content = task
    print(f"当前任务状态:")
    print(f"  ID: {task_id}")
    print(f"  状态: {status}")
    print(f"  回复内容: {reply_content}")
    
    # 生成回复内容
    subject = "春节好"
    reply_content = f"""您好，

感谢您的邮件。

主题：{subject}

我已经收到您的邮件，并会尽快处理。如果您有任何紧急问题，请随时联系我。

祝好，
邮件助手

[自动回复 - 队列处理]"""
    
    print(f"\n生成的回复内容:")
    print(f"  类型: {type(reply_content)}")
    print(f"  长度: {len(reply_content)}")
    print(f"  前100字符: {reply_content[:100]}")
    
    # 测试数据库更新
    current_time = datetime.now().isoformat()
    
    try:
        cursor.execute("""
            UPDATE reply_queue
            SET status = 'test_sent',
                updated_at = ?,
                reply_content = ?
            WHERE id = ?
        """, (current_time, reply_content[:500], task_id))
        
        print(f"\n数据库更新执行成功")
        
        # 提交事务
        conn.commit()
        
        # 检查更新后的状态
        cursor.execute("SELECT status, reply_content FROM reply_queue WHERE id = 1")
        updated_task = cursor.fetchone()
        
        if updated_task:
            updated_status, updated_reply_content = updated_task
            print(f"更新后的任务状态:")
            print(f"  状态: {updated_status}")
            print(f"  回复内容: {updated_reply_content[:100] if updated_reply_content else 'NULL'}")
            
            # 恢复原始状态
            cursor.execute("""
                UPDATE reply_queue
                SET status = 'sent',
                    updated_at = ?,
                    reply_content = NULL
                WHERE id = ?
            """, (current_time, task_id))
            conn.commit()
            print(f"\n已恢复原始状态")
        else:
            print(f"更新后未找到任务")
            
    except Exception as e:
        print(f"数据库更新失败: {e}")
        import traceback
        traceback.print_exc()
        
else:
    print("未找到任务")

conn.close()