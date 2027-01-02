"""Receiver fault stimuli for the existing frozen Scribbler boards."""
import hashlib
import json
import re
import select
import socket
import threading
import time
from pathlib import Path


# No firmware changes. Regular model scenarios and genuine nightly
# scenarios use controlled external wire/GPIO stimuli. The motor response
# suppression, duplicate and late actors require a genuine emitted response.
CASES = {
    'startup-owner-loss': ('owner-loss', 'startup', 'owner-revoked'),
    'startup-cfs-delay': ('proxy', 'startup', 'complete'),
    'standby-crc': ('trailing-crc', 'standby', 'complete'),
    'standby-mdly': ('chatter', 'standby', 'complete'),
    'active-crc': ('trailing-crc', 'active', 'complete'),
    'active-chatter': ('chatter', 'active', 'complete'),
    'active-storm': ('storm', 'active', 'shutdown'),
    'active-motor-timeout': ('motor-timeout', 'active', 'shutdown'),
    'active-motor-duplicate': ('motor-duplicate', 'active', 'shutdown'),
    'active-motor-late': ('motor-late', 'active', 'shutdown'),
    'tool-change-cfs-delay': ('proxy', 'change', 'complete'),
    'tool-change-protection': ('gpio', 'active', 'shutdown'),
    'tool-change-jam': ('jam', 'active', 'paused'),
    'standby-daemon-crash': ('crash', 'standby', 'shutdown'),
    'standby-daemon-hang': ('hang', 'standby', 'shutdown'),
    'standby-daemon-restart': ('restart', 'standby', 'complete'),
    'active-daemon-crash': ('crash', 'active', 'shutdown'),
    'active-daemon-hang': ('hang', 'active', 'shutdown'),
}

# Explicit qualification gaps, not passes. Wire suppression and register
# faults need verified actual controller and transport seams.
GAPS = (
    'Actual motor-register fault requires a verified physical fault seam on stock firmware; '
    'wire timeout is a separate genuine response-suppression scenario.',
    'Automatic verified re-establishment after an expired standby wire lease '
    'or actual daemon loss: current disconnect policy is fail-stop; '
    'a clean paired restart is distinct from automatic reconnect.',
    'Late same-key response after re-admission is distinct from post-expiry protective stop; '
    'the late/duplicate scenarios require that no unsafe replay occurs.',
    'Electrical feeder containment after motor protection shutdown '
    'and touchscreen display behavior are not observed by this direct-MCU harness.',
)

def jam_recovery(state):
    """Require the first fixture tool change to slot B and a feed-path cause."""
    recovery = state.get('recovery') or {}
    operation = state.get('operation') or {}
    reason = str(recovery.get('reason') or '').lower()
    feed_causes = ("didn't reach the hub", "isn't clearing the hub",
                   "didn't reach the printhead", 'stopped moving',
                   'tangled spool', 'jam', 'motor stalled', 'feeder stalled',
                   'filament feed timeout')
    return (recovery.get('blocked') is True and recovery.get('target') == 1
            and operation.get('kind') == 'change' and operation.get('target') == 1
            and any(cause in reason for cause in feed_causes))


MARKER = 'K2 FAULT ARM '
MOTOR_FAULTS = ('motor-timeout', 'motor-duplicate', 'motor-late')
MOTOR_LATE_MARKER = 'K2 FAULT MOTOR EXPIRED'
MOTOR_LATE_ACK = 'K2_TEST_MOTOR_LATE_VERIFIED'
OWNER_LOSS_ACK = 'K2_TEST_STARTUP_OWNER_LOSS_VERIFIED '
OFFER_BYTES_PER_SEC = 8000  # conservative host offer; guest receiver rate is separate
STORM_ADDRESS = 0x81  # same original periodic-protection key on both selected profiles
MDLY = bytes.fromhex('f722040000015f')


def crc(data):
    value = 0
    for byte in data:
        value ^= byte
        for _ in range(8):
            value = ((value << 1) ^ (7 if value & 128 else 0)) & 255
    return value


def valid(frame):
    return (len(frame) >= 6 and frame[0] == 0xf7
            and len(frame) == frame[2] + 3 and crc(frame[2:-1]) == frame[-1])


def damaged(frame):
    return frame[:-1] + bytes([frame[-1] ^ 1])


# Representative malformed unknown-address frame, not captured user data.
unknown_body = bytes.fromhex('f72004000001')
UNKNOWN = unknown_body + bytes([crc(unknown_body[2:])])
BAD = damaged(UNKNOWN)


