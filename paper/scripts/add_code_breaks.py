#!/usr/bin/env python3
"""Deterministically insert invisible TeX break-points (\\- and \\allowbreak) inside long \\texttt{...} spans
across paper/sections/*.tex without altering any visible identifier characters."""
import re
from pathlib import Path

SEC_DIR = Path(r"e:\Projects\skyguard-evacuation\paper\sections")


def process_code_body(body: str) -> str:
    # Skip if body contains nested TeX commands other than \_ or existing breaks
    if "$" in body or "\\text" in body:
        return body

    # Temporarily mask existing TeX control sequences (\allowbreak, \-, \_, \{, \})
    tokens = []
    out = []
    i = 0
    while i < len(body):
        if body[i] == "\\":
            if body.startswith("\\allowbreak{}", i):
                tokens.append("\\allowbreak{}")
                i += len("\\allowbreak{}")
                continue
            elif body.startswith("\\allowbreak", i):
                tokens.append("\\allowbreak{}")
                i += len("\\allowbreak")
                continue
            elif body.startswith("\\-", i):
                tokens.append("\\-")
                i += 2
                continue
            elif i + 1 < len(body):
                tokens.append(body[i : i + 2])
                i += 2
                continue
        tokens.append(body[i])
        i += 1

    # Rebuild plain length without break markers to check >= 11 chars
    plain_chars = [t for t in tokens if t not in ("\\allowbreak", "\\-")]
    if len(plain_chars) < 11:
        return body

    # Walk space-separated chunks or full token list inserting breaks cleanly
    new_tokens = []
    n = len(tokens)
    for idx, tok in enumerate(tokens):
        new_tokens.append(tok)
        nxt = tokens[idx + 1] if idx + 1 < n else ""
        if nxt in ("\\allowbreak", "\\-"):
            continue
        if tok in (".", ":", "/", "("):
            pass
        if len(tok) == 1 and "a" <= tok <= "z" and len(nxt) == 1 and "A" <= nxt <= "Z":
            new_tokens.append("\\-")
        elif tok == "." and len(nxt) == 1 and nxt.isalpha():
            new_tokens.append("\\allowbreak{}")
        elif tok in (":", "/") and len(nxt) == 1 and nxt.isalnum():
            new_tokens.append("\\allowbreak{}")
        elif tok == "(" and len(nxt) == 1 and nxt.isalpha():
            new_tokens.append("\\allowbreak{}")

    res = "".join(new_tokens)
    res = res.replace("\\allowbreak{}\\allowbreak{}", "\\allowbreak{}").replace("\\-\\-", "\\-")
    return res


def transform_tex(text: str) -> str:
    res = []
    i = 0
    needle = "\\texttt{"
    while i < len(text):
        pos = text.find(needle, i)
        if pos == -1:
            res.append(text[i:])
            break
        res.append(text[i:pos])
        j = pos + len(needle)
        depth = 1
        while j < len(text) and depth > 0:
            if text[j] == "\\" and j + 1 < len(text):
                j += 2
                continue
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
            j += 1
        inner = text[pos + len(needle) : j - 1]
        res.append(needle + process_code_body(inner) + "}")
        i = j
    return "".join(res)


def main():
    changed = 0
    for p in sorted(SEC_DIR.glob("*.tex")):
        orig = p.read_text(encoding="utf-8")
        upd = transform_tex(orig)
        if upd != orig:
            p.write_text(upd, encoding="utf-8")
            changed += 1
            print(f"Updated break-points in {p.name}")
        else:
            print(f"No change in {p.name}")
    print(f"Done. Modified {changed} section files.")


if __name__ == "__main__":
    main()
