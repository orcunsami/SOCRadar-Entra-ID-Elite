"""A package URL that cannot be reached must leave its cause in the deployment log.

The script runs under `set -e`, so with a plain `curl -s` a DNS or connection
failure ended the deployment without a single line saying why.
"""

import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _preflight():
    resources = json.loads((REPO / "deploy" / "azuredeploy.json").read_text())["resources"]
    resources = resources.values() if isinstance(resources, dict) else resources
    script = next(r["properties"]["scriptContent"] for r in resources
                  if "triggerFirstRun" in r.get("name", ""))
    return re.search(r'code=\$\(curl .*?exit 1; \}', script).group(0)


@unittest.skipUnless(shutil.which("curl") and shutil.which("bash"), "needs bash and curl")
class PackageDownloadErrors(unittest.TestCase):

    def _run(self, url):
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
        env.update(PACKAGE_URL=url, NO_PROXY="*")
        return subprocess.run(["bash", "-c", "set -e\n" + _preflight()], env=env,
                              capture_output=True, text=True, timeout=30)

    def test_the_cause_reaches_stderr(self):
        for url, cause in (("http://does-not-resolve.invalid/p.zip", "Could not resolve host"),
                           ("http://127.0.0.1:1/p.zip", "Failed to connect")):
            r = self._run(url)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(cause, r.stderr)


if __name__ == "__main__":
    unittest.main()
