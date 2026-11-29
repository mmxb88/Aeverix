import unittest
from advisor import analyze, unique_object


def row(trial='1', **changes):
    r=dict(workload='arithmetic',agents=32,environment='fixture',revision='fixture-v1',trial=trial,vcpu=2,memory_mib=64,attempted=512,completed=512,elapsed_ms=1200,p99_ms=80,peak_mib=10,oom=False,outputs_verified=True,usd_per_hour=.05)
    r.update(changes);return r

class TestAdvisor(unittest.TestCase):
    def run_rows(self, rows, **kwargs): return analyze(rows,'arithmetic',32,**kwargs)
    def test_valid(self):
        out=self.run_rows([row(str(i)) for i in range(3)])
        self.assertTrue(out['configurations'][0]['qualifies'])
        self.assertIsNotNone(out['recommendations'][0]['recommended'])
    def test_worst_trial(self):
        out=self.run_rows([row('1'),row('2'),row('3',completed=400,p99_ms=400)])
        self.assertIsNone(out['recommendations'][0]['recommended'])
        self.assertIn('completion_below_target',out['configurations'][0]['reasons'])
        self.assertIn('latency_above_target_or_missing',out['configurations'][0]['reasons'])
    def test_insufficient(self):
        self.assertIn('insufficient_trials',self.run_rows([row()])['configurations'][0]['reasons'])
    def test_duplicate(self):
        with self.assertRaises(ValueError): self.run_rows([row(),row()])
    def test_cost(self):
        out=self.run_rows([row(str(i)) for i in range(3)]+[row(str(i),vcpu=4,usd_per_hour=.03) for i in range(3)])
        self.assertEqual(out['recommendations'][0]['recommended']['vcpu'],4)
    def test_no_price(self):
        out=self.run_rows([row(str(i),usd_per_hour=None) for i in range(3)])
        self.assertEqual(out['recommendations'][0]['basis'],'vcpu_then_memory')
    def test_oom(self):
        out=self.run_rows([row('1'),row('2'),row('3',oom=True)])
        self.assertIn('oom_observed',out['configurations'][0]['reasons'])
    def test_zero_completion(self):
        out=self.run_rows([row('1'),row('2'),row('3',completed=0,p99_ms=None)])
        self.assertIsNone(out['recommendations'][0]['recommended'])
    def test_invalid_values(self):
        for kw in [dict(completed=513),dict(elapsed_ms=0),dict(vcpu=True),dict(peak_mib=float('nan')),dict(outputs_verified=False),dict(p99_ms=1300)]:
            with self.subTest(kw=kw),self.assertRaises(ValueError): self.run_rows([row(**kw)])
    def test_no_mixing(self):
        out=self.run_rows([row('1'),row('2'),row('3',revision='other')])
        self.assertTrue(all(r['recommended'] is None for r in out['recommendations']))
    def test_mixed_workload(self):
        out=self.run_rows([row('1'),row('2'),row('3',workload='other')])
        self.assertIsNone(out['recommendations'][0]['recommended'])
    def test_duplicate_json(self):
        with self.assertRaises(ValueError):unique_object([('a',1),('a',2)])
    def test_memory_headroom(self):
        out=self.run_rows([row('1'),row('2'),row('3',peak_mib=60)])
        self.assertIn('memory_headroom_below_target',out['configurations'][0]['reasons'])

    def test_order_invariance(self):
        rows=[row(str(i),vcpu=cpu) for cpu in (4,2,1) for i in range(3)]
        self.assertEqual(self.run_rows(rows),self.run_rows(list(reversed(rows))))
    def test_explicit_thresholds(self):
        out=self.run_rows([row('1'),row('2')],min_trials=2,min_rate=300)
        self.assertEqual(out['schema_version'],1)
        self.assertEqual(out['matching_trials'],2)
        self.assertEqual(out['thresholds']['min_rate'],300)
        self.assertEqual(out['thresholds']['min_trials'],2)
    def test_no_match(self):
        out=self.run_rows([row(workload='other')])
        self.assertEqual(out['matching_trials'],0)
        self.assertEqual(out['recommendations'],[])
    def test_no_completion_even_with_zero_targets(self):
        out=self.run_rows([row(str(i),completed=0,p99_ms=None) for i in range(3)],min_completion=0,min_rate=0)
        self.assertIn('no_completed_requests',out['configurations'][0]['reasons'])
    def test_mixed_cost_does_not_compare_prices(self):
        rows=[row(str(i),vcpu=4,usd_per_hour=.01) for i in range(3)]+[row(str(i),vcpu=2,usd_per_hour=None) for i in range(3)]
        out=self.run_rows(rows)
        self.assertEqual(out['recommendations'][0]['basis'],'vcpu_then_memory')
        self.assertEqual(out['recommendations'][0]['recommended']['vcpu'],2)
    def test_inconsistent_price(self):
        with self.assertRaises(ValueError):self.run_rows([row('1'),row('2',usd_per_hour=.06)])

if __name__=='__main__': unittest.main()
