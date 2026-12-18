"""Small offline report helpers. Plot all points without requiring Matplotlib."""
from html import escape
from pathlib import Path
from math import ceil

def line_chart(title, series, unit):
    colors = ['#007e76','#ce5c27','#4055ac','#993674']
    w,h = 850,245
    data = [v for ys in series.values() for v in ys]
    lo,hi=min(data+[0]),max(data+[0])
    span=hi-lo or 1
    step=max(0.01,ceil(span/4*100)/100)
    hi=lo+4*step
    Y=lambda v: h-25-(h-45)*(v-lo)/(hi-lo)
    length=max(len(ys) for ys in series.values())
    X=lambda i: 82+(w-110)*i/max(length-1,1)
    legend=''.join(f'<b style="color:{colors[i]}">{escape(label)}</b> &nbsp; '
                   for i,label in enumerate(series))
    out=[f'<h2>{escape(title)}</h2><p>{legend} · {escape(unit)}</p>',
         f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{escape(title)}">']
    for i in range(5):
        v=lo+i*step
        out.append(f'<path d="M82 {Y(v)}H{w-28}" stroke="#dae2e5"/><text x="76" y="{Y(v)+5}" text-anchor="end">{v:,.2f}</text>')
        n=round((length-1)*i/4)
        out.append(f'<text x="{X(n)}" y="{h-4}" text-anchor="middle">{n}</text>')
    out.append(f'<path d="M82 {Y(0)}H{w-28}" stroke="#69808a" stroke-dasharray="3 5"/>')
    for i,ys in enumerate(series.values()):
        points=' '.join(f'{X(j):.2f},{Y(v):.2f}' for j,v in enumerate(ys))
        out.append(f'<polyline fill="none" stroke="{colors[i]}" stroke-width="1.7" points="{points}"/>')
    return ''.join(out)+'</svg>'

def table(header, rows):
    head=''.join(f'<th>{escape(str(col))}</th>' for col in header)
    body=''.join('<tr>'+''.join(f'<td>{escape(str(col))}</td>' for col in row)+'</tr>' for row in rows)
    return f'<div><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

def write_page(path,title,strap,content):
    style="""body{font:16px/1.55 system-ui;color:#152e3e;background:#fcfdfb;max-width:1050px;margin:5% auto;padding:0 5%}
h1{font: bold clamp(30px,5vw,52px)/1.12 Georgia;letter-spacing:-1px}h2{margin-top:2em}b,small{color:#00776f}
div{overflow:auto}table{border-collapse:collapse;width:100%;font:14px/1.5 ui-monospace,monospace;text-align:right;white-space:nowrap}
td,th{padding:9px 12px;border-bottom:1px solid #dce5e6}tr:nth-child(even){background:#edf3f1}
th{color:white;background:#173745}td:first-child,th:first-child{text-align:left}svg{width:100%}text{fill:#50667a;font:13px system-ui}"""
    Path(path).write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title><style>{style}</style><body><small>{escape(strap)}</small><h1>{escape(title)}</h1>{content}</body></html>',encoding='utf-8')
