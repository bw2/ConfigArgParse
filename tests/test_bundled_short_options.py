"""Config and environment settings preserve bundled short-option values."""

import argparse
import sys
import unittest

import configargparse

SETTING_SOURCES = {
    "environment": {"env_vars": {"SETTING": "configured"}},
    "config": {"config_file_contents": "setting = configured", "env_vars": {}},
}


def make_parser(prefix="-", **kwargs):
    """Makes a parser with a setting that can come from an env var or config file.

    Args:
        prefix: the prefix char for the parser's options.
        **kwargs: passed on to configargparse.ArgumentParser.

    Returns:
        configargparse.ArgumentParser: the parser, with a -v flag that counts.
    """
    parser = configargparse.ArgumentParser(prefix_chars=prefix, **kwargs)
    parser.add_argument(prefix * 2 + "setting", env_var="SETTING")
    parser.add_argument(prefix + "v", action="count", default=0)
    return parser


class TestBundledShortOptions(unittest.TestCase):
    def test_bundled_option_values_are_not_subcommands(self):
        for arguments, nargs, output, verbosity in (
            (["-vo", "run", "run"], None, "run", 1),
            (["-vvvo", "run", "run"], None, "run", 3),
            (["-vo", "run", "run"], "?", "run", 1),
            (["-vo", "run", "out", "run"], 2, ["run", "out"], 1),
            (["-vo", "run", "out", "--flag", "run"], "+", ["run", "out"], 1),
        ):
            for source, kwargs in SETTING_SOURCES.items():
                with self.subTest(arguments=arguments, nargs=nargs, source=source):
                    parser = make_parser()
                    parser.add_argument("-o", "--output", nargs=nargs)
                    parser.add_argument("--flag", action="store_true")
                    parser.add_subparsers(dest="command").add_parser("run")

                    args = parser.parse_args(arguments, **kwargs)

                    self.assertEqual(args.setting, "configured")
                    self.assertEqual(args.output, output)
                    self.assertEqual(args.v, verbosity)
                    self.assertEqual(args.command, "run")

    def test_attached_values_and_separate_options_keep_the_subcommand(self):
        for arguments in (
            ["-vorun", "run"],
            ["-vo=run", "run"],
            ["-vo=", "run"],
            ["-v", "-o", "run", "run"],
        ):
            # older argparse versions keep the '=' in an attached value
            # (eg. '-vo=run' gives '=run'), so compare with plain argparse
            plain_parser = argparse.ArgumentParser()
            plain_parser.add_argument("-v", action="count", default=0)
            plain_parser.add_argument("-o", "--output")
            expected_output = plain_parser.parse_args(arguments[:-1]).output
            for source, kwargs in SETTING_SOURCES.items():
                with self.subTest(arguments=arguments, source=source):
                    parser = make_parser()
                    parser.add_argument("-o", "--output")
                    parser.add_subparsers(dest="command").add_parser("run")

                    args = parser.parse_args(arguments, **kwargs)

                    self.assertEqual(
                        vars(args),
                        dict(
                            setting="configured",
                            v=1,
                            output=expected_output,
                            command="run",
                        ),
                    )

    def test_exact_registered_option_takes_precedence(self):
        for source, kwargs in SETTING_SOURCES.items():
            with self.subTest(source=source):
                parser = make_parser()
                parser.add_argument("-o")
                parser.add_argument("-vo", action="store_true")
                parser.add_subparsers(dest="command").add_parser("run")

                args = parser.parse_args(["-vo", "run"], **kwargs)

                self.assertEqual(
                    vars(args),
                    dict(setting="configured", v=0, o=None, vo=True, command="run"),
                )

    def test_bundles_with_custom_prefix(self):
        for allow_abbrev in (True, False):
            for source, kwargs in SETTING_SOURCES.items():
                with self.subTest(allow_abbrev=allow_abbrev, source=source):
                    parser = make_parser(prefix="+", allow_abbrev=allow_abbrev)
                    parser.add_argument("+o", dest="output")
                    parser.add_subparsers(dest="command").add_parser("run")

                    if allow_abbrev or sys.version_info >= (3, 8):
                        args = parser.parse_args(["+vo", "run", "run"], **kwargs)
                        self.assertEqual(
                            vars(args),
                            dict(
                                setting="configured", v=1, output="run", command="run"
                            ),
                        )
                    else:
                        # before Python 3.8, allow_abbrev=False also disables
                        # short flag bundles, so argparse leaves '+vo' unknown
                        args, unknown = parser.parse_known_args(
                            ["+vo", "run"], **kwargs
                        )
                        self.assertEqual(
                            vars(args),
                            dict(setting="configured", v=0, output=None, command="run"),
                        )
                        self.assertEqual(unknown, ["+vo"])

    def test_bundle_of_flags_does_not_consume_subcommand(self):
        parser = make_parser()
        parser.add_subparsers(dest="command").add_parser("run")

        args = parser.parse_args(["-vv", "run"], **SETTING_SOURCES["environment"])

        self.assertEqual(vars(args), dict(setting="configured", v=2, command="run"))


if __name__ == "__main__":
    unittest.main()
