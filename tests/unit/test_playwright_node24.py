"""Node 24 hangs inside Playwright 1.52's TypeScript ESM loader before tests start."""

from __future__ import annotations

import os
import signal
import subprocess
from pathlib import Path

import pytest

WEB = Path("web")
LIST_TIMEOUT_SECONDS = 20


def _node_major() -> int | None:
    probe = subprocess.run(
        ["node", "-p", "process.versions.node"],
        check=False,
        capture_output=True,
        text=True,
    )
    if probe.returncode != 0:
        return None
    major = probe.stdout.strip().split(".", 1)[0]
    return int(major) if major.isdigit() else None


def test_npm_test_e2e_list_finishes_on_node_24() -> None:
    major = _node_major()
    installed = (WEB / "node_modules" / "@playwright" / "test").is_dir()
    if major is None or not installed:
        pytest.skip("web Playwright install is not available")

    proc = subprocess.Popen(
        ["npm", "run", "test:e2e", "--", "--list"],
        cwd=WEB,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
    )
    try:
        output, _ = proc.communicate(timeout=LIST_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        output, _ = proc.communicate()
        pytest.fail(
            "npm run test:e2e -- --list did not finish within "
            f"{LIST_TIMEOUT_SECONDS}s on Node {major} "
            "(Playwright TypeScript ESM loader hang)\n" + (output or "")[-2000:]
        )

    assert proc.returncode == 0, output
    assert ".spec.ts" in (output or "")
