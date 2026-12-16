"""Build and exercise a disposable Compose project without reading developer secrets."""

import argparse
import json
import os
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def stage(target: Path) -> None:
    # A plain copy also works on Windows when BuildKit rejects cloud reparse points.
    for pattern in (
        "DEPLOYMENT.md",
        "PRIVACY.md",
        ".env.sample",
        "requirements.in",
        "Dockerfile",
        ".dockerignore",
        "docker-compose.yml",
        "compose.https.yml",
        "Caddyfile",
        "requirements.txt",
        "requirements-hf.in",
        "app.py",
        "celery_app.py",
        "config.py",
        "db.py",
        "gunicorn.conf.py",
        "tasks.py",
        "agents/*.py",
        "llm/*.py",
        "loaders/*.py",
        "processing/*.py",
        "retrieval/*.py",
        "routes/*.py",
        "utils/*.py",
        "scripts/*.py",
        "frontend/Dockerfile",
        "frontend/.dockerignore",
        "frontend/nginx.conf",
        "frontend/package.json",
        "frontend/package-lock.json",
        "frontend/tsconfig*.json",
        "frontend/index.html",
        "frontend/vite.config.ts",
        "frontend/public/*.svg",
        "frontend/src/**/*.ts",
        "frontend/src/**/*.tsx",
        "frontend/src/**/*.css",
    ):
        for src in ROOT.glob(pattern):
            if src.is_file() and not src.is_symlink():
                dest = target / src.relative_to(ROOT)
                dest.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(src, dest)


def smoke(directory: Path) -> None:
    project = "sbcheck" + secrets.token_hex(5)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    values = {
        "HTTP_PORT": str(port),
        "CORS_ORIGINS": origin,
        "SITE_DOMAIN": "study.example.com",
        "VITE_SUPABASE_URL": "https://ci.supabase.co",
        "VITE_SUPABASE_ANON_KEY": "ci-public",
        "SUPABASE_JWT_SECRET": secrets.token_hex(32),
        "EMBED_PROVIDER": "keyword",
        "AWS_REGION": "us-east-1",
        "GROQ_API_KEY": "ci-only",
        "APP_IMAGE": f"{project}-api:check",
    }
    (directory / ".env").write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("COMPOSE_")}
    env.update(values, APP_ENV_FILE=".env")

    def compose(*args, check=True):
        return subprocess.run(
            ["docker", "compose", "-p", project, "-f", "docker-compose.yml", *args],
            cwd=directory,
            check=check,
            env=env,
        )

    compose("-f", "compose.https.yml", "config", "--quiet")
    try:
        compose("build", "api", "web")
        compose("up", "-d", "--no-build", "--wait", "--wait-timeout", "210")
        for attempt in range(20):
            try:
                with urllib.request.urlopen(origin + "/api/ready", timeout=5) as response:
                    assert json.load(response)["status"] == "ok"
                break
            except OSError:
                if attempt == 19:
                    raise
                time.sleep(1)
        for route in ("/chat/test", "/reset-password"):
            with urllib.request.urlopen(origin + route, timeout=5) as response:
                assert b'id="root"' in response.read()
                assert response.headers["Content-Security-Policy"]
        try:
            urllib.request.urlopen(origin + "/api/sessions", timeout=5)
        except urllib.error.HTTPError as exc:
            assert exc.code == 401
        else:
            raise AssertionError("Sessions must require authentication")
        # A synthetic user submits text via nginx and polls the real Celery worker.
        compose(
            "exec",
            "-T",
            "api",
            "python",
            "-c",
            """
import os, time, jwt, requests
from retrieval import vector_store
user = "11111111-1111-1111-1111-111111111111"
token = jwt.encode({"sub":user, "aud":"authenticated", "exp":int(time.time())+120},
                   os.environ["SUPABASE_JWT_SECRET"], algorithm="HS256")
http = requests.Session()
http.headers.update(Authorization="Bearer " + token)
url = "http://web/api/"
response = http.post(url+"upload", files={"file":("study.txt", b"Plants use sunlight.")}, timeout=15)
assert response.status_code == 202, response.text
upload = response.json()
for _ in range(45):
    task = http.get(url+"task/"+upload["task_id"], timeout=5).json()
    if task.get("state") in ("success","failure"):
        break
    time.sleep(1)
assert task.get("state") == "success", task
sid = upload["session_id"]
assert vector_store.search(sid,"sunlight")
assert http.delete(url+"sessions/"+sid,timeout=5).ok
assert not vector_store.index_exists(sid)
""",
        )
        print("Compose smoke test passed", flush=True)
    except Exception:
        compose("logs", "--tail=35", check=False)
        raise
    finally:
        compose("down", "--volumes", "--timeout", "15", check=False)
        subprocess.run(["docker", "image", "rm", values["APP_IMAGE"], f"{project}-web"], check=False)


def package(directory: Path) -> None:
    release = ROOT / "release"
    release.mkdir(exist_ok=True)
    archive = shutil.make_archive(str(release / "shadowbyte"), "zip", directory)
    print(f"Created {archive}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", action="store_true", help="Only create a source ZIP for deployment")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="shadowbyte-check-") as tmp:
        stage(Path(tmp))
        if args.package:
            package(Path(tmp))
        else:
            smoke(Path(tmp))
