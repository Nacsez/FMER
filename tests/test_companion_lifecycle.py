from pathlib import Path
import sys,unittest,io,json,tempfile
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from companion_lifecycle import BrowserLeases
import launch_companion as launcher
class LifecycleTests(unittest.TestCase):
 def test_tabs_refresh_close_and_transfer_guard(self):
  now=[0];l=BrowserLeases(lambda:now[0]);self.assertFalse(l.expired())
  l.update('a');l.update('b');l.update('a',True)
  now[0]=40;l.update('b');self.assertFalse(l.expired())
  l.update('b',True);now[0]=86;self.assertTrue(l.expired())
  self.assertFalse(l.expired(active=True));now[0]=120;self.assertFalse(l.expired())
  now[0]=132;self.assertTrue(l.expired());l.update('reopened');self.assertFalse(l.expired())
 def test_crashed_browser_and_no_browser_start_timeout(self):
  now=[0];l=BrowserLeases(lambda:now[0]);now[0]=119;self.assertFalse(l.expired())
  now[0]=121;self.assertTrue(l.expired());l.update('tab');now[0]=167;self.assertFalse(l.expired());now[0]=302;self.assertTrue(l.expired())
 def test_invalid_lease_rejected(self):
  l=BrowserLeases()
  for x in (None,'','x'*81):
   with self.assertRaises(ValueError):l.update(x)
class LauncherUpgradeTests(unittest.TestCase):
 def exercise(self,app,quit_busy=False):
  with tempfile.TemporaryDirectory() as tmp:
   data=str(Path(tmp).resolve());old=dict(app=app,data_root=data)
   replies=[io.BytesIO(json.dumps(old).encode()),OSError('busy') if quit_busy else io.BytesIO(b'{}')]
   with patch.dict(launcher.os.environ,FMER_DATA_DIR=data),patch.object(launcher,'candidate_ports',return_value=(15000,)),patch.object(launcher,'health',side_effect=[None,dict(app=launcher.APP)]),patch.object(launcher.urllib.request,'urlopen',side_effect=replies) as url,patch.object(launcher.socket,'create_connection',side_effect=OSError('closed')),patch.object(launcher.socket,'socket'),patch.object(launcher.subprocess,'Popen',return_value=Mock(pid=42)) as spawn:
    try:result=launcher.launch(False)
    except RuntimeError:
     spawn.assert_not_called();raise
    self.assertEqual(url.call_args_list[1].args[0].full_url,'http://127.0.0.1:15000/api/quit')
    spawn.assert_called_once();return result
 def test_previous_known_version_quits_before_new_version_starts(self):
  self.assertFalse(self.exercise('FMER Companion 735')['reused'])
 def test_unknown_library_owner_is_not_terminated(self):
  with self.assertRaisesRegex(RuntimeError,'Another application'):
   self.exercise('Unrelated app')
 def test_busy_older_companion_is_not_force_terminated(self):
  with self.assertRaisesRegex(RuntimeError,'previous companion is busy'):
   self.exercise('FMER Companion 735',quit_busy=True)
if __name__=='__main__':unittest.main()