class Frames:
    """Split the emulator byte stream without silently discarding partial frames."""
    def __init__(self):
        self.pending = bytearray()

    def feed(self, chunk):
        self.pending.extend(chunk)
        while self.pending:
            start = self.pending.find(b'\xf7')
            if start != 0:
                count = start if start >= 0 else len(self.pending)
                yield bytes(self.pending[:count])
                del self.pending[:count]
                continue
            if len(self.pending) < 3:
                return
            length = self.pending[2] + 3
            if length < 6:
                yield bytes(self.pending[:1])
                del self.pending[:1]
                continue
            if len(self.pending) < length:
                return
            yield bytes(self.pending[:length])
            del self.pending[:length]


def motor_address(row):
    # A Plus has Z1 periodic protection; the existing Pro fixture has X/Y.
    return 0x84 if row['model'] == 'K2Plus' else 0x81


def motor_request(frame, address):
    return valid(frame) and len(frame) == 7 and frame[1] == address and frame[3:6] == b'\x00\x0c\x0b'


def healthy_motor_reply(frame, address):
    return (valid(frame) and len(frame) == 14 and frame[1] == address
            and frame[3:5] == b'\x00\x0c' and not any(frame[5:-1]))


def wire_observations(output):
    return [(match.start(), float(match[1]), match[2], bytes.fromhex(match[3]))
            for match in re.finditer(r'rs485\s+([\d.]+)\s+([<>])\s+([0-9a-f]+)', output)]


def wire_frames(output):
    return [(when, direction, frame) for _, when, direction, frame in wire_observations(output)]


def correlated_window(output, request, injected, minimum_offset=0):
    """Prove the receiver saw the stimulus during the original transaction."""
    frames = wire_observations(output)
    for index, (offset, when, direction, frame) in enumerate(frames):
        if offset < minimum_offset or direction != '<' or frame != injected:
            continue
        previous = next((i for i in range(index - 1, -1, -1) if frames[i][2] == '>'), None)
        if previous is None or frames[previous][3] != request:
            continue
        following = next((i for i in range(index + 1, len(frames)) if frames[i][2] == '>'), len(frames))
        window = frames[previous:following]
        good = [(t, data.hex()) for _, t, side, data in window[1:]
                if side == '<' and valid(data) and data[1] == request[1] and data[4] == request[4]]
        stimuli = [t for _, t, side, data in window[1:] if side == '<' and data == injected]
        span = stimuli[-1] - stimuli[0]
        return dict(request=request.hex(), request_time=window[0][1], injected_time=when,
                    original_matches=good, stimulus_count=len(stimuli), stimulus_span_s=span,
                    next_tx=frames[following][3].hex() if following < len(frames) else None)
    return {}


def startup_a2_pair(request, response):
    return (bool(request) and bool(response) and valid(request) and valid(response)
            and request[1:5] == bytes((1, 3, 0, 0xa2))
            and response[1] == request[1] and response[3] == 0
            and response[4] == request[4] and len(response) == 20
            and response[5] == 1 and response[6] == 0 and any(response[7:-1]))


def startup_owner_loss_window(wire, request, response, offset):
    """Receiver proof for a held genuine CFS A2 response before owner loss.

    The response must be separately captured from the existing stock CFS
    endpoint; it must never be injected into the guest receiver. No later
    transmitter frame is acceptable, even if its key is different.
    """
    if not startup_a2_pair(request, response):
        return {}
    frames = wire_observations(wire)
    prior = [i for i, (position, _, side, data) in enumerate(frames)
             if position < offset and side == '>' and data == request]
    if not prior:
        return {}
    # A fresh stock CFS may not answer the first address scan. Bind the
    # held endpoint response to the most recent A2, not earlier probes.
    start = prior[-1]
    if any(side == '>' or (side == '<' and valid(data)
                           and data[1] == request[1] and data[4] == request[4])
           for _, _, side, data in frames[start + 1:]):
        return {}
    return dict(request=request.hex(), response=response.hex(),
                request_time=frames[start][1], request_offset=frames[start][0],
                held_offset=offset, receiver_replies=[], subsequent_tx=[])


def startup_owner_loss_token(proof):
    """Bind a guest kill permission to the exact held-response observation."""
    return hashlib.sha256(json.dumps(proof, sort_keys=True).encode()).hexdigest()


