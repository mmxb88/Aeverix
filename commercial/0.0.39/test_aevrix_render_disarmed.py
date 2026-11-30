from pathlib import Path
import tempfile
import unittest
from aevrix_render_disarmed import application, check_disk, check_environment, SERVICE, DIRNAME

class PreflightTests(unittest.TestCase):
    def test_platform_and_mode_are_bound(self):
        good=dict(RENDER="true",RENDER_SERVICE_ID=SERVICE,RENDER_SERVICE_TYPE="pserv")
        check_environment(good)
        for fields in ({"RENDER":"false"},{"RENDER_SERVICE_ID":"elsewhere"},
                       {"RENDER_SERVICE_TYPE":"web"},{"STRIPE_KEY":"fixture"},
                       {"AEVRIX_SANDBOX_OIDC_CLIENT_ID":"fixture"},
                       {"AEVRIX_LIVE_CHECKOUT":"1"}):
            with self.assertRaises(ValueError):
                check_environment(good | fields)

    def test_probe_removes_its_own_file_and_preserves_other_state(self):
        with tempfile.TemporaryDirectory() as t:
            disk=Path(t)
            root=disk/DIRNAME
            root.mkdir(mode=0o700)
            state=root/"private-state.db"
            state.write_bytes(b"untouched")
            sandbox=disk/"aevrix-synthetic-v1"
            sandbox.mkdir()
            check_disk(disk,mounted=lambda p:p==disk)
            self.assertEqual(list(root.iterdir()),[state])
            self.assertEqual(state.read_bytes(),b"untouched")
            self.assertEqual(list(sandbox.iterdir()),[])

    def test_no_mount_symlink_or_shared_permissions(self):
        with tempfile.TemporaryDirectory() as t:
            disk=Path(t)
            root=disk/DIRNAME
            root.mkdir(mode=0o755)
            root.chmod(0o755)
            with self.assertRaises(ValueError): check_disk(disk,mounted=lambda _:False)
            with self.assertRaises(ValueError): check_disk(disk,mounted=lambda _:True)
            root.rmdir()
            root.symlink_to(disk, target_is_directory=True)
            with self.assertRaises(ValueError): check_disk(disk,mounted=lambda _:True)

    def test_health_only_never_checkout_or_webhook(self):
        for method,path,qs,status in (("GET","/healthz","","200"),
              ("POST","/healthz","","404"),("GET","/healthz","q=1","404"),
              ("POST","/v1/stripe/live/webhook","","404"),("POST","/v1/live/checkout","","404"),
              ("POST","/v1/live/license","","404"),("GET","/v1/live/download","","404")):
            got=[]
            data=b"".join(application(dict(REQUEST_METHOD=method,PATH_INFO=path,QUERY_STRING=qs),
                                      lambda code,headers:got.append((code,headers))))
            self.assertTrue(got[0][0].startswith(status))
            self.assertEqual(dict(got[0][1])["Cache-Control"],"no-store")
            self.assertEqual(bool(data),status=="200")

if __name__=="__main__":
    unittest.main()
