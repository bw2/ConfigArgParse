"""Repeating a config-file arg must read every file, not just the last."""

import os
import tempfile
import unittest

import configargparse


class TestRepeatedConfigFileArg(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

    def write_config(self, name, contents):
        path = os.path.join(self.temp_dir.name, name)
        with open(path, "w") as f:
            f.write(contents)
        return path

    def make_parser(self, **config_arg_kwargs):
        parser = configargparse.ArgumentParser()
        parser.add_argument(
            "-c", "--config", is_config_file_arg=True, **config_arg_kwargs
        )
        parser.add_argument("--name", default="hi")
        parser.add_argument("--num", type=int, default=0)
        return parser

    def test_repeated_config_arg_reads_every_file(self):
        first = self.write_config("first.ini", "[section]\nname = first\n")
        second = self.write_config("second.ini", "[section]\nnum = 7\n")

        args = self.make_parser().parse_args(["-c", first, "-c", second])

        self.assertEqual(args.name, "first")
        self.assertEqual(args.num, 7)

    def test_later_config_file_wins(self):
        first = self.write_config(
            "first.ini", "[section]\nname = first\nnum = 1\n"
        )
        second = self.write_config("second.ini", "[section]\nname = second\n")

        args = self.make_parser().parse_args(["-c", first, "-c", second])

        self.assertEqual(args.name, "second")
        self.assertEqual(args.num, 1)

    def test_single_config_arg_still_works(self):
        only = self.write_config("only.ini", "[section]\nname = only\nnum = 3\n")

        args = self.make_parser().parse_args(["-c", only])

        self.assertEqual(args.name, "only")
        self.assertEqual(args.num, 3)

    def test_config_arg_default_still_works(self):
        default = self.write_config(
            "default.ini", "[section]\nname = default\nnum = 1\n"
        )
        other = self.write_config("other.ini", "[section]\nname = other\n")

        parser = self.make_parser(default=default)
        self.assertEqual(parser.parse_args([]).name, "default")

        # A file given on the command line replaces the default file rather
        # than being read in addition to it.
        args = self.make_parser(default=default).parse_args(["-c", other])
        self.assertEqual(args.name, "other")
        self.assertEqual(args.num, 0)


if __name__ == "__main__":
    unittest.main()
