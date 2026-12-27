"""Event-driven autonomous workflow orchestrator managing complaint progression safely without manual admin bottlenecks."""
import json
from typing import Any, Dict, List, Optional

from backend.models.database import get_connection, transaction, utc_now_iso
from backend.models.repositories import (
    AuditRepository,
    CaseRepository,
    JobRepository,
    NotificationRepository,
    PolicyRepository,
    WorkflowEventRepository,
)


class WorkflowOrchestrator:
    """Coordinates idempotent workflow events, autonomous transitions, retry limits, and exception escalation."""

    @staticmethod
    def get_policy() -> Dict[str, Any]:
        return PolicyRepository.get_all()

    @staticmethod
    def handle_consumer_registered(uid: str, email: str, activated: bool, ip_address: str = "") -> Dict[str, Any]:
        WorkflowEventRepository.record(
            event_type="ConsumerRegistered",
            user_id=uid,
            actor=uid,
            idempotency_key=f"consumer_registered:{uid}",
            status="Processed",
            decision_code="AUTO_ACTIVATED" if activated else "PENDING_MANUAL_ACTIVATION",
            reason="Automatic account activation after validation." if activated else "Manual activation required by policy.",
            payload={"email": email, "auto_activated": activated},
        )
        if activated:
            NotificationRepository.notify(
                uid,
                "Welcome to FoodGuard AI — Account Activated",
                "Your consumer account has been automatically validated and activated. You may sign in immediately.",
                category="account",
            )
            AuditRepository.record(
                "system:orchestrator", "system", "consumer_auto_activated", "user", uid, {"email": email}, ip_address
            )
        else:
            NotificationRepository.notify(
                uid,
                "Account registration received",
                "Your FoodGuard consumer account is pending administrator activation.",
                category="account",
            )
            AuditRepository.record(
                uid, "user", "consumer_registered", "user", uid, {"email": email}, ip_address
            )
        return {"activated": activated}

    @staticmethod
    def handle_complaint_submitted(
        case_id: int,
        owner: str,
        tracking_id: str,
        evidence_count: int = 0,
        start_worker_cb=None,
    ) -> Optional[Dict[str, Any]]:
        policy = PolicyRepository.get_all()
        WorkflowEventRepository.record(
            event_type="ComplaintSubmitted",
            case_id=case_id,
            user_id=owner,
            actor=owner,
            idempotency_key=f"complaint_submitted:{case_id}",
            status="Processed",
            decision_code="AUTO_INVESTIGATE" if (policy.get("automation_enabled") and policy.get("auto_queue_investigation")) else "MANUAL_QUEUE",
            payload={"tracking_id": tracking_id, "evidence_count": evidence_count},
        )

        if not policy.get("automation_enabled", True) or not policy.get("auto_queue_investigation", True):
            return None

        if start_worker_cb:
            start_worker_cb()

        job_id, created = JobRepository.enqueue_investigation(
            case_id, triggered_by="system:orchestrator", trigger_source="auto:submit"
        )
        if created:
            WorkflowEventRepository.record(
                event_type="InvestigationQueued",
                case_id=case_id,
                user_id=owner,
                actor="system:orchestrator",
                idempotency_key=f"inv_queued:{case_id}:{job_id}",
                status="Processed",
                decision_code="AUTO_QUEUED",
                reason="Investigation automatically queued upon complaint submission.",
                payload={"job_id": job_id, "trigger_source": "auto:submit"},
            )
            CaseRepository.update_status(
                case_id,
                "Evidence Processing",
                changed_by="system:orchestrator",
                remarks=f"Automated investigation job #{job_id} started upon complaint submission.",
            )
            with transaction() as conn:
                conn.execute("UPDATE cases SET automated_flow = 1, updated_at = ? WHERE id = ?", (utc_now_iso(), case_id))
            NotificationRepository.notify(
                owner,
                f"Investigation started for {tracking_id}",
                "Your complaint has been received and automated verification & 11-stage investigation has begun.",
                category="investigation",
                case_id=case_id,
            )
            AuditRepository.record(
                "system:orchestrator",
                "system",
                "auto_investigation_queued",
                "case",
                str(case_id),
                {"job_id": job_id, "trigger": "ComplaintSubmitted"},
            )
        return JobRepository.get_job(job_id)

    @staticmethod
    def handle_evidence_uploaded(
        case_id: int,
        actor: str,
        actor_role: str,
        saved_items: List[Dict[str, Any]],
        skipped_duplicates: List[Dict[str, Any]],
        auto_extract: bool = True,
        start_worker_cb=None,
    ) -> Optional[Dict[str, Any]]:
        case = CaseRepository.get_by_id(case_id)
        if not case:
            return None

        WorkflowEventRepository.record(
            event_type="EvidenceUploaded",
            case_id=case_id,
            user_id=case["owner"],
            actor=actor,
            status="Processed" if saved_items else "Skipped",
            decision_code="NEW_EVIDENCE" if saved_items else "DUPLICATE_ONLY",
            reason=f"{len(saved_items)} new file(s) uploaded, {len(skipped_duplicates)} duplicate(s) skipped.",
            payload={"saved": [s.get("name") for s in saved_items], "skipped": [d.get("name") for d in skipped_duplicates]},
        )

        # Do not trigger redundant investigations when only duplicates were skipped
        if not saved_items:
            return None

        policy = PolicyRepository.get_all()
        if actor_role == "user" and case["status"] in {"Needs More Evidence", "Human Review", "Resolution Proposed", "Under Review", "Reopened"}:
            next_st = "Under Review" if auto_extract else "Evidence Processing"
            CaseRepository.update_status(
                case_id,
                next_st,
                changed_by=actor,
                remarks=f"Consumer uploaded {len(saved_items)} additional evidence file(s).",
            )

        if not (policy.get("automation_enabled", True) and policy.get("auto_reinvestigate_on_upload", True)):
            NotificationRepository.notify(
                case["owner"],
                f"Additional evidence received for {case['tracking_id']}",
                f"{len(saved_items)} file(s) uploaded and queued for administrator review.",
                category="evidence",
                case_id=case_id,
            )
            return None

        reinv_cnt = int(case.get("auto_reinvestigations_count") or 0)
        max_reinv = int(policy.get("max_auto_reinvestigations", 2))
        if reinv_cnt >= max_reinv:
            esc_msg = (
                f"Automatic reinvestigation limit reached ({reinv_cnt}/{max_reinv}); "
                "escalated for administrator review of newly uploaded evidence."
            )
            WorkflowOrchestrator._apply_escalation(case, esc_msg, [esc_msg], actor="system:orchestrator")
            return None

        if start_worker_cb:
            start_worker_cb()

        job_id, created = JobRepository.enqueue_investigation(
            case_id, triggered_by="system:orchestrator", trigger_source="auto:evidence_upload"
        )
        if created:
            with transaction() as conn:
                conn.execute(
                    "UPDATE cases SET auto_reinvestigations_count = COALESCE(auto_reinvestigations_count, 0) + 1, updated_at = ? WHERE id = ?",
                    (utc_now_iso(), case_id),
                )
            WorkflowEventRepository.record(
                event_type="InvestigationQueued",
                case_id=case_id,
                user_id=case["owner"],
                actor="system:orchestrator",
                idempotency_key=f"inv_requeued_upload:{case_id}:{job_id}",
                status="Processed",
                decision_code="AUTO_REINVESTIGATION",
                reason="Fresh investigation queued automatically after consumer uploaded new evidence.",
                payload={"job_id": job_id, "trigger_source": "auto:evidence_upload"},
            )
            CaseRepository.update_status(
                case_id,
                "Evidence Processing",
                changed_by="system:orchestrator",
                remarks=f"Automated reinvestigation job #{job_id} started after additional evidence upload.",
            )
            NotificationRepository.notify(
                case["owner"],
                f"Re-investigation started for {case['tracking_id']}",
                f"Your {len(saved_items)} new evidence file(s) were received and a fresh verification is running automatically.",
                category="investigation",
                case_id=case_id,
            )
        return JobRepository.get_job(job_id)

    @staticmethod
    def _apply_escalation(
        case: Dict[str, Any],
        reason: str,
        escalation_reasons: List[str],
        actor: str = "system:orchestrator",
        target_status: str = "Escalated",
    ) -> None:
        cid = int(case["id"])
        now = utc_now_iso()
        with transaction() as conn:
            conn.execute(
                """
                UPDATE cases
                SET auto_decision_code = 'ESCALATE_HUMAN_REVIEW',
                    auto_decision_reason = ?,
                    auto_decision_at = ?,
                    escalation_reasons_json = ?,
                    human_intervention_required = 1,
                    updated_at = ?
                WHERE id = ?
                """,
                (reason, now, json.dumps(escalation_reasons, ensure_ascii=False), now, cid),
            )
            conn.execute(
                """
                INSERT INTO case_escalations (case_id, reason, priority, responsible_reviewer, deadline, follow_up_status, escalated_by, created_at, updated_at)
                VALUES (?, ?, 'High', 'admin', '', 'Open', ?, ?, ?)
                """,
                (cid, reason[:600], actor, now, now),
            )
            admin_rows = conn.execute("SELECT id FROM users WHERE role = 'admin' AND status = 'Active'").fetchall()

        CaseRepository.update_status(cid, target_status, changed_by=actor, remarks=reason[:300])
        WorkflowEventRepository.record(
            event_type="HumanReviewRequired",
            case_id=cid,
            user_id=case["owner"],
            actor=actor,
            status="Escalated",
            decision_code="ESCALATE_HUMAN_REVIEW",
            reason=reason,
            payload={"escalation_reasons": escalation_reasons, "target_status": target_status},
        )
        for adm in admin_rows:
            NotificationRepository.notify(
                adm["id"],
                f"Human Review Required: {case.get('tracking_id')}",
                reason,
                category="escalation",
                case_id=cid,
            )
        NotificationRepository.notify(
            case["owner"],
            f"Priority review for {case.get('tracking_id')}",
            "Your complaint has been routed to an administrator for priority human verification.",
            category="status",
            case_id=cid,
        )

    @staticmethod
    def handle_investigation_completed(
        case_id: int,
        job_id: Optional[int],
        investigation_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Persist autonomous gateway decision, emit workflow events, and execute routine route or escalate."""
        case = CaseRepository.get_by_id(case_id)
        if not case:
            return {}

        policy_decision = investigation_result.get("policy_decision") or {}
        sufficiency = investigation_result.get("sufficiency") or {}
        risk_result = investigation_result.get("risk") or {}
        route = policy_decision.get("route") or "HUMAN_REVIEW_REQUIRED"
        target_status = policy_decision.get("target_status") or "Human Review"
        reason = policy_decision.get("reason") or "Automated investigation complete."
        now = utc_now_iso()

        # Check whether this is a reinvestigation
        with get_connection() as conn:
            completed_jobs = int(
                conn.execute(
                    "SELECT COUNT(*) AS c FROM investigation_jobs WHERE case_id = ? AND status = 'Completed'", (case_id,)
                ).fetchone()["c"]
            )
            admin_rows = conn.execute("SELECT id FROM users WHERE role = 'admin' AND status = 'Active'").fetchall()

        inv_event_type = "ReinvestigationCompleted" if completed_jobs >= 1 and (case.get("auto_reinvestigations_count") or 0) > 0 else "InvestigationCompleted"
        WorkflowEventRepository.record(
            event_type=inv_event_type,
            case_id=case_id,
            user_id=case["owner"],
            actor="system:ai_orchestrator",
            idempotency_key=f"inv_done:{case_id}:{job_id}" if job_id else None,
            status="Processed",
            decision_code=route,
            reason=reason,
            payload={"risk_level": risk_result.get("risk_level"), "risk_score": risk_result.get("score"), "sufficient": sufficiency.get("sufficient")},
        )

        # Save sufficiency & gateway metadata onto cases
        with transaction() as conn:
            conn.execute(
                """
                UPDATE cases
                SET auto_decision_code = ?,
                    auto_decision_reason = ?,
                    auto_decision_at = ?,
                    escalation_reasons_json = ?,
                    evidence_sufficiency_json = ?,
                    recommended_refund_amount = ?,
                    recommended_refund_policy = ?,
                    human_intervention_required = ?,
                    automated_flow = 1,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    route,
                    reason,
                    now,
                    json.dumps(policy_decision.get("escalation_reasons") or [], ensure_ascii=False),
                    json.dumps(sufficiency, ensure_ascii=False),
                    policy_decision.get("recommended_refund_amount") or "",
                    policy_decision.get("refund_policy_note") or "",
                    1 if policy_decision.get("human_intervention_required") else 0,
                    now,
                    case_id,
                ),
            )

        # Route A: Additional Evidence Required
        if route == "REQUEST_ADDITIONAL_EVIDENCE":
            with transaction() as conn:
                conn.execute(
                    """
                    UPDATE cases
                    SET auto_evidence_requests_count = COALESCE(auto_evidence_requests_count, 0) + 1,
                        resolution_decision = 'Request Additional Evidence',
                        reviewer_id = 'system:decision_engine',
                        reviewer_notes = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (reason, now, case_id),
                )
                conn.execute(
                    """
                    INSERT INTO resolutions (case_id, decision, reviewer_id, reason, refund_recommended, replacement_recommended, created_at)
                    VALUES (?, 'Request Additional Evidence', 'system:decision_engine', ?, 0, 0, ?)
                    """,
                    (case_id, reason, now),
                )
            CaseRepository.update_status(case_id, "Needs More Evidence", changed_by="system:decision_engine", remarks=reason[:300])
            WorkflowEventRepository.record(
                event_type="AdditionalEvidenceRequired",
                case_id=case_id,
                user_id=case["owner"],
                actor="system:decision_engine",
                idempotency_key=f"ev_req:{case_id}:{job_id}" if job_id else None,
                status="Processed",
                decision_code=route,
                reason=reason,
                payload={"missing_codes": policy_decision.get("missing_codes") or []},
            )
            NotificationRepository.notify(
                case["owner"],
                f"Additional evidence needed for {case.get('tracking_id')}",
                reason,
                category="evidence",
                case_id=case_id,
            )
            AuditRepository.record("system:decision_engine", "system", "auto_request_evidence", "case", str(case_id), {"job_id": job_id})

        # Route B: Automatic Routine Resolution Proposal
        elif route in {"RECOMMEND_REFUND_REVIEW", "RECOMMEND_REPLACEMENT_REVIEW", "PROVIDE_FOOD_SAFETY_GUIDANCE"}:
            dec_label = policy_decision.get("decision_label") or "Recommend Refund Review"
            ref_flag = 1 if policy_decision.get("refund_recommended") else 0
            rep_flag = 1 if policy_decision.get("replacement_recommended") else 0
            with transaction() as conn:
                conn.execute(
                    """
                    UPDATE cases
                    SET resolution_decision = ?,
                        reviewer_id = 'system:decision_engine',
                        reviewer_notes = ?,
                        consumer_resolution_status = '',
                        consumer_resolution_notes = '',
                        consumer_resolution_at = '',
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (dec_label, reason, now, case_id),
                )
                conn.execute(
                    """
                    INSERT INTO resolutions (case_id, decision, reviewer_id, reason, refund_recommended, replacement_recommended, created_at)
                    VALUES (?, ?, 'system:decision_engine', ?, ?, ?, ?)
                    """,
                    (case_id, dec_label, reason, ref_flag, rep_flag, now),
                )
            CaseRepository.update_status(
                case_id,
                "Resolution Proposed",
                changed_by="system:decision_engine",
                remarks=f"Automated decision: {dec_label}. {reason[:220]}",
            )
            WorkflowEventRepository.record(
                event_type="ResolutionProposed",
                case_id=case_id,
                user_id=case["owner"],
                actor="system:decision_engine",
                idempotency_key=f"res_prop:{case_id}:{job_id}" if job_id else None,
                status="Processed",
                decision_code=route,
                reason=reason,
                payload={"decision": dec_label, "refund_amount": policy_decision.get("recommended_refund_amount")},
            )
            NotificationRepository.notify(
                case["owner"],
                f"Resolution proposed for {case.get('tracking_id')}: {dec_label}",
                f"{reason} Please review and respond in Track Complaint.",
                category="resolution",
                case_id=case_id,
            )
            AuditRepository.record("system:decision_engine", "system", "auto_resolution_proposed", "case", str(case_id), {"decision": dec_label, "job_id": job_id})

        # Route C: Exception / Human Review Escalation
        else:
            esc_reasons = policy_decision.get("escalation_reasons") or [reason]
            if target_status == "Escalated":
                WorkflowOrchestrator._apply_escalation(case, reason, esc_reasons, actor="system:decision_engine", target_status="Escalated")
            else:
                CaseRepository.update_status(
                    case_id,
                    "Human Review",
                    changed_by="system:decision_engine",
                    remarks=f"11-stage investigation completed (Risk: {risk_result.get('risk_level')}); routed to Human Review.",
                )
                WorkflowEventRepository.record(
                    event_type="HumanReviewRequired",
                    case_id=case_id,
                    user_id=case["owner"],
                    actor="system:decision_engine",
                    idempotency_key=f"hr_req:{case_id}:{job_id}" if job_id else None,
                    status="Escalated",
                    decision_code=route,
                    reason=reason,
                    payload={"escalation_reasons": esc_reasons},
                )
                for adm in admin_rows:
                    NotificationRepository.notify(
                        adm["id"],
                        f"Human Review Required: {case.get('tracking_id')}",
                        reason,
                        category="escalation",
                        case_id=case_id,
                    )
                NotificationRepository.notify(
                    case["owner"],
                    f"Investigation completed for {case.get('tracking_id')}",
                    f"Automated evidence analysis finished (Risk: {risk_result.get('risk_level')}). Your case is now awaiting Human Review.",
                    category="investigation",
                    case_id=case_id,
                )

        return policy_decision

    @staticmethod
    def handle_investigation_failed(case_id: int, job_id: int, error_message: str) -> None:
        case = CaseRepository.get_by_id(case_id)
        if not case:
            return
        policy = PolicyRepository.get_all()
        with get_connection() as conn:
            failed_cnt = int(
                conn.execute(
                    "SELECT COUNT(*) AS c FROM investigation_jobs WHERE case_id = ? AND status = 'Failed'", (case_id,)
                ).fetchone()["c"]
            )
        if failed_cnt >= int(policy.get("escalate_on_failed_jobs", 2)):
            WorkflowOrchestrator._apply_escalation(
                case,
                f"Repeated investigation failures ({failed_cnt}): {error_message[:200]}",
                [f"Investigation job #{job_id} failed ({failed_cnt} failures total)."],
                actor="system:worker",
                target_status="Escalated",
            )
        else:
            CaseRepository.update_status(
                case_id, "Investigation Failed", changed_by="system:worker", remarks=error_message[:200]
            )
            WorkflowEventRepository.record(
                event_type="HumanReviewRequired",
                case_id=case_id,
                user_id=case["owner"],
                actor="system:worker",
                status="Failed",
                decision_code="INVESTIGATION_FAILED",
                reason=error_message[:300],
            )
            NotificationRepository.notify(
                case["owner"],
                f"Investigation issue on {case.get('tracking_id') or f'Case #{case_id}'}",
                "Automated investigation encountered an error. An administrator can retry or review manually.",
                category="warning",
                case_id=case_id,
            )

    @staticmethod
    def handle_consumer_resolution_response(
        case_id: int,
        action: str,
        notes: str,
        actor: str,
        ip_address: str = "",
        start_worker_cb=None,
    ) -> Dict[str, Any]:
        case = CaseRepository.get_by_id(case_id)
        if not case:
            raise ValueError("Complaint not found.")
        policy = PolicyRepository.get_all()
        now = utc_now_iso()

        if action == "Accept Resolution":
            can_auto_close = (
                bool(policy.get("automation_enabled", True))
                and bool(policy.get("auto_close_on_accept", True))
                and not bool(case.get("human_intervention_required"))
                and case.get("risk") not in {"High", "Critical"}
            )
            with transaction() as conn:
                conn.execute(
                    """
                    UPDATE cases
                    SET consumer_resolution_status = 'Accepted',
                        consumer_resolution_notes = ?,
                        consumer_resolution_at = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (notes, now, now, case_id),
                )
                admin_rows = conn.execute("SELECT id FROM users WHERE role = 'admin' AND status = 'Active'").fetchall()

            WorkflowEventRepository.record(
                event_type="ResolutionAccepted",
                case_id=case_id,
                user_id=case["owner"],
                actor=actor,
                status="Processed",
                decision_code="ACCEPTED",
                reason=notes or "Consumer accepted proposed resolution.",
            )

            if can_auto_close:
                closure_reason = (
                    "Consumer accepted the proposed resolution and all eligibility conditions were satisfied. "
                    "Internal complaint review automatically closed (advisory decision only; does not confirm seller payment)."
                )
                with transaction() as conn:
                    conn.execute(
                        """
                        UPDATE cases
                        SET auto_decision_code = 'INTERNAL_REVIEW_CLOSED',
                            auto_decision_reason = ?,
                            auto_decision_at = ?,
                            resolution_decision = 'Close Complaint (Auto)',
                            reviewer_id = COALESCE(NULLIF(reviewer_id, ''), 'system:decision_engine'),
                            reviewer_notes = ?,
                            updated_at = ?
                        WHERE id = ?
                        """,
                        (closure_reason, now, closure_reason, now, case_id),
                    )
                    conn.execute(
                        """
                        INSERT INTO resolutions (case_id, decision, reviewer_id, reason, refund_recommended, replacement_recommended, created_at)
                        VALUES (?, 'Close Complaint', 'system:decision_engine', ?, ?, ?, ?)
                        """,
                        (
                            case_id,
                            closure_reason,
                            1 if "refund" in (case.get("resolution_decision") or "").lower() else 0,
                            1 if "replacement" in (case.get("resolution_decision") or "").lower() else 0,
                            now,
                        ),
                    )
                CaseRepository.update_status(
                    case_id, "Resolved", changed_by="system:decision_engine", remarks=closure_reason
                )
                WorkflowEventRepository.record(
                    event_type="ComplaintReviewClosed",
                    case_id=case_id,
                    user_id=case["owner"],
                    actor="system:decision_engine",
                    status="Processed",
                    decision_code="INTERNAL_REVIEW_CLOSED",
                    reason=closure_reason,
                )
                NotificationRepository.notify(
                    case["owner"],
                    f"Complaint review closed for {case.get('tracking_id')}",
                    "Your internal complaint review is now complete and your PDF resolution report is ready to download.",
                    category="resolution",
                    case_id=case_id,
                )
                AuditRepository.record(
                    "system:decision_engine", "system", "auto_complaint_review_closed", "case", str(case_id),
                    {"consumer_notes": notes}, ip_address,
                )
                return {
                    "message": "Resolution accepted. Internal complaint review automatically closed.",
                    "consumer_resolution_status": "Accepted",
                    "case_status": "Resolved",
                    "auto_closed": True,
                }

            # Manual closure required by policy/risk
            remark = f"Consumer accepted proposed resolution; awaiting final administrator closure. {notes}".strip()
            CaseRepository.update_status(case_id, case["status"], changed_by=actor, remarks=remark)
            for adm in admin_rows:
                NotificationRepository.notify(
                    adm["id"],
                    f"Consumer accepted resolution on {case.get('tracking_id')}",
                    remark,
                    category="resolution",
                    case_id=case_id,
                )
            AuditRepository.record(actor, "user", "consumer_resolution_response", "case", str(case_id), {"action": action, "status": "Accepted"}, ip_address)
            return {
                "message": "Response recorded: Accepted.",
                "consumer_resolution_status": "Accepted",
                "case_status": case["status"],
                "auto_closed": False,
            }

        if action == "Reject Resolution":
            escalate = bool(policy.get("escalate_on_rejected_resolution", True))
            next_status = "Human Review" if escalate else "Under Review"
            with transaction() as conn:
                conn.execute(
                    """
                    UPDATE cases
                    SET consumer_resolution_status = 'Rejected',
                        consumer_resolution_notes = ?,
                        consumer_resolution_at = ?,
                        human_intervention_required = 1,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (notes, now, now, case_id),
                )
                admin_rows = conn.execute("SELECT id FROM users WHERE role = 'admin' AND status = 'Active'").fetchall()

            remark = f"Consumer rejected proposed resolution and triggered human review. Reason: {notes}".strip()
            CaseRepository.update_status(case_id, next_status, changed_by=actor, remarks=remark)
            WorkflowEventRepository.record(
                event_type="ResolutionRejected",
                case_id=case_id,
                user_id=case["owner"],
                actor=actor,
                status="Escalated",
                decision_code="RESOLUTION_REJECTED",
                reason=notes,
            )
            WorkflowEventRepository.record(
                event_type="HumanReviewRequired",
                case_id=case_id,
                user_id=case["owner"],
                actor="system:orchestrator",
                status="Escalated",
                decision_code="CONSUMER_DISPUTE",
                reason=remark,
            )
            for adm in admin_rows:
                NotificationRepository.notify(
                    adm["id"],
                    f"Resolution rejected on {case.get('tracking_id')}",
                    remark,
                    category="escalation",
                    case_id=case_id,
                )
            AuditRepository.record(actor, "user", "consumer_resolution_response", "case", str(case_id), {"action": action, "status": "Rejected"}, ip_address)
            return {
                "message": "Response recorded: Rejected. Escalated for human administrator review.",
                "consumer_resolution_status": "Rejected",
                "case_status": next_status,
            }

        if action == "Request Re-investigation":
            reinv_cnt = int(case.get("auto_reinvestigations_count") or 0)
            max_reinv = int(policy.get("max_auto_reinvestigations", 2))
            with transaction() as conn:
                conn.execute(
                    """
                    UPDATE cases
                    SET consumer_resolution_status = 'Reinvestigation Requested',
                        consumer_resolution_notes = ?,
                        consumer_resolution_at = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (notes, now, now, case_id),
                )
                admin_rows = conn.execute("SELECT id FROM users WHERE role = 'admin' AND status = 'Active'").fetchall()

            CaseRepository.update_status(
                case_id, "Reopened", changed_by=actor, remarks=f"Consumer requested re-investigation. {notes}".strip()
            )
            WorkflowEventRepository.record(
                event_type="ReinvestigationRequested",
                case_id=case_id,
                user_id=case["owner"],
                actor=actor,
                status="Processed",
                decision_code="REINVESTIGATION_REQUESTED",
                reason=notes,
            )

            if policy.get("automation_enabled", True) and reinv_cnt < max_reinv:
                if start_worker_cb:
                    start_worker_cb()
                job_id, created = JobRepository.enqueue_investigation(
                    case_id, triggered_by="system:orchestrator", trigger_source="auto:reinvestigation"
                )
                if created:
                    with transaction() as conn:
                        conn.execute(
                            "UPDATE cases SET auto_reinvestigations_count = COALESCE(auto_reinvestigations_count, 0) + 1, updated_at = ? WHERE id = ?",
                            (utc_now_iso(), case_id),
                        )
                    WorkflowEventRepository.record(
                        event_type="InvestigationQueued",
                        case_id=case_id,
                        user_id=case["owner"],
                        actor="system:orchestrator",
                        idempotency_key=f"inv_reopened:{case_id}:{job_id}",
                        status="Processed",
                        decision_code="AUTO_REINVESTIGATION",
                        reason=f"Re-investigation queued automatically (job #{job_id}).",
                    )
                    NotificationRepository.notify(
                        case["owner"],
                        f"Re-investigation queued for {case.get('tracking_id')}",
                        f"Fresh investigation job #{job_id} has been queued automatically.",
                        category="investigation",
                        case_id=case_id,
                    )
                AuditRepository.record(actor, "user", "consumer_resolution_response", "case", str(case_id), {"action": action, "job_id": job_id}, ip_address)
                return {
                    "message": "Re-investigation requested and automatically queued.",
                    "consumer_resolution_status": "Reinvestigation Requested",
                    "case_status": "Reopened",
                    "job_id": job_id,
                }

            # Reached cap or automation paused -> notify admin
            for adm in admin_rows:
                NotificationRepository.notify(
                    adm["id"],
                    f"Re-investigation requested on {case.get('tracking_id')}",
                    f"Consumer requested re-investigation ({reinv_cnt}/{max_reinv} auto runs): {notes}",
                    category="escalation",
                    case_id=case_id,
                )
            AuditRepository.record(actor, "user", "consumer_resolution_response", "case", str(case_id), {"action": action, "status": "Reinvestigation Requested"}, ip_address)
            return {
                "message": "Response recorded: Reinvestigation Requested.",
                "consumer_resolution_status": "Reinvestigation Requested",
                "case_status": "Reopened",
            }

        raise ValueError("Invalid resolution response action.")
