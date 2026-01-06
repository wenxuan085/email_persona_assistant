import sqlite3
import sys

def check_reply_queue():
    conn = sqlite3.connect('data/email_history.db')
    cursor = conn.cursor()
    
    # 检查表结构
    cursor.execute("PRAGMA table_info(reply_queue)")
    columns = cursor.fetchall()
    print("reply_queue表结构:")
    for col in columns:
        print(f"  {col[1]} ({col[2]})")
    
    # 检查所有任务
    cursor.execute("SELECT id, status, sender_email, subject FROM reply_queue ORDER BY id")
    rows = cursor.fetchall()
    print(f"\n总共找到 {len(rows)} 个任务:")
    
    for row in rows:
        print(f"  ID: {row[0]}, Status: {row[1]}, Sender: {row[2]}, Subject: {row[3][:50] if row[3] else '无主题'}")
    
    # 检查pending状态的任务
    cursor.execute('SELECT id, status, sender_email, subject FROM reply_queue WHERE status="pending"')
    pending_rows = cursor.fetchall()
    print(f"\n找到 {len(pending_rows)} 个pending状态的任务:")
    
    for row in pending_rows:
        print(f"  ID: {row[0]}, Status: {row[1]}, Sender: {row[2]}, Subject: {row[3][:50] if row[3] else '无主题'}")
    
    # 检查不存在的任务ID（比如queue_1052）
    cursor.execute('SELECT id FROM reply_queue WHERE id=1052')
    task_1052 = cursor.fetchone()
    print(f"\n任务ID 1052 是否存在: {'是' if task_1052 else '否'}")
    
    conn.close()

if __name__ == "__main__":
    check_reply_queue()