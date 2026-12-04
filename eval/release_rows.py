"""Each Failure Matrix and threat-model row's tests, scored from one run of the backend suite.

Run the suite once with a JUnit record, then this script on it:

    cd backend && FA_TEST_POSTGRES_URL=<admin url of a disposable PostgreSQL> \
        python -m pytest -q --junitxml=../eval/results/release_junit.xml
    python eval/release_rows.py eval/results/release_junit.xml

Every parametrized case of a named test counts. A test that was skipped (for example the
PostgreSQL ones without FA_TEST_POSTGRES_URL) is reported as skipped, never as passed. The tests are
named by what they check; which part of a row they do not reach is said in failure-matrix.md.
"""

import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter

ROWS: dict[str, list[str]] = {
    "FM-01": [
        "test_auth::test_me_needs_a_valid_bearer_token",
        "test_auth::test_logging_out_ends_only_that_session",
        "test_auth::test_sessions_expire",
        "test_auth::test_rejecting_signs_the_person_out",
        "test_privacy_isolation::test_a_pending_account_reaches_nothing_but_its_own_status",
    ],
    "FM-02": [
        "test_supervisor_view::test_through_mcp_another_supervisor_learns_nothing",
        "test_privacy_isolation::test_no_route_hands_one_persons_records_to_another",
        "test_privacy_isolation::test_the_records_are_untouched_and_the_owner_still_reaches_them",
        "test_privacy_isolation::test_routes_without_an_id_answer_with_the_callers_own_data",
    ],
    "FM-03": [
        "test_mcp::test_the_mcp_endpoint_refuses_a_missing_or_revoked_token",
        "test_mcp::test_a_token_of_an_unapproved_account_does_not_work",
        "test_mcp::test_a_token_is_shown_once_stored_as_a_hash_and_can_be_revoked",
        "test_mcp_oauth::test_an_access_token_expires_after_an_hour",
        "test_mcp_oauth::test_revoking_in_settings_ends_the_access_and_refresh_tokens",
        "test_mcp_oauth::test_refreshing_rotates_both_tokens",
    ],
    "FM-04": [
        "test_mcp::test_a_demoted_supervisor_loses_team_access_at_once",
        "test_mcp::test_members_and_hr_read_no_team",
        "test_mcp::test_hr_can_do_nothing_through_mcp",
    ],
    "FM-05": ["test_event_privacy::"],
    "FM-06": [
        "test_mcp_postgres::test_two_approvals_at_once_apply_a_team_event_once",
        "test_concurrent_writes_postgres::test_approving_one_change_at_once_tells_the_team_once",
        "test_concurrent_writes_postgres::test_approve_and_decline_at_once_leave_one_decision",
        "test_concurrent_writes_postgres::test_a_second_approval_waits_for_the_first_then_is_refused",
    ],
    "FM-07": [
        "test_google_connect::test_an_expired_google_sign_in_asks_to_connect_again",
        "test_google_connect::test_a_sync_refused_before_any_day_is_shown_as_failed",
        "test_google_connect::test_a_failed_exchange_connects_nothing",
        "test_calendar::test_after_a_health_sync_the_check_in_rule_only_if_it_succeeded",
    ],
    "FM-08": [
        "test_health_client::test_rate_limits_are_retried_honoring_retry_after",
        "test_health_client::test_persistent_timeouts_end_in_a_clear_error",
        "test_health_client::test_rejected_sign_in_asks_to_reconnect_without_retrying",
        "test_pull::test_a_failed_pull_is_recorded_with_its_reason",
    ],
    "FM-09": [
        "test_calendar::test_the_calendar_keeps_syncing_when_google_health_has_expired",
        "test_calendar::test_google_health_keeps_syncing_after_the_calendar_is_disconnected",
        "test_calendar::test_disconnecting_google_health_leaves_the_calendar",
        "test_calendar::test_calendar_rows_never_mix_with_health_rows",
    ],
    "FM-10": [
        "test_supervisor_view::test_the_calendar_state_is_said_and_missing_is_never_zero",
        "test_supervisor_view::test_an_observed_zero_is_reported_as_zero",
        "test_supervisor_view::test_an_observed_zero_week_is_no_change_not_a_fall",
    ],
    "FM-11": [
        "test_qa_failure_recovery::test_storage_failure_rolls_back_a_note_and_allows_a_safe_retry",
        "test_api::test_unavailable_data_returns_a_clear_error",
        "test_db::test_migrations_can_be_rolled_back",
    ],
    "FM-12": [
        "test_hr_invite_postgres::",
        "test_concurrent_writes_postgres::test_sending_one_alert_at_once_delivers_once_and_refuses_the_rest",
    ],
    "FM-13": [
        "test_qa_failure_recovery::test_due_checkin_recovers_with_a_new_worker_without_early_or_duplicate_send",
        "test_checkin::test_repeat_syncs_neither_restart_the_hour_nor_send_twice",
        "test_checkin::test_the_person_is_told_the_exact_time_one_hour_later",
        "test_concurrent_writes_postgres::test_the_timer_and_send_now_at_once_deliver_once",
        "test_concurrent_writes_postgres::test_the_timer_skips_an_alert_being_sent_now",
    ],
    "FM-14": [
        "test_checkin::test_the_person_can_stop_it_while_it_waits",
        "test_checkin::test_leaving_the_team_stops_it_too",
        "test_checkin::test_a_rule_change_pauses_whoever_agreed_to_the_old_one_until_they_agree_again",
        "test_checkin::test_an_alert_waiting_when_the_rule_changed_still_goes_out_unless_stopped",
        "test_concurrent_writes_postgres::test_send_and_stop_at_once_leave_one_outcome",
    ],
    "FM-15": [
        "test_checkin::test_a_former_hr_contact_loses_access_at_once_and_gets_no_reminder",
        "test_checkin::test_someone_demoted_during_the_hour_receives_nothing",
        "test_checkin::test_a_former_hr_contact_cannot_read_the_name_in_their_inbox",
        "test_hr_invite::test_the_current_hr_contact_stays_until_the_replacement_accepts",
        "test_hr_invite_postgres::test_an_old_link_accepted_during_a_replacement_does_not_take_the_role",
    ],
    "FM-16": [
        "test_qa_failure_recovery::test_mail_failure_preserves_checkin_state_without_blind_resend",
        "test_team_email::test_unreachable_resend_raises_a_mail_error",
        "test_team_email::test_resend_refusals_raise_a_printable_error_without_the_key",
        "test_hr_invite::test_when_email_fails_the_supervisor_is_told",
    ],
    "FM-17": [
        "test_team_alerts::test_the_daily_pass_runs_once_and_one_team_failing_stops_no_other",
        "test_team_monitoring::test_a_failed_run_is_told_apart_from_one_that_withheld_reports",
        "test_team_monitoring::test_a_crashed_run_is_recorded_by_type_and_every_report_is_missing",
        "test_team_monitoring::test_a_failed_team_stage_names_neither_the_team_nor_the_error_anywhere",
    ],
    "FM-18": [
        "test_team_reports::test_too_few_people_with_data_withhold_the_report",
        "test_team_stats::test_a_metric_is_reported_at_five_people_and_withheld_at_four_on_its_own",
        "test_team_briefing::test_fixed_brief_withholds_metric_with_only_four_contributors",
        "test_supervisor_view::test_a_same_day_joiner_cannot_lift_a_withheld_calendar_figure_over_the_minimum",
        "test_team_metric_explorer::",
    ],
    "FM-19": [
        "test_supervisor_view::test_a_week_asked_for_mixes_in_nothing_current",
        "test_supervisor_view::test_a_busy_week_is_a_clear_change_and_another_week_is_not_borrowed",
        "test_supervisor_view::test_a_week_without_a_report_says_so_and_substitutes_none",
    ],
    "FM-20": [
        "test_team_briefing::test_the_weekly_command_briefs_and_emails_without_model_credentials",
        "test_team_briefing::test_fixed_brief_keeps_five_evidenced_slots_without_model_calls",
        "test_agentops_metrics::",
    ],
    "FM-21": [
        "test_observability::test_an_unhandled_error_is_reported_without_personal_data",
        "test_observability::test_an_error_log_is_reported_as_its_template_only",
        "test_qa_failure_recovery::test_failing_telemetry_transport_does_not_break_the_api_response",
        "test_prometheus::test_requests_are_counted_by_pattern_and_nothing_names_anyone",
    ],
    "FM-23": ["test_personal_features::"],
    "FM-24": [
        "test_mcp::test_a_token_is_limited_to_a_number_of_calls_a_minute",
        "test_auth::test_repeated_failures_lock_the_email_for_a_while",
        "test_teams::test_wrong_codes_are_refused_and_guessing_is_slowed",
        "test_member_removal::test_requests_are_capped_so_addresses_cannot_be_tried_in_bulk",
    ],
}
# The threat model's rows, each through the Failure Matrix rows that test its control.
THREATS = {
    "TM-01": ["FM-01", "FM-03"],
    "TM-02": ["FM-02", "FM-04"],
    "TM-03": ["FM-18"],
    "TM-04": ["FM-15"],
    "TM-05": ["FM-06"],
    "TM-06": ["FM-05"],
    "TM-07": ["FM-03", "FM-15"],
    "TM-08": ["FM-14", "FM-15"],
    "TM-09": ["FM-07", "FM-08", "FM-09", "FM-10"],
    "TM-10": [],
    "TM-11": ["FM-24"],
    "TM-12": ["FM-21"],
    "TM-13": ["FM-23"],
    "TM-14": ["FM-19"],
}
EXTRA = {  # tests of a threat's control that no matrix row names
    "TM-04": [
        "test_checkin::test_delivery_and_reminder_email_never_reach_supervisor",
        "test_checkin::test_an_alert_a_supervisor_received_before_v4_is_no_longer_shown",
        "test_mcp::test_hr_can_do_nothing_through_mcp",
    ],
    "TM-05": ["test_decision_record::test_a_recorded_change_waits_for_the_app_and_tells_nobody"],
    "TM-07": [
        "test_mcp_oauth::test_a_sign_in_is_answered_once_and_expires",
        "test_google_connect::test_a_state_works_once_and_expires",
        "test_hr_invite::test_an_expired_invitation_does_not_work",
    ],
    "TM-09": [
        "test_db::test_sources_are_never_mixed",
        "test_db::test_unknown_sources_are_rejected",
    ],
    "TM-10": ["test_checkin::test_marks_and_every_step_are_logged"],
}


