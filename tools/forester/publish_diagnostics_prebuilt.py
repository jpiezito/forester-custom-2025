#!/usr/bin/env python3
"""Publish an exported prebuilt to a NEW private GitHub draft. No token persisted."""
import argparse
import getpass
import hashlib
import http.client
import json
from pathlib import Path, PurePosixPath
import re
import ssl
import tarfile
import urllib.parse
import urllib.request

REPO = "jpiezito/openpilot"
FILES = ("forester-2025-core.tar.gz", "forester-2025-models.tar.gz",
         "forester-2025-sha256.txt", "catalog-v8.json", "model-bundle-SL2.json",
         "model-selection.json")
API = "https://api.github.com"

def headers(token):
    return {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "Forester-private-prebuilt"}

def api(token, path, method="GET", body=None):
    h = headers(token)
    if body is not None:
        h["Content-Type"] = "application/json"
        body = json.dumps(body).encode()
    req = urllib.request.Request(API + path, data=body, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.load(response)

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def audit(path):
    # Conservative filename/links gate; not a complete content privacy audit.
    sensitive = {".ssh", ".git", ".netrc", ".env", "authorized_keys", "known_hosts",
                 "github_key", "id_rsa", "id_ed25519", "params", "private_key",
                 "access_token", "credentials", "userdata", "realdata"}
    with tarfile.open(path, "r:gz") as tar:
        for m in tar:
            n = PurePosixPath(m.name)
            if n.is_absolute() or ".." in n.parts or any(x.lower() in sensitive for x in n.parts):
                raise RuntimeError("Review potentially sensitive/unsafe archive member: " + m.name)
            if m.issym() or m.islnk():
                target = PurePosixPath(m.linkname)
                if target.is_absolute():
                    raise RuntimeError("Review absolute archive link: " + m.name)
            if m.isdev() or m.isfifo():
                raise RuntimeError("Unexpected special file: " + m.name)
            if re.search(r"(?i)(\.pem|\.key|\.p12|\.pfx)$", n.name):
                raise RuntimeError("Review key-like archive member: " + m.name)

def upload(token, release_id, path):
    url = "/repos/" + REPO + "/releases/" + str(release_id) + "/assets?" + urllib.parse.urlencode({"name": path.name})
    conn = http.client.HTTPSConnection("uploads.github.com", timeout=120, context=ssl.create_default_context())
    try:
        h = headers(token)
        h.update({"Content-Type": "application/octet-stream", "Content-Length": str(path.stat().st_size)})
        conn.putrequest("POST", url)
        for k, v in h.items():
            conn.putheader(k, v)
        conn.endheaders()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024*1024), b""):
                conn.send(chunk)
        resp = conn.getresponse()
        raw = resp.read()
        if resp.status != 201:
            raise RuntimeError("Upload failed for " + path.name + ": HTTP " + str(resp.status))
        info = json.loads(raw)
        if info.get("size") != path.stat().st_size or info.get("state") != "uploaded":
            raise RuntimeError("Asset verification failed: " + path.name)
        if info.get("digest") and info["digest"] != "sha256:" + digest(path):
            raise RuntimeError("GitHub asset digest mismatch: " + path.name)
        print("UPLOADED:", path.name, flush=True)
    finally:
        conn.close()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("--tag", default="forester-19-21-ultimate-optimized-diagnostics-v1")
    p.add_argument("--upload", action="store_true")
    a = p.parse_args()
    root = a.directory.resolve()
    if root.parent != Path("/data") or not root.name.startswith("forester2025-portable-diagnostics-"):
        raise RuntimeError("Expected a Diagnostics export directory under /data.")
    for name in FILES:
        f = root / name
        if f.is_symlink() or not f.is_file() or not f.stat().st_size:
            raise RuntimeError("Missing asset: " + name)
    manifest = {}
    for line in (root / FILES[2]).read_text().splitlines():
        sha, name = line.split(maxsplit=1)
        manifest[name.strip().lstrip("*")] = sha
    for name in FILES[:2]:
        if digest(root / name) != manifest.get(name):
            raise RuntimeError("Checksum mismatch: " + name)
        audit(root / name)
    print("PREBUILT_CHECK_OK: archive checksums and conservative filename audit passed.")
    print("Review archive for embedded personal data before distributing; this is not a full content audit.")
    if not a.upload:
        return
    token = getpass.getpass("GitHub token (private jpiezito/openpilot Contents read/write; never paste in chat): ").strip()
    if not token:
        raise RuntimeError("Missing token")
    repo = api(token, "/repos/" + REPO)
    if not repo.get("private"):
        raise RuntimeError("Refusing upload to a non-private repository")
    rel = api(token, "/repos/" + REPO + "/releases", "POST", {
        "tag_name": a.tag, "target_commitish": "forester-19-21-ultimate-optimized-staging",
        "name": "Forester 19–21 Ultimate Optimized — Diagnostics prebuilt",
        "body": "Device-exported candidate. Diagnostics UI and 120 px Back button user-verified. TPMS/CVT live transport pending. Clean installation not verified. Keep private.",
        "draft": True, "prerelease": True})
    print("DRAFT CREATED:", rel["html_url"], flush=True)
    for name in FILES:
        upload(token, rel["id"], root / name)
    info = api(token, "/repos/" + REPO + "/releases/" + str(rel["id"]))
    if not info.get("draft") or not set(FILES).issubset({x["name"] for x in info.get("assets", [])}):
        raise RuntimeError("Draft or asset list verification failed")
    print("PRIVATE_PREBUILT_DRAFT_OK:", rel["html_url"], flush=True)

if __name__ == "__main__":
    main()
