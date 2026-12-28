import sys,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bundle import DATA, assemble,build,read,lvpack

class Packs(unittest.TestCase):
    def setUp(self):
        self.lv=lvpack()
        self.ee=read(DATA/'ee.json')
        self.m=read(DATA/'manifest.json')
        c=self.m['connections'][0]
        route=read(DATA/c['file'])
        self.joins=[dict(a=c['a'],b=c['b'],ns=c['ns'],trace=route['trace'],ways=route['ways'])]
    def compile(self):
        return assemble([self.lv,self.ee],self.joins,self.m['hubs'],self.m['prime'])[0]
    def test_determinism(self):
        snapshot=read(DATA/'network.json')
        self.assertEqual(snapshot,build()[0])
        for k in ('stations','airports','links'):self.lv[k].reverse()
        self.assertEqual(snapshot,self.compile())
    def test_disconnected(self):
        self.joins.clear()
        with self.assertRaisesRegex(ValueError,'Unexpected component'):self.compile()
    def test_reused_id(self):
        self.ee['stations'][0]['sid']=1
        with self.assertRaisesRegex(ValueError,'Reused native ID'):self.compile()
    def test_ambiguous_name(self):
        self.ee['stations'][0]['name']=self.lv['stations'][0]['name']
        with self.assertRaisesRegex(ValueError,'Ambiguous rail name'):self.compile()
    def test_source_duplicate(self):
        self.ee['stations'][0]['ref']=self.lv['stations'][0]['ref']
        with self.assertRaisesRegex(ValueError,'Duplicate source'):self.compile()
    def test_border_gap(self):
        self.joins[0]['trace'][0][0]+=.05
        with self.assertRaisesRegex(ValueError,'misses anchor'):self.compile()
    def test_duplicate_airfield(self):
        self.lv['airports'][0]['cell']=self.lv['airports'][1]['cell']
        with self.assertRaisesRegex(ValueError,'Duplicate airfield grid'):self.compile()
    def test_duplicate_exit(self):
        stop=copy.deepcopy(self.ee['stations'][0])
        stop.update(uid='EE/nexample',name='new stop',ref='nexample',sid=1000002,
                    coord=[26.1,57.8],build=[26.1,57.8])
        self.ee['stations'].append(stop)
        self.joins.append(dict(self.joins[0],b=stop['uid']))
        with self.assertRaisesRegex(ValueError,'same station exit'):self.compile()
    def test_another_independent_line(self):
        p,q=[dict(uid='ZZ/'+str(i),sid=2000000+i,name='Trial '+str(i),ref='trial'+str(i),
                  coord=[x,55],build=[x,55],kind='station')for i,x in enumerate((20,20.05))]
        line=dict(a=p['uid'],b=q['uid'],ns=0,ways=['example'],trace=[p['coord'],q['coord']])
        test=dict(country='ZZ',stations=[p,q],links=[line],airports=[])
        _,parts=assemble([test,self.ee,self.lv],self.joins,self.m['hubs']+[p['uid']],self.m['prime'])
        self.assertEqual(len(parts),3)
if __name__=='__main__':unittest.main()
