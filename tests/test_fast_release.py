from importlib.util import find_spec
from unittest import TestCase, skipUnless
from unittest.mock import patch
import os
import sys

from scripts import serve, check_staging
from passport_reader.config import Settings, FAST_ID


class LaunchTests(TestCase):
    def test_container_requires_production(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(serve, "settings", Settings.from_env()), \
                patch.object(sys, "argv", ["serve", "--container"]), self.assertRaises(SystemExit):
            serve.main()

    def test_container_port_and_loopback(self):
        env = dict(PASSPORT_ENV="production", PASSPORT_DEFAULT_MODEL=FAST_ID,
                   PASSPORT_API_KEY="x"*42, PORT="9876")
        with patch.dict(os.environ,env,clear=True), patch.object(serve,"settings",Settings.from_env()), \
                patch.object(serve.uvicorn,"run") as run:
            for args,addr,port in [([], "127.0.0.1",8000),(["--container"],"0.0.0.0",9876)]:
                with patch.object(sys,"argv",["serve",*args]):
                    serve.main()
                    self.assertEqual(run.call_args.kwargs["host"],addr)
                    self.assertEqual(run.call_args.kwargs["port"],port)
                    self.assertFalse(run.call_args.kwargs["access_log"])

    def test_smoke_client_checks_target_before_using_secret(self):
        for url in ("http://demo.onrender.com", "https://demo.onrender.com.other.org", "https://localhost"):
            with patch.dict(os.environ, PASSPORT_DEMO_URL=url), self.assertRaises(SystemExit):
                check_staging.target()


@skipUnless(find_spec("fastmrz") and find_spec("cv2"), "Install requirements-fastmrz.txt")
class FastEvidenceTests(TestCase):
    upper = "P<UTOERIKSSON<<ANNA<MARIA".ljust(44,"<")
    lower = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"

    def test_disagreement_in_names_is_withheld(self):
        from passport_reader.fast_td3 import agree
        result = agree([self.upper,self.lower,self.upper.replace("ANNA","AMNA"),self.lower])
        self.assertIsNone(result.mrz)
        self.assertNotIn("given_names",result.agreed_mrz_fields)
        self.assertNotIn("surname",result.agreed_mrz_fields)
        self.assertEqual(result.agreed_mrz_fields["passport_number"],"L898902C3")

    def test_same_wrong_composite_and_mismatching_lower_rejected(self):
        from passport_reader.fast_td3 import agree
        bad = self.lower[:-1]+"1"
        for lower in (self.lower,bad):
            self.assertIsNone(agree([self.upper,lower,self.upper,bad]))

    def test_complete_read(self):
        from passport_reader.fast_td3 import agree
        self.assertEqual(agree([self.upper,self.lower]*2).mrz,(self.upper,self.lower))
