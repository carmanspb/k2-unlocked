#!/usr/bin/env python3
"""Download and unpack verified K2 Unlocked firmware."""
import argparse
import hashlib
import fcntl
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import zipfile

REPOSITORY = 'carmanspb/k2-unlocked'
LATEST = 'https://api.github.com/repos/' + REPOSITORY + '/releases/latest'
RELEASES = 'https://api.github.com/repos/' + REPOSITORY + '/releases/tags/'
DEFAULT_DIRECTORY = Path('/mnt/UDISK/k2-unlocked/installation/package')
INSTALLATION_RECEIPT = Path('/mnt/UDISK/.k2-unlocked/system/platform/installation/receipt.json')
PREVIOUS_INSTALLATION = (
    'Previous installation files or recovery state remain. Before downloading another release, '
    'return to the original stock firmware and follow the Remove installation files instructions. '
    'Keep the existing package and launcher until recovery is complete.')
MAX_BYTES = 512 * 1024 * 1024
REQUIRED = {'boot.img', 'rootfs.ext4', 'manifest.json', 'k2-install.py', 'k2-switch.py', 'k2-cleanup.py', 'README.md'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fetch(url, target, limit):
    require(url.startswith('https://'), 'Downloads must use HTTPS.')
    request = Request(url, headers={'User-Agent': 'K2-Unlocked-setup', 'Accept': 'application/vnd.github+json'})
    size = 0
    digest = hashlib.sha256()
    with urlopen(request, timeout=60) as response, target.open('xb') as stream:
        require(response.geturl().startswith('https://'), 'Download redirected away from HTTPS.')
        while True:
            block = response.read(128 * 1024)
            if not block:
                break
            size += len(block)
            require(size <= limit, 'Download exceeds its size limit.')
            stream.write(block)
            digest.update(block)
    return digest.hexdigest()


def stable_assets(release, requested_tag=None):
    tag = release.get('tag_name', '')
    require(release.get('draft') is False and
            (tag == requested_tag if requested_tag else
             release.get('prerelease') is False and re.fullmatch(r'v\d+\.\d+\.\d+', tag)),
            'A published release with the requested tag is required.' if requested_tag else
            'A public stable firmware release is required.')
    name = 'k2-unlocked-' + tag + '.zip'
    assets = release.get('assets', [])
    selected = []
    for filename in (name, name + '.sha256'):
        matches = [asset for asset in assets if asset.get('name') == filename]
        require(len(matches) == 1, 'The stable release does not contain the expected firmware and checksum.')
        asset = matches[0]
        expected = 'https://github.com/' + REPOSITORY + '/releases/download/' + tag + '/' + filename
        require(asset.get('browser_download_url') == expected, 'Unexpected firmware download address.')
        selected.append(expected)
    return tag, name, selected


def verify_checksum(path, name, digest):
    fields = path.read_text(encoding='ascii').split()
    require(len(fields) == 2 and fields[0] == digest and fields[1].lstrip('*') == name,
            'Firmware download checksum does not match. Nothing was installed.')


def checked_entries(bundle):
    entries = bundle.infolist()
    names = [entry.filename for entry in entries]
    require(len(entries) <= 4096 and len(set(names)) == len(names), 'Duplicate or excessive ZIP entries.')
    require(sum(entry.file_size for entry in entries) <= MAX_BYTES, 'Unpacked firmware is too large.')
    require(REQUIRED <= set(names), 'The firmware package is missing installation files.')
    require(bundle.getinfo('manifest.json').file_size <= 1024 * 1024, 'Firmware manifest is too large.')
    for entry in entries:
        path = PurePosixPath(entry.filename)
        kind = stat.S_IFMT(entry.external_attr >> 16)
        require(not path.is_absolute() and '..' not in path.parts and '\\' not in entry.filename
                and path.as_posix() == entry.filename.rstrip('/'), 'Unsafe firmware archive path.')
        require(entry.filename in REQUIRED or (path.parts and path.parts[0] == 'licenses'),
                'Unexpected firmware archive file.')
        require(not entry.flag_bits & 1 and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                and kind in (0, stat.S_IFREG, stat.S_IFDIR)
                and (kind != stat.S_IFDIR or entry.is_dir()), 'Unsupported firmware archive entry.')
    return entries


def unpack(archive, destination):
    with zipfile.ZipFile(archive) as bundle:
        entries = checked_entries(bundle)
        require(shutil.disk_usage(destination.parent).free > sum(e.file_size for e in entries) + 8 * 1024 * 1024,
                'Not enough free space to unpack firmware.')
        destination.mkdir(mode=0o700)
        for entry in entries:
            target = destination / entry.filename
            if entry.is_dir():
                target.mkdir(mode=0o700, parents=True, exist_ok=True)
            else:
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with bundle.open(entry) as source, target.open('xb') as stream:
                    shutil.copyfileobj(source, stream, 128 * 1024)
                target.chmod(0o600)
        manifest = json.loads((destination / 'manifest.json').read_text())
        require(manifest.get('profile') == 'firmware' and manifest.get('schema') == 1,
                'This is not a full K2 Unlocked firmware package.')


def check_managed_installation(destination):
    """Keep the previous package and its cleanup receipt intact."""
    require(not os.path.lexists(destination), PREVIOUS_INSTALLATION)
    if not os.path.lexists(INSTALLATION_RECEIPT):
        return
    with os.fdopen(os.open(INSTALLATION_RECEIPT, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                and info.st_nlink == 1 and not info.st_mode & 0o022 and info.st_size <= 2 * 1024 * 1024,
                'Invalid installation receipt. Keep recovery files for investigation.')
        receipt = json.load(stream)
    require(isinstance(receipt, dict) and receipt.get('schema') == 1 and receipt.get('phase') == 'cleaned',
            PREVIOUS_INSTALLATION)


def retain_launcher(destination):
    """Save the temporary launcher without replacing any retained local copy."""
    launcher = destination.parent / 'setup.py'
    if os.path.lexists(launcher):
        info = launcher.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                and info.st_nlink == 1 and not info.st_mode & 0o022,
                'Unsafe existing setup launcher. Keep it for investigation.')
        return
    with launcher.open('xb') as stream:
        stream.write(Path(__file__).read_bytes())
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def prepare(destination, release_tag=None):
    require(not os.path.lexists(destination), 'The firmware folder already exists. Keep it and use a new empty destination.')
    parent = destination.parent.resolve(strict=True)
    require(parent.is_dir(), 'The download destination must have an existing parent folder.')
    destination = parent / destination.name
    with tempfile.TemporaryDirectory(prefix='.download-', dir=parent) as temporary:
        scratch = Path(temporary)
        marker = scratch / '.download-owner'
        with marker.open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(b'k2-unlocked-install-download-v1\n')
            stream.flush()
            os.fsync(stream.fileno())
        descriptor = os.open(scratch, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        metadata = scratch / 'release.json'
        release_url = RELEASES + release_tag if release_tag else LATEST
        try:
            fetch(release_url, metadata, 1024 * 1024)
        except HTTPError as error:
            if error.code == 404:
                error.close()
                message = (f'Published firmware release {release_tag} was not found.' if release_tag else
                           'No public stable firmware is available. Drafts and prereleases are not selected.')
                raise ValueError(message) from error
            raise
        tag, name, urls = stable_assets(json.loads(metadata.read_text()), release_tag)
        print('Downloading K2 Unlocked ' + tag + '...', flush=True)
        archive, checksum = scratch / name, scratch / (name + '.sha256')
        digest = fetch(urls[0], archive, MAX_BYTES)
        fetch(urls[1], checksum, 4096)
        verify_checksum(checksum, name, digest)
        unpack(archive, scratch / 'firmware')
        (scratch / 'firmware').rename(destination)
    print('Firmware downloaded and verified. No firmware has been installed.')
    print('Next: cd ' + str(destination))
    print('Then: python3 k2-install.py --boot-once')


# Platform inventory commit: a68acda2b1597a01f90b92ae6f4fe29ae8357b11
# BEGIN GENERATED INVENTORY (shared/baseline.py)
class Stock:
    def read(self, path, limit=4096, binary=False):
        with open(path, 'rb') as stream:
            data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError('Inventory attribute exceeds its bound')
        return data if binary else data.decode('utf-8', errors='strict').strip('\0\n ')

    def command(self, args):
        result = subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=10, env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C'})
        if len(result.stdout) > 4096:
            raise ValueError('Inventory command exceeds its bound')
        return result.stdout.decode().strip()

    moonraker_port = 7125

    def reported_versions(self):
        return local_mcu_versions(self.moonraker_port)

    def paths(self, pattern):
        return sorted(Path('/').glob(pattern.lstrip('/')))


def support_value(read, pattern):
    try:
        matches = re.findall(pattern, read(), re.M)
        return matches[0] if len(matches) == 1 else 'unknown'
    except (OSError, ValueError, subprocess.SubprocessError):
        return 'unknown'


def optional_detail(read):
    """Keep optional diagnostic failures outside the installation decision."""
    try:
        return read()
    except Exception:
        # A broken sysfs entry or helper must never stop the installer.
        # Never publish exception text (it may contain private paths).
        return 'unknown'


def partition_inventory(stock):
    """Read the slot labels and geometry from sysfs."""
    partitions, errors = {}, []
    for entry in stock.paths('/sys/class/block/mmcblk0p*'):
        values = {}
        for key in ('partition', 'start', 'size', 'ro', 'dev'):
            try:
                values[key] = stock.read(str(entry / key), 128)
            except (OSError, ValueError, UnicodeError):
                errors.append('partitions.' + entry.name + '.' + key)
        try:
            event = stock.read(str(entry / 'uevent'), 4096)
            labels = [row.split('=', 1)[1] for row in event.splitlines() if row.startswith('PARTNAME=')]
            if len(labels) != 1 or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', labels[0]):
                raise ValueError('Missing or duplicate factory partition label')
            values['label'] = labels[0]
        except (OSError, ValueError, UnicodeError):
            errors.append('partitions.' + entry.name + '.label')
        partitions[entry.name] = values
    return partitions, errors


PARTITION_REPORT_STATUS = 'eMMC partition geometry (512-byte sectors)'
PARTITION_REPORT_KEY = r'eMMC partition p([1-9][0-9]{0,3})'
PARTITION_REPORT_LIMIT = 64


def report_partition_label(label):
    if not isinstance(label, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', label):
        return 'unknown'
    # A label is not a CID/UUID. Do not expose identifiers masquerading as one.
    if re.fullmatch(r'[0-9a-fA-F]{24,}|[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}', label):
        return 'unknown'
    return label


def report_sector_value(value):
    return value if isinstance(value, str) and re.fullmatch(r'[0-9]{1,20}', value) else 'unknown'


def partition_report_fields(partitions):
    """Project the existing read-only inventory, never its private device fields."""
    fields = {PARTITION_REPORT_STATUS: 'unknown'}
    if not isinstance(partitions, dict) or not partitions:
        return fields
    entries = []
    for name, row in partitions.items():
        match = re.fullmatch(r'mmcblk0p([1-9][0-9]{0,3})', name) if isinstance(name, str) else None
        if match and isinstance(row, dict):
            entries.append((int(match[1]), row))
    partial = len(entries) != len(partitions) or len(entries) > PARTITION_REPORT_LIMIT
    for number, row in sorted(entries)[:PARTITION_REPORT_LIMIT]:
        observed = str(number) if row.get('partition') == str(number) else 'unknown'
        values = (observed, report_partition_label(row.get('label')),
                  report_sector_value(row.get('start')), report_sector_value(row.get('size')))
        partial |= 'unknown' in values
        fields[f'eMMC partition p{number}'] = 'number {}, label {}, start {}, sectors {}'.format(*values)
    if entries:
        fields[PARTITION_REPORT_STATUS] = 'partial' if partial else 'complete'
    if len(entries) > PARTITION_REPORT_LIMIT:
        fields[PARTITION_REPORT_STATUS] = 'partial (report limit reached)'
    return fields


def storage_geometry(stock):
    # The same bounded sysfs reader is used by the stricter trial preflight.
    inventory = optional_detail(lambda: partition_inventory(stock))
    return partition_report_fields(inventory[0] if isinstance(inventory, tuple) else {})


def valid_partition_report(key, value):
    if not isinstance(value, str):
        return False
    number = re.fullmatch(PARTITION_REPORT_KEY, key)
    row = re.fullmatch(r'number (unknown|[1-9][0-9]{0,3}), label ([A-Za-z0-9_-]{1,64}), '
                       r'start (unknown|[0-9]{1,20}), sectors (unknown|[0-9]{1,20})', value)
    return bool(number and row and row[1] in ('unknown', number[1]) and
                report_partition_label(row[2]) == row[2])


def valid_storage_detail(key, value):
    if not isinstance(value, str):
        return False
    if key == PARTITION_REPORT_STATUS:
        return value in ('unknown', 'partial', 'complete', 'partial (report limit reached)')
    if key == 'eMMC sector unit':
        return value == '512 bytes (Linux sysfs)'
    patterns = {'eMMC product': r'[A-Za-z0-9_-]{1,12}',
                'eMMC manufacturer': r'0x[0-9a-fA-F]{1,8}',
                'eMMC revision': r'0x[0-9a-fA-F]{1,8}',
                'eMMC sectors': r'[0-9]{1,20}',
                'eMMC logical block size (bytes)': r'[1-9][0-9]{0,6}'}
    return value == 'unknown' or bool(re.fullmatch(patterns.get(key, r'(?!)'), value))


def add_partition_report_rows(snapshot, group):
    rows = []
    for key in snapshot:
        match = re.fullmatch(PARTITION_REPORT_KEY, key) if isinstance(key, str) else None
        if match:
            rows.append((int(match[1]), key))
    partial = len(rows) > PARTITION_REPORT_LIMIT
    for _, key in sorted(rows)[:PARTITION_REPORT_LIMIT]:
        value = snapshot[key]
        if valid_partition_report(key, value):
            group[key] = value
            partial |= bool(re.search(r'\bunknown\b', value))
        else:
            partial = True
    if group.get(PARTITION_REPORT_STATUS) == 'complete':
        if not rows:
            group[PARTITION_REPORT_STATUS] = 'unknown'
        elif partial:
            group[PARTITION_REPORT_STATUS] = 'partial'


def hardware_details(stock):
    """Bounded read-only kernel attributes. Never scan buses or query controllers."""
    fields = {}
    for label, path, pattern in (
            ('Running kernel', '/proc/sys/kernel/osrelease', r'[0-9][A-Za-z0-9_.+-]{1,79}'),
            ('eMMC product', '/sys/block/mmcblk0/device/name', r'[A-Za-z0-9_-]{1,12}'),
            ('eMMC manufacturer', '/sys/block/mmcblk0/device/manfid', r'0x[0-9a-fA-F]{1,8}'),
            ('eMMC revision', '/sys/block/mmcblk0/device/hwrev', r'0x[0-9a-fA-F]{1,8}'),
            ('eMMC sectors', '/sys/block/mmcblk0/size', r'[0-9]{1,20}'),
            ('eMMC logical block size (bytes)', '/sys/block/mmcblk0/queue/logical_block_size',
             r'[1-9][0-9]{0,6}')):
        fields[label] = optional_detail(lambda: support_value(
            lambda: stock.read(path, 128), r'\A' + pattern + r'\Z'))

    def compatible():
        data = stock.read('/proc/device-tree/compatible', 512, binary=True)
        names = data.rstrip(b'\0').decode('ascii').split('\0')
        return ', '.join(name for name in names[:6] if re.fullmatch(
            r'[a-zA-Z0-9_-]{1,16},[a-zA-Z0-9_.+-]{1,40}', name)) or 'unknown'

    fields['Device tree compatible'] = optional_detail(compatible)
    fields['eMMC sector unit'] = '512 bytes (Linux sysfs)'
    return fields


def bus_location(node, bus, stock):
    """Extract numeric topology only. Never print a sysfs path."""
    if bus == 'i2c' and re.fullmatch(r'[0-9]{1,3}-[0-9a-f]{4}', node.name):
        return ' at ' + node.name
    if bus != 'usb':
        return ''
    path = node.resolve(strict=True)
    controller = next((p.name for p in path.parents if re.fullmatch(
        r'[0-9a-fA-F]{6,8}\.(?:usb|(?:ehci|ohci)[0-9]-controller)', p.name)), None)
    port = path.parent if ':' in path.name else path
    if not controller or not re.fullmatch(r'[0-9]+-[0-9]{1,2}(?:\.[0-9]{1,2}){0,6}', port.name):
        return ''
    speed = optional_detail(lambda: support_value(lambda: stock.read(str(port / 'speed'), 16),
                                                  r'\A(?:1\.5|12|480|5000|10000)\Z'))
    return ' at ' + controller + '/' + port.name.split('-', 1)[1] + (
        ' ' + speed + ' Mbps' if speed != 'unknown' else '')


def moonraker_open(connect, port=7125):
    """Retry a refused stock connection only. Never retry a status or validation failure."""
    import urllib.error
    if type(port) is not int or port not in (7125, 7126):
        raise ValueError('Unqualified local Moonraker status port')
    try:
        return connect(port)
    except OSError as error:
        reason = error.reason if isinstance(error, urllib.error.URLError) else error
        if port != 7125 or not isinstance(reason, ConnectionRefusedError):
            raise
    return connect(7126)


def moonraker_connection(port):
    import http.client
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=2)
    connection.connect()
    return connection


def openklipper_status(port, query, limit):
    """Request published Klipper fields only. Never wake motors or query the bus."""
    conn = moonraker_open(moonraker_connection, port)
    try:
        if conn.port != 7126:
            return {}
        conn.request('GET', '/printer/objects/query?' + query)
        response = conn.getresponse()
        if response.status != 200:
            return {}
        data = response.read(limit + 1)
        if len(data) > limit:
            return {}
        status = json.loads(data)['result']['status']
        return status if isinstance(status, dict) else {}
    finally:
        conn.close()


def openklipper_details(status):
    fields = {}
    motors = status.get('k2_motor_bus')
    if isinstance(motors, dict) and type(motors.get('motors_ready')) is bool:
        ready = 'ready' if motors['motors_ready'] else 'not ready'
        axes = motors.get('motors')
        if isinstance(axes, dict):
            started = [axis.upper() for axis in ('x', 'y', 'z', 'z1', 'e') if axes.get(axis) is True]
            if started:
                ready += ', initialized ' + ', '.join(started)
        fields['Motor controller (Klipper)'] = 'K2 OpenKlipper, ' + ready
    cfs = status.get('k2_cfs')
    if isinstance(cfs, dict) and type(cfs.get('online')) is bool:
        # OpenKlipper exposes one CFS at bus address 0x01. Cached firmware
        # may survive a disconnect, so only publish it while online.
        value = 'no connection reported'
        if cfs['online']:
            version = cfs.get('firmware')
            valid = isinstance(version, str) and re.fullmatch(r'[0-9]{1,3}(?:\.[0-9]{1,3}){2,3}', version)
            value = 'connected, firmware ' + (version if valid else 'not reported')
        fields['CFS T1 (Klipper)'] = value
    belts = status.get('k2_belt_tension')
    if isinstance(belts, dict):
        for axis in ('x', 'y'):
            sample = belts.get(axis)
            value = 'configured, no saved reading'
            if isinstance(sample, dict) and all(isinstance(sample.get(k), str) and
                    re.fullmatch('[0-9a-fA-F]{4}', sample[k]) for k in ('hw', 'sw')):
                value = 'last reading, hardware ' + sample['hw'] + ', firmware ' + sample['sw']
            fields['Belt ' + axis.upper() + ' (Klipper)'] = value
    return fields


def add_openklipper_details(stock, values):
    query = 'k2_motor_bus=motors_ready,motors&k2_cfs=online,firmware&k2_belt_tension=x,y'
    status = optional_detail(lambda: openklipper_status(stock.moonraker_port, query, 32768))
    if not isinstance(status, dict):
        return
    fields = openklipper_details(status)
    if not fields:
        return
    values.update(fields)
    values.pop('Live peripherals', None)
    if 'CFS T1 (Klipper)' in fields and values.get('CFSs (stock cache)') in ('no entries', 'unavailable', 'no valid scan data'):
        values.pop('CFSs (stock cache)', None)
    if 'Motor controller (Klipper)' in fields:
        config = optional_detail(lambda: openklipper_status(
            7126, 'configfile=config', 512 * 1024)['configfile']['config']['k2_motor_bus']['serial'])
        if isinstance(config, str) and re.fullmatch('/dev/ttyS[0-9]{1,2}', config):
            values['RS-485 interface'] = config


def support_devices(stock, bus):
    """Only expose product IDs and driver names. USB paths can contain serials."""
    try:
        nodes = stock.paths('/sys/bus/' + bus + '/devices/*')
    except OSError:
        return 'unknown'
    devices = set()
    for node in nodes[:64]:
        try:
            alias = stock.read(str(node / 'modalias'), 128)
            if bus == 'i2c' and alias.startswith('of:'):
                alias = 'i2c:' + stock.read(str(node / 'name'), 48)
            match = re.fullmatch(r'(sdio:c[0-9a-fA-F]{2}v[0-9a-fA-F]{4}d[0-9a-fA-F]{4}|'
                                 r'i2c:[A-Za-z0-9_.-]{1,48}|usb:v[0-9A-F]{4}p[0-9A-F]{4}d[0-9A-F]{4})'
                                 r'(?:dc[0-9A-F]{2}dsc[0-9A-F]{2}dp[0-9A-F]{2}ic[0-9A-F]{2}'
                                 r'isc[0-9A-F]{2}ip[0-9A-F]{2}in[0-9A-F]{2})?', alias)
            if not match:
                continue
            driver = (node / 'driver').resolve(strict=True).name if (node / 'driver').is_symlink() else 'unbound'
            if re.fullmatch(r'[a-zA-Z0-9_.-]{1,48}', driver):
                location = optional_detail(lambda: bus_location(node, bus, stock))
                if bus == 'sdio' and alias == 'sdio:c00v02D0dA9A6':
                    location = ' BCM43430 family (AP6212A candidate)'
                devices.add(f'{match[1]} ({driver})' + (location if location != 'unknown' else ''))
        except (OSError, RuntimeError, ValueError):
            continue
    if len(nodes) > 64:
        devices.add('[partial]')
    return ', '.join(sorted(devices)) or 'unknown'


RS485_GROUPS = ('Motors', 'Belts', 'RFIDs', 'CFSs')


def stock_rs485(stock, *, addresses=False):
    """Read only firmware identifiers from the last stock mcu_util_485 scan."""
    return rs485_records(inventory_cache(stock, '/tmp/.485_mcu_version'), addresses)


def rs485_records(data, addresses):
    versions = {}
    for group in RS485_GROUPS:
        records = data.get(group) if isinstance(data, dict) else None
        if not isinstance(records, (list, dict)):
            continue
        if isinstance(records, dict):
            records = records.values()
        found = []
        for record in records:
            if not isinstance(record, dict):
                continue
            version = record.get('version') or record.get('cur_ver') or record.get('app_ver')
            if isinstance(version, str) and re.fullmatch(
                    r'(?:(?:mot|bet|rfd|cfs)[0-9]_[0-9]{3}_[A-Z][0-9]{2}-)?'
                    r'(?:mot|bet|rfd|cfs)[0-9]_[0-9]{3}_[0-9]{3}', version):
                address = record.get('addr')
                if addresses and group in ('Motors', 'RFIDs', 'Belts') and isinstance(address, (int, str)) and re.fullmatch(r'[0-9]{1,3}', str(address)):
                    version = 'addr ' + str(address) + ' ' + version
                found.append(version)
        if found:
            versions[group] = found[:16]
    return versions


def cfs_warning(snapshot):
    for slot in ('T1', 'T2', 'T3', 'T4'):
        if snapshot.get('CFS ' + slot + ' (Klipper)') in ('connected, firmware 1.1.3', 'connected, firmware 1.2.2'):
            return ('Klipper reports older CFS firmware on ' + slot + '. Check and update the unit '
                    'in stock Creality before relying on six-byte CFS status.')
    versions = snapshot.get('CFSs (stock cache)', '').split(', ')
    if any(v.endswith(('cfs0_000_113', 'cfs0_000_122')) for v in versions):
        return ('The stock cache lists older CFS firmware with four-byte status replies. '
                'K2 Unlocked expects six bytes. Check and update the connected CFS in stock '
                'Creality before relying on CFS status.')


def local_status(port, query, limit=8192):
    """Read bounded Klipper status over loopback. Never open controller ports."""
    import http.client
    if type(port) is not int or port not in (7125, 7126):
        return {}
    try:
        conn = moonraker_open(moonraker_connection, port)
    except (OSError, http.client.HTTPException):
        return {}
    try:
        conn.request('GET', '/printer/objects/query?' + query)
        response = conn.getresponse()
        if response.status != 200:
            return {}
        data = response.read(limit + 1)
        if len(data) > limit:
            return {}
        status = json.loads(data)['result']['status']
        return status if isinstance(status, dict) else {}
    except (http.client.HTTPException, OSError, TypeError, ValueError, KeyError, AttributeError, RecursionError):
        return {}
    finally:
        conn.close()


def mapping(value):
    return value if isinstance(value, dict) else {}


def local_mcu_versions(port=7125):
    status = local_status(port, 'mcu=mcu_version&mcu%20nozzle_mcu=mcu_version')
    versions = {}
    for key in ('mcu', 'mcu nozzle_mcu'):
        value = mapping(status.get(key)).get('mcu_version')
        if isinstance(value, str) and re.fullmatch(r'[a-zA-Z0-9._+-]{1,96}', value):
            versions[key] = value
    return versions


def cfs_details(box):
    fields = {}
    for slot in ('T1', 'T2', 'T3', 'T4'):
        unit = mapping(box.get(slot))
        if not unit:
            continue
        label = 'CFS ' + slot + ' (Klipper)'
        if unit.get('state') == 'connect':
            version = unit.get('version')
            valid = isinstance(version, str) and re.fullmatch(r'[0-9]{1,3}(?:\.[0-9]{1,3}){2,3}', version)
            fields[label] = 'connected, firmware ' + (version if valid else 'not reported')
        elif unit.get('state') == 'disconnect' or unit.get('version') in (-1, '-1'):
            fields[label] = 'no connection reported'
        else:
            fields[label] = 'connection state unknown'
    return fields


def controller_details(status, config):
    fields = cfs_details(mapping(status.get('box')))
    motors = mapping(status.get('motor_control'))
    identities = mapping(motors.get('dev_uuid'))
    axes = [axis.upper() for axis in ('x', 'y', 'z', 'z1', 'e')
            if isinstance(identities.get(axis), list) and identities[axis]]
    if axes:
        fields['Motor IDs reported (Klipper)'] = ', '.join(axes)
    if type(motors.get('motor_ready')) is bool:
        fields['Motor controller (Klipper)'] = 'ready' if motors['motor_ready'] else 'not ready'
    if identities.get('e') == []:
        fields['Extruder motor ID (Klipper)'] = 'not reported'
    for axis in ('x', 'y'):
        key = 'belt_mdl mdl' + axis
        if key in config or key in status:
            fields['Belt ' + axis.upper() + ' (Klipper)'] = 'configured, communication unconfirmed'
    return fields


def configured_routing(config):
    fields = {}
    for name, label in (('mcu', 'Main MCU interface'), ('mcu nozzle_mcu', 'Nozzle MCU interface'),
                        ('serial_485 serial485', 'RS-485 interface')):
        port = mapping(config.get(name)).get('serial')
        if isinstance(port, str) and re.fullmatch(r'/dev/ttyS[0-9]{1,2}', port):
            fields[label] = port
    for name, keys in [('heater_bed', ('heater_pin', 'sensor_pin')),
                       ('extruder', ('step_pin', 'dir_pin', 'enable_pin'))]:
        pins = [mapping(config.get(name)).get(key) for key in keys]
        if not all(isinstance(pin, str) and re.fullmatch(r'[!^~]*(?:(?:mcu|nozzle_mcu):)?P[A-Z][0-9]{1,2}', pin)
                   for pin in pins):
            continue
        if name == 'heater_bed' and all('nozzle_mcu:' not in pin for pin in pins):
            fields['Bed control (configuration)'] = 'main MCU, heater/sensor ' + ', '.join(pins)
        if name == 'extruder':
            fields['Extruder (configuration)'] = 'step/dir/enable ' + ', '.join(pins)
    return fields


def belt_history(entries):
    """Accept only complete stock diagnostic replies, never export console text."""
    fields = {}
    axis = None
    for item in entries:
        kind, message = mapping(item).get('type'), mapping(item).get('message')
        if kind == 'command':
            match = re.fullmatch(r'BELT_MDL_INFO MDL_NAME=mdl([xy])', message or '')
            axis = match[1] if match else None
            versions = {}
        elif axis and kind == 'response':
            match = re.fullmatch(r"// (hal|soft)version:b'((?:\\x[0-9a-f]{2}){2})'", message or '')
            if match:
                versions[match[1]] = match[2].replace('\\x', ' ').strip().upper()
            elif message.startswith('// MDL_NAME:'):
                if message == '// MDL_NAME: mdl' + axis and len(versions) == 2:
                    fields['Belt ' + axis.upper() + ' (last diagnostic)'] = (
                        'hardware bytes ' + versions['hal'] + ', firmware bytes ' + versions['soft'])
                axis = None
    return fields


def saved_belt_versions(port):
    import http.client
    if port != 7125:
        return {}
    conn = http.client.HTTPConnection('127.0.0.1', 7125, timeout=2)
    try:
        conn.request('GET', '/server/gcode_store?count=100')
        response = conn.getresponse()
        if response.status != 200:
            return {}
        data = response.read(65537)
        return belt_history(json.loads(data)['result']['gcode_store']) if len(data) <= 65536 else {}
    finally:
        conn.close()


def motor_addresses(identities, cache):
    """Join the eight Klipper bytes to unique stock UUID prefixes in memory."""
    addresses = {}
    records = cache.get('Motors')
    if not isinstance(records, list):
        return {}
    for axis in ('x', 'y', 'z', 'z1', 'e'):
        token = identities.get(axis)
        if not isinstance(token, list) or len(token) != 8 or not any(token):
            continue
        if not all(type(i) is int and 0 <= i <= 255 for i in token):
            continue
        prefix = bytes(token).hex()
        matches = [r for r in records if isinstance(r, dict) and isinstance(r.get('uuid'), str)
                   and re.fullmatch(prefix + r'(?:[0-9a-f]{8})?', r['uuid'].replace(' ', '').lower())]
        if len(matches) == 1 and re.fullmatch('[0-9]{1,3}', str(matches[0].get('addr'))):
            addresses[axis.upper()] = str(matches[0]['addr'])
    return {a: v for a, v in addresses.items() if list(addresses.values()).count(v) == 1}


def nozzle_camera_power(stock):
    # Only interpret PF2 for the verified active-low Creality power script.
    script = stock.read('/usr/bin/nozzle_cam_power.sh', 4096, binary=True)
    if hashlib.sha256(script).hexdigest() != '35f8441be73a5c2741993832795bd0dee7dfba28277e8d2f795aa1d7abb274b9':
        return {}
    value = stock.read('/sys/class/gpio/gpio162/value', 8)
    return {'Nozzle camera power (stock)': {'1': 'off', '0': 'on'}[value]}


def live_details(port, cache=None):
    # Never store raw config, motor UUIDs, spool data or serial numbers.
    status = local_status(port, 'box=T1,T2,T3,T4&motor_control=motor_ready,dev_uuid'
                          '&belt_mdl%20mdlx=tension&belt_mdl%20mdly=tension', 32768)
    settings = local_status(port, 'configfile=config', 262144)
    config = mapping(mapping(settings.get('configfile')).get('config'))
    fields = controller_details(status, config)
    fields.update(configured_routing(config))
    axes = mapping(config.get('motor_control')).get('motor_closed_loop')
    if isinstance(axes, str) and 'e' in axes.lower().replace(' ', '').split(','):
        fields['Extruder drive (configuration)'] = 'closed loop'
    identities = mapping(mapping(status.get('motor_control')).get('dev_uuid'))
    addresses = motor_addresses(identities, mapping(cache))
    if addresses:
        fields['Motor addresses (matched)'] = ', '.join(a + ' ' + v for a, v in addresses.items())
    if not status:
        fields['Live peripherals'] = 'no Klipper status returned'
    return fields


def video_details(stock):
    # A single UVC interface can register both capture and metadata nodes.
    groups = {}
    for node in stock.paths('/sys/class/video4linux/video*')[:32]:
        if not re.fullmatch(r'video[0-9]{1,3}', node.name):
            continue
        location = optional_detail(lambda: bus_location(node / 'device', 'usb', stock))
        if location.startswith(' at '):
            groups.setdefault(location, []).append(node.name)
    return {'USB video' + location: ', '.join(sorted(names)) for location, names in groups.items()}


def scan_timeouts(stock):
    log = stock.read('/tmp/mcu_update.log', 262144)
    fields = {}
    pending = None
    for line in log.splitlines():
        if 'send ADDR_' in line:
            pending = next((name for name in ('BELT', 'CFS') if 'send ADDR_' + name in line), None)
        elif pending and 'send msg timeout' in line:
            fields[pending + ' discovery (startup)'] = 'timeout recorded'
            pending = None
        elif line.strip():
            pending = None
    return fields


def sysfs_details(stock):
    fields = {}
    mode = optional_detail(lambda: stock.read('/sys/class/graphics/fb0/modes', 256))
    if isinstance(mode, str) and re.fullmatch(r'[UDSV]:[0-9]{3,4}x[0-9]{3,4}[pi]-[0-9]{1,3}', mode):
        fields['Framebuffer mode'] = mode
    for device in ('wlan0', 'eth0'):
        state = optional_detail(lambda: stock.read('/sys/class/net/' + device + '/operstate', 32))
        if state in ('up', 'down', 'dormant', 'lowerlayerdown'):
            fields[device + ' link'] = state
    for path in stock.paths('/sys/class/input/input*/name')[:64]:
        name = optional_detail(lambda: stock.read(str(path), 64))
        if name in ('gt9xxnew_ts', 'gt9xx_ts', 'tlsc6x_ts', 'Goodix Capacitive TouchScreen'):
            fields['Touch input registered'] = name
    return fields


def inventory_cache(stock, path):
    result = optional_detail(lambda: json.loads(stock.read(path, 16384)))
    return result if isinstance(result, dict) else {}


def camera_details(stock, item):
    if not isinstance(item, dict):
        return 'no stock record'
    details = [item[k] for k in ('manufactory', 'cur_version')
               if isinstance(item.get(k), str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,32}', item[k])]
    node = item.get('video_node')
    if isinstance(node, str) and re.fullmatch(r'/dev/(?:v4l/by-id/(?:main|sub)-)?video[0-9]{1,2}', node):
        device = optional_detail(lambda: str(Path(node).resolve(strict=True)))
        if re.fullmatch(r'/dev/video[0-9]{1,2}', device):
            details.append(device)
            formats = optional_detail(lambda: stock.command(['/usr/bin/v4l2-ctl', '-d', device, '--list-formats']))
            codes = re.findall(r"^\s*\[\d+\]: '([A-Z0-9 ]{4})'", formats, re.M)
            details.append('/'.join(codes[:16]) or 'formats unavailable')
    return ', '.join(details) or 'unavailable'


def stock_peripherals(stock, cameras=None):
    """Read the stock MCU query results. Never contend with Klipper for a UART."""
    versions = {}
    try:
        data = json.loads(stock.read('/tmp/.mcu_version', 8192))
        for role in ('mcu0', 'noz0', 'bed0', 'extruder'):
            record = data.get(role) if isinstance(data, dict) else None
            version = record.get('version') if isinstance(record, dict) else None
            if isinstance(version, str) and re.fullmatch(
                    r'(?:mcu0|noz0|bed0|mot[0-9])_\d{3}_[A-Z]\d{2}-(?:mcu0|noz0|bed0|mot[0-9])_\d{3}_\d{3}', version):
                versions[role] = version
    except (OSError, ValueError, RecursionError):
        pass
    result = {'stock_mcu_versions': versions}
    try:
        if cameras is None:
            cameras = inventory_cache(stock, '/tmp/.cam_version')
        for role in ('main_cam', 'sub_cam'):
            item = cameras.get(role) if isinstance(cameras, dict) else None
            if isinstance(item, dict):
                result[role] = {key: item[key] for key in ('manufactory', 'cur_version')
                                if isinstance(item.get(key), str) and
                                re.fullmatch(r'[A-Za-z0-9_.-]{1,32}', item[key])}
    except (OSError, ValueError, RecursionError):
        pass
    return result


def peripheral_details(stock):
    fields = {}
    cameras = inventory_cache(stock, '/tmp/.cam_version')
    versions = stock_peripherals(stock, cameras)['stock_mcu_versions']
    live = optional_detail(lambda: stock.reported_versions())
    for key, label, api in (('mcu0', 'Main MCU', 'mcu'), ('noz0', 'Nozzle MCU', 'mcu nozzle_mcu'),
                            ('bed0', 'Bed MCU', None), ('extruder', 'Extruder motor', None)):
        cached = versions.get(key)
        value = live.get(api) if isinstance(live, dict) else None
        if cached:
            fields[label + ' (stock cache)'] = cached
        if isinstance(value, str) and re.fullmatch(r'[a-zA-Z0-9._+-]{1,96}', value):
            fields[label + ' (Klipper)'] = value
        elif label + ' (stock cache)' not in fields:
            fields[label] = 'firmware not reported'
    for role, label in [('main_cam', 'Chamber camera'), ('sub_cam', 'Nozzle camera')]:
        fields[label + ' (stock cache)'] = optional_detail(lambda: camera_details(stock, cameras.get(role)))
    return fields


def add_live_details(stock, values, cache):
    for read in (lambda: live_details(stock.moonraker_port, cache), lambda: sysfs_details(stock),
                 lambda: nozzle_camera_power(stock), lambda: saved_belt_versions(stock.moonraker_port),
                 lambda: video_details(stock), lambda: scan_timeouts(stock)):
        fields = optional_detail(read)
        if isinstance(fields, dict):
            values.update(fields)
    if 'Bed control (configuration)' in values:
        values.pop('Bed MCU', None)


def support_snapshot(stock):
    snapshot = optional_detail(lambda: _support_snapshot(stock))
    return snapshot if isinstance(snapshot, dict) else {'Hardware information': 'unavailable'}


def _support_snapshot(stock):
    """Read stock identifiers before staging without contacting any controllers."""
    values = {}
    for key, pattern in [('model', r'F[0-9]{3}'), ('board', r'CR[A-Z0-9]{6,24}'), ('struct_ver', r'[0-9]{1,3}')]:
        values[key] = support_value(lambda: stock.command(['/usr/bin/keybox', '-r', key]),
                                    rf'^(?:\[sst\] )?{key} = ({pattern})$')
    values['Creality firmware'] = support_value(lambda: stock.command(['fw_printenv', '-n', 'version']),
                                               r'^V?[0-9]{1,4}(?:\.[0-9]{1,4}){2,4}$')
    values['LCD'] = support_value(lambda: stock.read('/proc/cmdline'),
                                  r'(?:^|\s)lcm_id=([a-z0-9_]{1,64})(?=\s|$)')
    values['Root slot'] = support_value(lambda: stock.read('/proc/cmdline'),
                                        r'(?:^|\s)root=/dev/mmcblk0p([67])(?=\s|$)')
    values['Root slot'] = {'6': 'A', '7': 'B'}.get(values['Root slot'], 'unknown')
    cache = inventory_cache(stock, '/tmp/.485_mcu_version')
    peripherals = optional_detail(lambda: rs485_records(cache, addresses=True))
    if isinstance(peripherals, dict):
        for group, versions in peripherals.items():
            values[group + ' (stock cache)'] = ', '.join(versions)
    details = optional_detail(lambda: peripheral_details(stock))
    if isinstance(details, dict):
        values.update(details)
    add_live_details(stock, values, cache)
    for group in RS485_GROUPS:
        if group == 'CFSs' and any(key.startswith('CFS T') for key in values) and cache.get(group) in ([], {}):
            continue
        if not isinstance(peripherals, dict) or group not in peripherals:
            values[group + ' (stock cache)'] = 'no entries' if cache.get(group) in ([], {}) else 'no valid scan data'
    values.update(hardware_details(stock))
    values.update(storage_geometry(stock))
    for bus in ('sdio', 'usb', 'i2c'):
        values[bus.upper()] = optional_detail(lambda: support_devices(stock, bus))
    add_openklipper_details(stock, values)
    return values


def support_report(snapshot, outcome, error=None):
    # Error text may include command arguments or paths. Keep it outside the shareable block.
    lines = ['--- Hardware report ---', 'Result: ' + outcome]
    if error is not None:
        text = str(error).lower()
        fields = ('panel', 'firmware version', 'sdio', 'wi-fi', 'broadcom', 'aic', 'filament',
                  'model', 'partition', 'root slot', 'boot', 'storage', 'checksum', 'package')
        lines.append('Check: ' + next((field for field in fields if field in text), 'other'))
    lines.extend(inventory_lines(snapshot))
    return '\n'.join(lines + report_footer())


ASSESSMENT_GROUPS = (
    ('Printer', ('model', 'board', 'struct_ver', 'Creality firmware', 'Running kernel', 'Root slot',
                 'Device tree compatible', 'Hardware information')),
    ('Display and touchscreen', ('LCD', 'Framebuffer mode', 'Touch input registered', 'I2C')),
    ('Microcontrollers', ('Main MCU', 'Main MCU (Klipper)', 'Main MCU (stock cache)', 'Nozzle MCU',
                          'Nozzle MCU (Klipper)', 'Nozzle MCU (stock cache)', 'Bed MCU', 'Bed MCU (stock cache)',
                          'Bed control (configuration)', 'Main MCU interface', 'Nozzle MCU interface', 'RS-485 interface')),
    ('Motors', ('Motor controller (Klipper)', 'Motor IDs reported (Klipper)', 'Motor addresses (matched)',
                'Motors (stock cache)', 'Extruder drive (configuration)',
                'Extruder motor', 'Extruder motor (stock cache)', 'Extruder motor ID (Klipper)',
                'Extruder (configuration)')),
    ('Belt controllers', ('Belt X (Klipper)', 'Belt Y (Klipper)', 'Belt X (last diagnostic)',
                          'Belt Y (last diagnostic)', 'Belts (stock cache)', 'BELT discovery (startup)')),
    ('Filament management', ('RFIDs (stock cache)', 'CFS T1 (Klipper)', 'CFS T2 (Klipper)', 'CFS T3 (Klipper)',
                             'CFS T4 (Klipper)', 'CFSs (stock cache)', 'CFS discovery (startup)')),
    ('Cameras', ('Chamber camera (stock cache)', 'Nozzle camera (stock cache)', 'Nozzle camera power (stock)')),
    ('Networking', ('SDIO', 'wlan0 link', 'eth0 link', 'K2 Unlocked Wi-Fi')),
    ('Storage', ('eMMC product', 'eMMC manufacturer', 'eMMC revision', 'eMMC sectors',
                 'eMMC sector unit', 'eMMC logical block size (bytes)', PARTITION_REPORT_STATUS)),
    ('USB devices', ('USB',)),
)


def assessment_fields(snapshot):
    """Use the same field order for fresh, persisted and replayed reports."""
    fields = {}
    for title, keys in ASSESSMENT_GROUPS:
        if title == 'Cameras':
            keys += tuple(sorted(k for k in snapshot if isinstance(k, str) and re.fullmatch(
                r'USB video at [0-9a-fA-F]{6,8}\.(?:usb|(?:ehci|ohci)[0-9]-controller)/[0-9.]{1,20}(?: [0-9.]+ Mbps)?', k)))
        group = {}
        for key in keys:
            value = snapshot.get(key)
            if title == 'Storage' and not valid_storage_detail(key, value):
                continue
            if isinstance(value, str) and re.fullmatch(r'[a-zA-Z0-9:_,.()!+^~ /\[\]-]{1,8192}', value):
                group[key] = value
        if title == 'Storage':
            add_partition_report_rows(snapshot, group)
        if group:
            fields[title] = group
    return fields


def inventory_lines(snapshot):
    lines = ['', '================ HARDWARE ASSESSMENT ================']
    names = {'F008': 'K2 Plus', 'F012': 'K2 Pro', 'F021': 'K2'}
    labels = {'model': 'Printer model', 'board': 'Mainboard', 'struct_ver': 'Hardware structure', 'Root slot': 'Active boot slot',
              'LCD': 'LCD panel', 'BELT discovery (startup)': 'Belt discovery (startup)'}
    for heading, fields in assessment_fields(snapshot).items():
        lines.extend(['', heading])
        for key, value in fields.items():
            if key == 'model' and value in names:
                value += ' (' + names[value] + ')'
            if key == 'Framebuffer mode' and re.fullmatch(r'[UDSV]:[0-9]+x[0-9]+p-[0-9]+', value):
                value = value[2:].replace('p-', ' @ ') + ' Hz'
            if key.endswith(' discovery (startup)') and value == 'timeout recorded':
                value = 'earlier scan timed out'
                if key.startswith('CFS') and any(k.startswith('CFS T') and v.startswith('connected') for k, v in fields.items()):
                    value += ', connection confirmed since then'
            if key == 'Extruder motor' and value == 'firmware not reported':
                value = 'no firmware version in stock cache'
            if value == 'no entries':
                value = 'No firmware records in startup scan'
            lines.append('  ' + labels.get(key, key) + ': ' + value)
    warning = cfs_warning(snapshot)
    if warning:
        lines.extend(['', warning])
    return lines + ['', '============== END HARDWARE ASSESSMENT ==============']


def report_footer():
    return [
        '--- End hardware report ---',
        '',
        'Help us track which hardware works and which needs support.',
        'Please submit a compatibility report on GitHub, even if everything worked.',
        'https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml',
        'Review the block above and paste it into the Hardware report field.',
        'GitHub issues are public. Keep full logs, ZIP files and backups private.',
    ]
# END GENERATED INVENTORY


def print_inventory(outcome):
    print(support_report(support_snapshot(Stock()), outcome), flush=True)


STOCK_TARGETS = {'F008': ('K2 Plus', (1, 1, 5, 5)), 'F012': ('K2 Pro', (1, 1, 8, 3)),
                 'F021': ('Base K2', None)}


def check_stock_target():
    """Run before downloading anything, including a locally supplied archive."""
    try:
        factory = subprocess.check_output(['/usr/bin/keybox', '-r', 'model'], timeout=10,
                                          stderr=subprocess.DEVNULL, text=True)
        records = re.findall(r'(?m)^(?:\[sst\] )?model = (.*)$', factory)
        if len(records) != 1 or records[0] not in STOCK_TARGETS:
            raise ValueError('Cannot identify a supported factory printer model.')
        model, minimum = STOCK_TARGETS[records[0]]
        if minimum is None:
            raise ValueError('Base K2 cannot install K2 Unlocked. Only the read-only compatibility '
                             'report is available.')
        version = subprocess.check_output(['fw_printenv', '-n', 'version'], timeout=10,
                                          stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.SubprocessError, UnicodeError) as error:
        raise ValueError('Cannot read the printer model or stock version. Run from stock Creality firmware.') from error
    if not re.fullmatch(r'V?[0-9]{1,4}(?:\.[0-9]{1,4}){2,3}', version):
        raise ValueError('Cannot determine the stock Creality firmware version.')
    parts = tuple(map(int, version.lstrip('V').split('.')))
    if parts + (0,) * (4 - len(parts)) < minimum:
        needed = '.'.join(map(str, minimum))
        raise ValueError(f'{model} has stock firmware {version}. Update Creality firmware to '
                         f'{needed} or later before continuing.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hardware-report', action='store_true', help='Show the hardware report without downloading firmware')
    parser.add_argument('--directory', type=Path, default=None)
    parser.add_argument('--release', help='Exact published firmware release tag, including prereleases')
    args = parser.parse_args()
    try:
        if args.release is not None:
            require(re.fullmatch(r'v\d+\.\d+\.\d+(?:-[A-Za-z0-9][A-Za-z0-9.-]*)?', args.release),
                    'Use a full release tag such as v0.1.0-alpha.1.')
        require(os.geteuid() == 0, 'Run setup from a root SSH session on the printer.')
        if args.hardware_report:
            print_inventory('Hardware report only')
            return
        try:
            check_stock_target()
        except ValueError:
            print_inventory('Hardware report only (installation blocked)')
            raise
        os.umask(0o077)
        destination = args.directory or DEFAULT_DIRECTORY
        managed = destination.absolute() == DEFAULT_DIRECTORY
        if managed:
            check_managed_installation(destination)
            destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if managed:
                check_managed_installation(destination)
                retain_launcher(destination)
            prepare(destination, args.release)
        finally:
            os.close(descriptor)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(1, 'Setup stopped: ' + str(error) + '\n')


if __name__ == '__main__':
    main()
