"""Preload plugin: provide no-op Unix-only modules on Windows.

Home Assistant imports the Unix-only modules fcntl (runner) and resource
(util.resource), which do not exist on Windows. The HA test harness only
needs the imports to resolve; file locking and rlimit handling are not
exercised by these tests. Loaded via pytest addopts
(``-p win32_fcntl_stub``) so it runs before entry-point plugins. It is a
no-op on non-Windows platforms.
"""

import sys
import types

if sys.platform == "win32":
    if "fcntl" not in sys.modules:
        _fcntl = types.ModuleType("fcntl")
        _fcntl.flock = lambda *args, **kwargs: None
        _fcntl.lockf = lambda *args, **kwargs: None
        _fcntl.LOCK_EX = 2
        _fcntl.LOCK_SH = 1
        _fcntl.LOCK_UN = 8
        _fcntl.LOCK_NB = 4
        sys.modules["fcntl"] = _fcntl

    if "resource" not in sys.modules:
        _resource = types.ModuleType("resource")
        _resource.RLIMIT_NOFILE = 7
        _resource.getrlimit = lambda _which: (8192, 8192)
        _resource.setrlimit = lambda *_args: None
        sys.modules["resource"] = _resource

    # pytest-homeassistant-custom-component blocks sockets allowing only
    # AF_UNIX. Windows event loops create their self-pipe with an AF_INET
    # socketpair, so blocking would break every test. Neuter the block on
    # Windows only; Linux/CI keeps the protection.
    try:
        import pytest_socket

        pytest_socket.disable_socket = lambda *args, **kwargs: None
    except ImportError:  # pragma: no cover
        pass
