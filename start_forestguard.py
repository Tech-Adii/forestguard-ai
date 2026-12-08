"""Start and verify the two local ForestGuard processes on Windows."""

import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV = ROOT / ".venv312"
LOGS = ROOT / ".local-logs"
CASE_PATH = "/api/case-studies"
CASE_ID = "guacamayo-2021-2024"
FRONTEND_CHECK = "/src/pages/analyze.tsx"
FRONTEND_MARKER = "View Guacamayo example"
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def matches(url, text):
    try:
        with HTTP.open(url, timeout=2) as response:
            return response.status == 200 and text in response.read(2_000_000).decode("utf-8", errors="replace")
    except (OSError, urllib.error.URLError):
        return False


def start_process(command, cwd, name, processes, env):
    LOGS.mkdir(exist_ok=True)
    path = LOGS / f"{name}.log"
    with path.open("wb") as output:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdout=output, stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    processes.append(process)
    return process, path


def available(port):
    for host in ("127.0.0.1", "::1"):
        try:
            with socket.create_connection((host, port), timeout=.3):
                return False
        except OSError:
            continue
    return True


def select_ports():
    for offset in range(10):
        api_port, site_port = 8000 + offset, 5173 + offset
        api_url, site_url = f"http://127.0.0.1:{api_port}", f"http://localhost:{site_port}"
        api_ready = matches(api_url + CASE_PATH, CASE_ID)
        site_ready = (matches(site_url + FRONTEND_CHECK, FRONTEND_MARKER)
                      and matches(site_url + CASE_PATH, CASE_ID))
        if (api_ready or available(api_port)) and (site_ready or available(site_port)):
            return api_port, site_port, api_url, site_url, api_ready, site_ready
    raise RuntimeError("No matching API and frontend ports are available between 8000–8009 and 5173–5182.")


def wait_for(url, text, process, log):
    deadline = time.monotonic() + 35
    while process.poll() is None and time.monotonic() < deadline:
        if matches(url, text):
            return
        time.sleep(.4)
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines()[-18:]:
        print(line, flush=True)
    raise RuntimeError(f"The service did not become ready. See {log}.")


def select_python(setup):
    override = os.environ.get("FORESTGUARD_PYTHON")
    if override:
        return Path(override)
    python = VENV / "Scripts" / "python.exe"
    if setup and not python.is_file():
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    return python


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", "-Setup", action="store_true")
    parser.add_argument("--check-only", "-CheckOnly", action="store_true")
    parser.add_argument("--no-browser", "-NoBrowser", action="store_true")
    options = parser.parse_args()
    processes = []
    try:
        node = shutil.which("node")
        if not node:
            raise RuntimeError("Install Node.js and open a fresh terminal.")
        python = select_python(options.setup)
        if options.setup:
            npm = shutil.which("npm.cmd")
            if not npm:
                raise RuntimeError("Install npm and open a fresh terminal.")
            subprocess.run([str(python), "-m", "pip", "install", "-r", "backend/requirements.txt"],
                           cwd=ROOT, check=True)
            raster_setup = subprocess.run([str(python), "-m", "pip", "install", "-r", "backend/requirements-live.txt"],
                                          cwd=ROOT, check=False)
            if raster_setup.returncode:
                print("Rasterio setup failed. The archived comparison is available. See README.md for live data setup.")
            subprocess.run([npm, "ci"], cwd=FRONTEND, check=True)
        api_port, site_port, api_url, site_url, api_ready, site_ready = select_ports()
        env = {**os.environ, "FRONTEND_ORIGIN": site_url, "FORESTGUARD_PROXY_TARGET": api_url}
        if not api_ready:
            if not python.is_file():
                raise RuntimeError("Run Start-ForestGuard.cmd -Setup to create the Python 3.12 environment.")
            print("Starting ForestGuard API ...", flush=True)
            process, log = start_process([str(python), "-B", "-m", "uvicorn", "forestguard.main:app",
                                          "--host", "127.0.0.1", "--port", str(api_port)], BACKEND, "backend",
                                         processes, env)
            wait_for(api_url + CASE_PATH, CASE_ID, process, log)
        if not site_ready:
            vite = FRONTEND / "node_modules" / "vite" / "bin" / "vite.js"
            if not vite.is_file():
                raise RuntimeError("Run Start-ForestGuard.cmd -Setup to install the frontend dependencies.")
            print("Starting ForestGuard website ...", flush=True)
            process, log = start_process([node, str(vite), "--host", "localhost", "--port", str(site_port)],
                                         FRONTEND, "frontend", processes, env)
            wait_for(site_url + FRONTEND_CHECK, FRONTEND_MARKER, process, log)
        if not matches(site_url + CASE_PATH, CASE_ID):
            raise RuntimeError("The frontend could not reach the updated API.")
        print(f"ForestGuard is ready at {site_url}", flush=True)
        if not options.check_only:
            if not options.no_browser:
                webbrowser.open(site_url)
            if processes:
                input("Keep this window open. Press Enter to stop the servers started here. ")
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"ForestGuard could not start. {exc}", file=sys.stderr)
        return 1
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())

