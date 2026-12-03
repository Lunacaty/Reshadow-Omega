"""Incremental, checksummed backups of authorized Bridge runs to the local workspace.

Bridge credentials are read only from the environment and never written to disk.
The snapshot command runs on the remote Linux host; sync runs locally without ML.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import fnmatch
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shlex
import shutil
import tarfile
import tempfile
import time
import urllib.request

CONTENT_ROOT = Path("/content")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as source:
        while block := source.read(1024 * 1024):
            result.update(block)
    return result.hexdigest()


def save_json(path, value):
    temporary = Path(str(path) + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def archive_parts(path):
    parts = []
    with Path(path).open("rb") as source:
        while block := source.read(4 * 1024 * 1024):
            target = Path(str(path) + f".part-{len(parts):05d}")
            target.write_bytes(block)
            parts.append({"path": str(target), "sha256": sha(block), "size": len(block)})
    return parts


@contextmanager
def backup_lease(directory):
    Path(directory).mkdir(parents=True, exist_ok=True)
    with (Path(directory) / "writer.lock").open("a+b") as lock:
        if os.name == "posix":
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        else:
            import msvcrt
            if lock.seek(0, 2) == 0:
                lock.write(b"0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            if os.name == "posix":
                fcntl.flock(lock, fcntl.LOCK_UN)
            else:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def index_digest(manifest):
    return sha(json.dumps(dict(generation=manifest["generation"], files=manifest["files"]),
                          sort_keys=True, separators=(",", ":")).encode())


def acknowledge(directory, generation, expected):
    directory = Path(directory)
    with backup_lease(directory):
        manifest = json.loads((directory / f"checkpoint-{generation:06d}.json").read_text())
        if index_digest(manifest) != expected:
            raise ValueError("Acknowledged checkpoint index differs from the published snapshot")
        path = directory / "acknowledged.json"
        if path.exists() and json.loads(path.read_text())["generation"] > generation:
            raise ValueError("Cannot move the acknowledged checkpoint backwards")
        result = dict(generation=generation, indexSha256=expected)
        save_json(path, result)
        return result


def snapshot(config_path):
    config = json.loads(Path(config_path).read_text())
    with backup_lease(config["backup"]):
        return _snapshot(config_path)


def _snapshot(config_path):
    config = json.loads(Path(config_path).read_text())
    root, course, plan, backup = [Path(config[key]) for key in ("root", "course", "plan", "backup")]
    backup.mkdir(parents=True, exist_ok=True)
    latest = backup / "latest.json"
    head = json.loads(latest.read_text()) if latest.exists() else {"generation": 0, "files": {}}
    ack = backup / "acknowledged.json"
    acknowledged = json.loads(ack.read_text()) if ack.exists() else None
    previous = json.loads((backup / f"checkpoint-{acknowledged['generation']:06d}.json").read_text()) if acknowledged else head
    if acknowledged and index_digest(previous) != acknowledged["indexSha256"]:
        raise ValueError("The acknowledged remote base changed")
    # Upgrade published archives too; Cloudflare may truncate long responses.
    for metadata_path in sorted(backup.glob("checkpoint-*.json")):
        metadata = json.loads(metadata_path.read_text())
        if "parts" not in metadata:
            metadata["parts"] = archive_parts(metadata["archive"])
            save_json(metadata_path, metadata)
    # Read publication status first, then enumerate the artifacts it refers to.
    status_path = course / "curricula-status.json"
    status_bytes = status_path.read_bytes() if status_path.exists() else None
    paths = set(plan.glob("*.json")) | set(course.glob("*.json")) | set(course.glob("*.log")) | set(course.glob("*.jsonl"))
    for producer in [root, *map(Path, config.get("additionalRoots", []))]:
        work = producer / "game/.omega-work"
        patterns = config.get("workPatterns", {}).get(str(producer), ["*"])
        for run in work.glob("*"):
            if (str(producer) not in config.get("omitWorkRoots", []) and run.is_dir() and not run.name.startswith("contract-")
                    and any(fnmatch.fnmatchcase(run.name, pattern) for pattern in patterns)):
                paths.update(p for p in run.rglob("*") if p.is_file())
        paths.update((producer / "tools/reshadow_omega").glob("*.py"))
        binary = producer / "tools/decksearch/bin/Release/net10.0"
        if not binary.is_dir():
            binary = producer / "game/tools/decksearch/bin/Release/net10.0"
        paths.update(p for p in binary.glob("*") if p.is_file())
    for directory in map(Path, config.get("additionalDirectories", [])):
        # These archives duplicate already-backed-up raw curricula.
        paths.update(p for p in directory.rglob("*") if p.is_file() and p.suffix != ".tgz")
    # The source archive plus exact Python overlay and executable preserve the producer.
    source_archive = Path(config["sourceArchive"])
    if source_archive.exists():
        paths.add(source_archive)
    paths.update(Path(p) for p in config.get("additionalSourceArchives", []) if Path(p).exists())
    index, changes = {}, []
    staging = tempfile.TemporaryDirectory(dir=backup, prefix="staging-")
    content = CONTENT_ROOT.resolve()
    for path in sorted(paths):
        if path.name.endswith((".tmp", ".lock")) or "__pycache__" in path.parts:
            continue
        if not path.resolve().is_relative_to(content):
            raise ValueError("Snapshot path escaped /content")
        name = path.relative_to(content).as_posix()
        if any(fnmatch.fnmatchcase(name, pattern) for pattern in config.get("excludePatterns", [])):
            continue
        try:
            stat = path.stat()
            old = previous["files"].get(name)
            if path == status_path and status_bytes is not None:
                staged = Path(staging.name) / str(len(changes))
                staged.write_bytes(status_bytes)
            elif old and old["size"] == stat.st_size and old["mtimeNs"] == stat.st_mtime_ns:
                index[name] = old
                continue
            else:
                staged = Path(staging.name) / str(len(changes))
                shutil.copyfile(path, staged)
            after = path.stat()
            if path != status_path and (after.st_size != stat.st_size or after.st_mtime_ns != stat.st_mtime_ns):
                if old:
                    index[name] = old
                continue
            record = {"size": staged.stat().st_size, "mtimeNs": stat.st_mtime_ns, "sha256": file_sha(staged)}
            index[name] = record
            if old is None or old["sha256"] != record["sha256"]:
                changes.append((name, staged))
        except FileNotFoundError:
            continue
    generation = head["generation"] + 1
    manifest = {"protocol": "bridge-checkpoint-v2", "generation": generation,
                "createdUnix": time.time(), "files": index,
                "previousIndexSha256": index_digest(previous) if previous.get("generation", 0) else None,
                "changed": [name for name, _ in changes], "previousGeneration": previous.get("generation", 0)}
    target = backup / f"checkpoint-{generation:06d}.tgz"
    temporary = target.with_suffix(".tmp")
    with tarfile.open(temporary, "w:gz", compresslevel=1) as package:
        encoded = json.dumps(manifest, ensure_ascii=False).encode()
        info = tarfile.TarInfo("manifest.json")
        info.size = len(encoded)
        package.addfile(info, io.BytesIO(encoded))
        for name, staged in changes:
            info = tarfile.TarInfo("files/" + name)
            info.size = staged.stat().st_size
            with staged.open("rb") as source:
                package.addfile(info, source)
    os.replace(temporary, target)
    staging.cleanup()
    manifest["archive"] = str(target)
    manifest["archiveSha256"] = file_sha(target)
    manifest["parts"] = archive_parts(target)
    save_json(backup / f"checkpoint-{generation:06d}.json", manifest)
    save_json(latest, manifest)
    return manifest


def apply_archive(archive, destination):
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    previous_path = destination / "local-manifest.json"
    previous = json.loads(previous_path.read_text()) if previous_path.exists() else {"generation": 0}
    with tarfile.open(archive, "r:gz") as package:
        manifest = json.load(package.extractfile("manifest.json"))
        if manifest["previousGeneration"] != previous["generation"] or manifest["generation"] <= previous["generation"]:
            raise ValueError("Checkpoint generation gap or replay")
        if manifest.get("previousIndexSha256") and index_digest(previous) != manifest["previousIndexSha256"]:
            raise ValueError("Checkpoint parent index differs from the acknowledged local base")
        for name in manifest["changed"]:
            if "\\" in name or ":" in name or name.startswith("/"):
                raise ValueError("Unsafe checkpoint path")
            target = (destination / "content" / name).resolve()
            if not target.is_relative_to(destination / "content"):
                raise ValueError("Checkpoint path escaped the backup workspace")
            member = package.getmember("files/" + name)
            if not member.isfile():
                raise ValueError("Checkpoint payload is not a regular file")
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = Path(str(target) + ".sync-tmp")
            with package.extractfile(member) as source, temporary.open("wb") as output:
                shutil.copyfileobj(source, output, 1024 * 1024)
            if temporary.stat().st_size != manifest["files"][name]["size"] or file_sha(temporary) != manifest["files"][name]["sha256"]:
                temporary.unlink()
                raise ValueError("Checkpoint payload checksum mismatch")
            os.replace(temporary, target)
    # Do not acknowledge a delta whose unchanged base is absent or damaged.
    for name, record in manifest["files"].items():
        if "\\" in name or ":" in name or name.startswith("/"):
            raise ValueError("Unsafe checkpoint base path")
        target = (destination / "content" / name).resolve()
        if not target.is_relative_to(destination / "content") or not target.is_file() or file_sha(target) != record["sha256"]:
            raise ValueError("Checkpoint base missing or corrupt")
    save_json(destination / "local-manifest.json", manifest)
    return manifest


def bundle_backup(source, target):
    """Build one self-contained restore artifact from an acknowledged local base."""
    source, target = Path(source).resolve(), Path(target).resolve()
    manifest_path = source / "local-manifest.json"
    encoded = manifest_path.read_bytes()
    manifest = json.loads(encoded)
    temporary = Path(str(target) + ".tmp")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(temporary, "w:gz", compresslevel=1) as package:
        info = tarfile.TarInfo("restore-manifest.json")
        info.size = len(encoded)
        package.addfile(info, io.BytesIO(encoded))
        for name, record in manifest["files"].items():
            path = (source / "content" / name).resolve()
            if not path.is_relative_to(source / "content") or not path.is_file() or file_sha(path) != record["sha256"]:
                raise ValueError("Cannot bundle an incomplete or corrupt backup")
            info = tarfile.TarInfo("files/" + name)
            info.size = record["size"]
            with path.open("rb") as payload:
                package.addfile(info, payload)
            if file_sha(path) != record["sha256"]:
                raise ValueError("Backup changed while packaging; retry after sync completes")
    if manifest_path.read_bytes() != encoded:
        raise ValueError("Backup generation advanced while packaging; retry")
    os.replace(temporary, target)
    return {"file": str(target), "sha256": file_sha(target), "generation": manifest["generation"],
            "files": len(manifest["files"])}


def restore_bundle(archive, content_root="/content", namespace="omega219-"):
    """Restore missing task files; refuse to replace any different existing data."""
    content_root = Path(content_root).resolve()
    with tarfile.open(archive, "r:gz") as package:
        manifest = json.load(package.extractfile("restore-manifest.json"))
        targets = []
        for name, record in manifest["files"].items():
            parts = PurePosixPath(name).parts
            if ("\\" in name or ":" in name or name.startswith("/") or not parts or any(p in (".", "..") for p in parts)
                    or PurePosixPath(name).as_posix() != name or not parts[0].startswith(namespace)):
                raise ValueError("Restore path is outside the authorized task namespace")
            target = (content_root / name).resolve()
            if not target.is_relative_to(content_root):
                raise ValueError("Restore path escaped /content")
            member = package.getmember("files/" + name)
            if not member.isfile() or member.size != record["size"]:
                raise ValueError("Restore member is not the declared regular file")
            if target.exists() and (not target.is_file() or file_sha(target) != record["sha256"]):
                raise ValueError("Restore would replace different existing data: " + name)
            targets.append((target, member, record))
        for target, member, record in targets:
            if target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = Path(str(target) + ".restore-tmp")
            with package.extractfile(member) as source, temporary.open("wb") as output:
                shutil.copyfileobj(source, output, 1024 * 1024)
            if file_sha(temporary) != record["sha256"]:
                temporary.unlink()
                raise ValueError("Restore checksum mismatch")
            os.utime(temporary, ns=(record["mtimeNs"], record["mtimeNs"]))
            os.replace(temporary, target)
        if any(not target.is_file() or file_sha(target) != record["sha256"] for target, _, record in targets):
            raise ValueError("Restored base changed before verification completed")
    return {"restoredGeneration": manifest["generation"], "verifiedFiles": len(targets)}


def pending_chain(head, local_generation, read_generation):
    chain = []
    while head["generation"] != local_generation:
        if head["generation"] <= local_generation or not 0 <= head["previousGeneration"] < head["generation"]:
            raise ValueError("Local checkpoint is not the declared snapshot ancestor")
        chain.append(head)
        parent = head["previousGeneration"]
        if parent == local_generation:
            break
        if parent < local_generation:
            raise ValueError("Checkpoint parent skipped the acknowledged local base")
        head = read_generation(parent)
        if head["generation"] != parent:
            raise ValueError("Checkpoint parent metadata has another generation")
    return list(reversed(chain))


def sync(config, destination, interval):
    url = os.environ["OMEGA_BACKUP_BRIDGE_URL"].rstrip("/")
    token = os.environ["OMEGA_BACKUP_BRIDGE_TOKEN"]
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)

    def api(path, body=None):
        payload = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(url + path, data=payload,
            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)

    failures = 0
    def remote_command(command, marker):
        job = "omega219-checkpoint-" + str(time.time_ns())
        api("/exec", {"id": job, "cwd": "/content", "cmd": command})
        while True:
            result = api("/poll/" + job)
            if result["done"]:
                if result["code"] != 0:
                    raise RuntimeError("Remote checkpoint failed: " + result.get("tail", "")[-1200:])
                line = next(line[len(marker):] for line in result["tail"].splitlines() if line.startswith(marker))
                return json.loads(line)
            time.sleep(2)

    while True:
        try:
            local_path = destination / "local-manifest.json"
            pending_path = destination / "pending-snapshot.json"
            last = json.loads(local_path.read_text())["generation"] if local_path.exists() else 0
            backup = api("/download?path=" + config)["backup"]
            def ack_local(manifest):
                remote_command("python /content/omega219-checkpoint-tool.py ack " + shlex.quote(backup) +
                    " " + str(manifest["generation"]) + " " + index_digest(manifest), "CHECKPOINT_ACK ")
            if last:
                ack_local(json.loads(local_path.read_text()))
            if pending_path.exists():
                pending = json.loads(pending_path.read_text())
                if pending["backup"] != backup:
                    raise ValueError("Pending checkpoint belongs to another remote backup namespace")
                metadata = pending["metadata"]
            else:
                metadata = remote_command("python /content/omega219-checkpoint-tool.py snapshot " + shlex.quote(config), "CHECKPOINT_READY ")
                save_json(pending_path, dict(backup=backup, metadata=metadata))
            def read_generation(generation):
                return api("/download?path=" + str(PurePosixPath(backup) / f"checkpoint-{generation:06d}.json"))
            head = read_generation(metadata["generation"])
            if head["archiveSha256"] != metadata["archiveSha256"]:
                raise ValueError("Pinned remote checkpoint changed before acknowledgment")
            for item in pending_chain(head, last, read_generation):
                generation = item["generation"]
                target = destination / Path(item["archive"]).name
                temporary = Path(str(target) + ".download")
                def download_part(part):
                    cached = destination / PurePosixPath(part["path"]).name
                    if cached.exists() and cached.stat().st_size == part["size"] and file_sha(cached) == part["sha256"]:
                        return cached
                    request = urllib.request.Request(url + "/download?path=" + part["path"],
                        headers={"Authorization": "Bearer " + token})
                    with urllib.request.urlopen(request, timeout=180) as response:
                        block = response.read()
                    if len(block) != part["size"] or sha(block) != part["sha256"]:
                        raise ValueError("Downloaded checkpoint part checksum mismatch")
                    cached.write_bytes(block)
                    return cached
                with temporary.open("wb") as output:
                    with ThreadPoolExecutor(max_workers=3) as readers:
                        for cached in readers.map(download_part, item["parts"]):
                            with cached.open("rb") as payload:
                                shutil.copyfileobj(payload, output, 1024 * 1024)
                            print(f"BACKUP_PART {generation} {output.tell()}", flush=True)
                if file_sha(temporary) != item["archiveSha256"]:
                    raise ValueError("Downloaded checkpoint archive checksum mismatch")
                os.replace(temporary, target)
                manifest = apply_archive(target, destination)
                ack_local(manifest)
                save_json(destination / "sync-status.json", {"state": "healthy" if generation == metadata["generation"] else "catching-up",
                    "lastBackupUnix": time.time(), "generation": generation, "targetGeneration": metadata["generation"],
                    "snapshotUnix": manifest["createdUnix"], "snapshotAgeSeconds": time.time() - manifest["createdUnix"],
                    "files": len(manifest["files"]), "archive": str(target), "archiveSha256": item["archiveSha256"]})
                for part in item["parts"]:
                    (destination / PurePosixPath(part["path"]).name).unlink(missing_ok=True)
            manifest = json.loads(local_path.read_text())
            if manifest["generation"] != head["generation"] or index_digest(manifest) != index_digest(head):
                raise ValueError("Local acknowledgment does not match the pinned checkpoint")
            target, item = destination / PurePosixPath(head["archive"]).name, head
            pending_path.unlink(missing_ok=True)
            record = {"state": "healthy", "lastBackupUnix": time.time(), "generation": manifest["generation"],
                      "snapshotUnix": manifest["createdUnix"], "snapshotAgeSeconds": time.time() - manifest["createdUnix"],
                      "files": len(manifest["files"]), "changedFiles": len(manifest["changed"]),
                      "archive": str(target), "archiveSha256": item["archiveSha256"]}
            save_json(destination / "sync-status.json", record)
            print("BACKUP " + json.dumps(record), flush=True)
            failures = 0
        except Exception as error:
            failures += 1
            save_json(destination / "sync-status.json", {"state": "failed" if failures >= 3 else "retrying",
                      "consecutiveFailures": failures, "error": str(error), "unix": time.time()})
            print("BACKUP_ERROR " + str(error), flush=True)
            if failures >= 3:
                raise
        time.sleep(interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    make = sub.add_parser("snapshot")
    make.add_argument("config")
    bundle = sub.add_parser("bundle")
    bundle.add_argument("--source", required=True)
    bundle.add_argument("--output", required=True)
    restore = sub.add_parser("restore")
    restore.add_argument("archive")
    ack = sub.add_parser("ack")
    ack.add_argument("directory")
    ack.add_argument("generation", type=int)
    ack.add_argument("index_sha256")
    local = sub.add_parser("sync")
    local.add_argument("--remote-config", required=True)
    local.add_argument("--destination", required=True)
    local.add_argument("--interval", type=float, default=180)
    arguments = parser.parse_args()
    if arguments.mode == "snapshot":
        value = snapshot(arguments.config)
        print("CHECKPOINT_READY " + json.dumps({key: value[key] for key in ("archive", "archiveSha256", "generation")}), flush=True)
    elif arguments.mode == "bundle":
        print(json.dumps(bundle_backup(arguments.source, arguments.output)), flush=True)
    elif arguments.mode == "restore":
        print(json.dumps(restore_bundle(arguments.archive)), flush=True)
    elif arguments.mode == "ack":
        print("CHECKPOINT_ACK " + json.dumps(acknowledge(arguments.directory, arguments.generation, arguments.index_sha256)), flush=True)
    else:
        sync(arguments.remote_config, arguments.destination, arguments.interval)
