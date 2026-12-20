#!/usr/bin/env python3
"""Compile and run every Java example in the course with javac/java, and validate every exercise:
the solution must pass all checks and the starter must not.

usage: tools/check.py [glob]          e.g.  tools/check.py "07-*"
       SHOW=1 tools/check.py 07-*     also print each program's output
"""
from __future__ import annotations
import os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HARNESS = (ROOT / "assets" / "Harness.java").read_text()


def assemble(*parts: str) -> str:
    """Join solution/starter, harness and tests, hoisting all import lines to the top (as app.js does)."""
    body = "\n\n".join(parts)
    imports = []
    for m in re.finditer(r"^import\s+[\w.*\s]+;[ \t]*$", body, re.M):
        if m.group(0).strip() not in imports:
            imports.append(m.group(0).strip())
    body = re.sub(r"^import\s+[\w.*\s]+;[ \t]*$", "", body, flags=re.M)
    return "\n".join(imports) + "\n" + body
SHOW = os.environ.get("SHOW") == "1"
ENV = {k: v for k, v in os.environ.items() if k not in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS")}
UNPUBLIC = re.compile(r"^(\s*)public\s+((?:(?:final|abstract|sealed|non-sealed|strictfp)\s+)*(?:class|interface|record|enum|@interface)\s)", re.M)


def main_class(src: str) -> str | None:
    """the top-level type that declares main"""
    pos = src.find("static void main(")
    if pos < 0:
        return None
    best = None
    for m in re.finditer(r"^(?:(?:final|abstract|sealed|non-sealed)\s+)*(?:class|record|enum|interface)\s+(\w+)", src, re.M):
        if m.start() < pos:
            best = m.group(1)
    return best


def compile_run(src: str, stdin: str = "", timeout: int = 60) -> dict:
    src = UNPUBLIC.sub(r"\1\2", src)
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "Example.java"
        f.write_text(src)
        cp = subprocess.run(["javac", "-Xlint:all,-serial", "-encoding", "UTF-8", "-d", d, str(f)],
                            capture_output=True, text=True, env=ENV)
        if cp.returncode != 0:
            return {"compiled": False, "cerr": cp.stderr + cp.stdout}
        mc = main_class(src)
        if mc is None:
            return {"compiled": True, "cerr": cp.stderr, "code": "nomain", "out": "", "err": ""}
        try:
            rp = subprocess.run(["java", "-ea", "-Xss8m", "-cp", d, mc], input=stdin, capture_output=True, text=True,
                                timeout=timeout, env=ENV, cwd=d)
            return {"compiled": True, "cerr": cp.stderr, "code": rp.returncode, "out": rp.stdout, "err": rp.stderr}
        except subprocess.TimeoutExpired:
            return {"compiled": True, "cerr": cp.stderr, "code": "timeout", "out": "", "err": ""}


def scan(text: str):
    lines = text.splitlines()
    i, out, exercises = 0, [], []
    while i < len(lines):
        l = lines[i]
        if l.startswith(":::exercise"):
            j, parts, walk = i + 1, {}, []
            while lines[j].strip() != ":::":
                m = re.match(r"^```java\s+(starter|solution|tests)\s*$", lines[j])
                if m:
                    k, body = j + 1, []
                    while not lines[k].startswith("```"):
                        body.append(lines[k]); k += 1
                    parts[m.group(1)] = "\n".join(body); j = k + 1; continue
                j += 1
            exercises.append((l[11:].strip(), parts, i + 1))
            i = j + 1; continue
        if l.startswith(":::mem"):
            while lines[i].strip() != ":::":
                i += 1
            i += 1; continue
        m = re.match(r"^```(\w+)?\s*(\w+)?\s*$", l)
        if m:
            lang, mode = m.group(1) or "", m.group(2) or ""
            j, body = i + 1, []
            while not lines[j].startswith("```"):
                body.append(lines[j]); j += 1
            stdin, k = "", j + 1
            while k < len(lines) and not lines[k].strip():
                k += 1
            if k < len(lines) and lines[k].strip() == "```stdin":
                s, sl = k + 1, []
                while not lines[s].startswith("```"):
                    sl.append(lines[s]); s += 1
                stdin = "\n".join(sl) + "\n"
            if lang == "java":
                out.append((mode, "\n".join(body), stdin, i + 1))
            i = j + 1; continue
        i += 1
    return out, exercises


def parse_checks(out: str):
    passed = len(re.findall(r"^@@CM:PASS@@", out, re.M))
    fails = re.findall(r"^@@CM:FAIL@@(.*)$", out, re.M)
    end = re.search(r"^@@CM:END@@(\d+)/(\d+)$", out, re.M)
    return passed, fails, end


def check_block(fname, mode, code, stdin, ln):
    r = compile_run(code, stdin)
    tag = f"{fname}:{ln} [{mode or 'run'}]"
    probs = []
    if mode in ("", "warn", "exit") and not r["compiled"]:
        probs.append(f"{tag} does not compile:\n{r['cerr'][:1500]}")
    elif mode == "":
        if r["cerr"].strip():
            probs.append(f"{tag} compiles with warnings:\n{r['cerr'][:800]}")
        if r["code"] != 0:
            probs.append(f"{tag} exit {r['code']}\n{r['err'][:800]}")
    elif mode == "warn" and not r["cerr"].strip():
        probs.append(f"{tag} was expected to produce a javac warning")
    elif mode == "exit" and r["code"] == 0:
        probs.append(f"{tag} was expected to exit with an error")
    elif mode == "error" and r["compiled"] and r["code"] == 0:
        probs.append(f"{tag} was expected to fail (compile error or exception) but ran fine")
    shown = f"----- {tag}\n{r.get('out', '')}{r.get('err', '') if mode in ('error', 'exit') else ''}{r.get('cerr', '') if mode in ('warn', 'error') else ''}" if SHOW else ""
    return probs, shown


def check_exercise(fname, title, parts, ln):
    tag = f"{fname}:{ln} exercise '{title}'"
    for need in ("starter", "solution", "tests"):
        if need not in parts:
            return [f"{tag} missing {need}"], ""
    probs = []
    r = compile_run(assemble(parts["solution"], HARNESS, parts["tests"]))
    if not r["compiled"]:
        return [f"{tag} solution does not compile:\n{r['cerr'][:1500]}"], ""
    p, fails, end = parse_checks(r["out"])
    if not end or r["code"] != 0 or fails or int(end.group(1)) != int(end.group(2)):
        probs.append(f"{tag} solution fails: {fails[:5]} exit {r['code']}\n{r['err'][:800]}")
    if r["cerr"].strip():
        probs.append(f"{tag} solution has javac warnings:\n{r['cerr'][:600]}")
    s = compile_run(assemble(parts["starter"], HARNESS, parts["tests"]))
    if s["compiled"]:
        sp, sf, se = parse_checks(s["out"])
        if se and s["code"] == 0 and not sf and int(se.group(1)) == int(se.group(2)):
            probs.append(f"{tag} STARTER passes all tests")
    return probs, (f"----- {tag}: {p} checks\n" if SHOW else "")


def main() -> None:
    pat = sys.argv[1] if len(sys.argv) > 1 else "*"
    jobs = []
    for f in sorted((ROOT / "content").glob(pat + ".md" if not pat.endswith(".md") else pat)):
        text = f.read_text()
        blocks, exercises = scan(text)
        for mode, code, stdin, ln in blocks:
            if mode in ("", "error", "warn", "exit"):
                jobs.append(("b", f.name, mode, code, stdin, ln))
        for title, parts, ln in exercises:
            jobs.append(("e", f.name, title, parts, ln))
    nb = sum(1 for j in jobs if j[0] == "b"); ne = len(jobs) - nb

    def run(j):
        return check_block(*j[1:]) if j[0] == "b" else check_exercise(*j[1:])

    probs = []
    with ThreadPoolExecutor(max_workers=int(os.environ.get("JOBS", "4"))) as ex:
        for p, shown in ex.map(run, jobs):
            probs.extend(p)
            if shown:
                print(shown)
    for p in probs:
        print("PROBLEM", p, "\n")
    print(f"checked {nb} code blocks, {ne} exercises: " + ("ALL OK" if not probs else f"{len(probs)} problem(s)"))
    sys.exit(1 if probs else 0)


if __name__ == "__main__":
    main()
