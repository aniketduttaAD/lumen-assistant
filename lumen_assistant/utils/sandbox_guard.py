# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""
Process-level lock for the run_python_code child, applied just before user code.

The module wrappers and the AST check narrow what user code can name. They cannot
follow every object pandas and numpy hand back, so this module limits what the
process itself can do:

* a Python audit hook (it cannot be removed once added) refuses new processes,
  new network connections, file writes, file deletion, ctypes, and reads of
  anything other than installed code and time zone data;
* the database session is made read-only;
* passwords and keys already loaded into memory, and the environment, are wiped.

It is not an operating-system sandbox. A bug in a C extension could get past it,
which is why the tool is off by default on new installs.
"""

import os
import sys

_DENIED_EVENTS = frozenset(
    {
        "subprocess.Popen",
        "os.system",
        "os.exec",
        "os.spawn",
        "os.posix_spawn",
        "os.fork",
        "os.forkpty",
        "os.kill",
        "os.killpg",
        "os.remove",
        "os.rename",
        "os.rmdir",
        "os.truncate",
        "os.chmod",
        "os.chown",
        "os.link",
        "os.symlink",
        "os.putenv",
        "pty.spawn",
        "shutil.rmtree",
        "shutil.move",
        "shutil.copyfile",
        "shutil.copytree",
        "socket.bind",
        "socket.sendto",
        "socket.sendmsg",
        "gc.get_objects",
        "gc.get_referrers",
        "gc.get_referents",
        "webbrowser.open",
        "urllib.Request",
        "http.client.connect",
        "ftplib.connect",
        "smtplib.connect",
    }
)

_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC

_SECRET_WORDS = ("password", "secret", "key", "token", "credential")

_installed = False


def _real(path) -> str:
    return os.path.realpath(os.fsdecode(path))


def _within(path: str, roots: tuple) -> bool:
    return any(path == root or path.startswith(root + os.sep) for root in roots)


def _service_addresses(conf) -> set:
    """(host, port) pairs and socket paths of this site's own database and Redis."""
    import socket
    from urllib.parse import urlparse

    targets = [(conf.get("db_host") or "127.0.0.1", int(conf.get("db_port") or 3306))]
    allowed = set()
    if conf.get("db_socket"):
        allowed.add(conf.get("db_socket"))
    for key in ("redis_cache", "redis_queue", "redis_socketio"):
        url = urlparse(conf.get(key) or "")
        if url.scheme == "unix":
            allowed.add(url.path)
        elif url.hostname:
            targets.append((url.hostname, url.port or 6379))
    for host, port in targets:
        try:
            for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
                allowed.add((info[4][0], port))
        except OSError:
            continue
    return allowed


def _make_read_only(frappe) -> None:
    """Refuse writes on this database session, whatever code runs next."""
    frappe.db.rollback()
    if frappe.db.db_type == "postgres":
        statement = "SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"
    else:
        statement = "SET SESSION TRANSACTION READ ONLY"
    # A session setting, which the query builder cannot express.
    frappe.db.sql(statement)  # nosemgrep: frappe-sql-format-injection
    frappe.db.rollback()


def _wipe_secrets(frappe) -> None:
    conf = frappe.local.conf
    for name in list(conf.keys()):
        if any(word in name.lower() for word in _SECRET_WORDS):
            conf[name] = None
    for holder in (frappe.db, getattr(frappe.db, "_conn", None)):
        if holder is not None and getattr(holder, "password", None):
            holder.password = None
    os.environ.clear()


def lock_down(frappe, sites_path: str, site: str) -> None:
    """Apply the lock for the rest of this process's life."""
    global _installed
    if _installed:
        return

    sites = _real(sites_path)
    bench = os.path.dirname(sites)
    read_roots = tuple(
        {
            _real(p)
            for p in (
                sys.prefix,
                sys.base_prefix,
                sys.exec_prefix,
                os.path.join(bench, "apps"),
                os.path.join(sites, "assets"),
                "/usr/share/zoneinfo",
                *[entry for entry in sys.path if entry and "site-packages" in entry],
                *[os.path.dirname(app.__path__[0]) for app in _app_modules(frappe)],
            )
        }
    )
    read_files = frozenset(
        _real(p)
        for p in (
            "/etc/localtime",
            "/dev/null",
            "/dev/urandom",
            os.path.join(sites, "apps.txt"),
            os.path.join(sites, "apps.json"),
        )
    )
    # Frappe writes its own logs beside the sites folder and inside the site.
    log_roots = tuple(
        _real(p)
        for p in (os.path.join(bench, "logs"), os.path.join(sites, "logs"), os.path.join(sites, site, "logs"))
    )
    services = _service_addresses(frappe.local.conf)

    def writable(path: str) -> bool:
        return _within(path, log_roots) and path.endswith(".log")

    def check_open(args) -> None:
        path, mode, flags = args
        if isinstance(path, int):
            return
        path = _real(path)
        writing = bool(mode and set(mode) & set("wax+")) or bool((flags or 0) & _WRITE_FLAGS)
        if writing:
            if writable(path):
                return
        elif not path.endswith("_config.json") and (
            path in read_files or _within(path, read_roots) or writable(path)
        ):
            return
        raise PermissionError("run_python_code cannot open files")

    def hook(event: str, args: tuple) -> None:
        if event == "open":
            check_open(args)
        elif event == "os.mkdir":
            if not _within(_real(args[0]), log_roots):
                raise PermissionError("run_python_code cannot create folders")
        elif event == "socket.connect":
            address = args[1]
            target = tuple(address[:2]) if isinstance(address, tuple) else address
            if target not in services:
                raise PermissionError("run_python_code has no network access")
        elif event in _DENIED_EVENTS or event.startswith("ctypes."):
            raise PermissionError(f"run_python_code is not allowed to do this ({event})")

    _make_read_only(frappe)
    _wipe_secrets(frappe)
    sys.dont_write_bytecode = True
    sys.addaudithook(hook)
    _installed = True


def _app_modules(frappe):
    """Imported app packages: editable installs may live outside the bench folder."""
    modules = []
    for app in frappe.get_installed_apps():
        module = sys.modules.get(app)
        if module is not None and getattr(module, "__path__", None):
            modules.append(module)
    return modules
