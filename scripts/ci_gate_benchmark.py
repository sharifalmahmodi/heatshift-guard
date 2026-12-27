"""Reproduce docs/ci-gate.json: gate pass/fail/refusals on shipped fixtures."""
import json, os, subprocess, sys
ROOT = os.path.join(os.path.dirname(__file__), "..")
env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "src")}
def run(*args):
    r = subprocess.run([sys.executable, "-m", "heatshift", *args],
                       capture_output=True, text=True, env=env, cwd=ROOT)
    return r.returncode, (r.stdout + r.stderr).strip()
base = "examples/ci-gate/baseline.json"; reg = "examples/ci-gate/regressed.json"
out = {}
out["passing_exit"], out["passing"] = run("gate", "--baseline", base, "--candidate", base)
out["regressed_exit"], out["regressed"] = run("gate", "--baseline", base, "--candidate", reg)
out["missing_exit"], out["missing"] = run("gate", "--baseline", base, "--candidate", "nope.json")
out["legacy_0_5_0"] = ("gate invalid choice exit 2; weakened plan/audit exit 0, "
                       "work 255->465 min, stop hours [16,17,18,19]->[] (measured live)")
print(json.dumps(out, indent=2))
with open(os.path.join(ROOT, "docs/ci-gate.json"), "w") as fh:
    json.dump(out, fh, indent=2)
