"""Shell completion scripts for bash and zsh, generated from the argument parser.

The scripts are not written by hand: every word list is read from the parser that
`dataranger.cli.build_parser()` returns, so an option added there appears in both
shells without a second edit. Options that take a file or a folder are left to the
shell's own path completion, which both scripts fall back to when they have no
candidate of their own.
"""
from __future__ import annotations

import argparse

SHELLS = ("bash", "zsh")


def subparsers(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    """The sub-command parsers by name, in the order they were added."""
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    return {}


def _option_strings(parser: argparse.ArgumentParser) -> list[str]:
    """Every option string the parser accepts, in declaration order, without repeats."""
    seen: list[str] = []
    for action in parser._actions:
        for option in action.option_strings:
            if option not in seen:
                seen.append(option)
    return seen


def _choices_by_option(parser: argparse.ArgumentParser) -> dict[str, list[str]]:
    """The fixed choices of every option that has them, across the parser and its sub-commands."""
    out: dict[str, list[str]] = {}
    for sub in (parser, *subparsers(parser).values()):
        for action in sub._actions:
            if action.option_strings and action.choices and not isinstance(action.choices, dict):
                out.setdefault(action.option_strings[0], [str(c) for c in action.choices])
    return out


def _words(items: list[str]) -> str:
    return " ".join(items)


def bash_script(parser: argparse.ArgumentParser) -> str:
    """A bash completion script for *parser*, to be used through `eval "$(dataranger completion bash)"`."""
    commands = list(subparsers(parser))
    commands_pattern = "|".join(commands)
    top_level = [*commands, *_option_strings(parser)]
    lines = [
        "# bash completion for dataranger, generated from its argument parser.",
        '# Add this to ~/.bashrc:  eval "$(dataranger completion bash)"',
        "_dataranger_completion() {",
        "    local cur prev command i",
        "    COMPREPLY=()",
        '    cur="${COMP_WORDS[COMP_CWORD]}"',
        '    prev="${COMP_WORDS[COMP_CWORD-1]}"',
        '    command=""',
        "    for ((i = 1; i < COMP_CWORD; i++)); do",
        "        case \"${COMP_WORDS[i]}\" in",
        f"            {commands_pattern})",
        '                command="${COMP_WORDS[i]}"',
        "                break",
        "                ;;",
        "        esac",
        "    done",
    ]
    choices = _choices_by_option(parser)
    if choices:
        lines.append('    case "${prev}" in')
        for option, values in choices.items():
            lines += [
                f"        {option})",
                f'            COMPREPLY=( $(compgen -W "{_words(values)}" -- "${{cur}}") )',
                "            return 0",
                "            ;;",
            ]
        lines.append("    esac")
    lines += [
        '    if [ -z "${command}" ]; then',
        f'        COMPREPLY=( $(compgen -W "{_words(top_level)}" -- "${{cur}}") )',
        "        return 0",
        "    fi",
        '    case "${command}" in',
    ]
    for name, sub in subparsers(parser).items():
        options = _option_strings(sub)
        lines += [
            f"        {name})",
            f'            COMPREPLY=( $(compgen -W "{_words(options)}" -- "${{cur}}") )',
            "            ;;",
        ]
    lines += [
        "    esac",
        "    return 0",
        "}",
        "complete -o default -F _dataranger_completion dataranger",
    ]
    return "\n".join(lines) + "\n"


def zsh_script(parser: argparse.ArgumentParser) -> str:
    """A zsh completion script for *parser*, to be used through `eval "$(dataranger completion zsh)"`."""
    commands = list(subparsers(parser))
    commands_pattern = "|".join(commands)
    top_level = [*commands, *_option_strings(parser)]
    lines = [
        "#compdef dataranger",
        "# zsh completion for dataranger, generated from its argument parser.",
        '# Add this to ~/.zshrc:  eval "$(dataranger completion zsh)"',
        "_dataranger() {",
        '    local command=""',
        "    local word",
        "    local -a candidates",
        "    for word in ${words[2,CURRENT-1]}; do",
        '        case "${word}" in',
        f"            {commands_pattern})",
        '                command="${word}"',
        "                break",
        "                ;;",
        "        esac",
        "    done",
        '    case "${words[CURRENT-1]}" in',
    ]
    for option, values in _choices_by_option(parser).items():
        lines.append(f'        {option}) candidates=({_words(values)}); compadd -- "${{candidates[@]}}"; return 0 ;;')
    lines += [
        "    esac",
        '    case "${command}" in',
    ]
    for name, sub in subparsers(parser).items():
        lines.append(f'        {name}) candidates=({_words(_option_strings(sub))}) ;;')
    lines += [
        f'        "") candidates=({_words(top_level)}) ;;',
        "        *) candidates=(--help) ;;",
        "    esac",
        '    compadd -- "${candidates[@]}"',
        "    _files",
        "}",
        # `compdef` comes from zsh's completion system. `eval "$(dataranger completion zsh)"` is
        # often the first completion line in a .zshrc, so load it here rather than failing with
        # "command not found: compdef" on a shell that has never run compinit.
        "if ! (( $+functions[compdef] )); then",
        "    autoload -Uz compinit && compinit",
        "fi",
        "compdef _dataranger dataranger",
    ]
    return "\n".join(lines) + "\n"


RENDERERS = {"bash": bash_script, "zsh": zsh_script}
