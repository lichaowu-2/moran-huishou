#!/usr/bin/env python3
"""moran-huishou: a clone from the starting line that redoes the work while the session checks itself.

  start   --session ID                 fork the clone and leave it waiting
  round   --session ID                 clone reads the main result, then redoes the work; run it in the background
  collect --session ID [--file F]      hand in the session's own check, wait for hers, print it
  reply   --session ID [--file F]      one exchange of views
  log     --session ID --both N ...    record what was confirmed, and who found it
  status  --session ID | stats         look at state / totals over all sessions
  hook-prompt                          UserPromptSubmit hook: automatic mode (reads JSON on stdin)
  hook-stop                            Stop hook (reads JSON on stdin)
  hook-guard                           PreToolUse hook used inside the clone

Standard library only. State lives in ~/.moran-huishou (override: MORAN_HUISHOU_HOME).
It holds your prompts in plain text, so it is kept out of your repository.
Without --file, collect takes own/ID.md in that folder and reply takes own/ID-view.md, and each removes the file afterwards.
"""
import argparse, base64, contextlib, io, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("MORAN_HUISHOU_HOME") or Path.home() / ".moran-huishou").resolve()
OWN = HOME / "own"           # the session's own check waits here; the check skill lets it write here without asking
CHILD = "MORAN_HUISHOU_CHILD"
ROUND_DIR = "MORAN_HUISHOU_ROUND_DIR"
LOCK_WAIT = 10               # seconds; longer than the Stop hook ever holds the lock
COLLECT_WAIT = 540           # seconds collect waits for the clone; Claude Code ends a command after ten minutes at most
AUTO_DEFAULTS = {"model": "sonnet", "effort": "medium"}   # automatic mode starts out the way we run it, unless set
DEFAULTS = {
    "auto": False,           # true = the session is told to start and check on its own; costs extra quota
    "model": "",             # empty = your default model
    "effort": "",            # empty = default
    "tools": ["Read", "Grep", "Glob", "Write", "Edit"],
    "allow": [],             # extra permission rules, e.g. "Bash(npm test *)" (add "Bash" to tools too)
    "timeout_minutes": 30,
    "remind_after_chars": 0  # Stop hook reminder once this much new text has built up; 0 = off
}


def die(msg, code=1):
    print("moran-huishou: " + msg, file=sys.stderr)
    sys.exit(code)


def config():
    c = dict(DEFAULTS)
    p = HOME / "config.json"
    if p.exists():
        try:
            given = json.loads(p.read_text(encoding="utf-8-sig"))
        except ValueError as e:
            die("cannot read %s: %s" % (p, e))
        if not isinstance(given, dict):
            die("%s must hold a JSON object" % p)
        for k, v in given.items():
            if k not in DEFAULTS:
                print("moran-huishou: ignoring unknown setting %r in %s" % (k, p), file=sys.stderr)
            elif isinstance(v, bool) != isinstance(DEFAULTS[k], bool) or \
                    not isinstance(v, (int, float) if isinstance(DEFAULTS[k], int) else type(DEFAULTS[k])):
                die("wrong type for %r in %s" % (k, p))
            elif isinstance(v, list) and not all(isinstance(x, str) for x in v):
                die("item %d of %r in %s must be text" % ([isinstance(x, str) for x in v].index(False) + 1, k, p))
            else:
                c[k] = v
    if c["auto"]:
        for k, v in AUTO_DEFAULTS.items():
            c[k] = c[k] or v
    return c


def state_path(session):
    if not re.fullmatch(r"[0-9A-Za-z-]+", session or ""):
        die("bad session id: %r" % session)
    return HOME / "sessions" / session / "state.json"


def load(session):
    p = state_path(session)
    if not p.exists():
        die("no clone is waiting for this session. Run start before the work begins.")
    try:
        st = json.loads(p.read_text(encoding="utf-8"))
        ok = all(type(st[k]) is t for k, t in (("session", str), ("cwd", str), ("clone", str), ("round", int), ("offset", int))) \
            and type(st.get("cost_usd", 0)) in (int, float)
    except (ValueError, KeyError, TypeError):
        ok = False
    if not ok:
        die("%s is damaged. To keep the old rounds, rename the folder it is in, then run start again." % p)
    return st


def save(st):
    p = state_path(st["session"])
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


