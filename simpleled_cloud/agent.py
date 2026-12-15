"""Outbound registration, heartbeat and optional managed connection. Never follow redirects with credentials."""
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address, IPv4Network
from datetime import datetime, timezone
import logging
import time
from threading import Thread, Lock, Event
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
from urllib.parse import urlencode

VERSION = '0.6.5'
HOST = 'api.cloud.simpleled.pt'
PATH = '/api/v1/agent/heartbeat'
DATA = Path('/data')
APP_NET = IPv4Network('172.30.33.0/24')


def is_home_assistant(port):
    # Only public HA endpoints on the fixed local service. Never forward credentials.
    connection = HTTPConnection('homeassistant', port, timeout=2)
    try:
        connection.request('GET', '/auth/providers')
        response = connection.getresponse()
        if response.status != 200 or response.headers.get_content_type() != 'application/json':
            return False
        raw = response.read(16385)
        if len(raw) > 16384:
            return False
        providers = json.loads(raw)
        if isinstance(providers, dict):
            providers = providers.get('providers')
        return (isinstance(providers, list) and bool(providers)
                and all(isinstance(item, dict) and isinstance(item.get('type'), str)
                        and isinstance(item.get('name'), str) for item in providers)
                and any(item['type'] == 'homeassistant' for item in providers))
    except (OSError, HTTPException, ValueError, RecursionError):
        return False
    finally:
        connection.close()


def detect_port():
    matches = [port for port in (8123, 80) if is_home_assistant(port)]
    return matches[0] if len(matches) == 1 else None


def send(token, code='', receive=None, info=None, *, unknown=False):
    port = detect_port() if receive and not code and not unknown else None
    connection = HTTPSConnection(HOST, timeout=12)
    try:
        connection.request('POST', PATH, urlencode({'code': code}) if code else '', {
            'Authorization': 'Bearer ' + token,
            'X-Agent-Version': VERSION,
            **({'X-Agent-HA-Port': str(port)} if port else {}),
            **({'X-Agent-Access': '1' if receive else '0'} if not code and info and not unknown else
               {'X-Agent-Access': '1'} if receive and not code else {}),
            'Content-Type': 'application/x-www-form-urlencoded',
        })
        response = connection.getresponse()
        if response.status == 200:
            payload = json.loads(response.read(2049))
            if isinstance(payload, dict) and 'site' in payload:
                name = payload.pop('site')
                if not isinstance(name, str) or len(name) > 120:
                    return 'retry'
                if info:
                    info(name)
            if payload == {'state': 'paired'}:
                return 'paired'
            if (receive and not code and isinstance(payload, dict)
                    and set(payload) == {'state', 'access'} and payload['state'] == 'paired'):
                data = payload['access']
                if data is not None:
                    if not valid_access(data):
                        return 'retry'
                    receive(data)
                return 'paired'
        if response.status == 403 and json.loads(response.read(256)) == {'error': 'invalid_credentials'}:
            return 'denied'
        logging.warning('Cloud request failed (HTTP %d)', response.status)
        return 'retry'
    except (OSError, HTTPException, ValueError) as error:
        logging.warning('Cloud request failed (%s)', type(error).__name__)
        return 'retry'
    finally:
        connection.close()


