"""Tests that the code gives the same result on Windows, macOS and Linux, wherever Python would otherwise pick from
the system it runs on: the zip entries Office files are made of, the paths the scripts print, and the encoding they
print in."""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve()


def _python_files():
    for path in sorted(ROOT.rglob("*.py")):
        if ".git" not in path.parts and path != HERE:
            yield path


def test_every_zip_entry_made_in_code_says_which_system_made_it():
    # Python marks an entry made on Windows with 0 and on any other system with 3, so a file differs by a byte.
    missing = []
    for path in _python_files():
        text = path.read_text(encoding="utf-8")
        made = text.count("zipfile.ZipInfo(")
        if made and text.count(".create_system = 3") < made:
            missing.append(path.relative_to(ROOT).as_posix())
    assert missing == []


PATH_LIKE = re.compile(r"(?<![A-Za-z])(path|paths|folder|out|deck|target|source|document|twin)(?![A-Za-z])")
SHOWN_SAFELY = (".as_posix()", ".name", ".stem", ".suffix")


def test_every_path_a_script_prints_uses_forward_slashes():
    # On Windows a path prints with backslashes: output differs from the saved samples, and a path copied into a
    # Git Bash command (how Claude Code runs commands on Windows) breaks. Scripts print paths with .as_posix().
    found = []
    for path in _python_files():
        if "tests" in path.relative_to(ROOT).parts:
            continue
        source = path.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source)):
            if not (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "print"):
                continue
            for part in (n for arg in node.args for n in ast.walk(arg)):
                if isinstance(part, ast.FormattedValue):
                    shown = ast.get_source_segment(source, part.value)
                    if PATH_LIKE.search(shown) and not shown.endswith(SHOWN_SAFELY):
                        found.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno}: {shown}")
    assert found == []


def test_every_script_prints_in_utf_8():
    # Windows gives a script's piped output its own code page (cp1252 in English): a pound sign or a curly quote then
    # reaches Claude, or a test, as a byte that is not UTF-8. Each script sets UTF-8 before it prints.
    missing = []
    for path in _python_files():
        if "tests" in path.relative_to(ROOT).parts:
            continue
        text = path.read_text(encoding="utf-8")
        if "def main(" in text and "print(" in text:
            if 'reconfigure(encoding="utf-8"' not in text and ".utf8_output()" not in text:
                missing.append(path.relative_to(ROOT).as_posix())
    assert missing == []


def test_every_test_reads_a_program_s_output_as_utf_8():
    # Text read from a program with no encoding given is read in the system's code page, cp1252 on Windows.
    found = []
    for path in _python_files():
        source = path.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", None) in ("run", "check_output", "Popen"):
                words = {k.arg: k.value for k in node.keywords}
                as_text = any(isinstance(words.get(k), ast.Constant) and words[k].value is True
                              for k in ("text", "universal_newlines"))
                if as_text and "encoding" not in words:
                    found.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno}")
    assert found == []


def test_no_command_is_handed_to_the_system_s_own_shell():
    # shell=True runs a command through cmd.exe on Windows, which knows nothing of sh, $(...) or /usr/bin. A command
    # written for sh is run with a POSIX shell found on the machine (Git Bash's on Windows, as Claude Code does).
    found = []
    for path in _python_files():
        source = path.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Call):
                if any(k.arg == "shell" and getattr(k.value, "value", False) is True for k in node.keywords):
                    found.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno}")
                if getattr(node.func, "attr", None) in ("system", "popen") and getattr(node.func.value, "id", "") == "os":
                    found.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno}")
    assert found == []


def test_no_zip_entry_is_written_by_name_alone():
    # A name alone gives the entry the clock's time and the system's own code.
    by_name = re.compile(r"\.writestr\(\s*[\"']")
    found = [f"{p.relative_to(ROOT).as_posix()}:{n}" for p in _python_files()
             for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if by_name.search(line)]
    assert found == []
