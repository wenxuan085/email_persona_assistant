import sqlite3

def check_reply_queue():
    conn = sqlite3.connect('data/email_history.db')
    cursor = conn.cursor()
    
    # 检查表是否存在
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
    if cursor.fetchone():
        print("reply_queue表存在")
        
        # 获取任务总数
        cursor.execute("SELECT COUNT(*) FROM reply_queue")
        count = cursor.fetchone()[0]
        print(f"reply_queue中的任务总数: {count}")
        
        # 获取任务状态分布
        cursor.execute("SELECT status, COUNT(*) FROM reply_queue GROUP BY status")
        status_counts = cursor.fetchall()
        print("任务状态分布:")
        for status, count in status_counts:
            print(f"  {status}: {count}")
        
        # 获取一些示例任务
        cursor.execute("SELECT id, status, created_at FROM reply_queue LIMIT 5")
        tasks = cursor.fetchall()
        print("示例任务:")
        for task in tasks:
            print(f"  ID: {task[0]}, Status: {task[1]}, Created: {task[2]}")
    else:
        print("reply_queue表不存在")
    
    conn.close()

if __name__ == "__main__":
    check_reply_queue()