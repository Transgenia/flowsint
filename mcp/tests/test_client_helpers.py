"""Tests for the pure helpers of the flowsint MCP wrapper. Stdlib only, no network.

Run from the repo root:  py -3 -m unittest discover -s mcp/tests -v
"""
import ast
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
MCP_DIR = os.path.dirname(HERE)
sys.path.insert(0, MCP_DIR)

from flowsint_client import (  # noqa: E402
    node_props, redact_secrets, summarize_graph, summarize_logs,
)


def _node(ntype, props, label="n"):
    return {"id": "1", "nodeLabel": label, "nodeType": ntype, "nodeProperties": props}


class SummarizeGraphProps(unittest.TestCase):
    def test_whois_exposes_infra_fields_and_never_email(self):
        node = _node("whois", {
            "registrar": "Example Registrar", "creation_date": "2010-01-01",
            "expiration_date": "2027-01-01", "email": "persona@example.com",
            "organization": None, "domain": {"domain": "example.com"},
        })
        out = summarize_graph({"nds": [node], "rls": []})
        props = out["nodes"][0]["props"]
        self.assertEqual(props["registrar"], "Example Registrar")
        self.assertEqual(props["expiration_date"], "2027-01-01")
        self.assertNotIn("email", props)
        self.assertNotIn("domain", props)
        self.assertNotIn("organization", props)

    def test_certificate_fields_are_clipped(self):
        node = _node("SSLCertificate", {
            "issuer": "X" * 500, "is_expired": False, "key_size": 2048,
            "san_domains": ["d%d.example.com" % i for i in range(40)],
        })
        props = node_props(node)
        self.assertEqual(len(props["issuer"]), 200)
        self.assertIs(props["is_expired"], False)
        self.assertEqual(props["key_size"], 2048)
        self.assertEqual(len(props["san_domains"]), 10)

    def test_other_node_types_keep_the_compact_shape(self):
        out = summarize_graph({"nds": [_node("domain", {"domain": "example.com"})], "rls": []})
        self.assertEqual(set(out["nodes"][0]), {"id", "label", "type"})


class SummarizeLogs(unittest.TestCase):
    def test_completed_run_with_http_error_is_reported_as_failure(self):
        items = [
            {"type": "INFO", "created_at": "t1",
             "payload": {"message": "HTTP error 400 for https://api.example.com/v1: Client error"}},
            {"type": "COMPLETED", "created_at": "t2", "payload": {"message": "done"}},
            {"type": "FAILED", "created_at": "t3",
             "payload": {"message": "Enricher domain_to_asn errored: Required vault secret 'X' is missing."}},
            {"type": "INFO", "created_at": "t4", "payload": {"message": "Received 1 inputs"}},
        ]
        out = summarize_logs(items)
        self.assertEqual(out["failure_count"], 2)
        self.assertEqual([f["created_at"] for f in out["failures"]], ["t1", "t3"])
        self.assertEqual(len(out["logs"]), 4)

    def test_parse_and_array_errors_count_as_failures(self):
        items = [
            {"type": "INFO", "payload": {"message": "Template enricher error: Failed to parse JSON response: x"}},
            {"type": "INFO", "payload": {"message": "Expected array response but got NoneType"}},
        ]
        self.assertEqual(summarize_logs(items)["failure_count"], 2)

    def test_credentials_in_logged_urls_are_redacted(self):
        secret = "at_" + "A1b2C3d4" * 3
        items = [{"type": "INFO", "payload": {"message":
                  "HTTP error 403 for url 'https://api.example.com/v3?apiKey=%s&emailAddress=x'" % secret}}]
        out = summarize_logs(items)
        blob = repr(out)
        self.assertNotIn(secret, blob)
        self.assertIn("apiKey=<redacted>", blob)
        self.assertIn("emailAddress=x", blob)

    def test_redact_leaves_non_secret_text_alone(self):
        self.assertEqual(redact_secrets("domainName=example.com&type=TXT"),
                         "domainName=example.com&type=TXT")

    def test_non_list_input_is_tolerated(self):
        self.assertEqual(summarize_logs({"unexpected": 1})["failure_count"], 0)


class ReconCompanyContract(unittest.TestCase):
    """The skill once documented a 'mode' parameter that the wrapper never had."""

    def test_recon_company_schema_has_no_mode_parameter(self):
        with open(os.path.join(MCP_DIR, "flowsint_mcp.py"), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        keys = None
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                for k, v in zip(node.keys, node.values):
                    if isinstance(k, ast.Constant) and k.value == "flowsint_recon_company":
                        schema = v.elts[2]
                        keys = {x.value for x in schema.keys if isinstance(x, ast.Constant)}
        self.assertIsNotNone(keys, "flowsint_recon_company not found in the tool table")
        self.assertEqual(keys, {"seed_domain", "org_name", "name", "only"})


if __name__ == "__main__":
    unittest.main()
