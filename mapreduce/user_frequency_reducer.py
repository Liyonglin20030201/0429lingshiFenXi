#!/usr/bin/env python3
"""
用户购买频次分析 - Reducer
输入: 按key排序的 (用户ID, 区域) -> (购买金额, 购买日期)
输出: 用户购买频次统计
"""

import sys
from datetime import datetime

def main():
    current_key = None
    purchase_count = 0
    total_spent = 0.0
    dates = []
    
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        
        try:
            parts = line.split('\t')
            if len(parts) < 4:
                continue
            
            user_id = parts[0]
            region = parts[1]
            amount = float(parts[2])
            date_str = parts[3]
            
            key = f"{user_id}\t{region}"
            
            if current_key == key:
                purchase_count += 1
                total_spent += amount
                dates.append(date_str)
            else:
                if current_key:
                    prev_user, prev_region = current_key.split('\t')
                    
                    if dates:
                        dates_sorted = sorted(dates)
                        first_purchase = dates_sorted[0]
                        last_purchase = dates_sorted[-1]
                        
                        try:
                            first_date = datetime.strptime(first_purchase, '%Y-%m-%d')
                            last_date = datetime.strptime(last_purchase, '%Y-%m-%d')
                            days_between = (last_date - first_date).days
                        except:
                            days_between = 0
                        
                        avg_order_value = total_spent / purchase_count if purchase_count > 0 else 0
                        
                        if purchase_count >= 50:
                            user_level = '钻石'
                        elif purchase_count >= 30:
                            user_level = '铂金'
                        elif purchase_count >= 15:
                            user_level = '黄金'
                        elif purchase_count >= 5:
                            user_level = '白银'
                        else:
                            user_level = '普通'
                        
                        print(f"{prev_user}\t{prev_region}\t{purchase_count}\t{total_spent:.2f}\t{avg_order_value:.2f}\t{first_purchase}\t{last_purchase}\t{days_between}\t{user_level}")
                
                current_key = key
                purchase_count = 1
                total_spent = amount
                dates = [date_str]
        
        except (ValueError, IndexError) as e:
            continue
    
    if current_key:
        prev_user, prev_region = current_key.split('\t')
        
        if dates:
            dates_sorted = sorted(dates)
            first_purchase = dates_sorted[0]
            last_purchase = dates_sorted[-1]
            
            try:
                first_date = datetime.strptime(first_purchase, '%Y-%m-%d')
                last_date = datetime.strptime(last_purchase, '%Y-%m-%d')
                days_between = (last_date - first_date).days
            except:
                days_between = 0
            
            avg_order_value = total_spent / purchase_count if purchase_count > 0 else 0
            
            if purchase_count >= 50:
                user_level = '钻石'
            elif purchase_count >= 30:
                user_level = '铂金'
            elif purchase_count >= 15:
                user_level = '黄金'
            elif purchase_count >= 5:
                user_level = '白银'
            else:
                user_level = '普通'
            
            print(f"{prev_user}\t{prev_region}\t{purchase_count}\t{total_spent:.2f}\t{avg_order_value:.2f}\t{first_purchase}\t{last_purchase}\t{days_between}\t{user_level}")

if __name__ == "__main__":
    main()