def outcomes(path: str) -> dict[str, str]:
    """`file::test[case]` -> passed, failed or skipped."""
    out = {}
    for case in ET.parse(path).getroot().iter("testcase"):
        module = case.get("classname", "").split(".")[-1]
        state = "passed"
        if case.find("failure") is not None or case.find("error") is not None:
            state = "failed"
        elif case.find("skipped") is not None:
            state = "skipped"
        out[f"{module}::{case.get('name')}"] = state
    return out


def score(selectors: list[str], run: dict[str, str]) -> dict:
    hit = Counter()
    missing = []
    for selector in selectors:
        found = [
            s
            for key, s in run.items()
            if key == selector
            or key.startswith(selector + "[")
            or (selector.endswith("::") and key.startswith(selector))
        ]
        if not found:
            missing.append(selector)
        hit.update(found)
    return {"cases": sum(hit.values()), **dict(hit), "not_found": missing}


def main(path: str) -> None:
    run = outcomes(path)
    rows = {row: score(sel, run) for row, sel in ROWS.items()}
    threats = {
        tm: score([t for fm in fms for t in ROWS[fm]] + EXTRA.get(tm, []), run)
        for tm, fms in THREATS.items()
    }
    total = Counter(run.values())
    print(json.dumps({"suite": dict(total), "rows": rows, "threats": threats}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
