"""Git 저장소 개발 활동 보고서를 만든다.

저장소 루트에서 `python audit.py` 를 실행하면 git-audit-report.html 을 만들고
브라우저로 연다. (열지 않으려면 `python audit.py --no-open`)
"""
import html
import json
import subprocess
import sys
import time
import webbrowser
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

OUT = Path('git-audit-report.html')
WEEKDAYS = '월화수목금토일'
DAY = 24 * 3600


def git(*args):
    return subprocess.run(['git', *args], capture_output=True, text=True, encoding='utf-8', check=True).stdout


def kdate(d):
    return f'{d.year}. {d.month}. {d.day}.'


def collect():
    rows = [line.split() for line in git('log', '--format=%ad %at %ct', '--date=short').splitlines() if line.strip()]
    if not rows:
        sys.exit('커밋이 없습니다.')
    now = time.time()
    # 시각 이상 신호: 미래로 적힌 시각, 또는 작성 시각과 반영 시각이 하루 넘게 차이 나는 커밋.
    odd = sum(1 for _, at, ct in rows if int(at) > now + 60 or int(ct) > now + 60 or abs(int(ct) - int(at)) > DAY)
    count = Counter(day for day, _, _ in rows)
    first = date.fromisoformat(min(count))
    today = date.today()
    end = max(today, date.fromisoformat(max(count)))
    span = (end - first).days + 1
    daily = []
    for i in range(span):
        d = first + timedelta(i)
        daily.append({'date': d.isoformat(), 'label': f'{d.month:02d}-{d.day:02d}', 'wd': WEEKDAYS[d.weekday()],
                      'n': count.get(d.isoformat(), 0)})
    peak = max(daily, key=lambda r: r['n'])
    total = len(rows)
    return {
        'repo': Path(git('rev-parse', '--show-toplevel').strip()).name,
        'branch': git('rev-parse', '--abbrev-ref', 'HEAD').strip(),
        'first': first, 'today': today, 'span': span, 'total': total, 'active': len(count),
        'peak': peak, 'odd': odd, 'daily': daily,
    }


def render(s):
    active = s['active']
    fills = {
        'REPO': html.escape(s['repo']),
        'BRANCH': html.escape(s['branch']),
        'FIRST': kdate(s['first']),
        'TODAY': kdate(s['today']),
        'SPAN': str(s['span']),
        'TOTAL': str(s['total']),
        'PEAK': f"{s['peak']['date']} · {s['peak']['n']}회",
        'ACTIVE': f"{active}일 ({active / s['span'] * 100:.1f}%)",
        'AVG': f"{s['total'] / s['span']:.2g} / {s['total'] / active:.2f}회",
        'ODD': f"{s['odd']}건",
        'ODD_CLASS': 'ok' if s['odd'] == 0 else 'warn',
        'DATA': json.dumps(s['daily'], ensure_ascii=False),
    }
    page = TEMPLATE
    for key, value in fills.items():
        page = page.replace('{{' + key + '}}', value)
    return page


