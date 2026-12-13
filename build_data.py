#!/usr/bin/env python3
"""HS74ダッシュボード用データ生成: 本体CSV -> data/<Reporter>.json + data/meta.json
各報告国×輸出入×HS6について World + 上位12相手国 + その他(Other) の月次系列を出力する。
全28品目合計は World のみ。金額USD・数量kg（整数丸め）。"""
import csv, json, os
from collections import defaultdict

SRC = os.path.expanduser('~/workspace/your_files/trade74')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
REPORTERS = ['Japan', 'USA', 'Korea', 'China', 'Taiwan', 'India', 'Thailand']
TOP_N = 12

def months_range(a, b):
    out, y, m = [], a // 100, a % 100
    while y * 100 + m <= b:
        out.append(y * 100 + m)
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out

def main():
    os.makedirs(OUT, exist_ok=True)
    meta = {'reporters': {}}
    for rep in REPORTERS:
        rows = list(csv.DictReader(open(f'{SRC}/trade74_{rep}.csv', encoding='utf-8')))
        months = months_range(min(int(r['yyyymm']) for r in rows),
                              max(int(r['yyyymm']) for r in rows))
        midx = {m: i for i, m in enumerate(months)}
        # (flow, hs6, partner) -> {yyyymm: (qty, val)}
        data = defaultdict(dict)
        totals = defaultdict(float)  # (flow, hs6, partner) -> value合計（順位付け用）
        for r in rows:
            key = (r['import_export'], r['hs6'], r['partner'])
            q = float(r['quantity']) if r['quantity'] else None
            v = float(r['value']) if r['value'] else None
            data[key][int(r['yyyymm'])] = (q, v)
            totals[key] += v or 0
        series = {}
        partners_map = {}
        flows_hs = sorted({(f, h) for f, h, _ in data})
        for flow, hs6 in flows_hs:
            partners = [p for (f, h, p) in data if f == flow and h == hs6 and p != 'World']
            partners.sort(key=lambda p: -totals[(flow, hs6, p)])
            top = partners[:TOP_N]
            names = ['World'] + top + (['Other'] if len(partners) > TOP_N else [])
            partners_map[f'{flow}|{hs6}'] = names
            for name in names:
                qarr, varr = [None] * len(months), [None] * len(months)
                if name == 'Other':
                    world = data.get((flow, hs6, 'World'), {})
                    for mm in months:
                        wq, wv = world.get(mm, (None, None))
                        tq = tv = 0.0; has_q = has_v = False
                        for p in top:
                            pq, pv = data[(flow, hs6, p)].get(mm, (None, None))
                            if pq is not None: tq += pq; has_q = True
                            if pv is not None: tv += pv; has_v = True
                        if wv is not None:
                            varr[midx[mm]] = round(wv - (tv if has_v else 0))
                        if wq is not None and has_q:
                            qarr[midx[mm]] = round(wq - tq)
                else:
                    for mm, (q, v) in data.get((flow, hs6, name), {}).items():
                        if q is not None: qarr[midx[mm]] = round(q)
                        if v is not None: varr[midx[mm]] = round(v)
                series[f'{flow}|{hs6}|{name}'] = {'q': qarr, 'v': varr}
        # 全28品目合計（Worldのみ）
        for flow in ('export', 'import'):
            qarr, varr = [None] * len(months), [None] * len(months)
            for i, mm in enumerate(months):
                tq = tv = 0.0; has_q = has_v = False
                for (f, h, p), d in data.items():
                    if f == flow and p == 'World' and mm in d:
                        q, v = d[mm]
                        if q is not None: tq += q; has_q = True
                        if v is not None: tv += v; has_v = True
                if has_v: varr[i] = round(tv)
                if has_q: qarr[i] = round(tq)
            series[f'{flow}|ALL|World'] = {'q': qarr, 'v': varr}
            partners_map[f'{flow}|ALL'] = ['World']
        out = {'months': months, 'partners': partners_map, 'series': series}
        with open(f'{OUT}/{rep}.json', 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
        meta['reporters'][rep] = {'first': months[0], 'last': months[-1], 'rows': len(rows)}
        print(rep, months[0], months[-1], len(rows), 'series', len(series),
              os.path.getsize(f'{OUT}/{rep}.json'))
    with open(f'{OUT}/meta.json', 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

if __name__ == '__main__':
    main()
