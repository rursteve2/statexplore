import csv,copy,json,math,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from controller.adapter import extract,verify_sample,cell,readcsv,require
from compare_frozen_anchors import compare
KEYS=readcsv(ROOT/'reference/Pilot_Reference_Keys.csv')
FROZEN=[r for r in KEYS if r['expected']]
OBS=[{k:r[k] for k in ('case_id','reference_key')}|{'value':r['expected']} for r in FROZEN]
def mock_table(name,columns,rows):return dict(name=name,columns=columns,rows=rows)
class Tests(unittest.TestCase):
    def test_archived_key_inventory(self):self.assertEqual(len(compare(KEYS,OBS)),25)
    def test_wrong_value(self):
        o=copy.deepcopy(OBS);o[0]['value']='1';self.assertEqual(compare(KEYS,o)[0]['anchor_verdict'],'FAIL')
    def test_sign(self):
        o=copy.deepcopy(OBS);o[0]['value']=str(-float(o[0]['value']));self.assertEqual(compare(KEYS,o)[0]['anchor_verdict'],'FAIL')
    def test_zero_p(self):
        o=copy.deepcopy(OBS);o[1]['value']='0';self.assertEqual(compare(KEYS,o)[1]['anchor_verdict'],'FAIL')
    def test_missing(self):
        with self.assertRaises(ValueError):compare(KEYS,OBS[:-1])
    def test_duplicate(self):
        with self.assertRaises(ValueError):compare(KEYS,OBS+[OBS[0]])
    def test_extra(self):
        with self.assertRaises(ValueError):compare(KEYS,OBS+[dict(case_id='ATA-009',reference_key='fake',value='1')])
    def test_nonfinite_and_wrong_types(self):
        for val in ['NaN','Inf','-Inf','junk',True,1,None]:
            o=copy.deepcopy(OBS);o[0]['value']=val
            with self.assertRaises((ValueError,TypeError)):compare(KEYS,o)
    def test_semantic_order(self):
        r={'tables':[mock_table('Coefficients',['B','term'],[[3,'age10'],[1,'(Intercept)'],[2,'Stress']])]};self.assertEqual(extract('ATA-005',r),{'binary.coef.1':1,'binary.coef.2':2,'binary.coef.3':3})
    def test_duplicate_term(self):
        r={'tables':[mock_table('Coefficients',['term','B'],[['Stress',2],['Stress',2]])]}
        with self.assertRaises(ValueError):cell(r,'Coefficients','B',term='Stress')
    def test_missing_table(self):
        with self.assertRaises(ValueError):extract('ATA-005',{'tables':[]})
    def test_malformed_table(self):
        with self.assertRaises(ValueError):cell({'tables':[mock_table('X',['a','a'],[[1,2]])]},'X','a')
    def test_boolean_not_number(self):
        with self.assertRaises(ValueError):cell({'tables':[mock_table('X',['a'],[[True]])]},'X','a')
    def test_roster(self):
        r=[{'csv_data_row_1based':'2','identity_json':'{"ID":"2"}'},{'csv_data_row_1based':'3','identity_json':'{"ID":"3"}'}];c={'row_index':[2,3],'identities':{'ID':['2','3']}};self.assertEqual(verify_sample('ATA-002',c,r,[]),2)
        for bad in [{'row_index':[1,3],'identities':{'ID':['2','3']}},{'row_index':[2,2],'identities':{'ID':['2','2']}},{'row_index':[2,3],'identities':{'ID':['3','2']}},{'row_index':[2,3],'identities':{'ID':[2,3]}}]:
            with self.assertRaises(ValueError):verify_sample('ATA-002',bad,r,[])
    def test_gee_block_not_fake_anchors(self):self.assertEqual(extract('ATA-008',{'tables':[]}),{})
if __name__=='__main__':unittest.main(verbosity=2)
