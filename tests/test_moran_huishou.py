"""Runs without calling a model:  python -m unittest discover tests"""
import io, json, os, shlex, shutil, subprocess, sys, tempfile, time, unittest, uuid
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

TMP = Path(tempfile.mkdtemp())
os.environ["MORAN_HUISHOU_HOME"] = str(TMP / "home")
os.environ["CLAUDE_CONFIG_DIR"] = str(TMP / "claude")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import moran_huishou as mh


def user(text, **kw):
    return {"type": "user", "message": {"content": text}, **kw}


def says(*bs):
    return {"type": "assistant", "message": {"content": list(bs)}}


TEXT = {"type": "text", "text": "Done."}


class Transcript(unittest.TestCase):
    def test_only_the_users_words(self):
        self.assertEqual(mh.user_words(user("fix it")), "fix it")
        self.assertEqual(mh.user_words(user("<system-reminder>x</system-reminder>\nfix it")), "fix it")
        self.assertEqual(mh.user_words(user("<command-name>/plan</command-name><command-args>the trip</command-args>")), "/plan the trip")
        for r in (user("x", isMeta=True), user("x", isSidechain=True), user("x", isCompactSummary=True),
                  user([{"type": "tool_result", "content": "x"}]), user("<task-notification>x</task-notification>"),
                  user("<command-name>/moran-huishou:check</command-name><command-args>now</command-args>"),
                  user("hello", origin={"kind": "peer"}), user("[Request interrupted by user]")):
            self.assertIsNone(mh.user_words(r))

    def test_words_that_are_easy_to_lose(self):
        self.assertEqual(mh.user_words(user("<div>x</div>\nmake this red")), "<div>x</div>\nmake this red")
        self.assertEqual(mh.user_words(user("fix it\n<system-reminder>x</system-reminder>")), "fix it")
        self.assertEqual(mh.user_words(user("<bash-input>ls</bash-input>")), "! ls")
        self.assertEqual(mh.user_words(user("<command-name>/moran-huishou:start</command-name><command-args>then write it</command-args>")), "then write it")
        answered = user([{"type": "tool_result", "content": "x"}], toolUseResult={"questions": [], "answers": {"Which one?": "The second"}})
        self.assertEqual(mh.user_words(answered), "(The session asked: Which one?)\nThe second")
        refused = user([{"type": "tool_result", "is_error": True, "content": "The user doesn't want to proceed. To tell you how, the user said:\nuse tabs"}])
        self.assertIn("use tabs", mh.user_words(refused))

    def test_attachments_are_passed_on(self):
        folder = TMP / "att"
        folder.mkdir()
        img = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "aGk="}}
        w = mh.user_words(user([img, {"type": "text", "text": "like this"}]), mh.keeper(folder))
        self.assertEqual((folder / "0_attached_1.png").read_bytes(), b"hi")
        self.assertIn("0_attached_1.png", w)
        self.assertIn("like this", w)
        self.assertIn("could not be passed on", mh.user_words(user([img])))

    def test_where_the_first_stretch_begins(self):
        p = TMP / "begin.jsonl"
        bare = user("<command-name>/moran-huishou:start</command-name>")
        for last, kept in ((bare, ["old"]), (user("start a clone, then write it"), ["start a clone, then write it"])):
            p.write_text("".join(json.dumps(r) + "\n" for r in (user("old"), says(TEXT), last, says(TEXT))), encoding="utf-8")
            recs, _ = mh.read_from(p, mh.start_offset(p))
            self.assertEqual([w for w, _, _ in mh.digest(recs)], kept)

    def test_a_bare_start_with_nothing_before_it(self):
        p = TMP / "empty.jsonl"
        p.write_text(json.dumps(user("<command-name>/moran-huishou:start</command-name>")) + "\n", encoding="utf-8")
        self.assertEqual(mh.start_offset(p), p.stat().st_size)

    def test_words_typed_while_working(self):
        r = {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "also the title", "origin": {"kind": "human"}}}
        self.assertEqual(mh.user_words(r), "also the title")
        r["attachment"]["origin"]["kind"] = "agent"
        self.assertIsNone(mh.user_words(r))

    def test_half_written_line_is_left(self):
        p = TMP / "half.jsonl"
        p.write_bytes(b'{"a":1}\n{"b":')
        recs, end = mh.read_from(p, 0)
        self.assertEqual((recs, end), ([{"a": 1}], 8))

    def test_digest(self):
        turns = mh.digest([says(TEXT), user("one"), says(TEXT, {"type": "tool_use", "name": "Edit", "input": {"file_path": "a.md"}}),
                           says({"type": "tool_use", "name": "Bash", "input": {"command": "python x/moran_huishou.py start"}}), user("two")])
        self.assertEqual(turns, [("one", ["Done."], ["Edit a.md"]), ("two", [], [])])

    def test_prompt_leaves_braces_in_user_words(self):
        self.assertIn("{round_dir} {x}", mh.prompt("redo", round=1, round_dir="D", main_result="M", words="{round_dir} {x}"))


