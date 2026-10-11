"""Job management for long-running tasks."""

import os
import sys
import uuid
import json
import subprocess
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum
from loguru import logger

class JobStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class JobManager:
    """Manages asynchronous job execution."""

    #: Default wall-clock limit for one background job (seconds); 0 disables it.
    DEFAULT_TIMEOUT = 3600

    def __init__(self, jobs_dir: Path = None, timeout: int = None):
        root = Path(__file__).parent.parent.parent
        # MCP_JOBS_DIR is documented in README/INSTALLATION; honour it here.
        env_jobs_dir = os.environ.get("MCP_JOBS_DIR")
        self.jobs_dir = jobs_dir or (Path(env_jobs_dir) if env_jobs_dir else root / "jobs")
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        # MXFOLD2_JOB_TIMEOUT overrides the default; 0 or negative disables it.
        if timeout is None:
            env_timeout = os.environ.get("MXFOLD2_JOB_TIMEOUT")
            try:
                timeout = int(env_timeout) if env_timeout is not None else self.DEFAULT_TIMEOUT
            except ValueError:
                logger.warning(f"MCP: ignoring invalid MXFOLD2_JOB_TIMEOUT={env_timeout!r}")
                timeout = self.DEFAULT_TIMEOUT
        self.timeout = timeout
        self._running_jobs: Dict[str, subprocess.Popen] = {}
        # Serialises read-modify-write of job metadata (worker terminal state vs
        # cancel_job); without it the two could interleave and lose a cancel.
        self._meta_lock = threading.RLock()

    def _resolve_interpreter(self) -> str:
        """Pick the Python interpreter used to run job scripts.

        The bundled scripts import ``mxfold2``/``torch``, which live in the
        legacy ``env_py37`` environment, not in the MCP server environment.
        Resolution order:
          1. ``MXFOLD2_PYTHON`` override;
          2. ``<project root>/env_py37/bin/python3`` if it exists;
          3. ``sys.executable`` (last resort).
        """
        override = os.environ.get("MXFOLD2_PYTHON")
        if override:
            return override
        candidate = Path(__file__).parent.parent.parent / "env_py37" / "bin" / "python3"
        if candidate.exists():
            return str(candidate)
        return sys.executable

    def submit_job(
        self,
        script_path: str,
        args: Dict[str, Any],
        job_name: str = None
    ) -> Dict[str, Any]:
        """Submit a new job for background execution.

        Args:
            script_path: Path to the script to run
            args: Arguments to pass to the script
            job_name: Optional name for the job

        Returns:
            Dict with job_id and status
        """
        job_id = str(uuid.uuid4())[:8]
        job_dir = self.jobs_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)

        # Save job metadata
        metadata = {
            "job_id": job_id,
            "job_name": job_name or f"job_{job_id}",
            "script": script_path,
            "args": args,
            "status": JobStatus.PENDING.value,
            "submitted_at": datetime.now().isoformat(),
            "started_at": None,
            "completed_at": None,
            "error": None
        }

        self._save_metadata(job_id, metadata)

        # Start job in background
        self._start_job(job_id, script_path, args, job_dir)

        return {
            "status": "submitted",
            "job_id": job_id,
            "message": f"Job submitted. Use get_job_status('{job_id}') to check progress."
        }

    def _start_job(self, job_id: str, script_path: str, args: Dict, job_dir: Path):
        """Start job execution in background thread."""
        def run_job():
            metadata = self._load_metadata(job_id)
            metadata["status"] = JobStatus.RUNNING.value
            metadata["started_at"] = datetime.now().isoformat()
            self._save_metadata(job_id, metadata)

            try:
                # Build command (scripts need the legacy env that has mxfold2)
                cmd = [self._resolve_interpreter(), script_path]
                result_path = None
                for key, value in args.items():
                    if value is None:
                        continue
                    if isinstance(value, bool):
                        # store_true style flags take no value
                        if value:
                            cmd.append(f"--{key}")
                    else:
                        cmd.extend([f"--{key}", str(value)])
                        if key == "output":
                            result_path = str(value)

                # Only add our own --output when the caller did not ask for one;
                # appending a second --output silently overrode the caller's path.
                if result_path is None:
                    result_path = str(job_dir / "output.json")
                    cmd.extend(["--output", result_path])
                metadata["result_path"] = result_path

                # Run script
                log_file = job_dir / "job.log"
                limit = self.timeout if self.timeout and self.timeout > 0 else None
                timed_out = False
                with open(log_file, 'w') as log:
                    process = subprocess.Popen(
                        cmd,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        cwd=str(Path(script_path).parent.parent)
                    )
                    self._running_jobs[job_id] = process
                    try:
                        process.wait(timeout=limit)
                    except subprocess.TimeoutExpired:
                        timed_out = True
                        process.kill()
                        process.wait()
                        log.write(f"\n[manager] job exceeded MXFOLD2_JOB_TIMEOUT ({self.timeout}s) and was killed\n")
                        log.flush()

                # Update status - but never clobber a cancellation that landed
                # while the process was being killed (BUG-AU: previously the
                # worker overwrote CANCELLED with FAILED, 25/25 in a stress run).
                with self._meta_lock:
                    latest = self._load_metadata(job_id) or {}
                if latest.get("status") == JobStatus.CANCELLED.value:
                    metadata["status"] = JobStatus.CANCELLED.value
                    metadata["error"] = None
                elif timed_out:
                    metadata["status"] = JobStatus.FAILED.value
                    metadata["error"] = f"Job timed out after {self.timeout}s"
                elif process.returncode == 0:
                    metadata["status"] = JobStatus.COMPLETED.value
                else:
                    metadata["status"] = JobStatus.FAILED.value
                    metadata["error"] = f"Process exited with code {process.returncode}"

            except Exception as e:
                metadata["status"] = JobStatus.FAILED.value
                metadata["error"] = str(e)
                logger.error(f"Job {job_id} failed: {e}")

            finally:
                metadata["completed_at"] = datetime.now().isoformat()
                with self._meta_lock:
                    latest = self._load_metadata(job_id) or {}
                    if latest.get("status") == JobStatus.CANCELLED.value:
                        metadata["status"] = JobStatus.CANCELLED.value
                        metadata["error"] = None
                    self._save_metadata(job_id, metadata)
                self._running_jobs.pop(job_id, None)

        thread = threading.Thread(target=run_job, daemon=True)
        thread.start()

    def get_job_status(self, job_id: str) -> Dict[str, Any]:
        """Get status of a submitted job."""
        metadata = self._load_metadata(job_id)
        if not metadata:
            return {"status": "error", "error": f"Job {job_id} not found"}

        result = {
            "job_id": job_id,
            "job_name": metadata.get("job_name"),
            "status": metadata["status"],
            "submitted_at": metadata.get("submitted_at"),
            "started_at": metadata.get("started_at"),
            "completed_at": metadata.get("completed_at")
        }

        if metadata["status"] == JobStatus.FAILED.value:
            result["error"] = metadata.get("error")

        return result

    def get_job_result(self, job_id: str) -> Dict[str, Any]:
        """Get results of a completed job."""
        metadata = self._load_metadata(job_id)
        if not metadata:
            return {"status": "error", "error": f"Job {job_id} not found"}

        if metadata["status"] != JobStatus.COMPLETED.value:
            return {
                "status": "error",
                "error": f"Job not completed. Current status: {metadata['status']}"
            }

        # Prefer the caller-requested result path recorded at submit time.
        job_dir = self.jobs_dir / job_id
        recorded = metadata.get("result_path")
        candidates = []
        if recorded:
            candidates.append(Path(recorded))
        candidates.append(job_dir / "output.json")

        for output_file in candidates:
            if not output_file.exists():
                continue
            if output_file.suffix == ".json":
                with open(output_file) as f:
                    return {"status": "success", "result": json.load(f),
                            "output_file": str(output_file)}
            return {"status": "success", "output_file": str(output_file),
                    "message": "job produced a non-JSON artifact; read it from output_file"}
        return {"status": "error", "error": "Output file not found"}

    def get_job_log(self, job_id: str, tail: int = 50) -> Dict[str, Any]:
        """Get log output from a job."""
        job_dir = self.jobs_dir / job_id
        log_file = job_dir / "job.log"

        if not log_file.exists():
            # A just-submitted job may not have produced a log yet; distinguish
            # "known job, no output yet" from "unknown job".
            if self._load_metadata(job_id) is not None:
                return {"status": "success", "job_id": job_id, "log_lines": [], "total_lines": 0}
            return {"status": "error", "error": f"Log not found for job {job_id}"}

        with open(log_file) as f:
            lines = f.readlines()

        return {
            "status": "success",
            "job_id": job_id,
            "log_lines": lines[-tail:] if tail > 0 else lines,
            "total_lines": len(lines)
        }

    def cancel_job(self, job_id: str) -> Dict[str, Any]:
        """Cancel a running job (durably - the worker must not overwrite it)."""
        with self._meta_lock:
            if job_id not in self._running_jobs:
                return {"status": "error", "error": f"Job {job_id} not running"}
            self._running_jobs[job_id].terminate()
            metadata = self._load_metadata(job_id) or {"job_id": job_id}
            metadata["status"] = JobStatus.CANCELLED.value
            metadata["completed_at"] = datetime.now().isoformat()
            self._save_metadata(job_id, metadata)
        return {"status": "success", "message": f"Job {job_id} cancelled"}

    def list_jobs(self, status: Optional[str] = None) -> Dict[str, Any]:
        """List all jobs, optionally filtered by status."""
        jobs = []
        for job_dir in self.jobs_dir.iterdir():
            if job_dir.is_dir():
                metadata = self._load_metadata(job_dir.name)
                if metadata:
                    if status is None or metadata["status"] == status:
                        jobs.append({
                            "job_id": metadata["job_id"],
                            "job_name": metadata.get("job_name"),
                            "status": metadata["status"],
                            "submitted_at": metadata.get("submitted_at")
                        })

        return {"status": "success", "jobs": jobs, "total": len(jobs)}

    def _save_metadata(self, job_id: str, metadata: Dict):
        """Save job metadata to disk atomically.

        A plain open(...,'w')+json.dump leaves a window where a concurrent
        reader sees a truncated file and raises JSONDecodeError. Write to a
        sibling temp file and os.replace() it (atomic on POSIX).
        """
        meta_file = self.jobs_dir / job_id / "metadata.json"
        meta_file.parent.mkdir(parents=True, exist_ok=True)
        # Unique per writer: cancel_job and the worker both write this file, and
        # a shared "<name>.tmp" made os.replace() fail with FileNotFoundError
        # when two writers raced (BUG-AV).
        tmp_file = meta_file.with_name(
            f"{meta_file.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        with open(tmp_file, 'w') as f:
            json.dump(metadata, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_file, meta_file)

    def _load_metadata(self, job_id: str) -> Optional[Dict]:
        """Load job metadata from disk."""
        meta_file = self.jobs_dir / job_id / "metadata.json"
        if meta_file.exists():
            with open(meta_file) as f:
                return json.load(f)
        return None

# Global job manager instance
job_manager = JobManager()