@contextlib.contextmanager
def locked(session, wait):
    """Held from reading the state to saving it, so a slow command cannot put back what another has moved on.
    The system releases it when the process ends, however it ends."""
    p = state_path(session).with_name("lock")
    p.parent.mkdir(parents=True, exist_ok=True)
    give_up = time.monotonic() + wait
    with open(p, "a+b") as f:
        while True:
            try:
                f.seek(0)
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except (BlockingIOError, PermissionError):
                if time.monotonic() >= give_up:
                    die("another start, round, collect or reply is still running for this session. Run this again when it has finished.")
                time.sleep(0.1)
        try:
            yield
        finally:
            if os.name == "nt":
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def transcript(session):
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    hits = list(base.glob("*/%s.jsonl" % session))
    if not hits:
        die("no transcript found for session %s under %s" % (session, base))
    return max(hits, key=lambda p: p.stat().st_mtime)


# ---- reading the transcript -------------------------------------------------
# The transcript format is internal to Claude Code and can change. Everything
# that depends on it is in this section.

def blocks(content):
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [b for b in (content or []) if isinstance(b, dict)]


def strip_injected(t):
    t = (t or "").strip()
    while t.startswith("<system-reminder>") and "</system-reminder>" in t:
        t = t.split("</system-reminder>", 1)[1].strip()
    while t.endswith("</system-reminder>") and "<system-reminder>" in t:
        t = t.rsplit("<system-reminder>", 1)[0].strip()
    return t


def tag(t, name):
    a, b = "<%s>" % name, "</%s>" % name
    return t.split(a, 1)[1].split(b, 1)[0].strip() if a in t and b in t else ""


NOT_TYPED = ("<task-notification", "<local-command-", "<bash-stdout", "<bash-stderr", "<system-reminder",
             "<cross-session-message", "<teammate-message", "[Request interrupted")


def text_of(rec):
    return "".join(b.get("text") or "" for b in blocks((rec.get("message") or {}).get("content")) if b.get("type") == "text")


def is_start(rec):
    """Whether this record is the user typing /moran-huishou:start."""
    return rec.get("type") == "user" and not rec.get("isMeta") and "moran-huishou:start" in tag(text_of(rec), "command-name")


def user_answers(rec):
    """What the user picked or typed in a question dialog, or said when refusing a tool call."""
    res = rec.get("toolUseResult")
    if isinstance(res, dict) and isinstance(res.get("answers"), dict) and res["answers"]:
        return "\n\n".join("(The session asked: %s)\n%s" % (q, a if isinstance(a, str) else json.dumps(a, ensure_ascii=False))
                           for q, a in res["answers"].items())
    for b in blocks((rec.get("message") or {}).get("content")):
        c = "".join(x.get("text") or "" for x in blocks(b.get("content")))
        if b.get("is_error") and c.startswith("The user doesn't want to") and "the user said:\n" in c:
            return "(Refusing a tool call)\n" + c.split("the user said:\n", 1)[1].strip()
    return None


def user_words(rec, keep=None):
    """The user's own words in this record, or None.

    keep(block) stores an attached image or document and returns its path.
    When in doubt, this keeps the text: a stray notice costs little, a lost instruction costs the round.
    """
    if rec.get("isMeta") or rec.get("isSidechain") or rec.get("isCompactSummary"):
        return None
    if rec.get("type") == "attachment":            # typed while the session was working
        a = rec.get("attachment") or {}
        if a.get("type") != "queued_command" or (a.get("origin") or {}).get("kind", "human") != "human":
            return None
        content = a.get("prompt")
    elif rec.get("type") == "user":
        if (rec.get("origin") or {}).get("kind", "human") != "human":
            return None
        content = (rec.get("message") or {}).get("content")
    else:
        return None
    bs = blocks(content)
    if any(b.get("type") == "tool_result" for b in bs):
        return user_answers(rec)
    parts, files = [], []
    for b in bs:
        if b.get("type") == "text":
            parts.append(strip_injected(b.get("text")))
        elif b.get("type") in ("image", "document"):
            path = keep(b) if keep else None
            files.append("[The user attached this %s: %s]" % (b["type"], path) if path else
                         "[The user attached %s here. It could not be passed on to you.]" % ("an image" if b["type"] == "image" else "a document"))
            parts.append(files[-1])
    t = "\n".join(filter(None, parts))
    if t.startswith("<command-") and "<command-name>" in t:
        name, args = tag(t, "command-name"), "\n".join(filter(None, [tag(t, "command-args")] + files))
        if "moran-huishou" in name:
            return args if args and is_start(rec) else None
        return "%s %s" % (name, args) if args else None
    if t.startswith("<bash-input>"):
        return "! " + tag(t, "bash-input")
    if not t or t.startswith(NOT_TYPED):
        return None
    return t


