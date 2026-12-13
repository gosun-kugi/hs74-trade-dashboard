#!/usr/bin/env python3
"""HS74ダッシュボード用データ生成: 本体CSV -> data/<Reporter>.json + data/meta.json
各報告国×輸出入×HS6について World + 上位12相手国 + その他(Other) の月次系列を出力する。
全28品目合計は World のみ。金額USD・数量kg（整数丸め）。
EUは域外計（WorldExtraEU = World - EU加盟国計）と域外相手国の上位12+その他も出力する。"""
import csv, json, os
from collections import defaultdict

SRC = os.path.expanduser('~/workspace/your_files/trade74')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
REPORTERS = ['Japan', 'USA', 'Korea', 'China', 'Taiwan', 'India', 'Thailand', 'Morocco', 'EU']
TOP_N = 12
EU_MEMBERS = {'Austria','Belgium','Bulgaria','Croatia','Cyprus','Czechia','Denmark','Estonia',
              'Finland','France','Germany','Greece','Hungary','Ireland','Italy','Latvia',
              'Lithuania','Luxembourg','Malta','Netherlands','Poland','Portugal','Romania',
              'Slovakia','Slovenia','Spain','Sweden','Not specified (intra-EU)'}

def months_range(a, b):
    out, y, m = [], a // 100, a % 100
    while y * 100 + m <= b:
        out.append(y * 100 + m)
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out

def series_arrays(months, midx, data, flow, hs6, name, top=None, base=None):
    """name の系列配列を返す。top 指定時は base 系列から top 合計を引いた残差（Other系）。"""
    qarr, varr = [None] * len(months), [None] * len(months)
    if top is not None:
        for mm in months:
            bq, bv = base.get(mm, (None, None))
            tq = tv = 0.0; has_q = has_v = False
            for p in top:
                pq, pv = data[(flow, hs6, p)].get(mm, (None, None))
                if pq is not None: tq += pq; has_q = True
                if pv is not None: tv += pv; has_v = True
            if bv is not None:
                varr[midx[mm]] = round(bv - (tv if has_v else 0))
            if bq is not None and has_q:
                qarr[midx[mm]] = round(bq - tq)
    else:
        for mm, (q, v) in data.get((flow, hs6, name), {}).items():
            if mm not in midx: continue
            if q is not None: qarr[midx[mm]] = round(q)
            if v is not None: varr[midx[mm]] = round(v)
    return {'q': qarr, 'v': varr}

def main():
    os.makedirs(OUT, exist_ok=True)
    meta = {'reporters': {}}
    for rep in REPORTERS:
        rows = list(csv.DictReader(open(f'{SRC}/trade74_{rep}.csv', encoding='utf-8')))
        months = months_range(min(int(r['yyyymm']) for r in rows),
                              max(int(r['yyyymm']) for r in rows))
        midx = {m: i for i, m in enumerate(months)}
        data = defaultdict(dict)
        totals = defaultdict(float)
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
                if name == 'Other':
                    series[f'{flow}|{hs6}|Other'] = series_arrays(
                        months, midx, data, flow, hs6, name, top=top,
                        base=data.get((flow, hs6, 'World'), {}))
                else:
                    series[f'{flow}|{hs6}|{name}'] = series_arrays(
                        months, midx, data, flow, hs6, name)
            if rep == 'EU':
                # 域外計 = World - 加盟国計
                members = [p for p in partners if p in EU_MEMBERS]
                extra_base = {}
                world = data.get((flow, hs6, 'World'), {})
                for mm in months:
                    wq, wv = world.get(mm, (None, None))
                    mq = mv = 0.0; has_q = False
                    for p in members:
                        pq, pv = data[(flow, hs6, p)].get(mm, (None, None))
                        if pq is not None: mq += pq; has_q = True
                        if pv is not None: mv += pv
                    extra_base[mm] = (wq - mq if (wq is not None and has_q) else None,
                                      wv - mv if wv is not None else None)
                data[(flow, hs6, 'WorldExtraEU')] = extra_base
                series[f'{flow}|{hs6}|WorldExtraEU'] = series_arrays(
                    months, midx, data, flow, hs6, 'WorldExtraEU')
                non_members = [p for p in partners if p not in EU_MEMBERS]
                top_extra = non_members[:TOP_N]
                names_extra = (['WorldExtraEU'] + top_extra +
                               (['OtherExtraEU'] if len(non_members) > TOP_N else []))
                partners_map[f'{flow}|{hs6}|extra'] = names_extra
                for name in top_extra:
                    if f'{flow}|{hs6}|{name}' not in series:
                        series[f'{flow}|{hs6}|{name}'] = series_arrays(
                            months, midx, data, flow, hs6, name)
                if len(non_members) > TOP_N:
                    series[f'{flow}|{hs6}|OtherExtraEU'] = series_arrays(
                        months, midx, data, flow, hs6, 'OtherExtraEU',
                        top=top_extra, base=extra_base)
        # 全28品目合計（Worldのみ、EUは域外計も）
        for flow in ('export', 'import'):
            for pname in (['World', 'WorldExtraEU'] if rep == 'EU' else ['World']):
                qarr, varr = [None] * len(months), [None] * len(months)
                for i, mm in enumerate(months):
                    tq = tv = 0.0; has_q = has_v = False
                    for (f, h, p), d in data.items():
                        if f == flow and p == pname and h != 'ALL' and mm in d:
                            q, v = d[mm]
                            if q is not None: tq += q; has_q = True
                            if v is not None: tv += v; has_v = True
                    if has_v: varr[i] = round(tv)
                    if has_q: qarr[i] = round(tq)
                series[f'{flow}|ALL|{pname}'] = {'q': qarr, 'v': varr}
            partners_map[f'{flow}|ALL'] = ['World']
            if rep == 'EU':
                partners_map[f'{flow}|ALL|extra'] = ['WorldExtraEU']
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
