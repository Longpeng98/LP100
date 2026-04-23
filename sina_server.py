from flask import Flask, jsonify, request
import requests
import json

app = Flask(__name__)

# 添加CORS支持
@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response

import re

def get_symbol_with_prefix(stock_code):
    """根据股票代码添加交易所前缀（A股、ETF、港股、美股）"""
    stock_code = str(stock_code).strip()
    
    # 已有前缀直接返回
    if stock_code.startswith(('sh', 'sz', 'hk', 'us')):
        return stock_code
    
    # 上交所：6开头（主板）、5开头（ETF）、688开头（科创板）、9开头（B股）
    if stock_code.startswith(('6', '5', '688', '9')):
        return f'sh{stock_code}'
    
    # 深交所：0开头（主板）、2开头（中小板）、3开头（创业板）、1开头（LOF/ETF）
    if stock_code.startswith(('0', '2', '3', '1')):
        return f'sz{stock_code}'
    
    # 港股：5位数字（如09988）
    if stock_code.isdigit() and len(stock_code) == 5:
        return f'hk{stock_code}'
    
    # 美股：全大写字母（如AAPL）
    if stock_code.isalpha() and stock_code.isupper():
        return f'us{stock_code}'
    
    return stock_code

def fetch_kline_data(symbol, scale, datalen=150):
    """
    从新浪获取K线数据
    scale: 240=日K, 1200=周K, 3600=月K
    返回格式: [{"day":"2025-01-01","open":xx,"high":xx,"low":xx,"close":xx,"volume":xx}, ...]
    """
    # 根据市场类型选择不同的API接口
    if symbol.startswith(('sh', 'sz')):
        # A股和ETF基金
        url = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
        params = {
            'symbol': symbol,
            'scale': scale,
            'ma': 'no',
            'datalen': datalen
        }
    elif symbol.startswith('hk'):
        # 港股
        url = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/HK_MarketData.getKLineData"
        # 港股增加数据长度
        datalen = max(datalen, 200)
        params = {
            'symbol': symbol[2:],  # 移除hk前缀
            'scale': scale,
            'ma': 'no',
            'datalen': datalen
        }
    elif symbol.startswith('us'):
        # 美股
        url = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/US_MarketData.getKLineData"
        params = {
            'symbol': symbol[2:],  # 移除us前缀
            'scale': scale,
            'ma': 'no',
            'datalen': datalen
        }
    else:
        # 默认使用A股接口
        url = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
        params = {
            'symbol': symbol,
            'scale': scale,
            'ma': 'no',
            'datalen': datalen
        }
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Referer': 'https://finance.sina.com.cn/'
    }
    
    try:
        resp = requests.get(url, params=params, headers=headers, timeout=10)
        resp.encoding = 'utf-8'
        if resp.status_code == 200 and resp.text:
            # 返回的是纯JSON数组，无需处理JSONP
            data = json.loads(resp.text)
            # 统一字段名为前端期望的格式
            formatted = []
            for item in data:
                formatted.append({
                    'date': item['day'],
                    'open': float(item['open']),
                    'high': float(item['high']),
                    'low': float(item['low']),
                    'close': float(item['close']),
                    'volume': int(item['volume'])
                })
            return formatted
        else:
            print(f"获取K线失败 {symbol} scale={scale}, status={resp.status_code}")
            return []
    except Exception as e:
        print(f"获取K线异常 {symbol} scale={scale}: {e}")
        return []

# 从新浪财经API获取真实股票数据
def get_stock_data(stock_code):
    """获取股票完整的日、周、月K线数据"""
    symbol = get_symbol_with_prefix(stock_code)
    print(f"请求股票数据: {stock_code} -> {symbol}")

    # 增大 datalen 获取更长时间范围的数据
    day_data = fetch_kline_data(symbol, scale=240, datalen=2000)   # 日K最多2000条
    week_data = fetch_kline_data(symbol, scale=1200, datalen=1000) # 周K最多1000条
    month_data = fetch_kline_data(symbol, scale=3600, datalen=500) # 月K最多500条

    if not day_data and not week_data and not month_data:
        print(f"所有周期数据均为空，股票代码 {stock_code} 可能无效")
        return None

    return {
        "day": day_data,
        "week": week_data,
        "month": month_data
    }

@app.route('/api/stock/<stock_code>', methods=['GET'])
def get_stock(stock_code):
    data = get_stock_data(stock_code)
    if data:
        return jsonify(data)
    else:
        return jsonify({"error": "未找到股票数据"}), 404

@app.route('/')
def index():
    try:
        with open('stock_analyzer_v2.html', 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        return f"股票分析工具服务运行中... (Error loading HTML: {e})"

@app.route('/stock_analyzer_v2.html')
def stock_analyzer():
    try:
        with open('stock_analyzer_v2.html', 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        return f"Error loading HTML: {e}", 404

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=True)