def start_offset(path):
    """Where the first stretch begins: at the message that asked for the clone, since it may also hold the task.
    A bare /moran-huishou:start holds none, so then it is the user's last message before it: the task is often
    given first and the clone asked for next. With no such message it is the bare start itself if something is
    attached to it, or else the end of the last finished line."""
    pos, found, no_text = 0, None, True
    with open(path, "rb") as f:
        for line in f:
            if not line.endswith(b"\n"):             # still being written: the first round reads it
                break
            here, pos = pos, pos + len(line)
            if b'"user"' not in line and b"queued_command" not in line:
                continue
            try:
                r = json.loads(line)
            except ValueError:                       # one that matters is reported by read_from
                continue
            if not isinstance(r, dict) or r.get("toolUseResult") is not None:
                continue
            if user_words(r):
                bare = is_start(r) and not tag(text_of(r), "command-args")
                if found is None or not bare:
                    found, no_text = here, bare
    if no_text:
        read_from(path, 0)                           # an unreadable line may be the message that is missing
    return pos if found is None else found


def fits(path, offset):
    """Whether a saved position still makes sense. It does not if the transcript was shortened or replaced."""
    with open(path, "rb") as f:
        f.seek(max(offset - 1, 0))
        return offset == 0 or f.read(1) == b"\n"


