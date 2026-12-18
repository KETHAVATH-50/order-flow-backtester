"""Small inspectable research pipeline. Uses only the Python standard library."""
import csv
import math
from typing import NamedTuple
from statistics import mean, pstdev

class Quote(NamedTuple):
    step: int
    bid: int
    bid_qty: int
    ask: int
    ask_qty: int
    @property
    def mid(self):
        return (self.bid+self.ask)/2

class Row(NamedTuple):
    t: int
    entry: int
    exit: int
    x: tuple
    y: int

class Trade(NamedTuple):
    t: int
    entry: int
    exit: int
    side: int
    p: float
    entry_price: int
    exit_price: int
    gross: int
    net: float
    equity: float
    drawdown: float

FEATURES = ('queue_imbalance','normalized_ofi','spread','previous_mid_change')
def read_quotes(path):
    quotes=[]
    with open(path,encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames or not set(Quote._fields).issubset(reader.fieldnames):
            raise ValueError('expected '+','.join(Quote._fields))
        for line,r in enumerate(reader,2):
            try:
                q=Quote(*(int(r[name]) for name in Quote._fields))
            except (TypeError,ValueError) as e:
                raise ValueError(f'line {line} must contain integer values') from e
            if q.bid>=q.ask or min(q.bid,q.bid_qty,q.ask,q.ask_qty)<1:
                raise ValueError(f'line {line} needs positive depth and an uncrossed book')
            if quotes and q.step<=quotes[-1].step:
                raise ValueError(f'line {line} needs a strictly increasing step')
            quotes.append(q)
    return quotes

def features(prev,cur):
    # Bid increases add demand. Ask decreases add supply. Ties count size changes.
    bid_flow = (cur.bid_qty if cur.bid>=prev.bid else 0) - (prev.bid_qty if cur.bid<=prev.bid else 0)
    ask_flow = (cur.ask_qty if cur.ask<=prev.ask else 0) - (prev.ask_qty if cur.ask>=prev.ask else 0)
    depth=cur.bid_qty+cur.ask_qty
    return ((cur.bid_qty-cur.ask_qty)/depth, (bid_flow-ask_flow)/depth,
            cur.ask-cur.bid,cur.mid-prev.mid)

def split(quotes,horizon,lag):
    if lag<0 or horizon<=lag:
        raise ValueError('require 0 <= lag < horizon')
    n=len(quotes)
    a,b=3*n//5,4*n//5
    result=[]
    for start,end in [(0,a),(a,b),(b,n)]:
        # Each feature and its entire label window must stay in this partition.
        rows=[Row(t,t+lag,t+horizon,features(quotes[t-1],quotes[t]),
                  int(quotes[t+horizon].mid>quotes[t+lag].mid))
              for t in range(start+1,end-horizon)]
        if len(rows)<10:
            raise ValueError('too few snapshots per partition for this horizon')
        result.append(rows)
    return result

def sigmoid(z):
    return 1/(1+math.exp(-max(-40,min(40,z))))

class Logistic:
    """Fit scaling, intercept and L2-regularized slopes on the training rows only."""
    def __init__(self,rows,epochs=100,penalty=0.01):
        columns=list(zip(*(r.x for r in rows)))
        self.center=[mean(c) for c in columns]
        self.scale=[pstdev(c) or 1.0 for c in columns]
        xs=[self.transform(r.x) for r in rows]
        w=[0.0]*(len(self.center)+1)
        for _ in range(epochs):
            grad=[0.0]*len(w)
            for z,r in zip(xs,rows):
                err=sigmoid(sum(a*b for a,b in zip(w,z)))-r.y
                for j,x in enumerate(z):
                    grad[j]+=err*x
            for j in range(len(w)):
                w[j]-=.35*(grad[j]/len(rows)+(penalty*w[j] if j else 0))
        self.weights=w

    def transform(self,x):
        return [1.0]+[(v-m)/s for v,m,s in zip(x,self.center,self.scale)]

    def predict(self,x):
        return sigmoid(sum(a*b for a,b in zip(self.weights,self.transform(x))))

def score(rows,probs):
    return dict(accuracy=mean(int((p>=0.5)==r.y) for r,p in zip(rows,probs)),
                brier=mean((p-r.y)**2 for r,p in zip(rows,probs)))

def backtest(quotes,rows,probs,threshold,fee):
    if not math.isfinite(fee) or fee<0 or not 0.5<=threshold<=1:
        raise ValueError('invalid fee or threshold')
    if len(rows)!=len(probs):
        raise ValueError('one prediction required per decision')
    busy_through=-1
    trades=[]
    equity=peak=0.0
    for r,p in zip(rows,probs):
        if r.t<=busy_through or threshold==1:
            continue
        side=1 if p>=threshold else (-1 if p<=1-threshold else 0)
        if side==0:
            continue
        entry,exit=quotes[r.entry],quotes[r.exit]
        a=entry.ask if side==1 else entry.bid
        b=exit.bid if side==1 else exit.ask
        gross=side*(b-a)
        net=gross-2*fee
        equity+=net
        peak=max(peak,equity)
        trades.append(Trade(r.t,r.entry,r.exit,side,p,a,b,gross,net,equity,peak-equity))
        busy_through=r.exit
    return trades

def pnl(trades):
    return trades[-1].equity if trades else 0.0

def choose(quotes,validation,probs,fee):
    # 1.0 is the explicit no-trade candidate. Prefer a stricter cutoff on ties.
    scores={t:pnl(backtest(quotes,validation,probs,t,fee)) for t in (.52,.55,.60,.65,.70,.75,.80,1.)}
    return max(scores,key=lambda t:(scores[t],t)),scores
