import json
import sys
import tempfile
import unittest
import subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from model import Quote, Row, Logistic, backtest, choose, features, read_quotes, split, score

class ResearchTests(unittest.TestCase):
    def test_queue_and_order_flow_are_distinct(self):
        prev=Quote(1,99,10,101,10)
        now=Quote(2,99,16,101,4)
        self.assertEqual(features(prev,now),(.6,.6,2,0))
        up=Quote(3,100,8,102,12)
        self.assertEqual(features(now,up),(-.2,.6,2,1))
        self.assertEqual(features(prev,prev),(0,0,2,0))

    def test_direction_and_costs(self):
        q=[Quote(0,99,5,101,5),Quote(1,104,5,106,5)]
        rows=[Row(0,0,1,(),1)]
        long=backtest(q,rows,[.7],.6,.25)[0]
        short=backtest(q,rows,[.3],.6,.25)[0]
        self.assertEqual((long.entry_price,long.exit_price,long.net),(101,104,2.5))
        self.assertEqual((short.entry_price,short.exit_price,short.net),(99,106,-7.5))
        self.assertEqual(short.drawdown,7.5)
        self.assertEqual(backtest(q,rows,[.5],.6,0),[])
        self.assertEqual(backtest(q,rows,[1],1.,0),[])
        self.assertRaises(ValueError,backtest,q,rows,[.9],.6,-1)

    def test_no_overlap_and_flat_fallback(self):
        q=[Quote(i,99,1,101,1) for i in range(200)]
        train,val,test=split(q,5,1)
        self.assertEqual(train[-1].exit,119)
        self.assertEqual(val[0].t-1,120)
        self.assertEqual(val[-1].exit,159)
        self.assertEqual(test[0].t-1,160)
        self.assertTrue(all(not r.y for r in test))
        ps=[.9]*len(test)
        ts=backtest(q,test,ps,.6,.02)
        self.assertTrue(all(a.exit<b.t for a,b in zip(ts,ts[1:])))
        self.assertEqual(choose(q,test,ps,.02)[0],1)
        self.assertEqual(score(test,[0.]*len(test))['brier'],0)
        self.assertRaises(ValueError,split,q,1,1)
        self.assertRaises(ValueError,split,q[:15],5,1)

    def test_holdout_cannot_change_fit(self):
        q=[Quote(i,100+i%5,1+i%9,102+i%5,10-i%9) for i in range(500)]
        altered=q[:400]+[Quote(i,5000+i,999,5010+i,1) for i in range(400,500)]
        def fit(data):
            train,val,test=split(data,5,1)
            m=Logistic(train,epochs=12)
            cutoff,grid=choose(data,val,[m.predict(r.x) for r in val],.02)
            return (m.center,m.scale,m.weights,cutoff,grid),test
        a,t1=fit(q)
        b,t2=fit(altered)
        self.assertEqual(a,b)
        self.assertNotEqual(t1,t2)

    def test_bad_data(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.csv'
            for body in ('1,101,1,100,1','1,98,0,100,1','1,98,1,100,1\n1,99,1,100,2','1,98.7,1,100,2'):
                p.write_text('step,bid,bid_qty,ask,ask_qty\n'+body+'\n')
                self.assertRaises(ValueError,read_quotes,p)

    def test_seeded_generator_and_cli(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for name in ['a','b']:
                subprocess.run(['./build/generate','signal','500','7',root/name],check=True)
            self.assertEqual((root/'a').read_bytes(),(root/'b').read_bytes())
            self.assertEqual(len(read_quotes(root/'a')),500)
            subprocess.run([sys.executable,'tools/analyze.py',root/'a','--out',root/'r'],check=True,capture_output=True)
            data=json.loads((root/'r/metrics.json').read_text())
            self.assertEqual(data['split_counts'],[294,94,94])
            self.assertTrue((root/'r/report.html').is_file())

if __name__=='__main__':
    unittest.main()
