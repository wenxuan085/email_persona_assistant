import sqlite3
import sys

def check_tables(db_path):
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 获取所有表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        print(f"数据库: {db_path}")
        print(f"表列表:")
        for table in tables:
            print(f"  - {table[0]}")
        
        # 检查task_metadata表是否存在
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='task_metadata'")
        if cursor.fetchone():
            print("✓ task_metadata表存在")
            # 检查表结构
            cursor.execute("PRAGMA table_info(task_metadata)")
            columns = cursor.fetchall()
            print("  表结构:")
            for col in columns:
                print(f"    {col[1]} ({col[2]})")
        else:
            print("✗ task_metadata表不存在")
            
        conn.close()
        return True
    except Exception as e:
        print(f"错误: {e}")
        return False

if __name__ == "__main__":
    # 检查所有数据库文件
    import os
    data_dir = "data"
    if os.path.exists(data_dir):
        for file in os.listdir(data_dir):
            if file.endswith(".db"):
                db_path = os.path.join(data_dir, file)
                print("\n" + "="*60)
                check_tables(db_path)
    else:
        print("data目录不存在")