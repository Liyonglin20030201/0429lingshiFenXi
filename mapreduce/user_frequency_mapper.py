#!/usr/bin/env python3
"""
用户购买频次分析 - Mapper
输入: CSV格式的销售数据
输出: key-value 对，key为 (用户ID, 区域), value为 1 (表示一次购买)
"""

import sys
import csv

def main():
    reader = csv.reader(sys.stdin)
    header = next(reader, None)
    
    column_indices = {}
    if header:
        for idx, col in enumerate(header):
            column_indices[col.lower().strip()] = idx
    
    for line in reader:
        try:
            if len(line) < 8:
                continue
            
            user_id = line[column_indices.get('user_id', 7)] if column_indices else line[7]
            region = line[column_indices.get('region', 3)] if column_indices else line[3]
            total_amount_str = line[column_indices.get('total_amount', 9)] if column_indices else line[9]
            order_date_str = line[column_indices.get('order_date', 1)] if column_indices else line[1]
            
            try:
                total_amount = float(total_amount_str)
            except (ValueError, IndexError):
                total_amount = 0.0
            
            if user_id and user_id.strip() != '':
                key = f"{user_id}\t{region}"
                print(f"{key}\t{total_amount}\t{order_date_str}")
        
        except Exception as e:
            continue

if __name__ == "__main__":
    main()