TEMPLATE = """<title>Git 개발 활동 보고서</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;800&display=swap" rel="stylesheet">
<style>
/* VOICE work: 수업 발표에 붙이는 저장소 감사 보고서
   IDEA 깃 저장소 점검표: 숫자 카드, 일별 추이, 활동 요약
   PICTURE 관찰 기간 전체의 일별 커밋 막대 그래프
   COLOUR 옅은 청회색 바탕, 흰 카드, 파랑에서 청록으로 가는 막대, 초록/빨강 신호
   TYPE Noto Sans KR 한 가지, 굵기로 위계
   LAYOUT 제목 줄, 숫자 카드 4칸, 그래프(넓게) + 요약(좁게); 폰에서는 한 줄씩 */
:root{color-scheme:light dark;--bg:light-dark(#f4f7fc,#0f141c);--head:light-dark(#eaf0fb,#151d2a);--card:light-dark(#ffffff,#18202b);--ink:light-dark(#0f172a,#eef2f7);--muted:light-dark(#475467,#9aa5b4);--line:light-dark(#e4e9f2,#283241);--sub:light-dark(#fbfcfe,#1d2633);--blue:light-dark(#2347c5,#7d9bff);--teal:light-dark(#19a7bf,#3cc8d8);--ok:light-dark(#0b8a4e,#3ccf82);--warn:light-dark(#d1342f,#ff6b63)}
:root[data-theme=light]{color-scheme:light}
:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 "Noto Sans KR",system-ui,sans-serif;overflow-x:clip}
.page{max-width:1180px;margin:0 auto;padding-block:clamp(20px,3vw,40px);padding-left:max(4vw,16px,env(safe-area-inset-left,0px));padding-right:max(4vw,16px,env(safe-area-inset-right,0px))}
.top{background:linear-gradient(90deg,var(--head),color-mix(in srgb,var(--head) 40%,var(--bg)));border-radius:14px;padding:18px 20px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:12px 24px}
.eyebrow{color:var(--blue);font-weight:800;font-size:13px;letter-spacing:.08em}
h1{font-size:clamp(28px,4vw,40px);line-height:1.15;letter-spacing:-.02em;font-weight:800;margin:4px 0 6px}
.repo{color:var(--muted);font-size:14px;margin:0}
.print{font:700 14px "Noto Sans KR",sans-serif;color:var(--blue);background:color-mix(in srgb,var(--blue) 9%,var(--card));border:0;border-radius:8px;padding:10px 14px;cursor:pointer}
.print:hover{background:color-mix(in srgb,var(--blue) 18%,var(--card))}
.cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-top:22px}
.card{background:var(--card);border-radius:14px;box-shadow:0 2px 10px rgb(30 50 100/.07)}
.stat{padding:16px 18px}
.stat .k{font-size:13px;color:var(--muted);font-weight:500}
.stat .v{font-size:clamp(22px,2.6vw,28px);font-weight:800;letter-spacing:-.02em;margin-top:6px;white-space:nowrap}
.stat .v small{font-size:14px;font-weight:500;margin-left:3px}
.main{display:grid;grid-template-columns:minmax(0,2.4fr) minmax(0,1fr);gap:14px;margin-top:14px}
.panel{padding:18px 20px}
.panel-head{display:flex;justify-content:space-between;align-items:baseline;gap:12px}
h2{font-size:17px;font-weight:800;margin:0}
.note{color:var(--muted);font-size:13px}
.chart{display:grid;grid-template-columns:auto minmax(0,1fr);gap:0 8px;margin-top:18px}
.axis{position:relative;width:24px;color:var(--muted);font-size:13px}
.axis span{position:absolute;right:0;transform:translateY(50%)}
.plot{position:relative;height:clamp(240px,34vw,330px);border-bottom:1px solid var(--line)}
.grid{position:absolute;left:0;right:0;border-top:1px solid var(--line)}
.bars{position:absolute;inset:0;display:flex;align-items:flex-end;gap:1px}
.bar{flex:1 1 0;height:100%;display:flex;align-items:flex-end;justify-content:center;outline:none}
.bar i{display:block;width:min(100%,9px);background:linear-gradient(var(--blue),var(--teal));border-radius:3px 3px 0 0}
.bar:hover i,.bar:focus i{filter:brightness(1.25)}
.tip{position:absolute;pointer-events:none;background:var(--ink);color:var(--bg);font-size:13px;padding:5px 9px;border-radius:6px;white-space:nowrap;transform:translate(-50%,-100%)}
.dates{position:relative;height:22px;margin-left:32px;color:var(--muted);font-size:13px}
.dates span{position:absolute;top:5px;transform:translateX(-50%);white-space:nowrap}
.dates span:first-child{transform:none}
.dates span:last-child{transform:translateX(-100%)}
.sum{display:grid;gap:10px;margin-top:14px}
.item{border:1px solid var(--line);background:var(--sub);border-radius:10px;padding:12px 14px}
.item .k{font-size:13px;color:var(--muted)}
.item .v{font-size:19px;font-weight:800;margin-top:2px}
.item .d{font-size:13px;color:var(--muted);margin-top:2px}
.ok{color:var(--ok)}
.warn{color:var(--warn)}
@media(max-width:860px){.main{grid-template-columns:minmax(0,1fr)}.cards{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media print{body{background:#fff}.print{display:none}.card{box-shadow:none;border:1px solid #ddd}}
</style>

<div class="page">
  <div class="top">
    <div>
      <div class="eyebrow">GIT REPOSITORY AUDIT</div>
      <h1>Git 개발 활동 보고서</h1>
      <p class="repo">{{REPO}} · {{BRANCH}} 브랜치</p>
    </div>
    <button class="print" id="print" type="button">PDF / 인쇄</button>
  </div>

  <div class="cards">
    <div class="card stat"><div class="k">첫 커밋</div><div class="v">{{FIRST}}</div></div>
    <div class="card stat"><div class="k">보고서 기준일</div><div class="v">{{TODAY}}</div></div>
    <div class="card stat"><div class="k">관찰 기간</div><div class="v">{{SPAN}}<small>일</small></div></div>
    <div class="card stat"><div class="k">전체 커밋</div><div class="v">{{TOTAL}}<small>회</small></div></div>
  </div>

  <div class="main">
    <section class="card panel">
      <div class="panel-head"><h2>일별 커밋 추이</h2><span class="note">0회 날짜 포함</span></div>
      <div class="chart">
        <div class="axis" id="axis"></div>
        <div class="plot" id="plot"><div class="bars" id="bars"></div></div>
      </div>
      <div class="dates" id="dates"></div>
    </section>
    <section class="card panel">
      <h2>활동 요약</h2>
      <div class="sum">
        <div class="item"><div class="k">가장 활발한 날</div><div class="v">{{PEAK}}</div></div>
        <div class="item"><div class="k">활동일</div><div class="v">{{ACTIVE}}</div><div class="d">전체 관찰 기간 대비</div></div>
        <div class="item"><div class="k">하루 / 활동일 평균</div><div class="v">{{AVG}}</div></div>
        <div class="item"><div class="k">시각 이상 신호</div><div class="v {{ODD_CLASS}}">{{ODD}}</div>
          <div class="d">미래 작성 또는 작성·반영 시각 24시간 이상 차이. 이상 신호가 곧 조작을 의미하지는 않습니다.</div></div>
      </div>
    </section>
  </div>
</div>

<script>
{
  const data = {{DATA}};
  const peak = Math.max(...data.map(d => d.n)) || 1;
  const plot = document.getElementById('plot'), bars = document.getElementById('bars');
  const axis = document.getElementById('axis'), dates = document.getElementById('dates');
  for (let k = 0; k <= 4; k++) {
    const pct = k * 25 + '%';
    const g = document.createElement('div'); g.className = 'grid'; g.style.bottom = pct; plot.insertBefore(g, bars);
    const t = document.createElement('span'); t.textContent = Math.round(peak * k / 4); t.style.bottom = pct; axis.appendChild(t);
  }
  data.forEach((d, i) => {
    const bar = document.createElement('div'); bar.className = 'bar'; bar.tabIndex = 0;
    bar.dataset.tip = d.date + '(' + d.wd + ') · ' + d.n + '회';
    const fill = document.createElement('i'); fill.style.height = (d.n / peak * 100) + '%';
    bar.appendChild(fill); bars.appendChild(bar);
  });
  const marks = [0, Math.round((data.length - 1) / 2), data.length - 1].filter((v, i, a) => a.indexOf(v) === i);
  marks.forEach(i => {
    const s = document.createElement('span'); s.textContent = data[i].label;
    s.style.left = (i === 0 ? 0 : (i + .5) / data.length * 100) + '%';
    if (i === data.length - 1) s.style.left = '100%';
    dates.appendChild(s);
  });
  const fit = () => { axis.style.height = plot.clientHeight + 'px'; };
  fit(); const ro = new ResizeObserver(fit); ro.observe(plot);
  const tip = document.createElement('div'); tip.className = 'tip'; tip.hidden = true; plot.appendChild(tip);
  const show = e => {
    const bar = e.target.closest('.bar'); if (!bar) return;
    const r = bar.getBoundingClientRect(), p = plot.getBoundingClientRect(), f = bar.firstChild.getBoundingClientRect();
    tip.textContent = bar.dataset.tip; tip.hidden = false;
    tip.style.left = Math.min(Math.max(r.left - p.left + r.width / 2, 80), p.width - 80) + 'px';
    tip.style.top = Math.max(f.top - p.top - 8, 34) + 'px';
  };
  bars.addEventListener('pointerover', show); bars.addEventListener('focusin', show);
  bars.addEventListener('pointerleave', () => { tip.hidden = true; });
  bars.addEventListener('focusout', () => { tip.hidden = true; });
  const btn = document.getElementById('print');
  let framed = true; try { framed = window.self !== window.top; } catch (e) {}
  if (framed) btn.hidden = true; else btn.addEventListener('click', () => window.print());
}
</script>
"""


if __name__ == '__main__':
    stats = collect()
    OUT.write_text('<!doctype html>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n'
                   + render(stats), encoding='utf-8')
    print(f"첫 커밋 {stats['first']} · 관찰 기간 {stats['span']}일 · 전체 커밋 {stats['total']}회 · "
          f"활동일 {stats['active']}일 · 시각 이상 신호 {stats['odd']}건")
    print(f'보고서: {OUT.resolve()}')
    if '--no-open' not in sys.argv:
        webbrowser.open(OUT.resolve().as_uri())
