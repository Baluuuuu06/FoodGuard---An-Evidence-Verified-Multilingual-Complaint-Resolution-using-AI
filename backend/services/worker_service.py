"""Persistent background job worker for asynchronous evidence extraction and AI investigation."""
import logging
import threading
import time
from typing import Any, Dict, Optional

from backend.agents.orchestrator import run_case_investigation
from backend.config import Config
from backend.models.database import get_connection, transaction, utc_now_iso
from backend.models.repositories import CaseRepository, NotificationRepository
from backend.services.workflow_orchestrator import WorkflowOrchestrator

logger = logging.getLogger(__name__)


class InvestigationWorker:
    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._active_job_id: Optional[int] = None
        self._started_at: Optional[str] = None

    def recover_interrupted_jobs(self) -> int:
        """On startup, requeue any jobs left in 'Running' state due to an unexpected crash/restart."""
        now = utc_now_iso()
        with transaction() as conn:
            cur = conn.execute(
                """
                UPDATE investigation_jobs
                SET status = 'Queued', current_stage = 'Recovered after restart',
                    retry_count = retry_count + 1, updated_at = ?
                WHERE status = 'Running' AND retry_count < max_retries
                """,
                (now,),
            )
            recovered = cur.rowcount
            conn.execute(
                """
                UPDATE investigation_jobs
                SET status = 'Failed', current_stage = 'Max retries exceeded on restart',
                    error_message = 'Job exceeded retry limit after application restart', updated_at = ?
                WHERE status = 'Running' AND retry_count >= max_retries
                """,
                (now,),
            )
            return recovered

    def start(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self.recover_interrupted_jobs()
            self._stop_event.clear()
            self._started_at = utc_now_iso()
            self._thread = threading.Thread(target=self._run_loop, name="foodguard-worker", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)

    def status(self) -> Dict[str, Any]:
        alive = bool(self._thread and self._thread.is_alive())
        with get_connection() as conn:
            counts = {
                r["status"]: r["cnt"]
                for r in conn.execute("SELECT status, COUNT(*) AS cnt FROM investigation_jobs GROUP BY status").fetchall()
            }
        return {
            "running": alive,
            "started_at": self._started_at,
            "active_job_id": self._active_job_id,
            "queue_counts": counts,
        }

    def _claim_next_job(self) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        with transaction() as conn:
            row = conn.execute(
                "SELECT * FROM investigation_jobs WHERE status = 'Queued' ORDER BY id ASC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            conn.execute(
                """
                UPDATE investigation_jobs
                SET status = 'Running', current_stage = 'Starting', progress_pct = 2,
                    started_at = COALESCE(NULLIF(started_at, ''), ?), updated_at = ?
                WHERE id = ?
                """,
                (now, now, row["id"]),
            )
            return dict(row)

    def _update_progress(self, job_id: int, stage: str, pct: int) -> None:
        with transaction() as conn:
            conn.execute(
                "UPDATE investigation_jobs SET current_stage = ?, progress_pct = ?, updated_at = ? WHERE id = ?",
                (stage, pct, utc_now_iso(), job_id),
            )

    def _is_cancelled(self, job_id: int) -> bool:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT cancel_requested FROM investigation_jobs WHERE id = ?", (job_id,)
            ).fetchone()
            return bool(row and row["cancel_requested"])

    def _process_job(self, job: Dict[str, Any]) -> None:
        job_id = int(job["id"])
        case_id = int(job["case_id"])
        self._active_job_id = job_id
        try:
            CaseRepository.update_status(
                case_id, "AI Investigation", changed_by="system:worker", remarks=f"Job #{job_id} started"
            )
            run_case_investigation(
                case_id,
                job_id=job_id,
                progress_cb=lambda st, pct: self._update_progress(job_id, st, pct),
                is_cancelled_cb=lambda: self._is_cancelled(job_id),
            )
            with transaction() as conn:
                conn.execute(
                    """
                    UPDATE investigation_jobs
                    SET status = 'Completed', current_stage = 'Autonomous Decision and Human Escalation Gateway',
                        progress_pct = 100, completed_at = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (utc_now_iso(), utc_now_iso(), job_id),
                )
        except InterruptedError as exc:
            with transaction() as conn:
                conn.execute(
                    """
                    UPDATE investigation_jobs
                    SET status = 'Cancelled', current_stage = 'Cancelled', error_message = ?,
                        completed_at = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (str(exc), utc_now_iso(), utc_now_iso(), job_id),
                )
        except Exception as exc:
            logger.exception("Investigation job #%s failed for case #%s", job_id, case_id)
            with transaction() as conn:
                conn.execute(
                    """
                    UPDATE investigation_jobs
                    SET status = 'Failed', current_stage = 'Failed', error_message = ?,
                        completed_at = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (str(exc)[:500], utc_now_iso(), utc_now_iso(), job_id),
                )
            WorkflowOrchestrator.handle_investigation_failed(case_id, job_id, str(exc))
        finally:
            self._active_job_id = None

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                job = self._claim_next_job()
                if job:
                    self._process_job(job)
                else:
                    self._stop_event.wait(Config.WORKER_POLL_SECONDS)
            except Exception:
                logger.exception("Worker loop error")
                self._stop_event.wait(2.0)


worker_instance = InvestigationWorker()
