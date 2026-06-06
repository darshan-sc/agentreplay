import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agentcassette import cli


class CLITest(unittest.TestCase):
    def test_binary_path_uses_platform_executable_name(self):
        expected = "agentcassette.exe" if os.name == "nt" else "agentcassette"
        self.assertEqual(cli.binary_path().name, expected)

    @mock.patch("agentcassette.cli.subprocess.run")
    @mock.patch("agentcassette.cli.binary_path")
    def test_main_forwards_arguments_and_exit_code(self, binary_path, run):
        binary_path.return_value.is_file.return_value = True
        binary_path.return_value.__fspath__.return_value = "/tmp/agentcassette"
        run.return_value.returncode = 7

        with mock.patch.object(cli.sys, "argv", ["agentcassette", "validate", "run.jsonl"]):
            with self.assertRaises(SystemExit) as raised:
                cli.main()

        run.assert_called_once_with(
            ["/tmp/agentcassette", "validate", "run.jsonl"], check=False
        )
        self.assertEqual(raised.exception.code, 7)

    @mock.patch("agentcassette.cli.binary_path")
    def test_main_explains_missing_binary(self, binary_path):
        binary_path.return_value.is_file.return_value = False

        with self.assertRaisesRegex(SystemExit, "official platform wheel"):
            cli.main()
