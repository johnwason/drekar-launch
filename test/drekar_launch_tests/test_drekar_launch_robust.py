"""Launcher behavior in corner cases: long output lines, shutdown during a task's start delay, bad --var- arguments"""

import signal
import subprocess
import sys
import time

import pytest


def _write_config(tmp_path, tasks_yaml, name="test_robust"):
    (tmp_path / "drekar-launch.yaml").write_text(f"name: {name}\ntasks:\n{tasks_yaml}")


def test_long_output_line(tmp_path):
    """A line longer than the asyncio stream limit (64 KiB) is passed through; the task is not lost or restarted"""
    exe = sys.executable.replace("\\", "/")
    (tmp_path / "long_line.py").write_text(
        "import sys\nsys.stdout.write('x' * 200000 + '\\n')\nprint('after long line')\nsys.exit(7)\n")
    _write_config(tmp_path, f"""  - name: long_line
    program: {exe}
    args: long_line.py
    cwd: .
    quit-on-terminate: true
""")
    res = subprocess.run([sys.executable, "-m", "drekar_launch"], cwd=tmp_path, capture_output=True, timeout=60)
    out = res.stdout.decode(errors="replace")
    assert res.returncode == 7, f"Expected the task's exit status 7, got {res.returncode}:\n{out[-2000:]}"
    assert "[long_line]  after long line" in out
    assert out.count("x") >= 200000


@pytest.mark.skipif(sys.platform == "win32", reason="Sends SIGINT")
def test_exit_during_start_delay(tmp_path):
    """A task still waiting for its start delay when the launcher is stopped is not started, and does not make the
    launcher exit with an error"""
    exe = sys.executable.replace("\\", "/")
    (tmp_path / "marker.py").write_text("open('started.txt', 'w').close()\nimport time\ntime.sleep(60)\n")
    (tmp_path / "sleeper.py").write_text("import time\ntry:\n    time.sleep(60)\nexcept KeyboardInterrupt:\n    pass\n")
    _write_config(tmp_path, f"""  - name: sleeper
    program: {exe}
    args: sleeper.py
    cwd: .
  - name: delayed
    program: {exe}
    args: marker.py
    cwd: .
    start-delay: 30
""")
    launcher = subprocess.Popen([sys.executable, "-m", "drekar_launch"], cwd=tmp_path, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT)
    try:
        time.sleep(3)
        launcher.send_signal(signal.SIGINT)
        out, _ = launcher.communicate(timeout=30)
    finally:
        if launcher.poll() is None:
            launcher.kill()
    out = out.decode(errors="replace")
    assert launcher.returncode == 0, f"Return code {launcher.returncode}:\n{out}"
    assert not (tmp_path / "started.txt").exists(), "The delayed task was started during shutdown"


def test_var_without_value(tmp_path):
    """--var-name without =value is an empty string, not an IndexError"""
    exe = sys.executable.replace("\\", "/")
    (tmp_path / "launch.yaml.j2").write_text(f"""name: test_var
tasks:
  - name: t
    program: {exe}
    args: ["-c", "import sys; sys.exit(0 if '{{{{ vars.flag }}}}' == '' else 1)"]
    cwd: .
    quit-on-terminate: true
""")
    res = subprocess.run([sys.executable, "-m", "drekar_launch", "--config-j2=launch.yaml.j2", "--var-flag"],
                         cwd=tmp_path, capture_output=True, timeout=60)
    assert res.returncode == 0, res.stdout.decode(errors="replace") + res.stderr.decode(errors="replace")
