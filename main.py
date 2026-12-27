import os
import sys
import requests
import pandas as pd
from datetime import datetime, timedelta

API_KEY = os.environ.get('JQUANTS_API_KEY')
URL = 'https://api.jquants.com/v2/equities/bars/daily'


def get_daily(date):
    params = {'date': date}
    rows = []
    while True:
        response = requests.get(
            URL,
            headers={'x-api-key': API_KEY},
            params=params,
            timeout=30
        )
        response.raise_for_status()
        result = response.json()
        rows.extend(result.get('data', []))
        key = result.get('pagination_key')
        if not key:
            break
        params['pagination_key'] = key
    return rows


def main():
    if not API_KEY:
        print('ERROR: JQUANTS_API_KEY が設定されていません')
        sys.exit(1)

    if not os.path.exists('tickers.txt'):
        print('ERROR: tickers.txt がありません')
        sys.exit(1)

    with open('tickers.txt', encoding='utf-8') as f:
        tickers = {line.strip() for line in f if line.strip()}

    if not tickers:
        print('ERROR: 銘柄コードが登録されていません')
        sys.exit(1)

    rows = []
    today = datetime.now().date()
    for i in range(60):
        date = (today - timedelta(days=i)).strftime('%Y-%m-%d')
        try:
            daily = get_daily(date)
            rows.extend(r for r in daily if r.get('Code', '')[:4] in tickers)
            if len({r.get('Date') for r in rows}) >= 21:
                break
        except requests.RequestException as e:
            print(f'データ取得エラー: {e}')
            sys.exit(1)

    df = pd.DataFrame(rows)
    if df.empty:
        print('ERROR: 株価データを取得できませんでした')
        sys.exit(1)

    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values(['Code', 'Date'])
    results = []

    for code, group in df.groupby('Code'):
        group = group.drop_duplicates('Date').sort_values('Date')
        if len(group) < 21:
            continue
        last = group.iloc[-1]
        prev = group.iloc[-2]
        previous_volumes = group['Vo'].iloc[-21:-1]
        avg5 = previous_volumes.iloc[-5:].mean()
        avg20 = previous_volumes.mean()
        if pd.isna(avg5) or pd.isna(avg20) or avg5 <= 0 or avg20 <= 0:
            continue
        if (last['C'] > last['O'] and last['C'] > prev['C']
                and last['Vo'] > avg5 and last['Vo'] > avg20):
            results.append({
                'コード': code[:4],
                '日付': last['Date'].strftime('%Y-%m-%d'),
                '出来高': int(last['Vo']),
                '5日平均比': round(last['Vo'] / avg5, 2),
                '20日平均比': round(last['Vo'] / avg20, 2),
                '前日比(%)': round((last['C'] / prev['C'] - 1) * 100, 2),
                '陽線': '○'
            })

    results.sort(key=lambda x: x['20日平均比'], reverse=True)
    if results:
        out = pd.DataFrame(results)
        out.to_csv('results.csv', index=False, encoding='utf-8-sig')
        print(out.to_string(index=False))
    else:
        print('該当銘柄なし')


if __name__ == '__main__':
    main()
