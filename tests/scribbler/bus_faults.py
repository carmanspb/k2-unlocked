"""Nightly-only receiver fault stimuli for the existing frozen Scribbler boards."""
import json
import re
import select
import socket
import threading
import time
from pathlib import Path


# No firmware changes. Motor responses are the existing modeled device;
# CFS responses come from the unchanged application in the actual unit guest.
CASES = {
    'startup-cfs-delay': ('proxy', 'startup', 'complete'),
    'standby-crc': ('trailing-crc', 'standby', 'complete'),
    'standby-mdly': ('chatter', 'standby', 'complete'),
    'active-crc': ('trailing-crc', 'active', 'complete'),
    'active-chatter': ('chatter', 'active', 'complete'),
    'active-storm': ('storm', 'active', 'shutdown'),
    'tool-change-cfs-delay': ('proxy', 'change', 'complete'),
    'tool-change-protection': ('gpio', 'active', 'shutdown'),
    'tool-change-jam': ('jam', 'active', 'paused'),
    'standby-daemon-crash': ('crash', 'standby', 'shutdown'),
    'standby-daemon-hang': ('hang', 'standby', 'shutdown'),
    'standby-daemon-restart': ('restart', 'standby', 'complete'),
    'active-daemon-crash': ('crash', 'active', 'shutdown'),
    'active-daemon-hang': ('hang', 'active', 'shutdown'),
}

