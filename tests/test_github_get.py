"""Bounded GET transport; fixtures are not a claim of live authentication."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from autopilot.github_get import GHGet,parse_response
from autopilot.ci_wait import RetryAfter

REPO="owner/project"
REF="refs/heads/feature/ci"
URL="/repos/owner/project/git/ref/heads/feature%2Fci"


class TransportTests(unittest.TestCase):
    def test_strict_http_response(self):
        self.assertEqual(parse_response(b'HTTP/2.0 200 OK\r\nContent-Type: application/json\r\n\r\n{"x":1}',0),{"x":1})
        for body in (b'{"x":1,"x":2}',b'{"x":NaN}',b'[]'):
            with self.assertRaises(ValueError):
                parse_response(b"HTTP/2.0 200 OK\n\n"+body,0)
        with self.assertRaises(OSError):
            parse_response(b"HTTP/2.0 200 OK\n\n{}",1)

    def test_overflow_json_numbers_rejected(self):
        for body in (b'{"x":1e999}', b'{"x":[-1e999]}'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                parse_response(b"HTTP/2.0 200 OK\n\n"+body,0)
        self.assertEqual(parse_response(b'HTTP/2.0 200 OK\n\n{"x":1.25}',0),{"x":1.25})

    def test_rate_limit_respects_observed_retry_after_only(self):
        with self.assertRaises(RetryAfter) as exc:
            parse_response(b"HTTP/2.0 429 Too Many Requests\nRetry-After: 45\n\n{}",1)
        self.assertEqual(exc.exception.seconds,45)
        for headers in (b"",b"Retry-After: 0\n",b"Retry-After: 10\nRetry-After: 20\n"):
            with self.assertRaises(OSError):
                parse_response(b"HTTP/2.0 403 Forbidden\n"+headers+b"\n{}",1)

    def test_scope_and_only_ci_routes(self):
        get=GHGet(repo=REPO,ref=REF,executable="/usr/bin/gh")
        self.assertEqual(get._endpoint(URL),URL[1:])
        for url in ("/repos/other/project/git/ref/heads/feature%2Fci",
                    "/repos/owner/project/actions/secrets",URL+"?x=1",
                    "https://api.github.com"+URL,URL+"#fragment",
                    "/repos/owner/project/git/ref/heads/main",
                    "/repos/owner/project/actions/runs/3/attempts/1/jobs?page=11&per_page=100"):
            with self.subTest(url=url),self.assertRaises(ValueError):
                get._endpoint(url)

    @unittest.skipUnless(os.name=="posix","POSIX executor required")
    def test_subprocess_get_timeout_and_byte_limit(self):
        with tempfile.TemporaryDirectory() as d:
            exe=Path(d)/"gh-fixture"
            def fixture(code):
                exe.write_text("#!"+sys.executable+"\n"+code)
                exe.chmod(0o700)
            fixture('import sys,os\nassert "--method" in sys.argv and sys.argv[sys.argv.index("--method")+1]=="GET"\nassert os.environ["GH_PROMPT_DISABLED"]=="1"\nprint("HTTP/2.0 200 OK\\n\\n{}")\n')
            get=GHGet(repo=REPO,ref=REF,executable=exe,max_response=1024)
            self.assertEqual(get(URL,5),{})
            fixture('print("x"*8192)\n')
            with self.assertRaises(ValueError):
                get(URL,5)
            fixture('import time\ntime.sleep(3)\n')
            with self.assertRaises(TimeoutError):
                get(URL,0.2)