def read_from(path, offset, until=None, bad=None):
    """The finished records from offset on, and where they end. An unreadable one may hold the user's words,
    so it stops the program, unless the caller passes a list to collect the line numbers in."""
    with open(path, "rb") as f:
        f.seek(offset)
        data = f.read() if until is None else f.read(until - offset)
    end = data.rfind(b"\n") + 1                    # leave a half-written last line for next time
    recs, broken = [], []
    for i, line in enumerate(data[:end].split(b"\n"), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except ValueError:
            r = None
        if isinstance(r, dict):
            recs.append(r)
        else:
            broken.append(i)
    if broken:
        with open(path, "rb") as f:
            before = f.read(offset).count(b"\n")
        broken = [before + i for i in broken]
        if bad is None:
            die("line %s of %s cannot be read, and it may hold something the user said. Stopped; nothing was marked as checked. "
                "To go on from after it, the user has to say what to do next, then run start again." % (", ".join(map(str, broken)), path))
        bad += broken
    return recs, offset + end


# This program run on its own, not a command that only mentions it.
OWN_COMMAND = re.compile(r"""python[\d.]*\s+(?:"[^"\n]*moran_huishou\.py"|'[^'\n]*moran_huishou\.py'|[^\s"';&|]*moran_huishou\.py)"""
                         r"""\s+(?:start|round|collect|reply|log|status|stats)\b(?:"[^"]*"|'[^']*'|\d?>&\d|[^;&|\n"'])*""")


def digest(recs, keep=None):
    """[(user words, [assistant texts], [actions])] in order."""
    turns = []
    for r in recs:
        w = user_words(r, keep)
        if w:
            turns.append((w, [], []))
            continue
        if r.get("type") != "assistant" or r.get("isSidechain") or not turns:
            continue
        for b in blocks((r.get("message") or {}).get("content")):
            if b.get("type") == "text" and b.get("text", "").strip():
                turns[-1][1].append(b["text"].strip())
            elif b.get("type") == "tool_use":
                i = b.get("input") or {}
                if b.get("name") in ("Write", "Edit", "NotebookEdit"):
                    where = str(i.get("file_path") or i.get("notebook_path"))
                    if OWN not in Path(where).expanduser().parents:     # its own check is not hers to look for
                        turns[-1][2].append("%s %s" % (b["name"], where))
                elif b.get("name") in ("Bash", "PowerShell"):
                    c = str(i.get("command", "")).strip()
                    if not OWN_COMMAND.fullmatch(c):
                        turns[-1][2].append("Ran: " + c)
    return turns


# ---- talking to the clone ---------------------------------------------------

def prompt(name, **kw):
    t = (ROOT / "prompts" / (name + ".md")).read_text(encoding="utf-8")
    return re.sub(r"\{(\w+)\}", lambda m: str(kw.get(m.group(1), m.group(0))), t)


def find_claude(folder):
    """Full path of the claude command. npm installs it on Windows as claude.cmd."""
    exe = shutil.which("claude")
    if not exe:
        die("the `claude` command is not on PATH")
    if Path(exe).resolve().parent in (Path.cwd().resolve(), Path(folder).resolve()):
        die("refusing to run %s from the project folder. Remove it or fix PATH." % exe)
    return exe


def run_claude(cmd, text, timeout, **kw):
    """subprocess.run for claude, also when it is a .cmd file."""
    batch = cmd[0].lower().endswith((".cmd", ".bat"))
    if batch:                                      # cmd.exe reads these characters itself, even inside quotes
        bad = [x for x in cmd if re.search(r'[&|<>^%!"\r\n]', x)]
        if bad:
            die("claude.cmd cannot take these characters: %s. Change the folder name or setting, or install the native claude." % " ".join(bad))
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, encoding="utf-8", errors="replace", **kw)
    try:
        out, err = p.communicate(text, timeout)
    except BaseException:
        # Every wait here has a limit: a claude that cannot be ended must not hold this program, and its lock, for good.
        if batch:                                  # killing cmd.exe alone would leave claude running
            with contextlib.suppress(subprocess.TimeoutExpired):
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=10)
        p.kill()
        try:
            p.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            print("moran-huishou: the clone's process could not be ended. It may still be running and using your quota.", file=sys.stderr)
        raise
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def ask(st, resume, text, round_dir, fork=False):
    exe = find_claude(st["cwd"])
    c = config()
    guard = {"hooks": {"PreToolUse": [{"matcher": "Write|Edit|NotebookEdit", "hooks": [
        {"type": "command", "command": sys.executable, "args": [str(Path(__file__).resolve()), "hook-guard"]}]}]}}
    settings = state_path(st["session"]).parent / "clone_settings.json"      # a file, since claude.cmd breaks on JSON in arguments
    settings.write_text(json.dumps(guard), encoding="utf-8")
    d = Path(round_dir).resolve().as_posix()
    if d[1:2] == ":":
        d = d[0].lower() + d[2:]
    rule = "//" + d.lstrip("/")                    # permission rules write absolute paths as //path; Edit covers Write
    cmd = [exe, "-p", "--resume", resume, "--output-format", "json", "--permission-mode", "dontAsk",
           "--strict-mcp-config", "--disallowedTools", "mcp__*", "--tools", ",".join(c["tools"]), "--add-dir", str(HOME),
           "--settings", str(settings),
           "--allowedTools", ",".join(["Read", "Grep", "Glob", "Edit(%s/**)" % rule] + list(c["allow"]))]
    if fork:
        cmd.append("--fork-session")
    if c["model"]:
        cmd += ["--model", c["model"]]
    if c["effort"]:
        cmd += ["--effort", c["effort"]]
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_HOST_SESSION_ID")}
    env[CHILD] = "1"
    env[ROUND_DIR] = str(round_dir)
    try:
        r = run_claude(cmd, text, 60 * c["timeout_minutes"], cwd=st["cwd"], env=env)
    except subprocess.TimeoutExpired:
        die("the clone did not answer within %s minutes" % c["timeout_minutes"])
    try:
        out = json.loads(r.stdout)
    except ValueError:
        die("the clone failed (exit %s): %s" % (r.returncode, (r.stderr or r.stdout).strip()[-800:]))
    if r.returncode or out.get("is_error"):
        die("the clone failed: %s" % (out.get("result") or r.stderr or out))
    st["cost_usd"] = round(st.get("cost_usd", 0) + (out.get("total_cost_usd") or 0), 4)
    return out


# ---- commands ---------------------------------------------------------------

