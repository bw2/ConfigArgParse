"""Help handling follows the actions registered for each parser scope."""

import argparse

import pytest

import configargparse


def parser_with_config(tmp_path, prefix="-", add_help=True, valid=True, **kwargs):
    config = tmp_path / "settings.ini"
    config.write_text("[settings]\nport=443\n" if valid else "not an INI section\n")
    parser = configargparse.ArgumentParser(
        prefix_chars=prefix,
        add_help=add_help,
        default_config_files=[str(config)],
        config_file_parser_class=configargparse.ConfigparserConfigFileParser,
        **kwargs
    )
    parser.add_argument(prefix[0] * 2 + "port", type=int, default=80)
    return parser


@pytest.mark.parametrize("option", ["-h", "--help"])
@pytest.mark.parametrize("custom_help", [False, True])
def test_regular_traditional_spellings_do_not_skip_config(
    tmp_path, option, custom_help
):
    parser = parser_with_config(tmp_path, add_help=False)
    parser.add_argument(option, dest="host")
    if custom_help:
        parser.add_argument("--usage", action="help")

    args = parser.parse_args([option, "example.org"], env_vars={})

    assert args.host == "example.org"
    assert args.port == 443


@pytest.mark.parametrize("option", ["-h", "--help"])
@pytest.mark.parametrize("custom_help", [False, True])
def test_ignoring_help_keeps_regular_options(tmp_path, option, custom_help):
    parser = parser_with_config(tmp_path, add_help=False)
    parser.add_argument(option, dest="host")
    if custom_help:
        parser.add_argument("--usage", action="help")

    args, unknown = parser.parse_known_args(
        [option, "example.org"], ignore_help_args=True, env_vars={}
    )

    assert args.host == "example.org"
    assert args.port == 443
    assert unknown == []


HELP_CASES = [
    ("-", True, None, "-h"),
    ("-", True, None, "--help"),
    ("+", True, None, "+h"),
    ("+", True, None, "++help"),
    ("/", True, None, "//help"),
    ("-", False, ("--usage",), "--usage"),
    ("-", False, ("-?", "--usage"), "-?"),
    ("-", False, ("-?", "--usage"), "--usage"),
]


@pytest.mark.parametrize("prefix, add_help, aliases, option", HELP_CASES)
def test_registered_help_bypasses_bad_default_config(
    tmp_path, capsys, prefix, add_help, aliases, option
):
    parser = parser_with_config(tmp_path, prefix, add_help, valid=False)
    if aliases:
        parser.add_argument(*aliases, action="help")

    with pytest.raises(SystemExit) as caught:
        parser.parse_args([option], env_vars={})

    assert caught.value.code == 0
    output = capsys.readouterr()
    assert "usage:" in output.out
    assert output.err == ""


@pytest.mark.parametrize("prefix, add_help, aliases, option", HELP_CASES)
def test_ignoring_registered_help_still_loads_config(
    tmp_path, prefix, add_help, aliases, option
):
    parser = parser_with_config(tmp_path, prefix, add_help)
    if aliases:
        parser.add_argument(*aliases, action="help")

    args, unknown = parser.parse_known_args(
        [option], ignore_help_args=True, env_vars={}
    )

    assert args.port == 443
    assert unknown == []


@pytest.mark.parametrize("ignore_help", [False, True])
def test_resolved_short_help_alias_belongs_to_new_action(tmp_path, ignore_help):
    parser = parser_with_config(tmp_path, conflict_handler="resolve")
    parser.add_argument("-h", dest="host")

    args, unknown = parser.parse_known_args(
        ["-h", "example.org"], ignore_help_args=ignore_help, env_vars={}
    )

    assert args.host == "example.org"
    assert args.port == 443
    assert unknown == []


@pytest.mark.parametrize("ignore_help", [False, True])
@pytest.mark.parametrize("kind", ["separator", "positional", "option"])
def test_help_spellings_used_as_data_are_preserved(tmp_path, ignore_help, kind):
    parser = parser_with_config(tmp_path, add_help=False)
    parser.add_argument("--usage", action="help")
    if kind == "separator":
        parser.add_argument("values", nargs="*")
        arguments = ["--", "--usage"]
        expected = ["--usage"]
    elif kind == "positional":
        parser.add_argument("values", nargs=argparse.REMAINDER)
        arguments = ["start", "--usage"]
        expected = arguments
    else:
        parser.add_argument("--values", nargs=argparse.REMAINDER)
        arguments = ["--values", "--usage"]
        expected = ["--usage"]

    args, unknown = parser.parse_known_args(
        arguments, ignore_help_args=ignore_help, env_vars={}
    )

    assert args.values == expected
    assert args.port == 443
    assert unknown == []


def test_inactive_child_help_does_not_consume_active_child_option(tmp_path):
    parser = parser_with_config(tmp_path)
    children = parser.add_subparsers()
    active = children.add_parser("run", add_help=False)
    active.add_argument("--assist")
    inactive = children.add_parser("other", add_help=False)
    inactive.add_argument("--assist", action="help")

    args, unknown = parser.parse_known_args(
        ["run", "--assist", "literal"], ignore_help_args=True, env_vars={}
    )

    assert args.assist == "literal"
    assert args.port == 443
    assert unknown == []


@pytest.mark.parametrize("arguments", [["--tag=one"], ["--ta", "one"], ["run"]])
@pytest.mark.parametrize("ignore_help", [False, True])
def test_other_option_layouts_do_not_change_help_ownership(
    tmp_path, arguments, ignore_help
):
    parser = parser_with_config(tmp_path, add_help=False)
    parser.add_argument("-h", dest="host")
    parser.add_argument("--usage", action="help")
    parser.add_argument("--tag")
    parser.add_subparsers().add_parser("run")

    args, unknown = parser.parse_known_args(
        ["-h", "example.org"] + arguments,
        ignore_help_args=ignore_help,
        env_vars={},
    )

    assert args.host == "example.org"
    assert args.port == 443
    assert unknown == []


@pytest.mark.parametrize("ignore_help", [False, True])
def test_custom_help_with_an_attached_option_value(tmp_path, capsys, ignore_help):
    parser = parser_with_config(tmp_path, valid=ignore_help)
    parser.add_argument("--usage", action="help")
    parser.add_argument("--tag")

    if ignore_help:
        args, unknown = parser.parse_known_args(
            ["--tag=one", "--usage"], ignore_help_args=True, env_vars={}
        )
        assert args.port == 443
        assert args.tag == "one"
        assert unknown == []
    else:
        with pytest.raises(SystemExit) as caught:
            parser.parse_args(["--tag=one", "--usage"], env_vars={})
        assert caught.value.code == 0
        assert "usage:" in capsys.readouterr().out


@pytest.mark.parametrize("valid", [False, True])
def test_abbreviated_help_does_not_skip_config(tmp_path, capsys, valid):
    parser = parser_with_config(tmp_path, valid=valid)

    with pytest.raises(SystemExit) as caught:
        parser.parse_args(["--hel"], env_vars={})

    assert caught.value.code == (0 if valid else 2)
    output = capsys.readouterr()
    assert ("usage:" in output.out) == valid
    assert ("error:" in output.err) != valid


@pytest.mark.parametrize("option", ["-h", "--help"])
def test_unregistered_help_spelling_is_not_removed(tmp_path, option):
    parser = parser_with_config(tmp_path, add_help=False)
    parser.add_argument("--usage", action="help")

    args, unknown = parser.parse_known_args(
        [option], ignore_help_args=True, env_vars={}
    )

    assert args.port == 443
    assert unknown == [option]