# Explicit qualification gaps, not passes. A synthetic motor responder
# cannot suppress an internal reply or generate its own register fault.
GAPS = (
    'True motor-response timeout and actual motor-register fault: '
    'requires an existing faithful suppression seam or stock motor firmware model.',
    'Automatic verified re-establishment after an expired standby wire lease '
    'or actual daemon loss: current disconnect policy is fail-stop; '
    'a clean paired restart is distinct from automatic reconnect.',
    'Exact late or duplicate same-key response under real stock motor load: '
    'finite CRC and unrelated frames are exercised; duplicate response ambiguity '
    'is not represented as recoverable without unique original proof.',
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
OFFER_BYTES_PER_SEC = 8000  # conservative host offer; guest receiver rate is separate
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


def wire_frames(output):
    return [(float(when), direction, bytes.fromhex(raw))
            for when, direction, raw in re.findall(
                r'rs485\s+([\d.]+)\s+([<>])\s+([0-9a-f]+)', output)]


def correlated_window(output, request, injected):
    """Prove the receiver saw the stimulus during the original transaction."""
    frames = wire_frames(output)
    for index, (when, direction, frame) in enumerate(frames):
        if direction != '<' or frame != injected:
            continue
        previous = next((i for i in range(index - 1, -1, -1) if frames[i][1] == '>'), None)
        if previous is None or frames[previous][2] != request:
            continue
        following = next((i for i in range(index + 1, len(frames)) if frames[i][1] == '>'), len(frames))
        window = frames[previous:following]
        good = [(t, data.hex()) for t, side, data in window[1:]
                if side == '<' and valid(data) and data[1] == request[1] and data[4] == request[4]]
        stimuli = [t for t, side, data in window[1:] if side == '<' and data == injected]
        span = stimuli[-1] - stimuli[0]
        return dict(request=request.hex(), request_time=window[0][0], injected_time=when,
                    original_matches=good, stimulus_count=len(stimuli), stimulus_span_s=span,
                    next_tx=frames[following][2].hex() if following < len(frames) else None)
    return {}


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


class Driver:
    """A temporary far-peer or external-CFS wire proxy, never production code."""
    def __init__(self, row):
        self.row = row
        self.case = row['fault']
        self.kind, self.phase, self.expected = CASES[self.case]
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

    def attach(self, stack, command):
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
            if self.kind == 'proxy':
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

    def far_peer(self, client):
        parser = Frames()
        address = motor_address(self.row)
        if self.kind == 'storm':
            address = 0x81  # representative historical active protection scope
        burst, until, next_send = b'', 0, 0
        offered = 0
        while not self.stop.is_set():
            now = time.monotonic()
            if until and now >= until:
                self.record('burst-end', bytes=offered)
                until = 0
            elif until and now >= next_send:
                client.sendall(burst)
                offered += len(burst)
                next_send = now + len(burst) / OFFER_BYTES_PER_SEC
            ready, _, _ = select.select([client], [], [], .002 if until else .05)
            if not ready:
                continue
            chunk = client.recv(4096)
            if not chunk:
                return
            for frame in parser.feed(chunk):
                if self.sent or not self.armed():
                    continue
                if self.kind == 'gpio':
                    # Genuine stage-one CFS unload request; no shared motor TX.
                    if (valid(frame) and frame[1:7] == bytes.fromhex('0105ff110101')):
                        self.request = frame
                        from controls import qmp_control
                        qmp_control('qmp', 'fault0=kind=stop_pressed,part=1,for_ms=2000,seed=1,id=1')
                        self.sent = True
                        self.record('qmp-ack', action='modeled-protection-pin', request=frame.hex())
                    continue
                if motor_request(frame, address):
                    self.request = frame
                    if self.kind != 'storm':
                        continue
                elif not (self.request and healthy_motor_reply(frame, address)):
                    continue
                elif self.kind == 'storm':
                    continue
                if self.kind == 'trailing-crc':
                    burst, duration = damaged(frame), 0
                elif self.kind == 'chatter':
                    burst, duration = MDLY * 8, .2
                else:
                    burst, duration = (BAD + bytes(56) + UNKNOWN) * 2, 3.0
                self.injected = burst[:7] if self.kind != 'trailing-crc' else burst
                client.sendall(burst)
                self.record('injected', request=self.request.hex(),
                            stimulus=self.injected.hex(), duration=duration,
                            offered_bytes_per_second=OFFER_BYTES_PER_SEC)
                self.sent = True
                offered = len(burst)
                if duration:
                    until = now + duration
                    next_send = now + offered / OFFER_BYTES_PER_SEC

    def proxy(self, client):
        # Only the real CFS socket is proxied. All unselected traffic is
        # passed without adding a synthetic response or changing firmware.
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as unit:
            unit.settimeout(1)
            unit.connect('box1')
            requests, responses = Frames(), Frames()
            while not self.stop.is_set():
                ready, _, _ = select.select([client, unit], [], [], .05)
                for sender in ready:
                    chunk = sender.recv(4096)
                    if not chunk:
                        return
                    if sender is client:
                        unit.sendall(chunk)
                        for frame in requests.feed(chunk):
                            if (not self.sent and self.armed() and valid(frame)
                                    and frame[1] == 1 and frame[4] == 0x0a):
                                self.request = frame
                    else:
                        for frame in responses.feed(chunk):
                            if (not self.sent and self.request and valid(frame)
                                    and frame[1] == 1 and frame[4] == 0x0a):
                                # Corrupt candidate followed by the real original
                                # response after a finite injected delay.
                                self.injected = damaged(frame)
                                client.sendall(self.injected)
                                time.sleep(.025)
                                client.sendall(frame)
                                self.sent = True
                                self.record('injected', request=self.request.hex(),
                                            stimulus=self.injected.hex(), delay_ms=25)
                            else:
                                client.sendall(frame)

    def verify(self, output):
        if self.kind in ('crash', 'hang', 'restart'):
            return
        if self.error or not self.sent:
            raise RuntimeError(f'No qualified fault stimulus: {self.error or self.case}')
        if self.kind in ('jam', 'gpio'):
            if self.kind == 'gpio':
                section = output.partition(MARKER + self.case)[2].partition('K2 FAULT RESULT ')[0]
                frames = wire_frames(section)
                targets = [i for i, (_, side, frame) in enumerate(frames)
                           if side == '>' and frame == self.request]
                if len(targets) != 1:
                    raise RuntimeError('Long CFS lease absent or repeated')
                for _, side, frame in frames[targets[0] + 1:]:
                    if side == '>' and valid(frame) and frame[1] in (0x81, 0x82, 0x83, 0x84) and frame[4] == 0x0c:
                        raise RuntimeError('Motor verification overlapped unresolved CFS lease')
            return
        window = correlated_window(output.partition(MARKER + self.case)[2],
                                   self.request, self.injected)
        if not window:
            raise RuntimeError('Fault was not received under its original wire request')
        matches = window['original_matches']
        if self.kind in ('chatter', 'storm') and (window['stimulus_count'] < 2
                or window['stimulus_span_s'] < .05):
            raise RuntimeError('Sustained disturbance not demonstrated at receiver')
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
