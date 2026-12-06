"""Task output reaches the launcher's stdout while the tasks run, when the launcher's stdout is not a terminal"""

import subprocess
import sys
import time


TALKER = """
import sys, time
print("hello from " + sys.argv[1])
time.sleep(60)
"""


def test_output_not_buffered(tmp_path):
    (tmp_path / "talker.py").write_text(TALKER)
    (tmp_path / "quitter.py").write_text("import time\ntime.sleep(15)\n")
    exe = sys.executable.replace("\\", "/")
    # The talker prints once and keeps running: its line must show up before the launcher exits. The talker does not
    # flush, so the line only comes through if the launcher sets PYTHONUNBUFFERED for its tasks.
    (tmp_path / "drekar-launch.yaml").write_text(f"""name: test_output
tasks:
  - name: talker
    program: {exe}
    args: talker.py talker
    cwd: .
  - name: quitter
    program: {exe}
    args: quitter.py
    cwd: .
    quit-on-terminate: true
""")
    out_path = tmp_path / "launcher_stdout.txt"
    with open(out_path, "wb") as out:
        launcher = subprocess.Popen([sys.executable, "-m", "drekar_launch"], cwd=tmp_path, stdout=out,
                                    stderr=subprocess.STDOUT)
        try:
            t_end = time.monotonic() + 10
            found = False
            while time.monotonic() < t_end and launcher.poll() is None:
                if "[talker]  hello from talker" in out_path.read_text(errors="replace"):
                    found = True
                    break
                time.sleep(0.2)
            assert launcher.poll() is None, "The launcher exited early: " + out_path.read_text(errors="replace")
            assert found, "The task's output did not come through while it ran: " + out_path.read_text(errors="replace")
        finally:
            launcher.wait(timeout=60)
