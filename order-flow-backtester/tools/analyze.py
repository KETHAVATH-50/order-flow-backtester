"""Usage: python3 tools/analyze.py CSV --out results/example"""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean
from model import FEATURES, Logistic, Trade, backtest, choose, pnl, read_quotes, score, split
from visual import line_chart, table, write_page

def save(path,header,rows):
    with path.open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(header)
        w.writerows(rows)

def run(args):
    if not math.isfinite(args.fee) or args.fee<0:
        raise ValueError('fee must be finite and non-negative')
    q=read_quotes(args.csv)
    train,val,test=split(q,args.horizon,args.lag)
    if len({r.y for r in train})<2:
        raise ValueError('training target has only one class')
    model=Logistic(train)
    base=mean(r.y for r in train)
    selected,grid=choose(q,val,[model.predict(r.x) for r in val],args.fee)
    # Holdout observations do not enter either fitting or threshold selection.
    probs=[model.predict(r.x) for r in test]
    fitted=score(test,probs)
    baseline=score(test,[base]*len(test))
    trades=backtest(q,test,probs,selected,args.fee)
    fixed=backtest(q,test,probs,.55,args.fee)
    out=Path(args.out)
    out.mkdir(parents=True,exist_ok=True)
    save(out/'predictions.csv',['row','step','entry_row','exit_row',*FEATURES,'up','prob_up'],
         ([r.t,q[r.t].step,r.entry,r.exit,*r.x,r.y,p] for r,p in zip(test,probs)))
    save(out/'trades.csv',Trade._fields,trades)
    save(out/'fixed_trades.csv',Trade._fields,fixed)
    save(out/'validation.csv',['threshold','net_ticks'],grid.items())
    def stats(ts):
        return dict(trades=len(ts),gross_ticks=sum(t.gross for t in ts),net_ticks=pnl(ts),
                    closed_drawdown=max((t.drawdown for t in ts),default=0))
    report=dict(source=Path(args.csv).name,rows=len(q),horizon=args.horizon,lag=args.lag,
                fee_per_side=args.fee,split_counts=list(map(len,(train,val,test))),
                train_up_rate=base,validation_threshold=selected,logistic=fitted,
                baseline=baseline,selected=stats(trades),fixed_055=stats(fixed),
                features=FEATURES,means=model.center,scales=model.scale,intercept_and_weights=model.weights)
    (out/'metrics.json').write_text(json.dumps(report,indent=2)+'\n')
    print(f"{args.label} | accuracy {fitted['accuracy']:.2%}, baseline {baseline['accuracy']:.2%}, "
          f"threshold {selected}, {len(trades)} trades, {pnl(trades):.2f} net ticks")
    content=f"""<p>Prediction target · Is the midpoint at row t + {args.horizon} above its value at t + {args.lag}?
    Flat and down moves share the negative class. The three windows have {len(train):,} training,
    {len(val):,} validation and {len(test):,} test decisions after removing boundary cases.</p>"""
    content+=table(['Test forecast','Accuracy','Brier score'],
                   [[name,f"{s['accuracy']:.2%}",f"{s['brier']:.4f}"]
                    for name,s in [('Training base rate',baseline),('Logistic regression',fitted)]])
    content+=f'<h2>After spread and fees</h2><p>Each round trip crosses both quotes and pays {args.fee:g} ticks per side. The validation cutoff is {selected:.2f}. A cutoff of 1 disables trading. The 0.55 policy is a predeclared comparison.</p>'
    content+=table(['Test policy','Trades','Gross ticks','Net ticks','Closed drawdown'],
                   [[n,len(ts),sum(t.gross for t in ts),f'{pnl(ts):.2f}',f"{stats(ts)['closed_drawdown']:.2f}"]
                    for n,ts in [('Selected',trades),('Fixed 0.55',fixed),('Stay flat',[])]])
    def curve(ts):
        vals={t.exit:t.equity for t in ts}
        result=[0.]
        for i in range(test[0].t,test[-1].exit+1):
            result.append(vals.get(i,result[-1]))
        return result
    content+=line_chart('Realized equity',{'Selected':curve(trades),'Fixed 0.55':curve(fixed)},'net ticks by elapsed test row')
    content+='<h2>Model inputs</h2>'+table(['Feature','Training mean','Training SD used','Slope'],
             [[k,f'{m:.4f}',f'{s:.4f}',f'{w:.4f}'] for k,m,s,w in zip(FEATURES,model.center,model.scale,model.weights[1:])])
    content+='<p>Lower Brier scores indicate better probability forecasts. Each decision uses only two adjacent observable snapshots. Overlapping labels can be dependent. No significance or live profitability claim follows from this run. A trade assumes one unit at each displayed price, no market impact and no intermediate exits.</p>'
    write_page(out/'report.html',args.label,'ORDER FLOW     ·     HELD-OUT EVALUATION',content)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv')
    p.add_argument('--out',default='results/custom')
    p.add_argument('--label',default='User-supplied order book')
    p.add_argument('--horizon',type=int,default=5)
    p.add_argument('--lag',type=int,default=1)
    p.add_argument('--fee',type=float,default=.02)
    args=p.parse_args()
    try:
        run(args)
    except (ValueError,OSError) as e:
        p.error(str(e))
