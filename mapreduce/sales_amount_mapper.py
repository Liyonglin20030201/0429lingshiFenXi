#!/usr/bin/env python3
"""
销售额统计 - Mapper
输入: CSV格式的销售数据
输出: key-value 对，key为 (年份, 月份, 区域), value为销售额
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
            
            year = line[column_indices.get('year', 13)] if column_indices else line[13]
            month = line[column_indices.get('month', 14)] if column_indices else line[14]
            region = line[column_indices.get('region', 3)] if column_indices else line[3]
            total_amount_str = line[column_indices.get('total_amount', 9)] if column_indices else line[9]
            
            try:
                total_amount = float(total_amount_str)
            except (ValueError, IndexError):
                continue
            
            if year and month and region:
                key = f"{year}\t{month}\t{region}"
                print(f"{key}\t{total_amount}")
        
        except Exception as e:
            continue

if __name__ == "__main__":
    main()
