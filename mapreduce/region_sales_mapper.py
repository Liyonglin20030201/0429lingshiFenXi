#!/usr/bin/env python3
"""
区域销量排行 - Mapper
输入: CSV格式的销售数据
输出: key-value 对，key为 (区域, 类别), value为 (销售量, 销售额)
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
            
            region = line[column_indices.get('region', 3)] if column_indices else line[3]
            category = line[column_indices.get('category', 4)] if column_indices else line[4]
            quantity_str = line[column_indices.get('quantity', 8)] if column_indices else line[8]
            total_amount_str = line[column_indices.get('total_amount', 9)] if column_indices else line[9]
            
            try:
                quantity = int(quantity_str)
                total_amount = float(total_amount_str)
            except (ValueError, IndexError):
                continue
            
            if region and category:
                key = f"{region}\t{category}"
                print(f"{key}\t{quantity}\t{total_amount}")
        
        except Exception as e:
            continue

if __name__ == "__main__":
    main()