def cmd_start(a):
    path = transcript(a.session)
    old = state_path(a.session)
    st = {"session": a.session, "cwd": os.path.abspath(a.cwd or os.getcwd()), "round": 0, "offset": start_offset(path)}
    if old.exists():
        prev, bad = load(a.session), []
        st["round"], st["cost_usd"], st["first_clone"] = prev["round"], prev.get("cost_usd", 0), prev.get("first_clone")
        if not fits(path, prev["offset"]):
            print("Note: the transcript was shortened or replaced since the last check. This clone begins at the user's last message; "
                  "anything before it that was never checked will not be.")
            prev["offset"] = 0
        elif prev["offset"] < st["offset"]:
            skipped = len(digest(read_from(path, prev["offset"], st["offset"], bad)[0]))
            if skipped:
                print("Note: %d of the user's messages since the last check were never checked, and this new clone will not check them." % skipped)
            if bad:
                print("Note: line %s of the transcript cannot be read. What it held was never checked, and this new clone will not check it."
                      % ", ".join(map(str, bad)))
        if prev["round"]:
            st["offset"] = max(st["offset"], prev["offset"])      # do not go over a finished round again
    read_from(path, st["offset"])                     # stop now, not after the work, if the first round could not be read
    folder = old.parent / "wait"
    folder.mkdir(parents=True, exist_ok=True)
    out = ask(st, a.session, prompt("wait"), folder, fork=True)
    if not out.get("session_id") or out["session_id"] == a.session:
        die("Claude Code did not return a separate session for the clone")
    st["clone"], st["forked_at"] = out["session_id"], time.strftime("%Y-%m-%d %H:%M:%S%z")
    st.setdefault("first_clone", st["clone"])         # tells apart rounds with the same number if this folder is ever made anew
    save(st)
    print("The clone is waiting (%s)." % st["clone"])


def keeper(folder):
    """Saves attachments into the round folder, where the clone can open them."""
    count = [0]

    def keep(block):
        s = block.get("source")
        if not isinstance(s, dict) or s.get("type") != "base64" or not s.get("data"):
            return None
        try:
            data = base64.b64decode("".join(s["data"].split()), validate=True)
        except (ValueError, AttributeError):
            return None
        if not data:
            return None
        count[0] += 1
        ext = re.sub(r"[^0-9a-z]", "", str(s.get("media_type", "")).split("/")[-1].lower()) or "bin"
        p = folder / ("0_attached_%d.%s" % (count[0], ext))
        try:
            p.write_bytes(data)
        except OSError:
            return None
        return p
    return keep


def cmd_round(a):
    st = load(a.session)
    n = st["round"] + 1
    d = state_path(a.session).parent / ("round_%03d" % n)
    path = transcript(a.session)
    if not fits(path, st["offset"]):
        die("the transcript was shortened or replaced since the last check, so the place to go on from is lost. Nothing was checked. "
            "Run start again; it begins at the user's last message.")
    recs, end = read_from(path, st["offset"])
    if not digest(recs):
        if end < path.stat().st_size:
            die("nothing to check yet: the last line of the transcript is still being written. Run this again in a moment.")
        die("nothing to check: the user has said nothing new since %s" % ("the last round" if st["round"] else "the clone was started"))
    d.mkdir(parents=True, exist_ok=True)
    for old in ("1_clone_result.md", "main_result.md", "2_self_check.md", "2_compare.md"):
        (d / old).unlink(missing_ok=True)         # left by a round that broke off
    turns = digest(recs, keeper(d))
    words = "\n\n".join("[%d]\n%s" % (i, w) for i, (w, _, _) in enumerate(turns, 1))
    (d / "0_user_words.md").write_text(words, encoding="utf-8")
    main_text = "\n\n".join("## [%d] The user said\n%s\n\n### The main session answered\n%s\n\n### What it changed or ran\n%s" % (
        i, w, "\n\n".join(t) or "(no text)", "\n".join("- " + x.replace("\n", "\n  ") for x in acts) or "(nothing)")
        for i, (w, t, acts) in enumerate(turns, 1))
    (d / "main_result.md").write_text(main_text, encoding="utf-8")
    print("Round %d: the clone is working. Check the same stretch yourself now, and write down what you find." % n, flush=True)
    out = ask(st, st["clone"], prompt("redo", round=n, round_dir=d, main_result=d / "main_result.md", words=words), d)
    (d / "1_clone_result.md").write_text(out["result"], encoding="utf-8")
    st["round"], st["offset"] = n, end
    st.pop("compare_until", None)                 # left by 4.0, which had a second pass
    save(st)
    print("Round %d: the clone has finished. When your own check is written, run collect to see her result." % n)


