import json
from pathlib import Path
import unittest
from firstscan import check, target_probe

here = Path(__file__).parent
policy = json.loads((here / 'kiosk.json').read_text())
def run(lines, p=policy):
    return check('[+script] .script = {\n'+lines+'\n}',p)
def codes(lines):
    return [i['code'] for i in run(lines)['issues']]

class TestHost(unittest.TestCase):
    def test_ordered(self):
        r = check((here / 'ordered.build').read_text(),policy)
        self.assertEqual((r['issues'],r['wait_cap_ms']),([],1300))
        with self.subTest('ordered target export'):
            probe = target_probe((here / 'ordered.build').read_text(),policy)
            self.assertIn('observe("/dev/scan0", 5)', probe)
            self.assertIn('observe("/dev/receipt", 7)', probe)
            self.assertIn('ClockCycles()', probe)
            self.assertIn('SYSPAGE_ENTRY(qtime)', probe)
    def test_risky(self):
        r = check((here / 'risky.build').read_text(),policy)
        self.assertEqual([i['code'] for i in r['issues']],['ORDER','RACE','ORDER','BLOCK','RACE','BUDGET'])
        self.assertEqual(r['wait_cap_ms'],5300)
        with self.subTest('block risky export'):
            with self.assertRaises(ValueError):
                target_probe((here / 'risky.build').read_text(),policy)
    def test_no_preceding(self):
        self.assertEqual(codes('waitfor /dev/scan0 0.3'),['ORDER'])
    def test_existing(self):
        self.assertEqual(codes('reopen /dev/console 0.1'),[])
    def test_default(self):
        self.assertEqual(run('reopen')['wait_cap_ms'],5000)
    def test_tenths(self):
        self.assertEqual(run('waitfor /dev/console 0.1')['wait_cap_ms'],100)
    def test_overprecision(self):
        with self.assertRaises(ValueError): run('waitfor /dev/console 1.11')
    def test_external(self):
        with self.assertRaises(ValueError): run('[+external] waitfor /dev/console 1 10')
    def test_internal_poll(self):
        with self.assertRaises(ValueError): run('waitfor /dev/console 1 10')
    def test_foreground(self):
        self.assertEqual(codes('scan-manager'),['BLOCK'])
    def test_no_wait(self):
        self.assertEqual(codes('scan-manager &\nintake-reader &'),['RACE'])
    def test_with_modifier(self):
        self.assertEqual(codes('[pri=11] /sbin/scan-manager & # sample\nwaitfor /dev/scan0 1.5\nintake-reader &'),[])
    def test_no_script(self):
        with self.assertRaises(ValueError): check('hello',policy)
    def test_unknown(self):
        self.assertEqual(codes('something &'),['REVIEW'])
    def test_zero(self):
        self.assertEqual(codes('scan-manager &\nwaitfor /dev/scan0 0.0'),['ZERO'])
    def test_negative(self):
        with self.assertRaises(ValueError): run('waitfor /dev/scan0 -1.0')
    def test_invalid_policy(self):
        with self.assertRaises(ValueError): run('',dict(policy,budget_ms=-5))
    def test_duplicate(self):
        with self.assertRaises(ValueError): run('',dict(policy,producers={'a':'/dev/r','b':'/dev/r'}))
    def test_cap_boundary(self):
        self.assertEqual(codes('reopen /dev/console 1.5'),[])
    def test_manager_restart(self):
        self.assertEqual(codes('scan-manager &\nwaitfor /dev/scan0 0.3\nscan-manager &\nintake-reader &'),['RACE'])
