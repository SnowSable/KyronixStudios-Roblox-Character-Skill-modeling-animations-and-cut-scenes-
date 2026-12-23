"""Build dist/kyronixstudioscharacters-<version>.skill (a zip of the skill folder) after checking it is safe and valid to share.

    python build_skill.py            # checks, then builds
    python build_skill.py --check    # checks only

Checks: SKILL.md frontmatter (name <= 64 chars, description <= 1024, body < 500 lines), every reference file linked from
SKILL.md exists, no personal or machine details in any shipped file (generic patterns below, plus one regex per line in
an optional, git-ignored `.private-patterns` file: put your usernames, real name and private repo names there).

Metadata: the same patterns run over file names and over everything inside the one binary type that ships (.rbxanim:
zlib JSON, export_info included). Any other binary (images, video, audio, .blend, .fbx, office files) fails the check,
because those carry hidden metadata (EXIF/XMP, creation tools, author fields, absolute file paths). The .skill zip is
written with a fixed date, plain 644 permissions and no extra fields (no owner IDs, no time zone). Outside CI, the git
identity that commits will publish (user.name / user.email, and every author and committer already in the history) must
not match `.private-patterns`, so your real name never goes out with a commit.
The version is the first "## x.y.z" heading in CHANGELOG.md.
"""
import json
import os
import re
import subprocess
import sys
import zipfile
import zlib

ROOT = os.path.dirname(os.path.abspath(__file__))
NAME = "kyronixstudioscharacters"
SHIP = ["SKILL.md", "LICENSE", "references", "scripts", "studio", "agents", "requirements.txt", "README.md"]          # what goes into the .skill
SKIP_DIRS = {"__pycache__", ".git"}
BINARY_OK = {".rbxanim"}                                          # binaries the checker can open and read fully
ZIP_DATE = (2026, 1, 1, 0, 0, 0)                                  # every zip entry gets this date, not the file's
PATTERNS = [
    r"[A-Za-z]:\\\\?Users\\\\?[^\\\s]+",   # Windows user folders
    r"/(?:home|Users)/[a-z][\w.-]+/",      # Unix user folders
    r"/mnt/user-data",                     # cloud session upload paths
    r"claude\.ai/(?:code/)?artifact/",     # private artifact links
    r"\b[\w.+-]+@[A-Za-z][\w-]*\.(?:com|net|org|io|dev|gg|edu|co|me|app)\b",   # email addresses
    r"placeId\s*\d+",                       # private place ids
]


def shipped():
    for top in SHIP:
        p = os.path.join(ROOT, top)
        if os.path.isfile(p):
            yield p
            continue
        for d, dirs, files in os.walk(p):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            for f in files:
                if not f.endswith((".pyc", ".blend1")):
                    yield os.path.join(d, f)


def check():
    problems = []
    skill = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n(.*)", skill, re.S)
    if not m:
        return ["SKILL.md has no frontmatter"]
    front, body = m.groups()
    name = re.search(r"^name:\s*(.+)$", front, re.M)
    desc = re.search(r"^description:\s*(.+)$", front, re.M)
    if not name or name.group(1).strip() != NAME or len(NAME) > 64:
        problems.append(f"frontmatter name must be {NAME!r} (<= 64 chars)")
    if not desc or not 0 < len(desc.group(1).strip()) <= 1024 or "<" in desc.group(1):
        problems.append("description must be 1-1024 characters with no angle brackets")
    if body.count("\n") >= 500:
        problems.append(f"SKILL.md body is {body.count(chr(10))} lines (keep it under 500; move detail to references/)")
    for ref in sorted(set(re.findall(r"(?:`|\()(references/[\w.-]+\.md)(?:`|\))", skill))):
        if not os.path.isfile(os.path.join(ROOT, ref)):
            problems.append(f"SKILL.md links {ref}, which doesn't exist")
    priv = os.path.join(ROOT, ".private-patterns")
    private = [l.strip() for l in open(priv, encoding="utf-8") if l.strip() and not l.startswith("#")] if os.path.isfile(priv) else []
    rx = re.compile("|".join(f"(?:{p})" for p in PATTERNS + private), re.I)
    for path in shipped():
        rel = os.path.relpath(path, ROOT)
        hit = rx.search(rel)
        if hit:
            problems.append(f"{rel}: personal or machine detail in the file name {hit.group(0)!r}")
        try:
            text = open(path, encoding="utf-8").read()
        except UnicodeDecodeError:
            text = binary_text(path, problems)
            if text is None:
                continue
        for i, line in enumerate(text.splitlines(), 1):
            hit = rx.search(line)
            if hit:
                problems.append(f"{rel}:{i}: personal or machine detail {hit.group(0)!r}")
    return problems + git_identity(private)


def binary_text(path, problems):
    """Every string and key inside a binary the checker understands, one per line; None (and a problem) otherwise."""
    rel = os.path.relpath(path, ROOT)
    if os.path.splitext(path)[1].lower() not in BINARY_OK:
        problems.append(f"{rel}: binary file the checker can't read; images, video, audio, .blend and office files carry "
                        "hidden metadata (EXIF/XMP, author, tool, absolute paths). Leave it out, or strip it and add a reader here")
        return None
    try:
        data = json.loads(zlib.decompress(open(path, "rb").read()))      # .rbxanim = zlib JSON
    except (zlib.error, ValueError) as e:
        problems.append(f"{rel}: not a readable .rbxanim ({e})")
        return None
    out = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                out.append(str(k))
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            out.append(o)
    walk(data)
    return "\n".join(out)


def git_identity(private):
    """The name and email every commit publishes must not match your private patterns. Skipped in CI and outside git."""
    if os.environ.get("GITHUB_ACTIONS") or not os.path.isdir(os.path.join(ROOT, ".git")):
        return []
    if not private:
        return []                                      # nothing private listed: nothing to check against
    rx = re.compile("|".join(f"(?:{p})" for p in private), re.I)
    run = lambda *a: subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True).stdout.strip()
    problems = []
    me = f"{run('config', 'user.name')} <{run('config', 'user.email')}>"
    print(f"git identity commits will publish: {me}")
    if rx.search(me):
        problems.append(f"git user.name / user.email {me!r} matches .private-patterns: every commit publishes it. "
                        "Set a handle in this repo: git config user.name \"<your handle>\" (MAINTAINING.md)")
    for who in sorted(set(run("log", "--all", "--format=%an <%ae>%n%cn <%ce>").splitlines()) - {""}):
        if rx.search(who):
            problems.append(f"a commit already in this repo's history names {who!r}; rewrite it before pushing (MAINTAINING.md)")
    return problems


def version():
    m = re.search(r"^## (\d+\.\d+\.\d+)", open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read(), re.M)
    if not m:
        sys.exit("CHANGELOG.md needs a '## x.y.z' heading")
    return m.group(1)


def build():
    out = os.path.join(ROOT, "dist", f"{NAME}-{version()}.skill")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(shipped()):
            zi = zipfile.ZipInfo(os.path.join(NAME, os.path.relpath(path, ROOT)).replace(os.sep, "/"), ZIP_DATE)
            zi.external_attr = 0o100644 << 16                        # plain file, rw-r--r--; no owner IDs or extra fields
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, open(path, "rb").read())
    return out


if __name__ == "__main__":
    probs = check()
    for p in probs:
        print("FAIL", p)
    if probs:
        sys.exit(1)
    print("checks passed")
    if "--check" not in sys.argv:
        print("built", build())
