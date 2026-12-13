"""Opt-in Linux smoke test with Bubblewrap and static BusyBox.

Run directly with python3 tests/rootless_smoke.py. This checks only the synthetic
fixture below, never a project's launcher, gate, subordinate IDs or authority.
"""
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest


PROBE = r"""
set -eu
b=/bin/busybox
test "$($b id -u)" = "$1"
test "$($b id -g)" = "$2"
test "$($b xargs < /proc/self/uid_map)" = "$1 $1 1"
test "$($b xargs < /proc/self/gid_map)" = "$2 $2 1"
$b awk '/^Cap(Inh|Prm|Eff|Bnd|Amb):/ {if ($2 !~ /^0+$/) exit 1; n++}
        END {if (n != 5) exit 1}' /proc/self/status
$b awk 'NR > 2 {if ($1 != "lo:") exit 1; n++} END {if (n != 1) exit 1}' /proc/net/dev
test -z "${SYNTHETIC_TOKEN+x}"
test ! -e "$3"
test ! -e /home
test ! -e /run
test "$($b cat /sibling/input)" = fixture
if (echo changed > /sibling/input); then exit 1; fi
if $b touch /unexpected; then exit 1; fi
test ! -e /tmp/private
umask 077
echo temporary > /tmp/private
echo owned > /output/result
test "$($b stat -c '%u:%g:%a' /output/result)" = "$1:$2:600"
echo verified
exit "$4"
"""


class RootlessSmoke(unittest.TestCase):
    def test_disposable_boundary(self):
        uid, gid = os.getuid(), os.getgid()
        self.assertNotEqual(uid, 0, "run as an ordinary user")
        for tool in ("/usr/bin/bwrap", "/usr/bin/busybox"):
            self.assertFalse(Path(tool).stat().st_mode & (stat.S_ISUID | stat.S_ISGID))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            root = Path(directory).resolve()
            sibling, output = root / "sibling", root / "output"
            sibling.mkdir()
            output.mkdir()
            (sibling / "input").write_text("fixture")
            hidden = root / "unmounted"
            hidden.write_text("synthetic")
            # A fresh namespace after each outcome must start without /tmp/private.
            for expected in (0, 42, 0):
                result = subprocess.run([
                    "/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--new-session",
                    "--clearenv", "--cap-drop", "ALL", "--ro-bind", "/usr/bin/busybox",
                    "/bin/busybox", "--ro-bind", sibling, "/sibling", "--bind", output,
                    "/output", "--proc", "/proc", "--tmpfs", "/tmp", "--remount-ro", "/",
                    "--", "/bin/busybox", "sh", "-c", PROBE, "probe", str(uid), str(gid),
                    hidden, str(expected),
                ], env={"SYNTHETIC_TOKEN": "fixture"}, stdin=subprocess.DEVNULL,
                    capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertEqual(result.stdout, "verified\n")
                # An unrelated shell error must never count as a denied write.
                for target in ("/sibling/input", "/unexpected"):
                    self.assertIn(f"{target}: Read-only file system", result.stderr)
                self.assertEqual((sibling / "input").read_text(), "fixture")
                self.assertEqual(list(output.iterdir()), [output / "result"])
                owned = output / "result"
                self.assertEqual(owned.read_text(), "owned\n")
                self.assertEqual((owned.stat().st_uid, owned.stat().st_gid), (uid, gid))
                owned.unlink()
        self.assertFalse(root.exists())


if __name__ == "__main__":
    unittest.main()
