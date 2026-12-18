"""`dataranger completion` prints a shell script built from the argument parser.

Nothing here is a hand-written list: every assertion reads the generated script,
which is generated from `build_parser()`, so an option added to the parser shows
up in both shells without a second edit.
"""
import shutil
import subprocess

import pytest

from dataranger.cli import build_parser, main
from dataranger.completion import SHELLS, bash_script, zsh_script

SUBCOMMANDS = ("plan", "mcp", "bench", "demo", "patrol", "totals", "calibrate", "note", "completion")


def _subparser(parser, name):
    for action in parser._actions:
        if hasattr(action, "choices") and isinstance(action.choices, dict) and name in action.choices:
            return action.choices[name]
    raise AssertionError(f"no {name} subparser")


@pytest.mark.parametrize("render", [bash_script, zsh_script], ids=["bash", "zsh"])
def test_every_subcommand_is_completed(render):
    script = render(build_parser())
    for command in SUBCOMMANDS:
        assert command in script, command


@pytest.mark.parametrize("render", [bash_script, zsh_script], ids=["bash", "zsh"])
def test_option_names_come_from_the_parser(render):
    script = render(build_parser())
    for option in ("--facts-file", "--manifest-file", "--days", "--notify-webhook", "--out"):
        assert option in script, option


@pytest.mark.parametrize("render", [bash_script, zsh_script], ids=["bash", "zsh"])
def test_the_fixed_choices_of_an_option_are_completed(render):
    # bench --size and note --decision are the two options with fixed choices today.
    script = render(build_parser())
    assert "small medium large" in script
    assert "released kept fixed-by-hand" in script


@pytest.mark.parametrize("render", [bash_script, zsh_script], ids=["bash", "zsh"])
def test_a_new_option_appears_in_both_scripts_without_another_edit(render):
    parser = build_parser()
    _subparser(parser, "patrol").add_argument("--brand-new-option", help="added after the parser was built")
    assert "--brand-new-option" in render(parser)


@pytest.mark.parametrize("render", [bash_script, zsh_script], ids=["bash", "zsh"])
def test_options_are_completed_for_the_subcommand_that_has_them(render):
    script = render(build_parser())
    # --facts-file belongs to patrol only, so it must not be offered at the top level.
    top_level = script.split("patrol")[0]
    assert "--facts-file" not in top_level


def test_unknown_shell_fails_and_lists_the_supported_ones(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["completion", "fish"])
    assert excinfo.value.code != 0
    err = capsys.readouterr().err
    assert "bash" in err and "zsh" in err


@pytest.mark.parametrize("shell", SHELLS)
def test_the_command_prints_the_script_to_stdout(shell, capsys):
    assert main(["completion", shell]) == 0
    out = capsys.readouterr().out
    assert out.strip(), "the script must go to stdout"
    assert "dataranger" in out


def test_the_bash_script_is_valid_bash(tmp_path):
    # A word list is only half the job: the script has to parse as bash too.
    path = tmp_path / "dataranger.bash"
    path.write_text(bash_script(build_parser()))
    subprocess.run(["bash", "-n", str(path)], check=True)


@pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh is not installed here")
def test_the_zsh_script_is_valid_zsh(tmp_path):
    path = tmp_path / "dataranger.zsh"
    path.write_text(zsh_script(build_parser()))
    subprocess.run(["zsh", "-n", str(path)], check=True)


@pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh is not installed here")
def test_the_zsh_script_offers_candidates_in_a_real_zsh(tmp_path):
    """Parsing is not completing: run the generated script in zsh and read what it offers.

    `compadd` and `_files` are the only two completion builtins the script uses, so stubbing
    them to print their words turns a completion into something a test can assert on.
    """
    script = tmp_path / "dataranger.zsh"
    script.write_text(zsh_script(build_parser()))
    driver = tmp_path / "driver.zsh"
    driver.write_text("\n".join([
        "autoload -Uz compinit && compinit -u",
        f"source {script}",
        'compadd() { shift; print -r -- "$@" }',
        "_files() { : }",
        "probe() { words=(\"$@\"); CURRENT=$#words; _dataranger }",
        'print -r -- "--- top"',
        'probe dataranger ""',
        'print -r -- "--- patrol options"',
        'probe dataranger patrol "--"',
        'print -r -- "--- bench size"',
        'probe dataranger bench --size ""',
    ]) + "\n")
    out = subprocess.run(["zsh", "-f", str(driver)], check=True, capture_output=True, text=True).stdout
    top, patrol, bench = out.split("--- ")[1:]
    assert "patrol" in top and "totals" in top
    assert "--facts-file" in patrol and "--manifest-file" in patrol
    assert "small" in bench and "medium" in bench and "large" in bench
