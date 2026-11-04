"""Portable rehearsals bind each reviewed revision to its actual package."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from test_portable_companion import expected_release_profile

class Profiles(unittest.TestCase):
    def test_current_and_older_profiles_remain_distinct(self):
        for product,revision,profile in [('736',2,'736-r2'),('736',1,'736-r1'),('735',11,'735-r9'),('734',7,'734-r3')]:
            self.assertEqual(expected_release_profile(dict(product='FMER Companion '+product,companion_revision=revision)), 'fm1-compatible-to-'+profile)
    def test_unknown_revision_needs_its_own_rehearsal_definition(self):
        for revision in (None,True,0,3,'2'):
            with self.assertRaises(ValueError):expected_release_profile(dict(product='FMER Companion 736',companion_revision=revision))

if __name__=='__main__':unittest.main()
