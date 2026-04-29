#!/usr/bin/env python3
"""
销售额统计 - Reducer
输入: 按key排序的 (年份, 月份, 区域) -> 销售额
输出: 按key聚合的总销售额
"""

import sys

def main():
    current_key = None
    total_sales = 0.0
    order_count = 0
    
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        
        try:
            parts = line.split('\t')
            if len(parts) < 4:
                continue
            
            key = f"{parts[0]}\t{parts[1]}\t{parts[2]}"
            sales = float(parts[3])
            
            if current_key == key:
                total_sales += sales
                order_count += 1
            else:
                if current_key:
                    year, month, region = current_key.split('\t')
                    avg_sales = total_sales / order_count if order_count > 0 else 0
                    print(f"{year}\t{month}\t{region}\t{total_sales:.2f}\t{order_count}\t{avg_sales:.2f}")
                
                current_key = key
                total_sales = sales
                order_count = 1
        
        except (ValueError, IndexError) as e:
            continue
    
    if current_key:
        year, month, region = current_key.split('\t')
        avg_sales = total_sales / order_count if order_count > 0 else 0
        print(f"{year}\t{month}\t{region}\t{total_sales:.2f}\t{order_count}\t{avg_sales:.2f}")

if __name__ == "__main__":
    main()