def startup_owner_terminal(log):
    """Require the native owner-lost reason on the original A2 lease."""
    matches = [fields(line) for line in log.splitlines()
               if 'event=transport_fault ' in line]
    proofs = [item for item in matches
              if item.get('reason') == '6' and item.get('address') == '1'
              and item.get('fn') == '162' and item.get('job', '0').isdigit()
              and int(item['job']) > 0 and item.get('epoch', '0').isdigit()
              and int(item['epoch']) > 0]
    if len(proofs) != 1:
        return {}
    item = proofs[0]
    return {key: item[key] for key in ('epoch', 'job', 'address', 'fn', 'reason')}


def motor_proxy_window(wire, request, response, offset, kind):
    if not request or not response or not healthy_motor_reply(response, request[1]):
        return {}
    frames = wire_observations(wire)
    previous = [i for i, (position, _, direction, frame) in enumerate(frames)
                if position <= offset and direction == '>' and frame == request]
    if not previous:
        return {}
    start = previous[-1]
    # A second same-key TX would be replay, never evidence of a safe recovery.
    subsequent = frames[start + 1:]
    if any(side == '>' and frame == request for _, _, side, frame in subsequent):
        return {}
    replies = [(when, frame.hex()) for _, when, side, frame in subsequent
               if side == '<' and valid(frame) and frame[1] == request[1]
               and frame[4] == request[4]]
    copies = {'motor-timeout': 0, 'motor-duplicate': 2, 'motor-late': 1}[kind]
    if len(replies) != copies or any(data != response.hex() for _, data in replies):
        return {}
    return dict(request=request.hex(), response=response.hex(), action=kind,
                request_time=frames[start][1], receiver_replies=replies)


def motor_terminal(log, address, kind, require_owner_loss=False):
    rows = [fields(line) for line in log.splitlines() if line.startswith('k2-bus ')]
    expected = ('2', '4') if kind == 'motor-duplicate' else ('1', '3')
    proofs = []
    for lease in rows:
        if (lease.get('event'), lease.get('address'), lease.get('fn'),
                lease.get('outcome'), lease.get('tx_verified'), lease.get('disposition')) != (
                'lease_detail', str(address), '12', expected[0], '1', 'terminal'):
            continue
        if kind == 'motor-duplicate' and int(lease.get('duplicate', 0)) < 1:
            continue
        if kind != 'motor-duplicate' and lease.get('first_match_us') != '-1':
            continue
        epoch, job = lease['epoch'], lease['job']
        completion = any(row.get('event') == 'request_completion' and row.get('epoch') == epoch
                         and row.get('job') == job and row.get('status') == expected[1] for row in rows)
        loss = any(row.get('event') == 'transport_fault' and row.get('epoch') == epoch
                   and row.get('reason') == '6' for row in rows)
        if completion and (loss or not require_owner_loss):
            proofs.append(dict(epoch=epoch, job=job, status=int(expected[1]),
                               transport_reason=6 if loss else None))
    return proofs[0] if len(proofs) == 1 else None


def sustained_stimulus(output, injected, minimum_offset):
    times = [time for offset, time, direction, frame in wire_observations(output)
             if offset >= minimum_offset and direction == '<' and frame == injected]
    return dict(count=len(times), span_s=times[-1] - times[0] if times else 0)


def fresh_protection(output, request, after):
    """The first relevant post-pulse query must itself close cleanly."""
    frames = wire_observations(output)
    for index, (_, when, side, frame) in enumerate(frames):
        if when <= after or side != '>' or frame != request:
            continue
        following = next((i for i in range(index + 1, len(frames))
                          if frames[i][2] == '>'), None)
        if following is None:
            return {}
        replies = frames[index + 1:following]
        if (len(replies) != 1 or not healthy_motor_reply(replies[0][3], request[1])
                or frames[following][3] == request):
            return {}
        return dict(request_time=when, reply_time=replies[0][1],
                    reply=replies[0][3].hex(), next_tx=frames[following][3].hex())
    return {}


def standby_pulse_proof(wire, request, injected, offset):
    window = correlated_window(wire, request, injected, offset)
    if not window or window['next_tx'] in (None, window['request']):
        return {}
    matches = window['original_matches']
    if (len(matches) != 1 or matches[0][0] > window['injected_time']
            or not healthy_motor_reply(bytes.fromhex(matches[0][1]), request[1])
            or window['stimulus_count'] < 2 or window['stimulus_span_s'] < .05):
        return {}
    pulse = sustained_stimulus(wire, injected, offset)
    if pulse['count'] != window['stimulus_count']:
        return {}  # no remaining pulse bytes outside the original lease
    last = window['injected_time'] + window['stimulus_span_s']
    fresh = fresh_protection(wire, request, last)
    if not fresh:
        return {}
    return dict(original=window, fresh_protection=fresh)


