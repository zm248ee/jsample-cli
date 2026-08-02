import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from jsample.cli import main
from jsample.sampler import (
    JsonlError,
    count_labels,
    format_balance,
    read_jsonl,
    reservoir_sample,
    split_records,
    write_jsonl,
)


def sample_rows(count: int) -> list[dict[str, object]]:
    return [
        {"id": index, "status": "200" if index % 3 else "404", "path": f"/item/{index}"}
        for index in range(count)
    ]


class SamplerTests(unittest.TestCase):
    def test_reservoir_sample_is_deterministic(self):
        rows = sample_rows(40)
        first = reservoir_sample(rows, 8, 42)
        second = reservoir_sample(rows, 8, 42)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 8)

    def test_reservoir_sample_zero(self):
        self.assertEqual(reservoir_sample(sample_rows(3), 0, 7), [])

    def test_read_jsonl_skips_blank_lines(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "data.jsonl"
            path.write_text('\n{"id": 1}\n\n{"id": 2}\n', encoding="utf-8")
            rows = list(read_jsonl(path))
            self.assertEqual(rows, [{"id": 1}, {"id": 2}])

    def test_read_jsonl_rejects_non_object(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "data.jsonl"
            path.write_text("[1, 2, 3]\n", encoding="utf-8")
            with self.assertRaises(JsonlError):
                list(read_jsonl(path))

    def test_split_records_keeps_rows_disjoint(self):
        rows = sample_rows(10)
        train, test = split_records(rows, 0.3, 11)
        self.assertEqual(len(train), 7)
        self.assertEqual(len(test), 3)
        self.assertFalse({row["id"] for row in train} & {row["id"] for row in test})

    def test_count_labels_marks_missing_field(self):
        rows = [{"status": "200"}, {"status": "200"}, {"path": "/x"}]
        counts = count_labels(rows, "status")
        self.assertEqual(counts["200"], 2)
        self.assertEqual(counts["<missing>"], 1)
        self.assertIn("status", format_balance("status", counts))

    def test_write_jsonl_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "nested" / "out.jsonl"
            write_jsonl(path, [{"id": 1}, {"id": 2}])
            self.assertEqual(list(read_jsonl(path)), [{"id": 1}, {"id": 2}])


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.input = self.root / "logs.jsonl"
        self.input.write_text(
            "\n".join(json.dumps(row) for row in sample_rows(12)) + "\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_cli_writes_sample_and_report(self):
        output = self.root / "sample.jsonl"
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main([str(self.input), "--n", "5", "--seed", "42", "--out", str(output)])
        self.assertEqual(code, 0)
        self.assertEqual(len(list(read_jsonl(output))), 5)
        self.assertIn("sampled 5 records", stdout.getvalue())
        self.assertIn("status", stdout.getvalue())

    def test_cli_split_writes_both_files(self):
        split_dir = self.root / "split"
        code = main(
            [
                str(self.input),
                "--n",
                "10",
                "--seed",
                "7",
                "--test-fraction",
                "0.4",
                "--split-dir",
                str(split_dir),
                "--quiet",
            ]
        )
        self.assertEqual(code, 0)
        train = list(read_jsonl(split_dir / "train.jsonl"))
        test = list(read_jsonl(split_dir / "test.jsonl"))
        self.assertEqual(len(train), 6)
        self.assertEqual(len(test), 4)

    def test_cli_rejects_negative_sample_size(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = main([str(self.input), "--n", "-1"])
        self.assertEqual(code, 2)
        self.assertIn("--n", stderr.getvalue())

    def test_cli_reports_invalid_json(self):
        bad = self.root / "bad.jsonl"
        bad.write_text("not json\n", encoding="utf-8")
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = main([str(bad), "--n", "2"])
        self.assertEqual(code, 1)
        self.assertIn("invalid json", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
