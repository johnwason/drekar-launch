"""The Linux cgroup v2 support when the launcher has no cgroup to create its scope in"""

import sys

import pytest

import drekar_launch

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux cgroups")


def test_create_launcher_cgroup_without_parent_cgroup(monkeypatch, capsys):
    """In the root cgroup ("0::/" in /proc/self/cgroup, for example in a container) there is no parent cgroup: the
    launcher scope is not created, without an error"""
    scope_type = drekar_launch._linux_cgroupv2_launch_scope
    monkeypatch.setattr(scope_type, "cgroupv2_supported", staticmethod(lambda: True))
    monkeypatch.setattr(scope_type, "read_proc_cgroup", staticmethod(lambda pid: None))
    scope = scope_type()
    assert scope.cgroup_parent_path is None
    scope.create_launcher_cgroup()
    assert scope.cgroup_path is None
    assert "Traceback" not in capsys.readouterr().err
    # The tasks are not put in a cgroup
    assert scope.create_task_cgroup(12345) is not None
