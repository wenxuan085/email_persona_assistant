#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查发件人白名单配置
"""

import sqlite3
import os

def check_senders_whitelist():
    db_path = "data/email_history_mingwu_yingxing.db"
    
    # 检查白名单文件
    whitelist_path = "config/senders.txt"
    if not os.path.exists(whitelist_path):
        print(f"白名单文件不存在: {whitelist_path}")
        # 检查其他可能的位置
        whitelist_path = "config/senders.txt"
        if not os.path.exists(whitelist_path):
            print("未找到白名单文件")
            return
    
    # 读取白名单
    with open(whitelist_path, 'r', encoding='utf-8') as f:
        whitelist = [line.strip() for line in f if line.strip() and not line.startswith('#')]
    
    print(f"白名单中的发件人数量: {len(whitelist)}")
    print("白名单内容:")
    for i, sender in enumerate(whitelist[:10]):  # 显示前10个
        print(f"  {i+1}. {sender}")
    if len(whitelist) > 10:
        print(f"  ... 还有 {len(whitelist)-10} 个")
    
    # 连接数据库
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 获取所有待处理任务的发件人
    cursor.execute("""
        SELECT DISTINCT sender_email, COUNT(*) as count
        FROM reply_queue 
        WHERE status IN ('pending', 'urgent_pending')
        GROUP BY sender_email
        ORDER BY count DESC
    """)
    sender_rows = cursor.fetchall()
    
    print(f"\n待处理任务中的发件人（共 {len(sender_rows)} 个不同的发件人）:")
    
    whitelisted_senders = []
    non_whitelisted_senders = []
    
    for sender_email, count in sender_rows:
        # 检查是否在白名单中
        is_whitelisted = False
        for whitelist_entry in whitelist:
            # 白名单可能包含完整邮箱或域名
            if whitelist_entry in sender_email:
                is_whitelisted = True
                break
        
        if is_whitelisted:
            whitelisted_senders.append((sender_email, count))
        else:
            non_whitelisted_senders.append((sender_email, count))
    
    print(f"\n白名单内的发件人（{len(whitelisted_senders)} 个）:")
    for sender_email, count in whitelisted_senders:
        print(f"  {sender_email}: {count} 个任务")
    
    print(f"\n非白名单的发件人（{len(non_whitelisted_senders)} 个）:")
    for sender_email, count in non_whitelisted_senders:
        print(f"  {sender_email}: {count} 个任务")
    
    # 检查非白名单发件人的具体任务
    if non_whitelisted_senders:
        print(f"\n非白名单发件人的具体任务:")
        for sender_email, _ in non_whitelisted_senders:
            cursor.execute("""
                SELECT id, subject, scheduled_reply_time, status
                FROM reply_queue 
                WHERE status IN ('pending', 'urgent_pending')
                AND sender_email = ?
                LIMIT 3
            """, (sender_email,))
            tasks = cursor.fetchall()
            
            print(f"\n发件人: {sender_email}")
            for task in tasks:
                print(f"  ID: {task[0]}, 主题: {task[1]}, 计划时间: {task[2]}, 状态: {task[3]}")
    
    conn.close()
    
    # 总结
    print(f"\n=== 总结 ===")
    print(f"白名单发件人数量: {len(whitelisted_senders)}")
    print(f"非白名单发件人数量: {len(non_whitelisted_senders)}")
    print(f"总待处理任务数: {sum(count for _, count in sender_rows)}")
    
    if non_whitelisted_senders:
        print(f"\n⚠️  发现非白名单发件人的任务！")
        print(f"这可能解释了'非白邮箱邮件在队列中'的问题。")

if __name__ == "__main__":
    check_senders_whitelist()