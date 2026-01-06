#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查所有数据库表结构
"""

import sqlite3
import os

def main():
    db_path = "data/email_history.db"
    
    if not os.path.exists(db_path):
        print(f"数据库文件不存在: {db_path}")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 获取所有表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = cursor.fetchall()
        
        print(f"数据库: {db_path}")
        print(f"表数量: {len(tables)}")
        print("=" * 80)
        
        for table in tables:
            table_name = table[0]
            print(f"\n表: {table_name}")
            print("-" * 40)
            
            # 获取表结构
            cursor.execute(f'PRAGMA table_info({table_name})')
            columns = cursor.fetchall()
            
            print("列结构:")
            for col in columns:
                col_id, col_name, col_type, not_null, default_val, pk = col
                constraints = []
                if not_null:
                    constraints.append("NOT NULL")
                if pk:
                    constraints.append("PRIMARY KEY")
                if default_val:
                    constraints.append(f"DEFAULT {default_val}")
                
                constraint_str = " ".join(constraints) if constraints else ""
                print(f"  {col_name:25} {col_type:15} {constraint_str}")
            
            # 获取记录数
            cursor.execute(f'SELECT COUNT(*) FROM {table_name}')
            count = cursor.fetchone()[0]
            print(f"记录数: {count}")
            
            # 如果是task_metadata表，检查关键字段
            if table_name == 'task_metadata':
                required_fields = ['task_id', 'task_type', 'email_id', 'status', 'scheduled_time']
                existing_fields = [col[1] for col in columns]
                
                print("\n关键字段检查:")
                for field in required_fields:
                    if field in existing_fields:
                        print(f"  ✓ {field}")
                    else:
                        print(f"  ✗ {field} (缺失)")
        
        conn.close()
        print("\n" + "=" * 80)
        print("数据库检查完成")
        
    except Exception as e:
        print(f"检查数据库时出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()