def standby_token(proof):
    return hashlib.sha256(json.dumps(proof, sort_keys=True).encode()).hexdigest()


STANDBY_ACK = 'K2_TEST_STANDBY_MDLY '
STANDBY_COUNTERS = ('ipc_requests', 'completions', 'admitted_timeouts',
                    'read_fenced', 'read_ambiguous', 'ipc_errors')


def standby_continued(before, after):
    if not all(x.get('printer') == 'ready' and x.get('connected')
               and x.get('motor_ready') and x.get('print_state') == 'complete'
               and not x.get('printing') for x in (before, after)):
        return False
    if not all(before.get(k) is not None and before[k] == after.get(k)
               for k in ('instance', 'generation')):
        return False
    old, new = before.get('counters', {}), after.get('counters', {})
    if not all(type(x.get(k)) is int for x in (old, new) for k in STANDBY_COUNTERS):
        return False
    return (all(new[k] > old[k] for k in STANDBY_COUNTERS[:2])
            and all(new[k] == old[k] for k in STANDBY_COUNTERS[2:]))


def fields(line):
    return dict(re.findall(r'([A-Za-z0-9_]+)=([^ ]+)', line))


def recovery(log, address, function, mode):
    rows = [fields(line) for line in log.splitlines() if line.startswith('k2-bus ')]
    proofs = []
    for entry in rows:
        if (entry.get('event') != 'lease_recovery_detail'
                or entry.get('disposition') != 'terminal'
                or entry.get('outcome') != '0'
                or not int(entry.get('mode', '0')) & mode):
            continue
        same = [row for row in rows if (row.get('epoch'), row.get('job')) ==
                (entry.get('epoch'), entry.get('job'))]
        detail = next((row for row in same if row.get('event') == 'lease_detail'
                       and (row.get('address'), row.get('fn')) == (str(address), str(function))), None)
        completed = next((row for row in same if row.get('event') == 'request_completion'
                          and row.get('status') == '0'), None)
        if (detail and completed and detail.get('tx_verified') == '1'
                and int(detail.get('first_match_us', '-1')) >= 0):
            first_bad = int(entry.get('first_bad_us', '-1'))
            first_match = int(detail['first_match_us'])
            if mode == 2 and first_bad < first_match:
                continue
            if mode == 1 and not 0 <= first_bad <= first_match:
                continue
            proofs.append(dict(job=entry['job'], epoch=entry['epoch'], mode=int(entry['mode']),
                               address=address, function=function, first_bad_us=first_bad,
                               first_match_us=first_match, status=0))
    return proofs[0] if len(proofs) == 1 else None


def storm_fault(log, require_owner_loss=False):
    """A real native ambiguous motor read followed by owner-loss fail-stop."""
    rows = [fields(line) for line in log.splitlines() if line.startswith('k2-bus ')]
    proofs = []
    for lease in rows:
        if (lease.get('event') != 'lease_detail' or lease.get('address') != str(STORM_ADDRESS)
                or lease.get('fn') != '12' or lease.get('outcome') != '2'
                or lease.get('tx_verified') != '1' or lease.get('disposition') != 'terminal'
                or int(lease.get('crc', 0)) == 0 or int(lease.get('unmatched', 0)) == 0):
            continue
        epoch, job = lease['epoch'], lease['job']
        completion = any(row.get('event') == 'request_completion' and row.get('epoch') == epoch
                         and row.get('job') == job and row.get('status') == '4' for row in rows)
        fault = any(row.get('event') == 'transport_fault' and row.get('epoch') == epoch
                    and row.get('reason') == '6' for row in rows)
        if completion and (fault or not require_owner_loss):
            proofs.append(dict(epoch=epoch, job=job, status=4, transport_reason=6 if fault else None))
    return proofs[0] if len(proofs) == 1 else None