class Flow(unittest.TestCase):
    def test_a_whole_round(self):
        t = TMP / "claude" / "projects" / "p" / "s1.jsonl"
        t.parent.mkdir(parents=True)
        t.write_text(json.dumps(user("background")) + "\n" +
                     json.dumps(user("write it")) + "\n" + json.dumps(says(TEXT)) + "\n" +
                     json.dumps(user("<command-name>/moran-huishou:start</command-name>")) + "\n", encoding="utf-8")
        asked = []

        def fake(st, resume, text, folder, fork=False):
            main = Path(folder) / "main_result.md"
            asked.append((resume, text, main.read_text(encoding="utf-8") if main.exists() else ""))
            if len(asked) == 2:
                mh.die("timed out")
            return {"session_id": "clone", "result": "answer %d" % len(asked)}

        out = io.StringIO()
        with mock.patch.object(mh, "ask", fake), redirect_stdout(out), redirect_stderr(io.StringIO()):
            def call(*a):
                with mock.patch.object(sys, "argv", ["x", *a]):
                    mh.main()
            call("start", "--session", "s1")
            with self.assertRaises(SystemExit):
                call("round", "--session", "s1")            # the task came before start; the clone fails
            self.assertEqual(mh.load("s1")["round"], 0)
            call("round", "--session", "s1")                # the whole round again, in one pass
            with open(t, "a", encoding="utf-8") as f:
                f.write(json.dumps(user("later work")) + "\n")
            (TMP / "own.md").write_text("I found nothing", encoding="utf-8")
            call("collect", "--session", "s1", "--file", str(TMP / "own.md"))
            (TMP / "v.md").write_text("I disagree", encoding="utf-8")
            call("reply", "--session", "s1", "--file", str(TMP / "v.md"))
            with self.assertRaises(SystemExit):
                call("reply", "--session", "s1", "--file", str(TMP / "v.md"))   # one exchange only
            call("log", "--session", "s1", "--clone-only", "1", "--self-only", "0", "--both", "0", "--clone-wrong", "0")
            call("stats")
        self.assertEqual([a[0] for a in asked], ["s1", "clone", "clone", "clone"])
        self.assertEqual(asked[1], asked[2])
        self.assertIn("write it", asked[2][1])
        self.assertNotIn("background", asked[2][1])
        d = mh.state_path("s1").parent / "round_001"
        self.assertIn(str(d / "main_result.md"), asked[2][1])         # she is given the user's words and the result together
        self.assertIn("The main session answered\nDone.", asked[2][2])
        self.assertEqual((d / "1_clone_result.md").read_text(encoding="utf-8"), "answer 3")
        self.assertEqual((d / "2_self_check.md").read_text(encoding="utf-8"), "I found nothing")
        st = mh.load("s1")
        self.assertEqual([w for w, _, _ in mh.digest(mh.read_from(t, st["offset"])[0])], ["later work"])

    def test_nothing_to_check_and_work_left_behind(self):
        t = TMP / "claude" / "projects" / "p3" / "s3.jsonl"
        t.parent.mkdir(parents=True)
        t.write_text("", encoding="utf-8")
        bare = user("<command-name>/moran-huishou:start</command-name>")

        def add(*rs):
            with open(t, "a", encoding="utf-8") as f:
                f.writelines(json.dumps(r) + "\n" for r in rs)

        def call(cmd):
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(sys, "argv", ["x", cmd, "--session", "s3"]), redirect_stdout(out), redirect_stderr(err):
                try:
                    mh.main()
                except SystemExit:
                    pass
            return out.getvalue() + err.getvalue()

        with mock.patch.object(mh, "ask", lambda *a, **k: {"session_id": "c", "result": "x"}):
            add(bare)
            call("start")
            self.assertIn("nothing new since the clone was started", call("round"))
            add(user("one"), says(TEXT), user("two"), says(TEXT), bare)
            self.assertIn("1 of the user's messages", call("start"))
            self.assertIn("Round 1: the clone has finished", call("round"))
            self.assertIn("nothing new since the last round", call("round"))
            self.assertNotIn("Note:", call("start"))

    def test_a_new_clone_does_not_find_old_results(self):
        t = TMP / "claude" / "projects" / "p2" / "s2.jsonl"
        t.parent.mkdir(parents=True)
        t.write_text(json.dumps(user("start a clone, then write it")) + "\n", encoding="utf-8")
        seen, n = [], [0]

        def fake(st, resume, text, folder, fork=False):
            n[0] += 1
            seen.append(sorted(p.name for p in Path(folder).glob("*.md")))
            if n[0] == 2:
                (Path(folder) / "1_clone_result.md").write_text("old", encoding="utf-8")
                mh.die("timed out")
            return {"session_id": "clone%d" % n[0], "result": "x"}

        with mock.patch.object(mh, "ask", fake), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            def call(*a):
                with mock.patch.object(sys, "argv", ["x", *a]):
                    mh.main()
            call("start", "--session", "s2")
            with self.assertRaises(SystemExit):
                call("round", "--session", "s2")
            call("start", "--session", "s2")
            call("round", "--session", "s2")
        self.assertEqual(seen[3], ["0_user_words.md", "main_result.md"])