def own_file(session, kind=""):
    return OWN / (session + kind + ".md")


def own_check(file, note=""):
    """The text of the session's own check, or stop."""
    try:
        text = Path(file).read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        text = ""
    if not text.strip():
        die("your own check is not written yet (%s is missing or empty). Finish it first, then run collect again. "
            "If you found nothing, write that.%s" % (file, note))
    return text


def cmd_collect(a):
    """Shows her result only once the session's own check is written, so that neither leans on the other."""
    st = load(a.session)
    if not st["round"]:
        die("no round has finished yet")
    d = state_path(a.session).parent / ("round_%03d" % st["round"])
    hers, own = d / "1_clone_result.md", d / "2_self_check.md"
    if own.exists():
        die("round %d was already collected: %s\nNo later round has finished. If you started one, its output says what went wrong."
            % (st["round"], hers))
    own.write_text(a.own, encoding="utf-8")
    own_file(a.session).unlink(missing_ok=True)
    print("Round %d. Your own check: %s\nHer result: %s\n\n%s" % (st["round"], own, hers, hers.read_text(encoding="utf-8")))


def cmd_reply(a):
    st = load(a.session)
    if not st["round"]:
        die("there is no round to discuss yet")
    d = state_path(a.session).parent / ("round_%03d" % st["round"])
    if (d / "4_clone_reply.md").exists():
        die("this round has already had its one exchange: %s" % (d / "4_clone_reply.md"))
    file = Path(a.file or own_file(a.session, "-view"))
    if not file.exists():
        die("your view is not written yet (%s is missing)" % file)
    opinion = file.read_text(encoding="utf-8-sig")
    (d / "3_main_view.md").write_text(opinion, encoding="utf-8")
    out = ask(st, st["clone"], prompt("reply", round=st["round"], opinion=opinion), d)
    (d / "4_clone_reply.md").write_text(out["result"], encoding="utf-8")
    own_file(a.session, "-view").unlink(missing_ok=True)
    save(st)
    print(out["result"])


def cmd_log(a):
    st = load(a.session)
    row = {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "session": a.session, "first_clone": st.get("first_clone"), "round": st["round"],
           "clone_only": a.clone_only, "self_only": a.self_only, "both": a.both, "clone_wrong": a.clone_wrong, "note": a.note}
    HOME.mkdir(parents=True, exist_ok=True)
    line = json.dumps(row, ensure_ascii=False).encode("utf-8") + b"\n"
    with open(HOME / "ledger.jsonl", "a+b") as f:
        if f.seek(0, os.SEEK_END):
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":                   # an earlier write was cut off; leave it on a line of its own
                line = b"\n" + line
        f.write(line)
    print("Logged round %d." % st["round"])


def cmd_status(a):
    print(json.dumps(load(a.session), ensure_ascii=False, indent=1))


FOUND = ("clone_only", "self_only", "both")
FOUND_4_0 = ("wrong", "missed")                   # 4.0 noted the kind of mistake, not who found it


def cmd_stats(a):
    p = HOME / "ledger.jsonl"
    if not p.exists():
        die("no rounds logged yet")
    logged, bad = {}, []
    for i, x in enumerate(p.read_bytes().split(b"\n"), 1):
        if not x.strip():
            continue
        try:
            r = json.loads(x)
            sum(r[k] for k in (FOUND if FOUND[0] in r else FOUND_4_0) + ("clone_wrong",))
            logged[r["session"], r.get("first_clone"), r["round"]] = r      # a round logged again replaces its earlier line
        except (ValueError, KeyError, TypeError):
            bad.append(str(i))
    for names, line in (
            (FOUND, "%d rounds, %d found something. Found by the clone only: %d, by your own check only: %d, by both: %d. Clone wrong: %d."),
            (FOUND_4_0, "Logged by 4.0, without who found it: %d rounds, %d found something. "
                        "Main session wrong: %d, missed: %d. Clone wrong: %d.")):
        rows = [r for r in logged.values() if (FOUND[0] in r) == (names is FOUND)]
        if rows or names is FOUND:
            print(line % (len(rows), sum(1 for r in rows if any(r[k] for k in names)),
                          *(sum(r[k] for r in rows) for k in names + ("clone_wrong",))))
    if bad:
        print("Not counted, cannot be read: line %s of %s." % (", ".join(bad), p))


