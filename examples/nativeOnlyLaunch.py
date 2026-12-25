"""Check native-only launch and an external .ns module: python3 examples/nativeOnlyLaunch.py."""
import os
import json
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix="nusa-community-") as temp:
    directory = Path(temp)
    package = directory / "nusa_packages" / "miniweb"
    package.mkdir(parents=True)
    (package / "router.ns").write_text('func respond(name):\n    return {"body": "Halo " + name}\n')
    entry = directory / "main.ns"
    entry.write_text('router = impor("miniweb/router.ns")\nprint(router.respond("Nopal")["body"])\n')
    unsupported = directory / "unsupported.ns"
    unsupported.write_text('print("interpreter ran")\nfunctionNeverDefined()\n')
    env = os.environ.copy()
    env.pop("NusaInterp", None)
    env.pop("NUSA_INTERP", None)
    env["NusaCache"] = str(directory / "cache")

    route = subprocess.run([str(root / "nusa"), "why", str(entry)], cwd=root, env=env, capture_output=True, text=True, timeout=35)
    assert route.returncode == 0 and route.stderr.strip() == "nusa: native", route
    run = subprocess.run([str(root / "nusa"), str(entry)], cwd=root, env=env, capture_output=True, text=True, timeout=35)
    assert run.returncode == 0 and run.stdout == "Halo Nopal\n", run

    manifest = directory / "nusa.json"
    manifest.write_text(json.dumps({"scripts": {"start": "main.ns"}}))
    started = subprocess.run([str(root / "nusa"), "start"], cwd=directory, env=env, capture_output=True, text=True, timeout=35)
    assert started.returncode == 0 and started.stdout == "Halo Nopal\n", started

    for arguments in (["why", str(unsupported)], [str(unsupported)], ["run", str(unsupported)]):
        rejected = subprocess.run([str(root / "nusa"), *arguments], cwd=root, env=env, capture_output=True, text=True, timeout=35)
        assert rejected.returncode != 0 and "functionNeverDefined" in rejected.stderr and "interpreter ran" not in rejected.stdout, rejected

    manifest.write_text(json.dumps({"scripts": {"start": "unsupported.ns"}}))
    rejected = subprocess.run([str(root / "nusa"), "start"], cwd=directory, env=env, capture_output=True, text=True, timeout=35)
    assert rejected.returncode != 0 and "functionNeverDefined" in rejected.stderr and "interpreter ran" not in rejected.stdout, rejected

    env["NusaInterp"] = "1"
    interpreted = subprocess.run([str(root / "nusa"), str(entry)], cwd=root, env=env, capture_output=True, text=True, timeout=35)
    assert interpreted.returncode == 0 and interpreted.stdout == "Halo Nopal\n", interpreted

    env.pop("NusaInterp")
    pathProbe = directory / "paths.ns"
    pathProbe.write_text("print(__file__)\n")
    for path in (pathProbe.name, str(pathProbe), pathProbe.name):
        result = subprocess.run([str(root / "nusa"), path], cwd=directory, env=env, capture_output=True, text=True, timeout=35)
        assert result.returncode == 0 and result.stdout == path + "\n", result

    nusa = str(root / "nusa")
    scaffold = subprocess.run([nusa, "mod", "init", "greeting"], cwd=directory, env=env, capture_output=True, text=True, timeout=10)
    assert scaffold.returncode == 0, scaffold
    started = subprocess.run([nusa, "start"], cwd=directory / "greeting", env=env, capture_output=True, text=True, timeout=35)
    assert started.returncode == 0 and started.stdout == "Halo Nusantara\n", started
    project = directory / "project"
    project.mkdir()
    linked = subprocess.run([nusa, "mod", "link", "../greeting"], cwd=project, env=env, capture_output=True, text=True, timeout=10)
    assert linked.returncode == 0, linked
    assert (project / "nusa_packages" / "greeting").resolve() == directory / "greeting"
    (project / "main.ns").write_text('pkg = impor("greeting")\nprint(pkg.hello("Nopal"))\n')
    linkedRun = subprocess.run([nusa, "main.ns"], cwd=project, env=env, capture_output=True, text=True, timeout=35)
    assert linkedRun.returncode == 0 and linkedRun.stdout == "Halo Nopal\n", linkedRun

print("Native-only launcher and community module: PASS")
