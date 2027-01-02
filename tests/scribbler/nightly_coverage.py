"""Previously reported failures and exact nightly evidence obligations.

A mapped row is a planned test, not a pass. Gaps stay explicit rather than
being hidden by a healthy baseline row or a modeled peripheral reply.
"""
from dataclasses import dataclass
import host_contracts


@dataclass(frozen=True)
class Obligation:
    key: str
    requirement: str
    rows: tuple = ()
    missing: str = ''
    baseline: tuple = ()


# The older BUS/RFID matrix and recovery policy controls identify distinct
# safety properties. Links to incident reports are in the developer guide.
# Row suffixes match the registry in profiles.py, not arbitrary test names.
OBLIGATIONS = (
    Obligation('BUS01', 'Bounded parser fragmentation, CRC and subsequent unique response',
               ('standby-crc', 'active-crc'), 'partial/fragmented actual response and corrupt-first controls'),
    Obligation('BUS02', 'TX closure, delayed and absent response, no unsafe replay',
               ('active-motor-timeout', 'active-motor-late'), 'transmitter drain/syscall and cancellation controls'),
    Obligation('BUS03', 'Discovery rounds, duplicate/missing responders, real multi-unit inventory',
               ('startup-cfs-delay',), 'two/four-unit duplicate/missing-response discovery controls'),
    Obligation('BUS04', 'A0 assignment/epoch, A2 identity and same-UID reclaim',
               (), 'same-UID power-cycle, A0 late/duplicate/uncertain mutation and A2 evidence'),
    Obligation('BUS05', 'Unsupported legacy four-byte normal state rejected, valid status event accepted',
               (), '', ('all',)),
    Obligation('BUS06', 'Strap restore/readback and owner loss',
               (), 'actual startup owner loss during strap context; physical electrical restoration separate'),
    Obligation('BUS07', 'XY/Z/extruder startup, calibration, model-specific protection',
               (), 'missing reply during enable', ('all',)),
    Obligation('BUS08', 'Progressive readiness without unnecessary fixed delays',
               (), 'timed actual startup phase authority and no premature read; #237/#238', ('all',)),
    Obligation('BUS09', 'Multiple CFS idle-before-preload conflict and fourth-unit failure',
               (), 'forced actual delayed preload/fourth-unit failure remains; natural initializing admission is checked', ('multi-unit',)),
    Obligation('BUS10', 'Session priority, BUSY and critical deadline',
               ('active-chatter', 'tool-change-protection'), 'real concurrent IPC and authorized critical admission timing'),
    Obligation('BUS11', 'Stale identity, disconnect/reappear, preserve active job identity',
               (), 'same UID and changed UID controls, retained active-job source, denied unsafe resume'),
    Obligation('BUS12', 'Separate nozzle/extruder path',
               (), 'warm-retained nozzle incident #289 mechanism not established', ('all',)),
    Obligation('BUS13', 'Periodic Z1 protection: distinguish unverified from actual fault',
               ('active-motor-timeout', 'active-crc', 'standby-crc'), 'idle #313 timing and actual firmware register fault'),
    Obligation('BUS14', 'Real kinematic or nozzle fault and protective stop',
               ('tool-change-protection', 'tool-change-jam'), 'actual firmware-produced motor register/PB3 fault; electrical feeder containment'),
    Obligation('BUS15', 'Daemon crash, hang, verified paired standby restart',
               ('standby-daemon-crash', 'standby-daemon-hang', 'standby-daemon-restart',
                'active-daemon-crash', 'active-daemon-hang')),
    Obligation('BUS16', 'Queue priority and bounded mixed-client stress',
               ('active-storm',), 'real IPC saturation plus long soak and resource profile'),
    Obligation('BUS17', 'Late old lease, cancel and restart, same-key re-admission',
               ('active-motor-duplicate', 'active-motor-late'), 'dirty journal/old-key after actual re-admission, no unsafe mutation'),
    Obligation('BUS18', 'Multiple adapters and unsupported protocol rejection',
               (), 'genuine CFS2 full-path topology and exact unsupported request control'),
    Obligation('BUS19', 'Startup owner loss or revoked strap generation',
               ('startup-owner-loss',), 'revoked strap generation distinct from startup-owner-loss; remains unqualified'),
    Obligation('BUS20', 'Bounded parser/queue and independent watchdog',
               ('active-storm',), 'actual IPC queue bound and watchdog under mixed load'),
    Obligation('BUS21', 'Mixed-version activation, exclusive UART owner, rollback',
               (), 'native old/new pair mismatch, old-first UART owner refusal, stop/quiesce/rollback; separate installation lane'),
    Obligation('BUS22', 'Persistent Y-belt READ_VERSION storm and CFS freshness failure',
               ('active-storm',), 'actual stock 0x22 overflow trigger with three G32/153 units, second print slots 4→5 (#292/#293)'),
    Obligation('RFID01', 'Held-tag notification rearm', (), 'actual side-reader tag/PA5 latch (#220)'),
    Obligation('RFID02', 'Deferred RFID until startup readiness', (), 'actual side notification before and after readiness (#238)'),
    Obligation('RFID03', 'Optional side reader cannot disrupt required CFS path',
               ('active-chatter',), 'actual tag metadata/read failure during other CFS operations'),
    Obligation('RFID04', 'Typed metadata/cache identity and duplicate/manual policy', (), 'actual tag state/UID changes and API generation'),
    Obligation('RFID05', 'Tail ejection, insertion, replacement identity and deferred metadata',
               (), 'simultaneous old-tail/new inlet and genuine application/CFS path, #299/#235'),
    Obligation('RFID06', 'Tag removal, fresh edge and reconnect', (), 'actual reader tag/PA5 evidence'),
    Obligation('RFID07', 'Restricted writer/Spoolman interop', (), 'separate genuine tag reader/writer lane, cannot infer from no-tag identity'),
    Obligation('RCV01', 'Finite chatter before and after valid response',
               ('standby-mdly', 'active-chatter'), 'pre-valid and extended eligible closure hold with original deadline'),
    Obligation('RCV02', 'Complete corrupt-first/trailing and partial negatives',
               ('standby-crc', 'active-crc'), 'corrupt-first and partial/truncated exact receiver ordering, policy off/on'),
    Obligation('RCV03', 'Missing valid reply fenced until independent recovery',
               ('active-motor-timeout',), 'verified standby fence recovery and safe other scope'),
    Obligation('RCV04', 'Wrong key/identity, duplicate/contradictory and expired match',
               ('active-motor-duplicate', 'active-motor-late'), 'wrong UID and contradiction, actual same-key re-admission'),
    Obligation('RCV05', 'Busy before TX, deferred admission, fresh operation after quiet'),
    Obligation('RCV06', 'Optional RFID failure degrades only optional state',
               ('active-chatter',), 'independent tag and stale-cache state'),
    Obligation('RCV07', 'Required vs unrelated CFS paths and retained tail',
               ('tool-change-cfs-delay', 'tool-change-jam'), 'unrelated unit failure vs actual source runout/refill and mutation uncertainty'),
    Obligation('RCV08', 'Healthy periodic query through recoverable interference, print continues',
               ('standby-crc', 'standby-mdly', 'active-crc', 'active-chatter')),
    Obligation('RCV09', 'Established protection never masked by chatter',
               ('tool-change-protection',), 'stock motor generated fault and PB3 pin, not injected healthy/fault reply'),
    Obligation('RCV10', 'Persistent storm and true daemon loss',
               ('active-storm', 'active-daemon-crash', 'active-daemon-hang')),
    Obligation('RCV11', 'Uncertain mutation never replayed', (), 'actual A0/CFS write ACK loss or contradiction and retained journal'),
    Obligation('RCV12', 'Policy configuration parsing and bounded print admission', (), '', ('all',)),
    Obligation('FEEDER', 'Feeder stop/containment, cutter and independent slot/path sensors',
               ('tool-change-jam',), 'virtual physical path/actuator observations, physical electrical/cutting qualification separate'),
    Obligation('THERMAL', 'Cold/no-saved full production mesh, adaptive mesh and actual nozzle/bed readiness',
               (), 'full measured profile artifact handoff and actual adaptive qualification pending', ('all',)),
)