def cmd_hook_prompt(a):
    """Automatic mode: tell the session, with each message, to start a clone or that one is waiting.
    It cannot fork the clone here, since this message may not be in the transcript yet. Never blocks the message;
    if something is wrong it says so, because a mode that is silently off looks the same as one with nothing to do."""
    if os.environ.get(CHILD):
        return
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            if not config()["auto"]:
                return
            d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
            if str(d.get("prompt") or "").lstrip().startswith(("/moran-huishou:",) + NOT_TYPED):
                return                                 # asked for by hand, or a notice such as a finished background command
            text = prompt("auto_check" if state_path(d.get("session_id")).exists() else "auto_start")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}))
    except (Exception, SystemExit) as e:
        print(json.dumps({"systemMessage": "%s\nmoran-huishou: automatic mode did not run for this message." % (err.getvalue().strip() or repr(e))}))


def cmd_hook_stop(a):
    """Remind the user once per round that enough has piled up. Never blocks, never raises."""
    try:
        if os.environ.get(CHILD):
            return
        c = config()
        d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        p = state_path(d.get("session_id"))
        if not c["remind_after_chars"] or not p.exists():
            return
        with locked(d["session_id"], 0):               # a command is running: leave it to the next stop
            st = load(d["session_id"])
            if st.get("reminded") == st["round"]:
                return
            recs, _ = read_from(d["transcript_path"], st["offset"], bad=[])
            size = sum(len(w) + sum(map(len, t)) for w, t, _ in digest(recs))
            if size < c["remind_after_chars"]:
                return
            st["reminded"] = st["round"]
            save(st)
            print(json.dumps({"systemMessage": "moran-huishou: a good stretch of work has built up. Run /moran-huishou:check to go over it together with the clone."}))
    except (Exception, SystemExit):
        return


def cmd_hook_guard(a):
    """Inside the clone: refuse writes outside the round folder, whatever the user's own settings allow."""
    try:
        d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        i = d.get("tool_input") or {}
        target = Path(d.get("cwd") or ".", i.get("file_path") or i.get("notebook_path") or "").resolve()
        base = Path(os.environ[ROUND_DIR]).resolve()
        ok = target != base and base in target.parents
    except Exception:
        ok = False
    if not ok:
        print("The clone may only write inside its round folder: %s" % os.environ.get(ROUND_DIR), file=sys.stderr)
        sys.exit(2)


def main():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in (("start", cmd_start), ("round", cmd_round), ("collect", cmd_collect), ("reply", cmd_reply), ("log", cmd_log), ("status", cmd_status)):
        s = sub.add_parser(name)
        s.add_argument("--session", required=True)
        s.set_defaults(fn=fn)
        if name == "start":
            s.add_argument("--cwd")
        if name in ("collect", "reply"):
            s.add_argument("--file")
        if name == "log":
            for x in ("--clone-only", "--self-only", "--both", "--clone-wrong"):
                s.add_argument(x, type=int, required=True)
            s.add_argument("--note", default="")
    for name, fn in (("stats", cmd_stats), ("hook-prompt", cmd_hook_prompt), ("hook-stop", cmd_hook_stop), ("hook-guard", cmd_hook_guard)):
        sub.add_parser(name).set_defaults(fn=fn)
    a = p.parse_args()
    if a.cmd not in ("start", "round", "collect", "reply"):
        return a.fn(a)
    (transcript if a.cmd == "start" else load)(a.session)      # nothing to work on: say so before making a folder
    if a.cmd == "collect":
        n = load(a.session)["round"]
        d = state_path(a.session).parent / ("round_%03d" % n)
        done = "\nRound %d was already collected: %s" % (n, d / "1_clone_result.md") if n and (d / "2_self_check.md").exists() else ""
        a.own = own_check(a.file or own_file(a.session), done)                 # said at once, also while she is still working
    with locked(a.session, COLLECT_WAIT if a.cmd == "collect" else LOCK_WAIT):
        a.fn(a)


if __name__ == "__main__":
    main()
