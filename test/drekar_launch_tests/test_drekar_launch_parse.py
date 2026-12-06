import os
import sys
from pathlib import Path

import pytest

import drekar_launch


def test_environment_and_env_file(tmp_path):
    env_file = tmp_path / "test.env"
    env_file.write_text("# comment\n\nDREKAR_TEST_A=from_file\nDREKAR_TEST_B=from_file\n")
    task = drekar_launch.parse_task_launch_from_yaml({
        "name": "task",
        "program": sys.executable,
        "env-file": str(env_file),
        "environment": {"DREKAR_TEST_B": "from_yaml", "DREKAR_TEST_C": 3},
    }, str(tmp_path))
    assert task.environment["DREKAR_TEST_A"] == "from_file"
    # environment overrides the env-file
    assert task.environment["DREKAR_TEST_B"] == "from_yaml"
    assert task.environment["DREKAR_TEST_C"] == "3"
    # The env-file adds to the current environment instead of replacing it
    assert task.environment["PATH"] == os.environ["PATH"]


def test_program_found_on_path(tmp_path):
    name = Path(sys.executable).name
    task = drekar_launch.parse_task_launch_from_yaml({"name": "task", "program": name,
        "environment": {"PATH": str(Path(sys.executable).parent)}}, str(tmp_path))
    assert Path(task.program).parent == Path(sys.executable).parent


def test_program_not_found(tmp_path):
    with pytest.raises(Exception, match="no_such_program_drekar"):
        drekar_launch.parse_task_launch_from_yaml({"name": "task", "program": "no_such_program_drekar"},
                                                  str(tmp_path))


def test_non_utf8_output(tmp_path):
    """Output that is not UTF-8 is logged with replacement characters; it does not stop the output reader"""
    import asyncio
    code = "import sys, time; sys.stdout.buffer.write(b'bad \\xff byte\\n'); sys.stdout.flush(); time.sleep(1); print('after')"
    task = drekar_launch.DrekarTask(name="bad_output", program=sys.executable, cwd=str(tmp_path),
        args=["-c", code], restart=False, restart_backoff=1, tags=[], environment=os.environ.copy(), start_delay=0,
        quit_on_terminate=True)
    loop = asyncio.new_event_loop()
    try:
        asyncio.set_event_loop(loop)
        exit_event = asyncio.Event()
        core = drekar_launch.DrekarCore("test", [task], exit_event, tmp_path, False, loop)
        try:
            loop.call_soon(core.start_all)
            loop.run_until_complete(asyncio.wait_for(exit_event.wait(), 30))
            core.stop_all()
            loop.run_until_complete(core.wait_all_stopped())
            assert core.get_exit_status() == 0
        finally:
            core.close()
    finally:
        loop.close()
    log = (tmp_path / "bad_output.log").read_text(encoding="utf-8")
    assert "bad � byte" in log
    assert "after" in log


def test_echo_unencodable():
    """Output the terminal cannot encode (a Windows console using cp1252) is shown with replacement characters"""
    import io
    buf = io.BytesIO()
    stream = io.TextIOWrapper(buf, encoding="cp1252", newline="\n")
    drekar_launch._echo("[task]  bad \ufffd byte\n", stream)
    stream.flush()
    assert buf.getvalue() == b"[task]  bad ? byte\n"