def gpio_fault(log, require_owner_loss=False):
    rows = [fields(line) for line in log.splitlines() if line.startswith('k2-bus ')]
    proofs = []
    for event in rows:
        if (event.get('event') != 'event_verification_conflict' or event.get('status') != '10'
                or event.get('no_tx') != '1' or event.get('fn') != '12'
                or event.get('blocker_address') != '1' or event.get('blocker_fn') != '17'
                or event.get('blocker_stage') != '1' or event.get('blocker_reply') != '0'):
            continue
        epoch, blocker = event['epoch'], event['blocker_job']
        fault = any(row.get('event') == 'transport_fault' and row.get('epoch') == epoch
                    and row.get('job') == blocker and row.get('reason') == '6' for row in rows)
        if fault or not require_owner_loss:
            proofs.append(dict(epoch=epoch, job=event['job'], blocker_job=blocker,
                               status=10, transport_reason=6 if fault else None))
    return proofs[0] if len(proofs) == 1 else None


class Driver:
    """A temporary far-peer or external-CFS wire proxy, never production code."""
    def __init__(self, row):
        self.row = row
        self.case = row['fault']
        self.kind, self.phase, self.expected = CASES[self.case]
        self.capture_mcu = self.expected == 'shutdown' and self.phase != 'standby'
        self.wire_offset = 0
        self.mcu_offsets = None
        self.stop = threading.Event()
        self.error = None
        self.sent = False
        self.request = None
        self.injected = None
        self.events = []
        self.thread = None
        self.marker_seen = False
        self.serial_offset = 0
        self.serial_tail = b''
        self.console_input = None
        self.standby_ack = None
        self.pulse_ended = False
        self.wire_size = 0
        self.actual_motor_reply = None
        self.motor_socket = None
        self.motor_late_sent = False
        self.motor_late_ack = False
        self.owner_loss_ack = None
        self.held_cfs_reply = None

    def record(self, event, **fields):
        self.events.append(dict(event=event, host_mono_ns=time.monotonic_ns(), **fields))
        Path('fault-actor.json').write_text(json.dumps(self.events, indent=2))

    def armed(self):
        if self.marker_seen:
            return True
        path = Path('serial.log')
        if not path.exists():
            return False
        marker = (MARKER + self.case).encode()
        with path.open('rb') as stream:
            stream.seek(self.serial_offset)
            data = self.serial_tail + stream.read()
            self.serial_offset = stream.tell()
        self.marker_seen = marker in data
        self.serial_tail = data[-len(marker):]
        return self.marker_seen

    def attach(self, stack, command, controllers=None):
        if self.kind in ('crash', 'hang', 'restart'):
            return
        if self.kind == 'jam':
            self.thread = threading.Thread(target=self.jam, daemon=True)
        else:
            listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            listener.bind('fault-peer')
            listener.listen(1)
            listener.settimeout(120)
            stack.callback(listener.close)
            if self.kind in MOTOR_FAULTS:
                if controllers is None:
                    raise ValueError('Motor wire faults require a genuine controller endpoint')
                identity, self.motor_socket = controllers.main_motor_link(motor_address(self.row))
                old = f'socket,id={identity},path={self.motor_socket}'
                if command.count(old) != 1:
                    raise ValueError('Missing exact genuine motor serial channel')
                command[command.index(old)] = f'socket,id={identity},path=fault-peer'
                target = self.motor_proxy
            elif self.kind in ('proxy', 'owner-loss'):
                for index, argument in enumerate(command):
                    if argument == 'socket,id=box1,path=box1':
                        command[index] = 'socket,id=box1,path=fault-peer'
                        break
                else:
                    raise ValueError('Missing exact stock CFS serial channel')
                target = self.proxy
            else:
                marker = ',cfs-link=world.cfs'
                if command[2].count(marker) != 1:
                    raise ValueError('Missing existing CFS far-peer link')
                command[2] = command[2].replace(marker, ':fault-peer' + marker)
                command.extend(['-chardev', 'socket,id=fault-peer,path=fault-peer'])
                target = self.far_peer
            self.thread = threading.Thread(target=self.guarded, args=(target, listener), daemon=True)
        self.thread.start()
        stack.callback(self.close)

    def guarded(self, target, listener):
        try:
            with listener.accept()[0] as client:
                client.settimeout(1)
                target(client)
        except Exception as exc:
            if not self.stop.is_set():
                self.error = repr(exc)
                self.record('error', reason=self.error)

    def close(self):
        self.stop.set()
        if self.thread:
            self.thread.join(3)

    def jam(self):
        try:
            while not self.stop.is_set():
                if self.armed():
                    # Existing actual CFS board model's mechanical input.
                    from controls import qmp_control
                    qmp_control('box-qmp1', 'cfs1b=jam')
                    self.record('qmp-ack', action='cfs1b=jam')
                    self.sent = True
                    return
                self.stop.wait(.05)
        except Exception as exc:
            self.error = repr(exc)
            self.record('error', reason=self.error)

    def select_stimulus(self, frame, address):
        if self.sent or not self.armed():
            return None
        if self.kind == 'gpio':
            # Genuine stage-one CFS unload request; no shared motor TX.
            if valid(frame) and frame[1:7] == bytes.fromhex('0105ff110101'):
                self.request = frame
                self.wire_offset = Path('wire.log').stat().st_size
                from mcu_wire import capture_offsets
                self.mcu_offsets = capture_offsets()
                from controls import qmp_control
                qmp_control('qmp', 'fault0=kind=stop_pressed,part=1,for_ms=2000,seed=1,id=1')
                self.sent = True
                self.record('qmp-ack', action='modeled-protection-pin', request=frame.hex())
            return None
        if motor_request(frame, address):
            self.request = frame
            if self.kind != 'storm':
                return None
        elif not (self.request and healthy_motor_reply(frame, address)):
            return None
        elif self.kind == 'storm':
            return None
        if self.kind == 'trailing-crc':
            return damaged(frame), 0
        if self.kind == 'chatter':
            return MDLY, .2
        return (BAD + bytes(56) + UNKNOWN) * 2, 3.0


    def maybe_standby_ack(self):
        if self.case != 'standby-mdly' or not self.pulse_ended or self.standby_ack:
            return
        path = Path('wire.log')
        size = path.stat().st_size
        if size == self.wire_size or self.console_input is None:
            return
        self.wire_size = size
        proof = standby_pulse_proof(path.read_bytes().decode('latin1'),
                                    self.request, self.injected, self.wire_offset)
        if proof:
            self.standby_ack = standby_token(proof)
            self.console_input.write((STANDBY_ACK + self.standby_ack + '\n').encode())
            self.console_input.flush()
            self.record('standby-pulse-verified', token=self.standby_ack, **proof)

    def far_peer(self, client):
        parser = Frames()
        address = motor_address(self.row)
        if self.kind == 'storm':
            address = STORM_ADDRESS
        burst, until, next_send = b'', 0, 0
        offered = 0
        while not self.stop.is_set():
            now = time.monotonic()
            if until and now >= until:
                self.record('burst-end', bytes=offered)
                until = 0
                self.pulse_ended = True
            elif until and now >= next_send:
                client.sendall(burst)
                offered += len(burst)
                next_send = now + len(burst) / OFFER_BYTES_PER_SEC
            self.maybe_standby_ack()
            ready, _, _ = select.select([client], [], [], .002 if until else .05)
            if not ready:
                continue
            chunk = client.recv(4096)
            if not chunk:
                return
            for frame in parser.feed(chunk):
                selected = self.select_stimulus(frame, address)
                if selected is None:
                    continue
                burst, duration = selected
                self.injected = burst[:7] if self.kind != 'trailing-crc' else burst
                self.wire_offset = Path('wire.log').stat().st_size
                if self.capture_mcu:
                    from mcu_wire import capture_offsets
                    self.mcu_offsets = capture_offsets()
                client.sendall(burst)
                self.record('injected', request=self.request.hex(),
                            stimulus=self.injected.hex(), duration=duration,
                            offered_bytes_per_second=OFFER_BYTES_PER_SEC, wire_offset=self.wire_offset)
                self.sent = True
                offered = len(burst)
                if duration:
                    until = now + duration
                    next_send = now + offered / OFFER_BYTES_PER_SEC

    def proxy_request(self, unit, requests, chunk):
        unit.sendall(chunk)
        for frame in requests.feed(chunk):
            if (not self.sent and self.armed() and valid(frame)
                    and frame[1] == 1
                    and frame[4] == (0xa2 if self.kind == 'owner-loss' else 0x0a)):
                self.request = frame

    def proxy_response(self, client, responses, chunk):
        for frame in responses.feed(chunk):
            if (self.kind == 'owner-loss' and self.request and valid(frame)
                    and frame[1] == 1 and frame[4] == 0xa2):
                if self.held_cfs_reply:
                    raise RuntimeError('Unexpected second A2 stock response')
                from profiles import CFS
                firmware, expected_sha = CFS[self.row['box']]
                sha = hashlib.sha256((Path('firmware') / firmware).read_bytes()).hexdigest()
                if sha != expected_sha:
                    raise RuntimeError('Held reply endpoint firmware mismatch')
                self.held_cfs_reply = frame
                self.record('stock-cfs-response-held', endpoint='box1',
                            sha256=sha, request=self.request.hex(), response=frame.hex())
            elif (self.kind == 'proxy' and not self.sent and self.request and valid(frame)
                    and frame[1] == 1 and frame[4] == 0x0a):
                # Corrupt candidate followed by the real original
                # response after a finite injected delay.
                self.injected = damaged(frame)
                self.wire_offset = Path('wire.log').stat().st_size
                client.sendall(self.injected)
                time.sleep(.025)
                client.sendall(frame)
                self.sent = True
                self.record('injected', request=self.request.hex(),
                            stimulus=self.injected.hex(), delay_ms=25, wire_offset=self.wire_offset)
            else:
                client.sendall(frame)

    def maybe_owner_loss_ack(self):
        if not self.held_cfs_reply or self.owner_loss_ack or self.console_input is None:
            return
        wire = Path('wire.log').read_bytes().decode('latin1')
        self.wire_offset = len(wire)
        proof = startup_owner_loss_window(wire, self.request, self.held_cfs_reply, self.wire_offset)
        if not proof:
            return
        self.owner_loss_ack = startup_owner_loss_token(proof)
        self.record('startup-receiver-ack', token=self.owner_loss_ack, **proof)
        self.console_input.write((OWNER_LOSS_ACK + self.owner_loss_ack + '\n').encode())
        self.console_input.flush()
        self.sent = True

    def proxy(self, client):
        # Only the real CFS socket is proxied. All unselected traffic is
        # passed without adding a synthetic response or changing firmware.
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as unit:
            unit.settimeout(1)
            unit.connect('box1')
            requests, responses = Frames(), Frames()
            while not self.stop.is_set():
                if self.kind == 'owner-loss':
                    self.maybe_owner_loss_ack()
                ready, _, _ = select.select([client, unit], [], [], .005 if self.kind == 'owner-loss' else .05)
                for sender in ready:
                    chunk = sender.recv(4096)
                    if not chunk:
                        return
                    if sender is client:
                        self.proxy_request(unit, requests, chunk)
                    else:
                        self.proxy_response(client, responses, chunk)

    def motor_response(self, client, frame):
        address = motor_address(self.row)
        if not (self.request and not self.sent and healthy_motor_reply(frame, address)):
            client.sendall(frame)
            return
        from mcu_wire import capture_offsets
        self.mcu_offsets = capture_offsets()
        self.actual_motor_reply = frame
        self.wire_offset = Path('wire.log').stat().st_size
        self.sent = True
        self.record('motor-endpoint-response', request=self.request.hex(),
                    response=frame.hex(), action=self.kind, wire_offset=self.wire_offset)
        if self.kind == 'motor-duplicate':
            client.sendall(frame * 2)

    def maybe_release_late(self, client):
        if self.kind != 'motor-late' or not self.sent or self.motor_late_ack:
            return
        if not self.motor_late_sent:
            if MOTOR_LATE_MARKER not in Path('serial.log').read_text(errors='replace'):
                return
            self.motor_late_sent = True
            self.record('late-after-expiry', response=self.actual_motor_reply.hex())
            client.sendall(self.actual_motor_reply)
        elif self.console_input is not None:
            wire = Path('wire.log').read_text(errors='replace')
            proof = motor_proxy_window(wire, self.request, self.actual_motor_reply,
                                       self.wire_offset, self.kind)
            if proof:
                self.console_input.write((MOTOR_LATE_ACK + '\n').encode())
                self.console_input.flush()
                self.motor_late_ack = True

    def motor_proxy(self, client):
        # Direct byte forwarding to the actual controller. Modify only its
        # first armed protection response; never manufacture a healthy reply.
        address = motor_address(self.row)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as unit:
            unit.settimeout(1)
            unit.connect(self.motor_socket)
            requests, responses = Frames(), Frames()
            while not self.stop.is_set():
                self.maybe_release_late(client)
                ready, _, _ = select.select([client, unit], [], [], .025)
                for sender in ready:
                    chunk = sender.recv(4096)
                    if not chunk:
                        return
                    if sender is client:
                        unit.sendall(chunk)
                        for frame in requests.feed(chunk):
                            if not self.sent and self.armed() and motor_request(frame, address):
                                self.request = frame
                    else:
                        for frame in responses.feed(chunk):
                            self.motor_response(client, frame)

    def verify_gpio(self, wire):
        frames = wire_observations(wire)
        # The far peer saw the original request before triggering GPIO.
        # Include the last emitted TX line even if its debug write lagged.
        preceding = [index for index, (offset, _, side, _) in enumerate(frames)
                     if side == '>' and offset <= self.wire_offset]
        if not preceding or frames[preceding[-1]][3] != self.request:
            raise RuntimeError('Long CFS lease absent at GPIO trigger')
        target = preceding[-1]
        for _, _, side, frame in frames[target + 1:]:
            if side != '>' or not valid(frame):
                continue
            if frame == self.request:
                raise RuntimeError('Long CFS lease replayed after GPIO trigger')
            if frame[1] in (0x81, 0x82, 0x83, 0x84) and frame[4] == 0x0c:
                raise RuntimeError('Motor verification overlapped unresolved CFS lease')
        self.record('gpio-wire-verified', request=self.request.hex(), wire_offset=self.wire_offset)

    def verify_wire(self, wire):
        if self.case == 'standby-mdly':
            proof = standby_pulse_proof(wire, self.request, self.injected, self.wire_offset)
            if not proof or not self.standby_ack or standby_token(proof) != self.standby_ack:
                raise RuntimeError('No verified completed standby pulse and fresh protection')
            self.record('receiver-verified', **proof['original'],
                        fresh_protection=proof['fresh_protection'], standby_ack=self.standby_ack)
            return
        window = correlated_window(wire, self.request, self.injected, self.wire_offset)
        if not window:
            raise RuntimeError('Fault was not received under its original wire request')
        matches = window['original_matches']
        if self.kind == 'storm':
            # A correct early rejection must not be held open solely to meet
            # the stimulus duration. Observe the persistent traffic separately.
            pulse = sustained_stimulus(wire, self.injected, self.wire_offset)
            if pulse['count'] < 2 or pulse['span_s'] < .05:
                raise RuntimeError('Sustained disturbance not demonstrated at receiver')
            window['continued_storm'] = pulse
        elif self.kind == 'chatter' and (window['stimulus_count'] < 2
                                        or window['stimulus_span_s'] < .05):
            raise RuntimeError('Finite chatter not demonstrated within original lease')
        if window['next_tx'] == window['request']:
            raise RuntimeError('Original wire request replayed')
        if self.expected == 'complete':
            if len(matches) != 1:
                raise RuntimeError('Expected one original correlated response')
            if self.kind == 'trailing-crc' and matches[0][0] > window['injected_time']:
                raise RuntimeError('Expected trailing corruption after original response')
            if self.kind == 'proxy' and matches[0][0] < window['injected_time']:
                raise RuntimeError('Expected corruption before delayed original response')
        self.record('receiver-verified', **window)

    def verify(self, output):
        if self.kind not in ('crash', 'hang', 'restart'):
            if self.error or not self.sent:
                raise RuntimeError(f'No qualified fault stimulus: {self.error or self.case}')
            if self.kind != 'jam':
                # Separate simulator stderr from guest console; use byte offsets
                # to tie a stimulus to the original wire window, not console order.
                wire = Path('wire.log').read_bytes().decode('latin1')
                if self.kind in MOTOR_FAULTS:
                    proof = motor_proxy_window(wire, self.request, self.actual_motor_reply,
                                               self.wire_offset, self.kind)
                    if not proof or (self.kind == 'motor-late' and not self.motor_late_ack):
                        raise RuntimeError('Missing receiver evidence for genuine motor stimulus')
                    self.record('motor-receiver-verified', **proof)
                elif self.kind == 'owner-loss':
                    proof = startup_owner_loss_window(wire, self.request, self.held_cfs_reply,
                                                      self.wire_offset)
                    if not proof or startup_owner_loss_token(proof) != self.owner_loss_ack:
                        raise RuntimeError('Held startup A2 lacks fail-closed receiver evidence')
                    self.record('startup-receiver-final', token=self.owner_loss_ack, **proof)
                elif self.kind == 'gpio':
                    self.verify_gpio(wire)
                else:
                    self.verify_wire(wire)
        if self.capture_mcu:
            from mcu_wire import verify_emergencies
            for proof in verify_emergencies(self.mcu_offsets):
                self.record('mcu-emergency-verified', **proof)
