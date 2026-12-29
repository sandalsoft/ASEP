"""Read-only Python leads for the independent, language-neutral code audit."""
import argparse
import ast
from collections import defaultdict
import json
from pathlib import Path


def review(root):
    groups = defaultdict(list)
    findings, gaps = [], []
    scanned = 0
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if any(x in {".git", ".venv", ".asep", "node_modules", "build"} for x in relative.parts):
            continue
        if path.is_symlink() or not path.is_file():
            gaps.append(str(relative))
            continue
        try:
            tree = ast.parse(path.read_bytes())
        except (OSError, ValueError, SyntaxError):
            gaps.append(str(relative))
            continue
        scanned += 1
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            body = fn.body
            if ast.get_docstring(fn) is not None:
                body = body[1:]
            position = dict(file=str(relative), line=fn.lineno, name=fn.name)
            if fn.name.startswith("test") and body and all(
                isinstance(stmt, ast.Pass) or
                (isinstance(stmt, ast.Assert) and isinstance(stmt.test, ast.Constant)
                 and bool(stmt.test.value)) for stmt in body
            ):
                findings.append(dict(kind="empty or constant test", **position))
            elif len(body) == 1 and isinstance(body[0], ast.Return):
                call = body[0].value
                if (isinstance(call, ast.Call) and not call.keywords
                        and all(isinstance(a, ast.Name) for a in call.args)
                        and [a.id for a in call.args] == [a.arg for a in fn.args.args]):
                    findings.append(dict(kind="forwarding wrapper", **position))
            elif len(body) >= 2:
                groups[tuple(ast.dump(s) for s in body)].append(position)
    for locations in groups.values():
        if len(locations) > 1:
            findings.append(dict(kind="identical bodies", locations=locations))
    return dict(python_files=scanned, skipped=gaps, unverified=findings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, nargs="?", default=Path.cwd())
    print(json.dumps(review(parser.parse_args().project), indent=2))
