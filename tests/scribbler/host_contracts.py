"""Exact source application/native contract lane, never stock plant evidence."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


# Tests are named explicitly so renamed, skipped, or absent regressions fail
# the host contract lane instead of being silently substituted.
NATIVE = {
    'BUS01': ('test_lab_daemon.DaemonTests.test_fragmented_frame_and_state_validation',
              'test_lab_daemon.FiniteChatterClosureTests.test_partial_during_hold_fault'),
    'BUS02': ('test_lab_daemon.DaemonTests.test_competing_inventory_and_cancel_active',
              'test_service_startup.Service.test_temt_unsupported_after_write_is_terminal_no_replay'),
    'BUS03': ('test_lab_daemon.DaemonTests.test_late_multiresponder_repeated_dedup',),
    'BUS04': ('test_lab_daemon.AssignmentClosureTests.test_assignment_completed_while_motor_queue_nonidle',
              'test_lab_daemon.AssignmentClosureTests.test_assignment_genuine_path_revocation_faults'),
    'BUS05': ('test_lab_daemon.DaemonTests.test_old_four_byte_status_is_not_valid_normal_state',),
    'BUS10': ('test_lab_daemon.CompatibilityTests.test_critical_queue_precedes_ordinary_at_next_lease',
              'test_lab_daemon.CompatibilityTests.test_session_queued_behind_active_wire_not_polling'),
    'BUS11': ('test_lab_daemon.ScopedReclaimFenceTests.test_same_address_uid_does_not_unfence_but_actual_modeled_reassignment_does',),
    'BUS16': ('test_lab_daemon.CompatibilityTests.test_critical_queue_precedes_ordinary_at_next_lease',),
    'BUS17': ('test_journal_restart.JournalRestartTests.test_crashed_read_quarantines_identical_reply_across_generation',
              'test_journal_restart.JournalRestartTests.test_dirty_global_cannot_switch_to_read_only_alternate_endpoint',
              'test_journal_restart.JournalRestartTests.test_corrupt_or_unknown_journal_fails_closed'),
    'BUS19': ('test_lab_daemon.DaemonTests.test_bad_ipc_disconnect_no_tx',
              'test_lab_daemon.FiniteChatterClosureTests.test_revoked_authority_during_hold_fault_no_new_tx',
              'test_lab_daemon.ProtectionEventLeaseTests.test_lost_klippy_owner_during_event_never_transmits_motor_read',
              'test_lab_daemon.OwnerHandoffTests.test_unproven_disconnect_is_terminal_even_after_idle_context'),
    'BUS20': ('test_lab_daemon.DaemonTests.test_persistent_storm_faults_instead_of_regranting_wire',
              'test_lab_daemon.FiniteChatterClosureTests.test_critical_pending_during_hold_fault_no_new_tx'),
    'BUS21': ('test_lab_daemon.SocketOwnershipTests.test_alternate_socket_same_device_refused',
              'test_lab_daemon.CompatibilityTests.test_second_klipper_principal_rejected',
              'test_service_startup.Service.test_v3_peer_refused_before_uart',
              'test_service_startup.Service.test_clean_quiesce_rebinds_fresh_capability_generation',
              'test_lab_daemon.OwnerHandoffTests.test_fresh_owner_cannot_reclaim_predecessor_topology'),
    'BUS22': ('test_lab_daemon.StormModelTests.test_inherited_guard_avoids_modeled_flood',),
    'RCV01': ('test_lab_daemon.FiniteChatterClosureTests.test_finite_unrelated_over_50ms_closes_before_original_deadline',),
    'RCV02': ('test_lab_daemon.FiniteChatterClosureTests.test_healthy_periodic_complete_trailing_crc_recovery',
              'test_lab_daemon.FiniteChatterClosureTests.test_trailing_crc_strict_negative_classes',
              'test_lab_daemon.CompatibilityTests.test_read_crc_then_valid_recovers_without_new_wire_attempt',
              'test_lab_daemon.CompatibilityTests.test_crc_only_remains_fenced_no_retry_other_key_eligible',
              'test_lab_daemon.FiniteChatterClosureTests.test_partial_during_hold_fault'),
    'RCV04': ('test_lab_daemon.CompatibilityTests.test_two_correlated_read_replies_not_unique',
              'test_journal_restart.JournalRestartTests.test_crashed_read_quarantines_identical_reply_across_generation'),
    'RCV05': ('test_lab_daemon.CompatibilityTests.test_pretransmission_busy_defers_no_tx_same_key_after_quiet',
              'test_lab_daemon.CompatibilityTests.test_critical_queue_precedes_ordinary_at_next_lease'),
    'RCV09': ('test_lab_daemon.FiniteChatterClosureTests.test_actual_periodic_protection_fault_never_extended',),
    'RCV10': ('test_lab_daemon.FiniteChatterClosureTests.test_persistent_unrelated_past_original_deadline_fault',
              'test_lab_daemon.FiniteChatterClosureTests.test_critical_pending_during_hold_fault_no_new_tx'),
    'RCV11': ('test_lab_daemon.MutationContractTests.test_uncertain_mutation_never_returns_retryable_timeout',
              'test_journal_restart.JournalRestartTests.test_crashed_mutation_revokes_affected_device_scope'),
    'RCV12': ('test_lab_daemon.FiniteChatterClosureTests.test_policy_disable_trailing_noise_changes_behavior_without_recompile',
              'test_lab_daemon.FiniteChatterClosureTests.test_policy_disable_finite_chatter_changes_behavior_without_recompile',
              'test_lab_daemon.FiniteChatterClosureTests.test_policy_disable_prevalid_same_binary',
              'test_lab_daemon.FiniteChatterClosureTests.test_policy_schema_invalid_before_uart_or_socket',
              'test_service_startup.Service.test_readiness_policy_rejects_missing_duplicate_unknown_and_bounds'),
}
KLIPPER = {
    'BUS06': ('test_motor_control.HostTests.test_discovery_strap_events_follow_verified_readback',
              'test_motor_control.HostTests.test_discovery_failed_strap_never_signals_held',
              'test_motor_control.HostTests.test_startup_retry_invalidates_homing_before_strapping'),
    'BUS19': ('test_motor_control.HostTests.test_startup_boundary_restart_cancels_before_pin_ownership',
              'test_motor_control.HostTests.test_startup_boundary_shutdown_cancels_before_pin_ownership',
              'test_motor_control.HostTests.test_disconnect_clears_readiness_and_stops_timers',
              'test_motor_control.MotorRestartLifecycleTests.test_restart_refuses_incomplete_or_failed_restore'),
    'BUS21': ('test_serial_485.NativeTransportTests.test_idle_firmware_restart_requires_native_quiesce_ack',
              'test_serial_485.NativeTransportTests.test_active_firmware_restart_retains_terminal_owner_loss',
              'test_serial_485.NativeTransportTests.test_generic_configured_capability_rebind_after_clean_quiesce'),

    'BUS09': ('test_cfs_readiness.StartupTests.test_two_units_delayed_preload_blocks_until_stable',
              'test_cfs_readiness.StartupTests.test_fourth_unit_fault_holds_startup_and_can_recover',
              'test_cfs_readiness.StartupTests.test_persistent_conflict_requires_user_attention',
              'test_cfs_readiness.StartupTests.test_preloading_rejects_filament_operations'),
    'BUS13': ('test_motor_control.HostTests.test_invalid_periodic_protection_cannot_be_ignored',),
    'BUS14': ('test_motor_control.HostTests.test_verified_unexpected_kinematic_fault_still_shuts_down',
              'test_motor_control.HostTests.test_runtime_extruder_fault_pauses_and_verifies_clear'),
    'RFID01': ('test_external_rfid_reader.ExternalRfidReaderTests.test_boot_assertion_rearms_on_ready_but_release_does_not',),
    'RFID02': ('test_external_rfid_reader.ExternalRfidReaderTests.test_startup_barrier_all_cfs_counts_and_motor_order',),
    'RFID03': ('test_external_rfid_reader.ExternalRfidReaderTests.test_busy_cfs_scan_rearms_once_without_applying_stale_record',),
    'RFID05': ('test_cfs_pipeline.CFSPipelineTests.test_box_runout_retains_verified_tail_ownership',
               'test_cfs_pipeline.CFSPipelineTests.test_runout_matches_consumed_source_across_refill_and_live_edits',
               'test_cfs_pipeline.CFSPipelineTests.test_auto_refill_uses_same_old_tail_cooperation',
               'test_cfs_pipeline.CFSPipelineTests.test_refill_during_empty_tail_feed_stops_old_mode',
               'test_cfs_api.CFSAPITests.test_paused_api_source_selection_keeps_existing_operation_guards',
               'test_cfs_api.CFSAPINativeFeedTests.test_refilled_source_profile_save_does_not_wait_for_tail_flush',
               'test_cfs_api.CFSAPINativeFeedTests.test_refilled_source_manual_cas_supersedes_deferred_rfid'),
    'RCV03': ('test_serial_485.NativeTransportTests.test_explicit_timeout_no_retry_and_key_quarantine',),
}


def selectors(mapping):
    return sorted({test for tests in mapping.values() for test in tests})


def passed_ids(log):
    # unittest -v can interleave expected logging between its test header and
    # terminal status. Recognize only exact per-test completion, never a bare
    # suite-level OK, a skipped test, or an ambiguous duplicate test ID.
    header = re.compile(r'^test_\w+ \(([\w.]+)\) \.\.\. (.*)$')
    results, seen, pending = set(), set(), None
    for line in log.splitlines():
        match = header.match(line)
        if match:
            name, status = match.groups()
            pending = None if name in seen else name
            if name in seen:
                results.discard(name)
            seen.add(name)
        elif pending:
            status = line.strip()
        else:
            continue
        if status == 'ok' and pending:
            results.add(pending)
            pending = None
        elif status in ('FAIL', 'ERROR', 'expected failure', 'unexpected success') or status.startswith('skipped'):
            pending = None
        elif status.startswith('Ran ') or status.startswith('----'):
            pending = None
    return results


def require_tests(log, mapping):
    expected = set(selectors(mapping))
    missing = expected - passed_ids(log)
    if missing:
        raise ValueError('Required host contract tests missing or not passed: ' + ', '.join(sorted(missing)))
    return sorted(expected)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def record():
    sources = json.loads(os.environ['HOST_SOURCE_REVISIONS'])
    for name, sha in sources.items():
        actual = subprocess.check_output(['git','-C',name,'rev-parse','HEAD'],text=True).strip()
        if actual != sha or not re.fullmatch('[0-9a-f]{40}',sha):
            raise ValueError('Host contract checkout differs from selected revision')
    logs = {'native':'native-contracts.log','klipper':'klipper-contracts.log'}
    tests = {kind: require_tests(Path(log).read_text(), NATIVE if kind=='native' else KLIPPER)
             for kind,log in logs.items()}
    receipt = dict(scope='host-native-pty-and-application-only', sources=sources, tests=tests,
                   log_sha256={k:digest(v) for k,v in logs.items()}, passed=True)
    Path('host-contracts.json').write_text(json.dumps(receipt,indent=2)+'\n')


def verify(receipt, expected):
    return (receipt.get('scope') == 'host-native-pty-and-application-only' and receipt.get('passed') is True
            and receipt.get('sources') == expected
            and receipt.get('tests') == {'native':selectors(NATIVE),'klipper':selectors(KLIPPER)}
            and set(receipt.get('log_sha256',{})) == {'native','klipper'}
            and all(re.fullmatch('[0-9a-f]{64}',value) for value in receipt['log_sha256'].values()))


def verify_artifact(receipt_path, expected):
    path = Path(receipt_path)
    receipt = json.loads(path.read_text())
    if not verify(receipt,expected):
        return False
    logs = {'native': path.parent/'native-contracts.log', 'klipper': path.parent/'klipper-contracts.log'}
    return all(digest(log) == receipt['log_sha256'][kind]
               and require_tests(log.read_text(), NATIVE if kind=='native' else KLIPPER) == receipt['tests'][kind]
               for kind,log in logs.items())


if __name__ == '__main__':
    if sys.argv[1:] == ['klipper-selectors']:
        print(' '.join(selectors(KLIPPER)))
    elif sys.argv[1:] == ['record']:
        record()
    else:
        raise SystemExit('Expected klipper-selectors or record')