def coverage(rows):
    """Return rows and unresolved obligations without promoting a plan to evidence."""
    result = []
    for entry in OBLIGATIONS:
        matched = [row['id'] for row in rows if row.get('fault') in entry.rows
                   or (row.get('multicfs') == 'second-print' and entry.key in ('BUS03', 'BUS22'))
                   or (row.get('multicfs') == 'startup-link-reclaim' and entry.key in ('BUS03', 'BUS04', 'BUS09', 'BUS11'))
                   or (row.get('refill') and entry.key in ('RFID05', 'RCV07'))
                   or (not row.get('fault') and ('all' in entry.baseline or
                       ('multi-unit' in entry.baseline and row.get('main') == 'PRO32'
                        and row.get('nozzle') == 'HEAD30' and row.get('case') == 'cfs')))]
        host = list(host_contracts.NATIVE.get(entry.key, ())) + list(host_contracts.KLIPPER.get(entry.key, ()))
        result.append(dict(id=entry.key, requirement=entry.requirement, rows=matched, host_tests=host,
                           missing=entry.missing,
                           state='incomplete' if entry.missing or not (matched or host) else 'planned'))
    return result


def required_gaps(rows):
    """Unresolved required emulation coverage; physical qualification is separate."""
    return [item for item in coverage(rows) if item['state'] == 'incomplete']
