#!/usr/bin/env python3
"""
狐蒂云活动页面监控爬虫
- 随机30-60秒访问一次
- 检测新上架机器和购买状态变化
- 通过Server酱推送到微信
仅依赖 requests 标准库
"""

import requests
import re
import time
import random
import json
import os
from datetime import datetime

# ============ 配置区域 ============
# Server酱配置 (https://sct.ftqq.com/)
SERVERCHAN_SENDKEY = "PLEASE_REPLACE_WITH_YOUR_SENDKEY"  # 替换为你的Server酱 SendKey

MONITOR_URL = "https://www.szhdy.com/activities/default.html?method=activity&id=9"
CHECK_INTERVAL_MIN = 30  # 最小检查间隔(秒)
CHECK_INTERVAL_MAX = 60  # 最大检查间隔(秒)
# =================================

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "monitor_data.json")


def load_previous_data():
    """加载上次保存的数据"""
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_current_data(data):
    """保存当前数据"""
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def fetch_page():
    """获取页面内容"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    }
    try:
        response = requests.get(MONITOR_URL, headers=headers, timeout=30)
        response.encoding = 'utf-8'
        return response.text
    except Exception as e:
        print(f"[错误] 获取页面失败: {e}")
        return None


def parse_products(html):
    """解析页面中的产品信息（使用正则表达式）"""
    products = {}

    # 找到所有 data-id
    id_pattern = r'data-id="(\d+)"'
    id_matches = list(re.finditer(id_pattern, html))

    for i, match in enumerate(id_matches):
        product_id = match.group(1)
        start_pos = match.start()

        # 找到这个卡片的结束位置（下一个 data-id 或文件结束）
        if i + 1 < len(id_matches):
            end_pos = id_matches[i + 1].start()
        else:
            end_pos = len(html)

        # 向前找到卡片开始位置
        card_start = html.rfind('<div', 0, start_pos)
        card_html = html[card_start:end_pos]

        # 提取标题
        title_match = re.search(r'<h1[^>]*>([^<]+)</h1>', card_html)
        title = title_match.group(1).strip() if title_match else "未知产品"

        # 提取价格
        price_match = re.search(r'data-current="([\d.]+)"', card_html)
        price = price_match.group(1) if price_match else "未知"

        # 提取折扣
        discount_match = re.search(r'<span[^>]*class="main-price-discount"[^>]*>([^<]+)</span>', card_html)
        discount = discount_match.group(1).strip() if discount_match else ""

        # 判断购买状态
        if 'disableButton' in card_html or '商品已售罄' in card_html or '已售罄' in card_html:
            status = "已售罄"
        elif '立即购买' in card_html:
            status = "可购买"
        else:
            status = "未知"

        # 提取配置信息
        config = {}
        config_pattern = r'<h5>([^:：]+)[：:]?\s*</h5>\s*</div>\s*<div[^>]*class="form-content-data"[^>]*>.*?<p class="form-text">\s*([^<]+)\s*</p>'
        for config_match in re.finditer(config_pattern, card_html, re.DOTALL):
            key = config_match.group(1).strip()
            value = config_match.group(2).strip()
            config[key] = value

        products[product_id] = {
            'title': title,
            'price': price,
            'discount': discount,
            'status': status,
            'config': config
        }

    return products


def send_notification(title, content):
    """通过Server酱发送通知到微信"""
    if not SERVERCHAN_SENDKEY:
        print("[警告] Server酱 SendKey 未配置，跳过发送通知")
        return False

    url = f"https://sctapi.ftqq.com/{SERVERCHAN_SENDKEY}.send"
    data = {
        'title': title,
        'desp': content  # 支持Markdown格式
    }

    try:
        response = requests.post(url, data=data, timeout=10)
        result = response.json()
        if result.get('code') == 0:
            print("[信息] Server酱通知发送成功")
            return True
        else:
            print(f"[错误] Server酱发送失败: {result.get('message')}")
            return False
    except Exception as e:
        print(f"[错误] Server酱发送异常: {e}")
        return False


def format_product_info(product):
    """格式化产品信息（Markdown格式）"""
    config_str = ""
    for key, value in product['config'].items():
        if '温馨' not in key and '融合' not in key and '优惠券' not in key:
            config_str += f"- **{key}** {value}\n"

    return f"""### {product['title']}
