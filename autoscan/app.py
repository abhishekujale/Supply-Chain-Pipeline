import json, os, re, secrets, subprocess, tempfile, threading
from pathlib import Path
from flask import Flask, abort, redirect, render_template_string, request

app = Flask(__name__)
app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]
CSRF = secrets.token_hex(16)
URL = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/?")
scans = []
lock = threading.Lock()

def run(*cmd):
    try:
        return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              errors="replace", timeout=1200,
                              env=os.environ | {"GIT_TERMINAL_PROMPT": "0"})
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 1, "", "Timed out")

def check(repo, file, tmp, image):
    row = {"file": str(file.relative_to(repo)), "findings": []}
    for context in dict.fromkeys([repo, file.parent]):
        built = run("docker", "build", "--pull", "-f", str(file), "-t", image, str(context))
        if built.returncode == 0:
            break
    else:
        return row | {"result": "BUILD FAILED", "error": built.stderr[-2000:]}
    try:
        saved = run("docker", "save", image, "-o", f"{tmp}/image.tar")
        if saved.returncode:
            return row | {"result": "SCAN ERROR", "error": saved.stderr[-2000:]}
        scan = run("docker", "run", "--rm", "-v", "trivy-cache:/root/.cache/",
                   "-v", f"{tmp}/image.tar:/image.tar:ro", "aquasec/trivy:0.77.0", "image",
                   "--input", "/image.tar", "--scanners", "vuln,secret",
                   "--severity", "HIGH,CRITICAL", "--format", "json", "--quiet")
        if scan.returncode:
            return row | {"result": "SCAN ERROR", "error": scan.stderr[-2000:]}
        for r in json.loads(scan.stdout).get("Results", []):
            for v in r.get("Vulnerabilities", []):
                row["findings"].append((v["Severity"], v["PkgName"], v["VulnerabilityID"],
                                        v.get("FixedVersion") or "no fix yet"))
            for s in r.get("Secrets", []):
                row["findings"].append(("SECRET", r["Target"], s["Title"], "remove and rotate"))
        row["findings"].sort()
        bad = any(f[0] == "CRITICAL" for f in row["findings"])
        return row | {"result": "BLOCKED" if bad else "PASS"}
    finally:
        run("docker", "image", "rm", image)

def work(scan):
    with lock:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                repo = Path(tmp) / "repo"
                scan["status"] = "Downloading the repository"
                if run("git", "clone", "--depth", "1", "--", scan["url"], str(repo)).returncode:
                    scan["status"] = "Could not download. Check that the repository is public."
                    return
                files = sorted(p for p in repo.rglob("*")
                               if p.is_file() and not p.is_symlink()
                               and not p.name.endswith(".dockerignore")
                               and (p.name == "Dockerfile" or p.name.startswith("Dockerfile.")
                                    or p.name.endswith(".Dockerfile")))
                for n, f in enumerate(files, 1):
                    scan["status"] = f"Building and scanning {n} of {len(files)}"
                    scan["rows"].append(check(repo, f, tmp, f"autoscan:{secrets.token_hex(6)}"))
                passed = files and all(r["result"] == "PASS" for r in scan["rows"])
                scan["status"] = "Passed" if passed else "Failed" if files else "No Dockerfile found"
        except Exception as e:
            scan["status"] = f"Error: {e}"
        finally:
            scan["done"] = True

PAGE = """<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
{% if scan and not scan.done %}<meta http-equiv=refresh content=5>{% endif %}
<title>Repository scan</title>
<style>:root{color-scheme:light dark}
body{font:16px/1.5 system-ui,sans-serif;max-width:56rem;margin:auto;padding:1.5rem;overflow-wrap:anywhere}
input,button{font:inherit;padding:.6rem}input[name=url]{width:min(32rem,100%)}
table{border-collapse:collapse;width:100%}td{padding:.3rem .5rem;border-bottom:1px solid #8886}</style>
<h1>Repository scan</h1>
<form method=post action="/"><input type=hidden name=csrf value="{{csrf}}">
<input name=url required placeholder="https://github.com/user/repo" aria-label="GitHub URL">
<button>Scan</button></form>
<p>Scanning runs the repository's code on this machine. Paste only repositories you trust.</p>
{% if scan %}<h2>{{scan.status}}</h2>
{% for r in scan.rows %}<h3>{{r.file}}: {{r.result}}</h3>
{% if r.error %}<pre style="white-space:pre-wrap">{{r.error}}</pre>{% endif %}
{% if r.findings %}<details><summary>{{r.findings|length}} findings</summary><table>
{% for f in r.findings %}<tr>{% for c in f %}<td>{{c}}{% endfor %}{% endfor %}</table></details>{% endif %}
{% endfor %}{% endif %}"""

@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        url = request.form["url"].strip()
        if request.form["csrf"] != CSRF:
            abort(403)
        if not URL.fullmatch(url):
            return "Use a link like https://github.com/user/repo", 400
        scans.append({"url": url, "status": "Waiting", "rows": [], "done": False})
        threading.Thread(target=work, args=(scans[-1],), daemon=True).start()
        return redirect(f"/{len(scans) - 1}")
    return render_template_string(PAGE, csrf=CSRF, scan=None)

@app.get("/<int:number>")
def show(number):
    if number >= len(scans):
        return redirect("/")
    return render_template_string(PAGE, csrf=CSRF, scan=scans[number])

app.run(host="127.0.0.1", port=5000)
