import sqlite3
import os

def check_database(db_path):
    print(f"\n检查数据库: {db_path}")
    if not os.path.exists(db_path):
        print(f"  数据库文件不存在: {db_path}")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 检查reply_queue表是否存在
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
        if cursor.fetchone():
            print("  reply_queue表存在")
            
            # 获取任务总数
            cursor.execute("SELECT COUNT(*) FROM reply_queue")
            count = cursor.fetchone()[0]
            print(f"  任务总数: {count}")
            
            # 获取任务状态分布
            cursor.execute("SELECT status, COUNT(*) FROM reply_queue GROUP BY status")
            status_counts = cursor.fetchall()
            print("  任务状态分布:")
            for status, cnt in status_counts:
                print(f"    {status}: {cnt}")
            
            # 获取所有任务ID
            cursor.execute("SELECT id, status, created_at FROM reply_queue ORDER BY id")
            tasks = cursor.fetchall()
            print(f"  所有任务ID (共{len(tasks)}个):")
            for task in tasks[:20]:  # 只显示前20个
                print(f"    ID: {task[0]}, Status: {task[1]}, Created: {task[2]}")
            if len(tasks) > 20:
                print(f"    ... 还有{len(tasks)-20}个任务")
            
            # 检查是否有ID为1049或1052的任务
            cursor.execute("SELECT id, status, created_at FROM reply_queue WHERE id IN (1049, 1052)")
            specific_tasks = cursor.fetchall()
            if specific_tasks:
                print("  找到用户提到的任务:")
                for task in specific_tasks:
                    print(f"    ID: {task[0]}, Status: {task[1]}, Created: {task[2]}")
            else:
                print("  未找到ID为1049或1052的任务")
        else:
            print("  reply_queue表不存在")
        
        conn.close()
    except Exception as e:
        print(f"  检查数据库时出错: {e}")

if __name__ == "__main__":
    # 检查所有数据库文件
    data_dir = "data"
    if os.path.exists(data_dir):
        db_files = [
            "data/email_history.db",
            "data/email_history_default.db", 
            "data/email_history_mingwu_yingxing.db",
            "data/test_email_history.db"
        ]
        
        for db_file in db_files:
            check_database(db_file)
    else:
        print("data目录不存在")