def lines(*rs):
    return b"".join(r if isinstance(r, bytes) else json.dumps(r).encode() + b"\n" for r in rs)


BARE = user("<command-name>/moran-huishou:start</command-name>")
BROKEN = b'{"type":"user","message":{"content":"IMPORTANT"}\n'


class Recovery(unittest.TestCase):
    """Damaged or changing files, and commands that overlap."""

    def setUp(self):
        self.s = str(uuid.uuid4())
        self.t = TMP / "claude" / "projects" / self.s / (self.s + ".jsonl")
        self.t.parent.mkdir(parents=True)
        self.ledger = mh.HOME / "ledger.jsonl"
        self.ledger.unlink(missing_ok=True)
        self.asked, self.during = [], None

        def fake(st, resume, text, folder, fork=False):
            self.asked.append(text)
            if self.during:
                f, self.during = self.during, None
                f()
            return {"session_id": "clone", "result": "x"}
        for p in (mock.patch.object(mh, "ask", fake), mock.patch.object(mh, "LOCK_WAIT", 0), mock.patch.object(mh, "COLLECT_WAIT", 0)):
            p.start()
            self.addCleanup(p.stop)

    def put(self, *rs, mode="ab"):
        with open(self.t, mode) as f:
            f.write(lines(*rs))

    def call(self, cmd, *more):
        out = io.StringIO()
        argv = ["x", cmd] + ([] if cmd == "stats" else ["--session", self.s]) + list(more)
        with mock.patch.object(sys, "argv", argv), redirect_stdout(out), redirect_stderr(out):
            try:
                mh.main()
            except SystemExit:
                pass
        return out.getvalue()

    def log(self, clone_only="1", self_only="0", both="0", clone_wrong="0", note=""):
        return self.call("log", "--clone-only", clone_only, "--self-only", self_only, "--both", both, "--clone-wrong", clone_wrong, "--note", note)

    def folder(self, n=1):
        return mh.state_path(self.s).parent / ("round_%03d" % n)

    def words(self, n=1):
        return (self.folder(n) / "0_user_words.md").read_text(encoding="utf-8")

    # 1
    def test_a_slow_reply_does_not_put_the_round_back(self):
        self.put(user("one"))
        self.call("start")
        self.call("round")
        self.put(user("two"))
        view, seen = TMP / "view.md", []
        view.write_text("I disagree", encoding="utf-8")
        self.during = lambda: seen.append(self.call("round"))
        self.call("reply", "--file", str(view))
        self.assertIn("still running", seen[0])
        self.assertIn("Round 2: the clone has finished", self.call("round"))
        self.assertEqual(mh.load(self.s)["round"], 2)
        self.assertIn("nothing new", self.call("round"))

    def test_the_lock_holds_between_processes_and_ends_with_them(self):
        code = "import sys; sys.path.insert(0, sys.argv[1]); import moran_huishou as m\n" \
               "with m.locked(sys.argv[2], 0): print('held', flush=True); sys.stdin.read()"
        self.put(user("one"))
        self.call("start")
        with subprocess.Popen([sys.executable, "-B", "-c", code, str(Path(mh.__file__).parent), self.s],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
            self.assertEqual(p.stdout.readline().strip(), b"held")
            self.assertIn("still running", self.call("round"))
            p.kill()
        with mock.patch.object(mh, "LOCK_WAIT", 5):
            self.assertIn("Round 1: the clone has finished", self.call("round"))

    def test_the_stop_hook_leaves_a_running_command_alone(self):
        self.put(user("one"))
        self.call("start")
        self.put(user("a lot of work"))

        def hook():
            data = json.dumps({"session_id": self.s, "transcript_path": str(self.t)}).encode()
            out = io.StringIO()
            with mock.patch.object(mh, "config", lambda: dict(mh.DEFAULTS, remind_after_chars=1)), redirect_stdout(out), \
                    redirect_stderr(io.StringIO()), mock.patch.object(sys, "stdin", mock.Mock(buffer=io.BytesIO(data))):
                mh.cmd_hook_stop(None)
            return out.getvalue()
        seen = []
        self.during = lambda: seen.append(hook())
        self.call("round")
        self.assertEqual(seen, [""])
        self.put(user("more"), BROKEN)
        self.assertIn("systemMessage", hook())
        self.assertEqual(hook(), "")

    # 2
    def test_a_transcript_that_got_shorter(self):
        self.put(user("A" * 500))
        self.call("start")
        self.call("round")
        self.put(user("new task"), mode="wb")
        self.assertIn("shortened or replaced", self.call("round"))
        self.assertIn("shortened or replaced", self.call("start"))
        self.assertIn("Round 2: the clone has finished", self.call("round"))
        self.assertIn("new task", self.words(2))

    # 3
    def test_a_line_half_written_at_start_is_read_later(self):
        whole = lines(user("the task"))
        self.put(whole[:20])
        self.call("start")
        self.assertIn("still being written", self.call("round"))
        self.put(whole[20:], user("later"), whole[:20])
        self.assertIn("Round 1: the clone has finished", self.call("round"))
        self.assertEqual(self.words(), "[1]\nthe task\n\n[2]\nlater")
        self.put(whole[20:])
        self.call("round")
        self.assertEqual(self.words(2), "[1]\nthe task")

    def test_a_round_stops_at_an_unreadable_line(self):
        for broken in (BROKEN, b"17\n", b"\x00\x00\x00\n"):
            with self.subTest(broken):
                self.setUp()
                self.put(user("one"))
                self.call("start")
                self.put(broken, user("later"))
                before, n = mh.load(self.s), len(self.asked)
                said = self.call("round")
                self.assertIn("line 2 of", said)
                self.assertNotIn("Round", said)
                self.assertEqual((mh.load(self.s), len(self.asked)), (before, n))
                said = self.call("start")               # "later" is the new starting point
                self.assertIn("1 of the user's messages", said)
                self.assertIn("line 2 of the transcript cannot be read", said)
                self.assertIn("Round 1: the clone has finished", self.call("round"))
                self.assertEqual(self.words(), "[1]\nlater")

    def test_start_stops_at_an_unreadable_line_that_may_be_the_task(self):
        for before in ((), (user("old"),)):
            self.setUp()
            self.put(*before, BROKEN, BARE)
            self.assertIn("line %d of" % (len(before) + 1), self.call("start"))
            self.assertEqual(self.asked, [])
            self.put(user("the task again"), BARE)
            self.assertIn("is waiting", self.call("start"))
            self.call("round")
            self.assertEqual(self.words(), "[1]\nthe task again")

    # 4
    def test_a_damaged_attachment_is_marked_and_the_round_goes_on(self):
        def img(data):
            return {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}}
        self.put(user([{"type": "text", "text": "look"}] + [img(x) for x in ("a", "!!!!", "====", 5, "aG\nk=")] +
                      [{"type": "image", "source": "broken"}, {"type": "document", "source": ["x"]}]))
        self.call("start")
        self.assertIn("Round 1: the clone has finished", self.call("round"))
        self.assertEqual(self.words().count("could not be passed on"), 6)
        self.assertEqual([p.read_bytes() for p in self.folder().glob("0_attached*")], [b"hi"])
        with mock.patch.object(Path, "write_bytes", side_effect=OSError):
            self.assertIsNone(mh.keeper(TMP)(img("aGk=")))

    def test_an_attachment_on_the_start_line_is_kept(self):
        img = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "aGk="}}

        def start(args):
            return user([{"type": "text", "text": "<command-name>/moran-huishou:start</command-name>" + args}, img])
        self.put(start("<command-args>look at this</command-args>"))
        self.call("start")
        self.call("round")
        self.assertRegex(self.words(), r"look at this\n\[The user attached this image: .*0_attached_1\.png\]")
        self.setUp()
        self.put(user("the task"), start(""))
        self.call("start")
        self.call("round")
        self.assertRegex(self.words(), r"the task\n\n\[2\]\n\[The user attached this image")
        self.setUp()
        self.put(start(""))                             # nothing but the image, and no message before it
        self.call("start")
        self.call("round")
        self.assertRegex(self.words(), r"^\[1\]\n\[The user attached this image")

    def test_a_start_with_only_an_attachment_stops_at_an_unreadable_task(self):
        start = user([{"type": "text", "text": "<command-name>/moran-huishou:start</command-name>"},
                      {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "aGk="}}])
        self.put(BROKEN, start)
        self.assertIn("line 1 of", self.call("start"))
        self.assertEqual(self.asked, [])
        self.put(user("the task again"), start)
        self.assertIn("is waiting", self.call("start"))
        self.call("round")
        self.assertRegex(self.words(), r"^\[1\]\nthe task again\n\n\[2\]\n\[The user attached this image")

    # 5
    def test_a_ledger_line_cut_off(self):
        self.put(user("one"))
        self.call("start")
        self.call("round")
        self.log()
        with open(self.ledger, "ab") as f:
            f.write(b'{"time":')
        self.put(user("two"))
        self.call("round")
        self.log()
        self.assertEqual(self.ledger.read_bytes().split(b"\n")[1], b'{"time":')
        said = self.call("stats")
        self.assertIn("2 rounds, 2 found something. Found by the clone only: 2", said)
        self.assertIn("line 2 of", said)

    def test_a_round_logged_twice_counts_once(self):
        self.put(user("one"))
        self.call("start")
        self.call("round")
        self.log()
        self.log("3", note="A\u2028B")
        self.assertEqual(self.call("stats"), "1 rounds, 1 found something. Found by the clone only: 3, by your own check only: 0, by both: 0. Clone wrong: 0.\n")

    def test_rounds_from_before_a_folder_was_made_anew_still_count(self):
        clones = iter("abc")
        with mock.patch.object(mh, "ask", lambda *a, fork=False, **k: {"session_id": next(clones) if fork else "x", "result": "x"}):
            self.put(user("one"))
            self.call("start")
            self.call("round")
            self.log("7")
            folder = self.folder().parent
            folder.rename(folder.with_name(folder.name + "-old"))
            self.put(user("two"))
            self.call("start")
            self.call("round")
            self.log("2")
            self.call("start")                          # another clone, same folder: still the same round
            self.log("3")
        self.assertIn("2 rounds, 2 found something. Found by the clone only: 10,", self.call("stats"))

    def test_files_from_an_earlier_version(self):
        self.put(user("one"))
        self.call("start")
        self.call("round")
        p = mh.state_path(self.s)
        st = json.loads(p.read_text(encoding="utf-8"))
        st.pop("first_clone", None)
        p.write_text(json.dumps(st), encoding="utf-8")
        self.ledger.write_bytes(lines({"time": "", "session": self.s, "round": 1, "wrong": 5, "missed": 0, "clone_wrong": 0, "note": ""}))
        self.put(user("two"))
        self.call("start")
        self.log("1")                                   # round 1 again, by this version
        self.assertIn("Round 2: the clone has finished", self.call("round"))
        self.log("1")
        self.assertIn("2 rounds, 2 found something. Found by the clone only: 2,", self.call("stats"))
        self.assertNotIn("4.0", self.call("stats"))         # its line was replaced, as round 1 was logged again

    def test_who_found_it_is_counted_apart_and_old_lines_are_still_read(self):
        old = {"time": "", "session": "old", "first_clone": "c", "wrong": 5, "missed": 2, "clone_wrong": 1, "note": ""}
        self.ledger.write_bytes(lines(dict(old, round=1), dict(old, round=2, wrong=0, missed=0), dict(old, round=3, wrong="x")))
        self.assertIn("\nLogged by 4.0, without who found it: 2 rounds, 1 found something. Main session wrong: 5, missed: 2. Clone wrong: 2.\n",
                      "\n" + self.call("stats"))
        self.put(user("one"))
        self.call("start")
        self.call("round")
        self.log("1", "2", "3", "4")
        self.put(user("two"))
        self.call("round")
        self.log("0", "1", "0", "0")
        self.put(user("three"))
        self.call("round")
        self.log("0", "0", "0", "2")
        self.assertEqual(self.call("stats").splitlines(), [
            "3 rounds, 2 found something. Found by the clone only: 1, by your own check only: 3, by both: 3. Clone wrong: 6.",
            "Logged by 4.0, without who found it: 2 rounds, 1 found something. Main session wrong: 5, missed: 2. Clone wrong: 2.",
            "Not counted, cannot be read: line 3 of %s." % self.ledger])

    def test_a_round_that_4_0_left_half_done(self):
        self.put(user("one"))
        self.call("start")
        p = mh.state_path(self.s)
        p.write_text(json.dumps(dict(json.loads(p.read_bytes()), compare_until=5)), encoding="utf-8")
        self.folder().mkdir()
        (self.folder() / "2_compare.md").write_text("old", encoding="utf-8")
        self.assertIn("has finished", self.call("round"))
        self.assertNotIn("compare_until", mh.load(self.s))
        self.assertFalse((self.folder() / "2_compare.md").exists())
        self.assertEqual(self.words(), "[1]\none")

    def test_her_result_stays_closed_until_the_own_check_is_written(self):
        own = TMP / (self.s + ".md")
        self.put(user("one"))
        self.call("start")
        own.write_text("mine", encoding="utf-8")
        self.assertIn("no round has finished", self.call("collect", "--file", str(own)))
        seen = []
        self.during = lambda: seen.append(self.call("collect", "--file", str(own)))
        self.assertNotIn("1_clone_result", self.call("round"))
        self.assertIn("still running", seen[0])             # she took longer than collect waits
        for text in (None, "", " \n"):
            own.unlink(missing_ok=True) if text is None else own.write_text(text, encoding="utf-8")
            said = self.call("collect", "--file", str(own))
            self.assertIn("not written yet", said)
            self.assertNotIn("1_clone_result", said)
            self.assertFalse((self.folder() / "2_self_check.md").exists())
        own.write_text("mine", encoding="utf-8")
        self.assertIn("1_clone_result.md", self.call("collect", "--file", str(own)))
        self.assertEqual((self.folder() / "2_self_check.md").read_text(encoding="utf-8"), "mine")
        own.write_text("changed after reading hers", encoding="utf-8")
        self.assertIn("already collected", self.call("collect", "--file", str(own)))
        self.assertEqual((self.folder() / "2_self_check.md").read_text(encoding="utf-8"), "mine")

    def test_the_own_check_has_a_place_of_its_own(self):
        own, view = mh.own_file(self.s), mh.own_file(self.s, "-view")
        self.assertEqual(own, mh.HOME / "own" / (self.s + ".md"))
        self.put(user("one"), says({"type": "tool_use", "name": "Write", "input": {"file_path": str(own)}},
                                   {"type": "tool_use", "name": "Write", "input": {"file_path": "C:/p/a.md"}}))
        recs, _ = mh.read_from(self.t, 0)
        self.assertEqual(mh.digest(recs)[0][2], ["Write C:/p/a.md"])
        self.call("start")
        self.call("round")
        self.assertIn(str(own), self.call("collect"))          # says where it looked
        own.parent.mkdir(exist_ok=True)
        own.write_text("mine", encoding="utf-8")
        self.assertIn("1_clone_result.md", self.call("collect"))
        self.assertEqual((self.folder() / "2_self_check.md").read_text(encoding="utf-8"), "mine")
        self.assertFalse(own.exists())
        self.assertIn("Round 1 was already collected", self.call("collect"))
        self.assertIn(str(view), self.call("reply"))
        view.write_text("my view", encoding="utf-8")
        self.call("reply")
        self.assertEqual((self.folder() / "3_main_view.md").read_text(encoding="utf-8"), "my view")
        self.assertFalse(view.exists())

    def test_a_damaged_state_file(self):
        self.put(user("one"))
        self.call("start")
        good = json.loads(mh.state_path(self.s).read_bytes())
        for bad in ("{", "[]", *(json.dumps(dict(good, **x)) for x in ({"offset": None}, {"round": "1"}, {"clone": None}, {"cost_usd": None}))):
            mh.state_path(self.s).write_text(bad, encoding="utf-8")
            for cmd in ("start", "round"):
                self.assertIn("is damaged", self.call(cmd), bad)
            self.assertEqual(mh.state_path(self.s).read_text(encoding="utf-8"), bad)

    def test_commands_are_kept_as_they_were_run(self):
        own = 'python "C:/a b/scripts/moran_huishou.py" log --session s --note "a; b"'
        ran = ["echo 'a   b'\nls", "cat moran_huishou.py", own + " && rm x"]
        self.put(user("one"), says(*({"type": "tool_use", "name": "Bash", "input": {"command": c}} for c in ran + [own, own + " 2>&1"])))
        recs, _ = mh.read_from(self.t, 0)
        self.assertEqual(mh.digest(recs)[0][2], ["Ran: " + c for c in ran])