- **价格**: {product['price']}元 ({product['discount']})
- **状态**: {product['status']}
- **配置**:
{config_str}"""


def compare_and_notify(previous, current):
    """比较数据变化并发送通知"""
    changes = []
    change_titles = []

    # 检测新产品
    new_products = set(current.keys()) - set(previous.keys())
    if new_products:
        for pid in new_products:
            product = current[pid]
            changes.append(f"## 🆕 新上架产品\n\n{format_product_info(product)}")
            change_titles.append(f"新上架: {product['title']}")

    # 检测状态变化
    for pid in current:
        if pid in previous:
            prev_status = previous[pid].get('status', '')
            curr_status = current[pid].get('status', '')

            if prev_status != curr_status:
                product = current[pid]
                if curr_status == "可购买":
                    changes.append(f"## ✅ 产品可购买了!\n\n{format_product_info(product)}")
                    change_titles.append(f"可购买: {product['title']}")
                elif curr_status == "已售罄":
                    changes.append(f"## ❌ 产品已售罄\n\n{format_product_info(product)}")
                    change_titles.append(f"已售罄: {product['title']}")
                else:
                    changes.append(f"## 🔄 状态变化\n\n{format_product_info(product)}\n\n从「{prev_status}」变为「{curr_status}」")
                    change_titles.append(f"状态变化: {product['title']}")

            # 检测价格变化
            prev_price = previous[pid].get('price', '')
            curr_price = current[pid].get('price', '')
            if prev_price != curr_price and prev_price and curr_price:
                product = current[pid]
                changes.append(f"## 💲 价格变化\n\n{format_product_info(product)}\n\n从「{prev_price}元」变为「{curr_price}元」")
                change_titles.append(f"价格变化: {product['title']}")

    # 发送通知
    if changes:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        title = f"狐蒂云监控: {', '.join(change_titles[:3])}"
        if len(change_titles) > 3:
            title += f" 等{len(change_titles)}项变化"

        content = f"**时间**: {timestamp}\n\n---\n\n" + "\n\n---\n\n".join(changes)
        send_notification(title, content)
        return True

    return False


def main():
    """主循环"""
    print("=" * 50)
    print("狐蒂云活动监控爬虫启动")
    print(f"监控地址: {MONITOR_URL}")
    print(f"检查间隔: {CHECK_INTERVAL_MIN}-{CHECK_INTERVAL_MAX}秒")
    print("=" * 50)

    # 检查配置
    if not SERVERCHAN_SENDKEY:
        print("\n[警告] 请先配置 Server酱 SendKey!")

    # 首次运行加载数据
    previous_data = load_previous_data()
    if previous_data:
        print(f"[信息] 已加载上次保存的 {len(previous_data)} 个产品数据")
    else:
        print("[信息] 首次运行，将建立基准数据")

    print("-" * 50)

    # 首次启动发送测试通知
    print("[信息] 发送启动通知...")
    send_notification("狐蒂云监控已启动", f"监控程序已启动\n\n**监控地址**: {MONITOR_URL}\n**检查间隔**: {CHECK_INTERVAL_MIN}-{CHECK_INTERVAL_MAX}秒\n\n有变化会及时通知你!")

    while True:
        try:
            interval = random.randint(CHECK_INTERVAL_MIN, CHECK_INTERVAL_MAX)

            print(f"[{datetime.now().strftime('%H:%M:%S')}] 正在检查...")
            html = fetch_page()

            if html:
                current_data = parse_products(html)
                print(f"[信息] 发现 {len(current_data)} 个产品")

                if previous_data:
                    has_changes = compare_and_notify(previous_data, current_data)
                    if has_changes:
                        print("[信息] 检测到变化，已发送通知!")
                else:
                    print("[信息] 首次运行，建立基准数据:")
                    for pid, product in current_data.items():
                        print(f"  - {product['title']} | {product['price']}元 | {product['status']}")

                save_current_data(current_data)
                previous_data = current_data

            print(f"[信息] {interval}秒后再次检查...")
            time.sleep(interval)

        except KeyboardInterrupt:
            print("\n[信息] 用户中断，程序退出")
            break
        except Exception as e:
            print(f"[错误] 发生异常: {e}")
            time.sleep(60)


if __name__ == "__main__":
    main()