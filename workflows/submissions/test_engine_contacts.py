"""Network contacts and assignments belong to the operator, not the copied engine."""

import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]


class OperatorConfiguration(unittest.TestCase):
    def run_code(self, code, contact=""):
        env = os.environ.copy()
        env["NBS_CONTACT_EMAIL"] = contact
        env["PYTHONPATH"] = str(ROOT / "engine/src")
        result = subprocess.run([sys.executable, "-c", code], env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_crossref_omits_empty_contact(self):
        self.run_code('''
from unittest.mock import patch
from nbs_ruralscan.schema_tools import verify_metadata as m
with patch.object(m.urllib.request, "urlopen", side_effect=m.urllib.error.HTTPError("",404,"",{},None)) as call:
    assert m._crossref("10.1000/example") == (None, "not_found")
request = call.call_args.args[0]
assert "mailto" not in request.full_url
assert "mailto" not in request.get_header("User-agent")
''')

    def test_operator_contact_is_encoded(self):
        self.run_code('''
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
from nbs_ruralscan.schema_tools import verify_metadata as m
from nbs_ruralscan.ingest.acquisition_queue import UA
with patch.object(m.urllib.request, "urlopen", side_effect=m.urllib.error.HTTPError("",404,"",{},None)) as call:
    m._crossref("10.1000/example")
request = call.call_args.args[0]
assert parse_qs(urlparse(request.full_url).query)["mailto"] == ["operator+test@example.org"]
assert "operator+test@example.org" in UA["User-Agent"]
''', "operator+test@example.org")

    def test_unpaywall_requires_contact_before_network(self):
        self.run_code('''
from unittest.mock import patch
from nbs_ruralscan.schema_tools import access_status as m
with patch.object(m.urllib.request, "urlopen") as call:
    try:
        m.lookup("10.1000/example")
    except ValueError as error:
        assert "NBS_CONTACT_EMAIL" in str(error)
    else:
        raise AssertionError("Missing contact accepted")
    call.assert_not_called()
''')

    def test_unpaywall_explicit_contact_and_assignment(self):
        self.run_code('''
from unittest.mock import patch, MagicMock
from urllib.parse import parse_qs, urlparse
from nbs_ruralscan.schema_tools import access_status as m, discovery_registration as d
response = MagicMock()
response.__enter__.return_value.read.return_value = b'{"is_oa":true,"best_oa_location":{"license":"cc-by"}}'
with patch.object(m.urllib.request, "urlopen", return_value=response) as call:
    assert m.lookup("10.1000/example", email="explicit@example.org")["license"] == "cc-by"
assert parse_qs(urlparse(call.call_args.args[0]).query)["email"] == ["explicit@example.org"]
assert d._parser().get_default("assigned") == ""
''')
