#!/usr/bin/env python3
"""
区域销量排行 - Reducer
输入: 按key排序的 (区域, 类别) -> (销售量, 销售额)
输出: 按key聚合的总销量和总销售额
"""

import sys

def main():
    current_key = None
    total_quantity = 0
    total_sales = 0.0
    order_count = 0
    
    region_totals = {}
    
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        
        try:
            parts = line.split('\t')
            if len(parts) < 4:
                continue
            
            region = parts[0]
            category = parts[1]
            quantity = int(parts[2])
            sales = float(parts[3])
            
            key = f"{region}\t{category}"
            
            if current_key == key:
                total_quantity += quantity
                total_sales += sales
                order_count += 1
            else:
                if current_key:
                    prev_region, prev_category = current_key.split('\t')
                    print(f"{prev_region}\t{prev_category}\t{total_quantity}\t{total_sales:.2f}\t{order_count}")
                    
                    if prev_region not in region_totals:
                        region_totals[prev_region] = {'quantity': 0, 'sales': 0.0, 'orders': 0}
                    region_totals[prev_region]['quantity'] += total_quantity
                    region_totals[prev_region]['sales'] += total_sales
                    region_totals[prev_region]['orders'] += order_count
                
                current_key = key
                total_quantity = quantity
                total_sales = sales
                order_count = 1
        
        except (ValueError, IndexError) as e:
            continue
    
    if current_key:
        prev_region, prev_category = current_key.split('\t')
        print(f"{prev_region}\t{prev_category}\t{total_quantity}\t{total_sales:.2f}\t{order_count}")
        
        if prev_region not in region_totals:
            region_totals[prev_region] = {'quantity': 0, 'sales': 0.0, 'orders': 0}
        region_totals[prev_region]['quantity'] += total_quantity
        region_totals[prev_region]['sales'] += total_sales
        region_totals[prev_region]['orders'] += order_count
    
    sorted_regions = sorted(
        region_totals.items(),
        key=lambda x: x[1]['sales'],
        reverse=True
    )
    
    print("\n=== 区域销量排行 ===")
    for rank, (region, data) in enumerate(sorted_regions, 1):
        print(f"排名{rank}: {region} - 销量: {data['quantity']}, 销售额: {data['sales']:.2f}, 订单数: {data['orders']}")

if __name__ == "__main__":
    main()