class Together(unittest.TestCase):
    def test_the_session_is_free_while_the_clone_works(self):
        folder, project, home = TMP / "slow bin", TMP / "slow project", TMP / "slow home"
        folder.mkdir()
        project.mkdir()
        go, got, fake = TMP / "go", TMP / "got.txt", TMP / "slow_fake.py"
        fake.write_text("import json, os, sys, time\n"
                        "text = sys.stdin.buffer.read().decode('utf-8')\n"
                        "if '--fork-session' not in sys.argv:\n"
                        "    open(%r, 'wb').write(text.encode('utf-8'))\n"
                        "    end = time.time() + 60\n"
                        "    while not os.path.exists(%r) and time.time() < end: time.sleep(0.05)\n"
                        "print(json.dumps({'session_id': 'forked', 'result': 'HERS'}))\n" % (str(got), str(go)), encoding="utf-8")
        if os.name == "nt":
            (folder / "claude.cmd").write_text('@"%s" "%s" %%*\r\n' % (sys.executable, fake), encoding="mbcs", newline="")
        else:
            (folder / "claude").write_text('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, fake), encoding="utf-8")
            (folder / "claude").chmod(0o755)
        t = TMP / "claude" / "projects" / "p5" / "s5.jsonl"
        t.parent.mkdir(parents=True)
        t.write_bytes(lines(user("add them up"), says({"type": "text", "text": "The sum is 7."})))
        own = TMP / "own5.md"
        own.write_text("My own check", encoding="utf-8")
        env = dict(os.environ, MORAN_HUISHOU_HOME=str(home), PATH=str(folder) + os.pathsep + os.environ["PATH"])

        def command(cmd, *more):
            return [sys.executable, "-B", mh.__file__, cmd] + ([] if cmd == "stats" else ["--session", "s5"]) + list(more)

        def run(*a):
            r = subprocess.run(command(*a), cwd=project, env=env, capture_output=True, timeout=30)
            return r.returncode, (r.stdout + r.stderr).decode("utf-8")
        self.assertEqual(run("start")[0], 0)
        with subprocess.Popen(command("round"), cwd=project, env=env, stdout=subprocess.PIPE) as p:
            try:
                self.assertIn(b"Check the same stretch yourself now", p.stdout.readline())      # said at once
                end = time.monotonic() + 30
                while not (got.exists() and got.stat().st_size) and time.monotonic() < end:
                    time.sleep(0.05)
                self.assertEqual(run("status")[0], 0)
                code, said = run("collect", "--file", str(TMP / "none.md"))
                self.assertIn("not written yet", said)
                self.assertNotIn("HERS", said)
                with subprocess.Popen(command("collect", "--file", str(own)), cwd=project, env=env, stdout=subprocess.PIPE) as c:
                    time.sleep(1)
                    self.assertIsNone(p.poll(), "the round must still be going on")
                    self.assertIsNone(c.poll(), "collect must wait for her")
                    go.write_text("", encoding="utf-8")
                    self.assertIn(b"HERS", c.stdout.read())
            finally:
                go.write_text("", encoding="utf-8")
            self.assertIn(b"has finished", p.stdout.read())
        asked = got.read_text(encoding="utf-8")
        main = home.resolve() / "sessions" / "s5" / "round_001" / "main_result.md"
        self.assertIn("add them up", asked)
        self.assertIn(str(main), asked)
        self.assertIn("The sum is 7.", main.read_text(encoding="utf-8"))


class Guard(unittest.TestCase):
    def check(self, target):
        folder = TMP / "round"
        data = json.dumps({"cwd": str(TMP), "tool_input": {"file_path": target}}).encode()
        with mock.patch.dict(os.environ, {mh.ROUND_DIR: str(folder)}), redirect_stderr(io.StringIO()), \
                mock.patch.object(sys, "stdin", mock.Mock(buffer=io.BytesIO(data))):
            try:
                mh.cmd_hook_guard(None)
                return True
            except SystemExit:
                return False

    def test_writes(self):
        self.assertTrue(self.check(str(TMP / "round" / "a.md")))
        for bad in (str(TMP / "a.md"), str(TMP / "round" / ".." / "a.md"), str(TMP / "round2" / "a.md"), "a.md", ""):
            self.assertFalse(self.check(bad), bad)


class Skills(unittest.TestCase):
    def test_only_this_script_runs_without_asking(self):
        files = list(mh.ROOT.glob("skills/*/SKILL.md"))
        self.assertEqual(len(files), 3)
        for f in files:
            text = f.read_text(encoding="utf-8")
            name = "python3" if "Bash(python3 " in text else "python"      # AGENTS.md has some users change it
            script = name + ' "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" '
            own = " Edit(~/.moran-huishou/own/**)" if f.parent.name == "check" else ""
            self.assertIn("allowed-tools: Bash(%s*) PowerShell(%s*)%s\n" % (script, script, own), text)
            self.assertIn("\n" + script, text.replace("\n   ", "\n"))     # the command it shows is the one that is allowed

    def test_the_commands_shown_are_ones_the_program_takes(self):
        seen = 0
        for f in mh.ROOT.glob("skills/*/SKILL.md"):
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith(("python ", "python3 ")) and "--session" in line:
                    seen += 1
                    argv = [x.replace("<n>", "0") for x in shlex.split(line)[1:]]
                    with self.subTest(argv), mock.patch.object(sys, "argv", argv), redirect_stderr(io.StringIO()) as err:
                        with self.assertRaises(SystemExit):
                            mh.main()                       # stops at the session id, which is a placeholder here
                        self.assertNotIn("usage:", err.getvalue())
        self.assertEqual(seen, 5)                          # start, round, collect, reply, log


class Automatic(unittest.TestCase):
    """The hook as Claude Code runs it: a process of its own, with the message on stdin."""

    def hook(self, config, session="auto-1", prompt="write it", **env):
        home = TMP / "auto home"
        home.mkdir(exist_ok=True)
        (home / "config.json").write_text(config, encoding="utf-8")
        name = json.loads((mh.ROOT / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]["UserPromptSubmit"][0]["hooks"][0]["args"][-1]
        r = subprocess.run([sys.executable, mh.__file__, name], input=json.dumps({"session_id": session, "prompt": prompt}).encode(),
                           env={**os.environ, "MORAN_HUISHOU_HOME": str(home), **env}, capture_output=True)
        self.assertEqual((r.returncode, r.stderr), (0, b""))        # anything else could hold up the user's message
        return json.loads(r.stdout) if r.stdout else None

    def test_silent_unless_turned_on(self):
        for c in ("{}", '{"auto": false}', '{"model": "m"}'):
            self.assertIsNone(self.hook(c))

    def test_start_first_then_check(self):
        told = lambda **kw: self.hook('{"auto": true}', **kw)["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(told(), mh.prompt("auto_start"))
        state = TMP / "auto home" / "sessions" / "auto-2" / "state.json"
        state.parent.mkdir(parents=True)
        state.write_text("{}", encoding="utf-8")
        self.assertEqual(told(session="auto-2"), mh.prompt("auto_check"))

    def test_not_in_the_clone_and_not_when_asked_for_by_hand(self):
        self.assertIsNone(self.hook('{"auto": true}', **{mh.CHILD: "1"}))
        self.assertIsNone(self.hook('{"auto": true}', prompt="/moran-huishou:start write it"))
        self.assertIsNone(self.hook('{"auto": true}', prompt="<task-notification>\n<task-id>x</task-id>"))

    def test_it_says_when_it_could_not_run(self):
        self.assertIn("config.json", self.hook('{"auto": tru')["systemMessage"])
        self.assertIn("did not run", self.hook('{"auto": true}', session="../x")["systemMessage"])


class Settings(unittest.TestCase):
    def read(self, data):
        mh.HOME.mkdir(parents=True, exist_ok=True)
        p, err = mh.HOME / "config.json", io.StringIO()
        p.write_bytes(data)
        try:
            with redirect_stderr(err):
                try:
                    return mh.config(), err.getvalue()
                except SystemExit:
                    return None, err.getvalue()
        finally:
            p.unlink()

    def test_config(self):
        c, err = self.read(b'\xef\xbb\xbf{"model": "m", "timeout_minutes": 0.5}')
        self.assertEqual((c["model"], c["timeout_minutes"], err), ("m", 0.5, ""))
        c, err = self.read(b'{"modle": "m"}')
        self.assertEqual(c, mh.DEFAULTS)
        self.assertIn("'modle'", err)
        self.assertIs(mh.DEFAULTS["auto"], False)            # costs quota, so nobody gets it without asking
        c = self.read(b'{"auto": true}')[0]
        self.assertEqual((c["auto"], c["model"], c["effort"]), (True, "sonnet", "medium"))   # the way we run it
        c = self.read(b'{"auto": true, "model": "opus", "effort": "high"}')[0]
        self.assertEqual((c["model"], c["effort"]), ("opus", "high"))                       # what the user set wins
        for bad in (b'{"auto": 1}', b'{"auto": "true"}', b'{"timeout_minutes": true}', b'{"tools": "Read"}', b'{"timeout_minutes": "5"}', b"[]", b'{"tools": ["Read", null]}'):
            c, err = self.read(bad)
            self.assertIsNone(c)
            self.assertIn("config.json", err)


@unittest.skipUnless(os.name == "nt", "claude.cmd exists on Windows only")
class NpmCommand(unittest.TestCase):
    def test_start_through_claude_cmd(self):
        folder, project = TMP / "npm bin", TMP / "project"
        folder.mkdir()
        project.mkdir()
        fake = TMP / "fake.py"
        fake.write_text("import json, sys\na = sys.argv\n"
                        "guard = json.load(open(a[a.index('--settings') + 1], encoding='utf-8'))\n"
                        "ok = guard['hooks']['PreToolUse'][0]['matcher'] == 'Write|Edit|NotebookEdit' and sys.stdin.read()\n"
                        "print(json.dumps({'session_id': 'forked', 'result': 'ok', 'is_error': not ok}))\n", encoding="utf-8")
        (folder / "claude.cmd").write_text('@"%s" "%s" %%*\r\n' % (sys.executable, fake), encoding="mbcs", newline="")
        t = TMP / "claude" / "projects" / "p4" / "s4.jsonl"
        t.parent.mkdir(parents=True)
        t.write_text(json.dumps(user("do it")) + "\n", encoding="utf-8")

        def start(path):
            env = dict(os.environ, PATH=str(path) + os.pathsep + os.path.join(os.environ["SystemRoot"], "System32"))
            r = subprocess.run([sys.executable, "-B", mh.__file__, "start", "--session", "s4"], cwd=project, env=env, capture_output=True)
            return r.returncode, r.stdout.decode("utf-8") + r.stderr.decode("utf-8")
        self.assertEqual(start(folder), (0, "The clone is waiting (forked).%s" % os.linesep))
        shutil.copy(folder / "claude.cmd", project)
        self.assertIn("refusing to run", start(project)[1])     # not from the project folder
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            mh.run_claude([str(folder / "claude.cmd"), "a|b"], "", 5)

    def test_timeout_ends_the_real_process(self):
        slow = TMP / "slow.cmd"
        slow.write_text('@"%s" -c "import time; time.sleep(8)"\r\n' % sys.executable, encoding="mbcs", newline="")
        begin = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired):
            mh.run_claude([str(slow)], "", 0.5)
        self.assertLess(time.monotonic() - begin, 6)

    def test_a_process_that_cannot_be_ended_does_not_hold_us(self):
        slow, real, err = TMP / "stuck.cmd", subprocess.run, io.StringIO()
        slow.write_text('@"%s" -c "import time; time.sleep(12)"\r\n' % sys.executable, encoding="mbcs", newline="")

        def refused(cmd, **kw):
            return real([sys.executable, "-c", "raise SystemExit(1)"], **kw)
        begin = time.monotonic()
        with mock.patch.object(subprocess, "run", refused), redirect_stderr(err), self.assertRaises(subprocess.TimeoutExpired):
            mh.run_claude([str(slow)], "", 0.5)
        self.assertLess(time.monotonic() - begin, 9)
        self.assertIn("may still be running", err.getvalue())


if __name__ == "__main__":
    unittest.main()
