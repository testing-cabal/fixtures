#  fixtures: Fixtures with cleanups for testing and convenience.
#
# Copyright (c) 2010, 2011, Robert Collins <robertc@robertcollins.net>
#
# Licensed under either the Apache License, Version 2.0 or the BSD 3-clause
# license at the users choice. A copy of both licenses are available in the
# project source as Apache-2.0 and BSD. You may not use this file except in
# compliance with one of these two licences.
#
# Unless required by applicable law or agreed to in writing, software
# distributed under these licenses is distributed on an "AS IS" BASIS, WITHOUT
# WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.  See the
# license you chose for the specific language governing permissions and
# limitations under that license.

from __future__ import annotations

__all__ = [
    "FakePopen",
    "PopenFixture",
]

import locale
import random
import subprocess
import sys
from typing import Any, IO, Final, TYPE_CHECKING
from collections.abc import Callable

from fixtures import Fixture

if TYPE_CHECKING:
    if sys.version_info >= (3, 11):
        from typing import Self
    else:
        from typing_extensions import Self


class _Unpassed:
    """Sentinel type for unpassed arguments."""

    pass


_unpassed: Final = _Unpassed()


class FakeProcess:
    """A test double process, roughly meeting subprocess.Popen's contract."""

    def __init__(self, args: dict[str, Any], info: dict[str, Any]) -> None:
        self._args = args
        self.stdin: Any = info.get("stdin")
        self.stdout: Any = info.get("stdout")
        self.stderr: Any = info.get("stderr")
        self.pid: int = random.randint(0, 65536)  # noqa: S311
        self._returncode: int = info.get("returncode", 0)
        self.returncode: int | None = None

    @property
    def args(self) -> Any:
        return self._args["args"]

    def poll(self) -> int | None:
        """Get the current value of FakeProcess.returncode.

        The returncode is None before communicate() and/or wait() are called,
        and it's set to the value provided by the 'info' dictionary otherwise
        (or 0 in case 'info' doesn't specify a value).
        """
        return self.returncode

    def communicate(
        self, input: bytes | str | None = None, timeout: float | None = None
    ) -> tuple[Any, Any]:
        self.returncode = self._returncode
        if self.stdin and input:
            self.stdin.write(input)
        return self._read_output(self.stdout), self._read_output(self.stderr)

    def _read_output(self, stream: Any) -> Any:
        output = stream.getvalue() if stream else ""
        if isinstance(output, bytes) and any(
            self._args.get(key)
            for key in ("text", "universal_newlines", "encoding", "errors")
        ):
            encoding = self._args.get("encoding") or locale.getpreferredencoding(False)
            errors = self._args.get("errors") or "strict"
            return (
                output.decode(encoding, errors)
                .replace("\r\n", "\n")
                .replace("\r", "\n")
            )
        return output

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None:
        self.wait()

    def kill(self) -> None:
        pass

    def wait(
        self, timeout: float | None = None, endtime: float | None = None
    ) -> int | None:
        if self.returncode is None:
            self.communicate()
        return self.returncode


class FakePopen(Fixture):
    """Replace subprocess.Popen.

    Primarily useful for testing, this fixture replaces subprocess.Popen with a
    test double.

    :ivar procs: A list of the processes created by the fixture.
    """

    def __init__(
        self, get_info: Callable[[dict[str, Any]], dict[str, Any]] = lambda _: {}
    ) -> None:
        """Create a PopenFixture

        :param get_info: Optional callback to control the behaviour of the
            created process. This callback takes a kwargs dict for the Popen
            call, and should return a dict with any desired attributes.
            Only parameters that are supplied to the Popen call are in the
            dict, making it possible to detect the difference between 'passed
            with a default value' and 'not passed at all'.

            e.g.
            def get_info(proc_args):
                self.assertEqual(subprocess.PIPE, proc_args['stdin'])
                return {'stdin': StringIO('foobar')}

            The default behaviour if no get_info is supplied is for the return
            process to have returncode of None, empty streams and a random pid.

            After communicate() or wait() are called on the process object,
            the returncode is set to whatever get_info returns (or 0 if
            get_info is not supplied or doesn't return a dict with an explicit
            'returncode' key).
        """
        super().__init__()
        self.get_info = get_info

    def _setUp(self) -> None:
        self.addCleanup(setattr, subprocess, "Popen", subprocess.Popen)
        subprocess.Popen = self  # type: ignore[assignment,misc]
        self.procs: list[FakeProcess] = []

    # The method has the correct signature so we error appropriately if called
    # wrongly.
    def __call__(
        self,
        args: str | list[str],
        bufsize: int | _Unpassed = _unpassed,
        executable: str | None | _Unpassed = _unpassed,
        stdin: None | int | IO[Any] | _Unpassed = _unpassed,
        stdout: None | int | IO[Any] | _Unpassed = _unpassed,
        stderr: None | int | IO[Any] | _Unpassed = _unpassed,
        preexec_fn: Callable[[], None] | None | _Unpassed = _unpassed,
        close_fds: bool | _Unpassed = _unpassed,
        shell: bool | _Unpassed = _unpassed,
        cwd: str | None | _Unpassed = _unpassed,
        env: dict[str, str] | None | _Unpassed = _unpassed,
        universal_newlines: bool | _Unpassed = _unpassed,
        startupinfo: Any | _Unpassed = _unpassed,
        creationflags: int | _Unpassed = _unpassed,
        restore_signals: bool | _Unpassed = _unpassed,
        start_new_session: bool | _Unpassed = _unpassed,
        pass_fds: Any | _Unpassed = _unpassed,
        *,
        group: str | int | None | _Unpassed = _unpassed,
        extra_groups: list[str | int] | None | _Unpassed = _unpassed,
        user: str | int | None | _Unpassed = _unpassed,
        umask: int | None | _Unpassed = _unpassed,
        encoding: str | None | _Unpassed = _unpassed,
        errors: str | None | _Unpassed = _unpassed,
        text: bool | None | _Unpassed = _unpassed,
        pipesize: int | _Unpassed = _unpassed,
        process_group: int | None | _Unpassed = _unpassed,
    ) -> FakeProcess:
        if sys.version_info < (3, 11) and not isinstance(process_group, _Unpassed):
            raise TypeError(
                "FakePopen.__call__() got an unexpected keyword argument "
                "'process_group'"
            )

        proc_args = dict(args=args)
        local = locals()
        for param in [
            "bufsize",
            "executable",
            "stdin",
            "stdout",
            "stderr",
            "preexec_fn",
            "close_fds",
            "shell",
            "cwd",
            "env",
            "universal_newlines",
            "startupinfo",
            "creationflags",
            "restore_signals",
            "start_new_session",
            "pass_fds",
            "group",
            "extra_groups",
            "user",
            "umask",
            "encoding",
            "errors",
            "text",
            "pipesize",
            "process_group",
        ]:
            if not isinstance(local[param], _Unpassed):
                proc_args[param] = local[param]
        proc_info = self.get_info(proc_args)
        result = FakeProcess(proc_args, proc_info)
        self.procs.append(result)
        return result


PopenFixture = FakePopen
