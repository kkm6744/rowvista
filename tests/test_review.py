import csv
import gzip
import json
import re

from tests.case import Sandbox


class ReviewTests(Sandbox):
    def test_full_change_stream_even_when_preview_empty(self):
        self.review("--json", self.out, "--events", self.events, "--limit", 0)
        data = self.result()
        self.assertEqual(data["counts"], dict(added=1, removed=1, changed=1, schema=0, same=0))
        self.assertTrue(data["truncated"])
        self.assertEqual(data["events"], [])
        events = [json.loads(line) for line in self.read(self.events).splitlines()]
        self.assertEqual([e["kind"] for e in events], ["removed", "changed", "added"])
        self.assertEqual(events[1]["fields"], [{"name": "n", "before": "20", "after": "30"}])

    def test_sampling_is_per_type(self):
        self.write(self.b, "id,n\n2,25\n3,33\n4,22\n")
        self.review("--json", self.out, "--limit", 1)
        self.assertEqual(len(self.result()["events"]), 3)
        self.assertEqual(self.result()["counts"]["added"], 2)
        self.assertTrue(self.result()["truncated"])

    def test_order_and_composite_keys_are_exact(self):
        self.write(self.a, "\ufeffid,zone,n\na|b,c,01\na,b|c,02\n001,东,10\n1,东,99\n")
        self.write(self.b, "zone,n,id\n东,99,1\nc,01,a|b\n东,10,001\nb|c,02,a\n")
        self.review("--key", "zone", "--fail-on-change", "--json", self.out)
        self.assertEqual(self.result()["counts"]["same"], 4)

    def test_utf8_gzip_tsv_quotes_and_newlines(self):
        self.write(self.a, 'id,n\r\n1,"a,字\n""b"""\r\n')
        b = self.root / "in.TSV.GZ"
        with gzip.open(b, "wt", encoding="utf-8-sig", newline="") as out:
            csv.writer(out, delimiter="\t").writerows([["n", "id"], ['a,字\n"b"', "1"]])
        self.cli("diff", self.a, b, "--key", "id", "--fail-on-change")

    def test_schema_only_is_not_a_row_edit(self):
        self.write(self.b, "id,m\n1,new\n2,newer\n")
        self.review("--json", self.out, "--fail-on-change", code=1)
        r = self.result()
        self.assertEqual(r["schema"], dict(added=["m"], removed=["n"]))
        self.assertEqual(r["exceeded"], ["schema"])
        self.assertEqual(r["counts"]["changed"], 0)
        self.assertEqual(r["suppressed"], 2)
        self.review("--ignore", "m", "--ignore", "n", "--fail-on-change")

    def test_decimal_tolerance_exact_boundary_and_text_fallback(self):
        self.write(
            self.a,
            "id,n\n1,0.30\n2,100000000000000000000000000000.0\n3,unavailable\n4,1e5\n5,\n6,-1.01\n",
        )
        self.write(
            self.b,
            "id,n\n1,0.35\n2,100000000000000000000000000000.0501\n3,na\n4,100000\n5,0\n6,-1.06\n",
        )
        self.review("--tolerance", "n=.05", "--json", self.out)
        r = self.result()
        self.assertEqual(r["by_column"], {"n": 4})
        self.assertEqual(r["suppressed"], 2)
        self.assertEqual([v["key"]["id"] for v in r["events"]], ["2", "3", "4", "5"])

    def test_threshold_equal_passes_and_over_limit_writes_report(self):
        self.write(self.rules, '{"key":["id"],"max":{"added":1,"changed":1,"removed":1}}')
        self.assertIn("PASS", self.review("--policy", self.rules))
        self.review("--policy", self.rules, "--fail-on-change", "--json", self.out, code=1)
        self.assertEqual(self.result()["exceeded"], ["added", "changed", "removed"])

    def test_mask_applies_to_every_export_even_keys(self):
        self.write(self.a, "id,n,skip\nprivate1,private2,private3\nprivate4,private5,private6\n")
        self.write(self.b, "id,n,skip\nprivate4,private7,private8\nprivate9,private10,private11\n")
        md = self.root / "review.md"
        result = self.review(
            "--mask",
            "id",
            "--mask",
            "n",
            "--ignore",
            "skip",
            "--events",
            self.events,
            "--json",
            self.out,
            "--html",
            self.html,
            "--markdown",
            md,
        )
        self.assertNotIn("private", result)
        for path in [self.out, self.html, self.events, md]:
            self.assertNotIn("private", self.read(path))
        self.assertEqual(
            self.result()["events"][1]["fields"][0],
            {"name": "n", "before": "[masked]", "after": "[masked]"},
        )
        self.assertNotIn("[masked]", self.read(md))

    def test_embedded_json_cannot_close_script(self):
        bad = "</script><b>inert & escaped</b>"
        self.write(self.a, "id,n\n1," + bad + "\n")
        self.review("--html", self.html)
        html = self.read(self.html)
        self.assertNotIn(bad, html)
        blob = re.search(
            r'<script id="payload" type="application/json">(.*?)</script>', html, re.S
        )[1]
        self.assertEqual(json.loads(blob)["events"][0]["fields"][0]["before"], bad)

    def test_policy_errors_fail_closed(self):
        invalid = [
            "[]",
            '{"typo":1}',
            '{"max":{"added":true}}',
            '{"max":{"schema":-1}}',
            '{"key":"id"}',
            '{"key":["n"]}',
            '{"mask":["typo"]}',
            '{"mask":["n"],"mask":[]}',
            '{"tolerance":{"n":1.1}}',
            '{"tolerance":{"n":"NaN"}}',
            '{"ignore":["id"]}',
            '{"tolerance":{"n":"0"},"ignore":["n"]}',
            '{"tolerance":{"id":"1"}}',
            "{",
        ]
        for rule in invalid:
            with self.subTest(rule=rule):
                self.write(self.rules, rule)
                self.review("--policy", self.rules, "--json", self.out, code=2)
                self.assertFalse(self.out.exists())

    def test_bad_tables_do_not_leak_data_or_leave_results(self):
        for table in [
            "",
            "id,id\n1,2\n",
            "id, \n3,4\n",
            "n,m\n1,2\n",
            "id,n\n,abc\n",
            "id,n\n1,secret,extra\n",
            "id,n\nsecret\n",
            'id,n\n1,"secret\n',
            "id,n\nsecret,first\nsecret,last\n",
            "id,n\n\n",
        ]:
            with self.subTest(table=table):
                self.write(self.b, table)
                result = self.review("--events", self.events, "--json", self.out, code=2)
                self.assertNotIn("secret", result)
                self.assertFalse(self.events.exists())
                self.assertFalse(self.out.exists())
                self.assertFalse(list(self.root.glob(".rowvista-*")))

    def test_encoding_and_archive_errors(self):
        self.b.write_bytes(b"id,n\n1,\xff")
        self.review(code=2)
        bad = self.root / "bad.csv.gz"
        bad.write_bytes(gzip.compress(b"id,n\n1,foo\n")[:-5])
        self.cli("diff", self.a, bad, "--key", "id", code=2)

    def test_missing_key_and_bad_options(self):
        self.cli("diff", self.a, self.b, code=2)
        for options in [
            ["--key", "id"],
            ["--limit", -1],
            ["--limit", 10001],
            ["--tolerance", "n=1e3"],
            ["--tolerance", "n=1", "--tolerance", "n=2"],
            ["--json", self.out, "--html", self.out],
        ]:
            self.review(*options, code=2)
        self.assertFalse(self.out.exists())