def identity(directory):
    path = directory / 'agent.key'
    if not path.exists():
        with open(path, 'x', encoding='ascii', opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
            f.write(secrets.token_hex(32))
    key = path.read_text(encoding='ascii')
    if not re.fullmatch('[a-f0-9]{64}', key):
        raise ValueError('Invalid local identity')
    return key


def normalize_code(value):
    return re.sub(r'[\s-]', '', value).upper()


def connect(directory, code, submit=send):
    path = directory / 'agent.key'
    if path.exists():
        result = submit(identity(directory))
        if result != 'denied':
            return result
    code = normalize_code(code)
    if not re.fullmatch('[2-9A-HJ-NP-Z]{12}', code):
        return 'denied'
    # Rotate an unrecognized identity before any new enrollment.
    if path.exists():
        path.unlink()
    return submit(identity(directory), code)


def valid_access(data):
    return (isinstance(data, dict) and set(data) == {'id', 'secret'}
            and isinstance(data['id'], str) and isinstance(data['secret'], str)
            and re.fullmatch('[a-z0-9]{15}', data['id'])
            and re.fullmatch('[a-z0-9]{48}', data['secret']))


class Connector:
    """One child process with a fixed endpoint and no persistent configuration."""

    def __init__(self):
        self.child = None
        self.current = None

    def stop(self):
        if self.child is not None and self.child.poll() is None:
            self.child.terminate()
            try:
                self.child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.child.kill()
                self.child.wait()
        self.child = None
        self.current = None

    def update(self, access):
        if not valid_access(access):
            self.stop()
            return
        if self.child is not None and self.child.poll() is None and access == self.current:
            return
        self.stop()
        config = dict(access, endpoint='https://access.cloud.simpleled.pt', disableClients=True)
        fd = os.memfd_create('connection', os.MFD_CLOEXEC)
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, json.dumps(config).encode('ascii'))
            os.lseek(fd, 0, os.SEEK_SET)
            self.child = subprocess.Popen(
                ['/usr/local/bin/newt'], pass_fds=(fd,),
                env={'HOME': '/tmp', 'CONFIG_FILE': f'/proc/self/fd/{fd}',
                     'NEWT_SYSTEM_SUBSTRATE': 'CONTAINER'},
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.current = access
        finally:
            os.close(fd)


def cycle(directory, code, enabled, connector):
    grants = []
    def submit(token, invitation=''):
        return send(token, invitation, grants.append if enabled else None)
    status = connect(directory, code, submit)
    connector.update(grants[0] if enabled and status == 'paired' and grants else None)
    return status


def local_access(directory):
    if not (directory / 'agent.key').exists():
        return False
    try:
        value = (directory / 'remote-access').read_bytes()
        return {b'on': True, b'off': False}.get(value)
    except FileNotFoundError:
        pass
    try:
        options = json.loads((directory / 'options.json').read_text())
    except (FileNotFoundError, ValueError):
        return None
    legacy = options.get('allow_remote_access') if isinstance(options, dict) else None
    if isinstance(legacy, bool):
        save_access(directory, legacy)
        return legacy
    # Missing migration data must neither grant access nor revoke an owner request.
    return None


def save_access(directory, enabled):
    pending = directory / 'remote-access.tmp'
    pending.write_text('on' if enabled else 'off')
    pending.replace(directory / 'remote-access')


class Runtime:
    def __init__(self, directory, enabled):
        self.directory = directory
        self.unknown = enabled is None
        self.enabled = enabled is True
        self.connector = Connector()
        self.lock = Lock()
        self.wake = Event()
        self.updated = time.monotonic()
        self.code = ''
        self.pending_access = False
        self.logged_address = None
        self.setup_until = 0
        self.setup_id = ''
        self.browser_session = False
        self.info = dict(version=VERSION, state='checking', name='', seen=None,
                         allowed=self.enabled, running=False)

    def setup(self, action=None):
        # A local generation ID binds preview and confirmation. It grants no HA access.
        with self.lock:
            now = time.monotonic()
            if (action == 'cancel' or not self.enabled or self.info['state'] != 'paired'
                    or not self.info['running'] or now - self.updated >= 150
                    or self.connector.child is None or self.connector.child.poll() is not None):
                self.setup_until = 0
            elif action == 'browser' or (action == 'start' and now >= self.setup_until):
                self.browser_session = action == 'browser'
                self.setup_until = now + 600
                self.setup_id = secrets.token_hex(16)
            if now >= self.setup_until or self.browser_session != (action in ('browser', 'verify')):
                return '', 0
            return self.setup_id, max(1, int(self.setup_until - now))

    def report_address(self, local_ip):
        # Use the local end of the Supervisor ingress socket, never a request header.
        try:
            address = IPv4Address(local_ip)
        except ValueError:
            return
        if address not in APP_NET or address in (APP_NET.network_address, APP_NET.broadcast_address):
            return
        with self.lock:
            if self.enabled and self.info['state'] == 'paired' and self.logged_address != address:
                logging.info('simpleLED Cloud | IPv4: %s', address)
                self.logged_address = address

    def _save_access(self, enabled):
        save_access(self.directory, enabled)
        self.unknown = False
        self.enabled = self.info['allowed'] = enabled

    def set_access(self, enabled):
        with self.lock:
            if self.info['state'] != 'paired':
                return False
            self._save_access(enabled)
            if not enabled:
                self.setup_until = 0
                self.connector.stop()
                self.info['running'] = False
            self.wake.set()
            return True

    def enroll(self, code):
        code = normalize_code(code)
        with self.lock:
            if self.info['state'] not in ('waiting', 'denied') or not re.fullmatch('[2-9A-HJ-NP-Z]{12}', code):
                return False
            self.code = code
            self.pending_access = False
            self.info['state'] = 'checking'
            self.wake.set()
            return True

    def tick(self):
        with self.lock:
            code = self.code
        grants, names = [], []
        def submit(key, invitation=''):
            if invitation:
                # Only a new pairing action authorizes this fresh local key.
                with self.lock:
                    self.pending_access = True
            with self.lock:
                enabled, unknown = self.enabled, self.unknown
            if unknown:
                return send(key, invitation, None, names.append, unknown=True)
            return send(key, invitation, grants.append if enabled else None, names.append)
        if not code and not (self.directory/'agent.key').exists():
            state = 'waiting'
        else:
            state = connect(self.directory, code, submit)
        with self.lock:
            if code != self.code:
                return
            if self.pending_access and state == 'paired':
                self._save_access(True)
            try:
                self.connector.update(grants[0] if self.enabled and grants and state == 'paired' else None)
            except OSError as error:
                self.connector.stop()
                logging.error('Connection startup failed (%s)', type(error).__name__)
            if state != 'retry':
                self.code = ''
                self.pending_access = False
            previous = self.info['state']
            self.info.update(state=state, running=self.connector.child is not None)
            if state != 'paired' or not self.info['running']:
                self.setup_until = 0
            if state == 'paired':
                self.info['seen'] = datetime.now(timezone.utc).isoformat()
                self.info['name'] = names[0] if names else ''
            if state == 'denied':
                self.info.update(name='', seen=None)
            if state != previous:
                logging.info('Cloud state: %s', state)
            self.updated = time.monotonic()


class Panel(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data=b'', kind='application/json'):
        self.send_response(status)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        if self.path.partition('?')[0] == '/connect.html':
            self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; "
                             "style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; "
                             "base-uri 'none'; form-action 'none'")
        self.send_header('Content-Type', kind)
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def trusted(self):
        return self.client_address[0] == '172.30.32.2'

    def do_GET(self):
        runtime = self.server.runtime
        if self.path == '/health':
            return self.reply(200 if time.monotonic()-runtime.updated < 150 else 503)
        if self.path == '/setup/check' and IPv4Address(self.client_address[0]) in APP_NET:
            generation, _ = runtime.setup()
            if not generation:
                return self.reply(409)
            return self.reply(200, generation.encode('ascii'), 'text/plain')
        if not self.trusted():
            return self.reply(403)
        page = self.path.partition('?')[0]
        if page in ('/connect.html', '/connect.js'):
            asset = Path(__file__).with_name(page[1:])
            kind = 'text/javascript' if page.endswith('.js') else 'text/html'
            return self.reply(200, asset.read_bytes(), kind + '; charset=utf-8')
        if self.path == '/status':
            runtime.report_address(self.connection.getsockname()[0])
            _, remaining = runtime.setup()
            with runtime.lock:
                data = json.dumps(dict(runtime.info, setup_seconds=remaining)).encode()
            return self.reply(200, data)
        if self.path in ('/', '/icon.png'):
            file = Path(__file__).with_name('icon.png' if self.path != '/' else 'panel.html')
            return self.reply(200, file.read_bytes(), 'image/png' if self.path != '/' else 'text/html; charset=utf-8')
        self.reply(404)

    def do_POST(self):
        if self.path in ('/connect/start', '/connect/check'):
            if (not self.trusted() or self.headers.get('X-Cloud-Action') != 'connect'
                    or 'Transfer-Encoding' in self.headers or self.headers.get('Content-Length', '0') != '0'):
                return self.reply(403)
            address = IPv4Address(self.connection.getsockname()[0])
            if address not in APP_NET or address in (APP_NET.network_address, APP_NET.broadcast_address):
                return self.reply(409)
            runtime = self.server.runtime
            generation, _ = runtime.setup('browser' if self.path.endswith('/start') else 'verify')
            if not generation:
                return self.reply(409)
            return self.reply(200, json.dumps(dict(address=str(address), generation=generation,
                                                   name=runtime.info['name'])).encode())
        if self.path in ('/setup/start', '/setup/cancel'):
            if (not self.trusted() or self.headers.get('X-Cloud-Action') != 'setup'
                    or 'Transfer-Encoding' in self.headers or self.headers.get('Content-Length', '0') != '0'):
                return self.reply(403)
            action = self.path.rsplit('/', 1)[1]
            generation, _ = self.server.runtime.setup(action)
            return self.reply(204 if generation or action == 'cancel' else 409)
        if self.path in ('/access/on', '/access/off'):
            if (not self.trusted() or self.headers.get('X-Cloud-Action') != 'access'
                    or 'Transfer-Encoding' in self.headers or self.headers.get('Content-Length', '0') != '0'):
                return self.reply(403)
            return self.reply(204 if self.server.runtime.set_access(self.path == '/access/on') else 409)
        if (not self.trusted() or self.path != '/pair' or self.headers.get('X-Cloud-Action') != 'pair-access'
                or 'Transfer-Encoding' in self.headers):
            return self.reply(403)
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 64:
                return self.reply(400)
            code = self.rfile.read(length).decode('ascii')
        except ValueError:
            return self.reply(400)
        self.reply(202 if self.server.runtime.enroll(code) else 409)


def main():
    os.umask(0o077)
    logging.Formatter.converter = time.gmtime
    logging.basicConfig(level=logging.INFO, format='%(asctime)s UTC %(levelname)s %(message)s')
    runtime = Runtime(DATA, local_access(DATA))
    stop = Event()
    def finish(*args):
        stop.set()
        runtime.wake.set()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, finish)
    with ThreadingHTTPServer(('0.0.0.0', 8099), Panel) as server:
        server.runtime = runtime
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            while not stop.is_set():
                runtime.wake.clear()
                enrolling = bool(runtime.code)
                runtime.tick()
                if not stop.is_set():
                    state = runtime.info['state']
                    delay = 2 if enrolling and state == 'paired' else 30 if state == 'retry' else 45
                    runtime.wake.wait(delay)
        finally:
            runtime.connector.stop()
            server.shutdown()


if __name__ == '__main__':
    main()
