"""One-shot, local-only proxy setup for Home Assistant OS."""
from contextlib import closing
from hashlib import sha256
from http.client import HTTPConnection
from ipaddress import IPv4Address, IPv4Network, ip_network
import json
import os
from pathlib import Path
import re
import socket
import secrets
from http.server import BaseHTTPRequestHandler, HTTPServer
from tempfile import TemporaryDirectory
import time

PREVIEW_SECONDS = 600
APP_NET = IPv4Network('172.30.33.0/24')
HTTP_FIELDS = set('server_host server_port ssl_certificate ssl_peer_certificate '
                  'ssl_peer_certificate_remote ssl_key cors_allowed_origins '
                  'use_x_forwarded_for trusted_proxies login_attempts_threshold '
                  'ip_ban_enabled ssl_profile use_x_frame_options'.split())


class Stop(Exception):
    """Only operator-safe messages may be printed."""


def agent_address(token):
    with closing(HTTPConnection('supervisor', timeout=5)) as client:
        client.request('GET', '/addons/self/info', headers={'Authorization': 'Bearer ' + token})
        response = client.getresponse()
        if response.status != 200:
            raise Stop('Не удалось проверить источник установки.')
        slug = json.loads(response.read(131072))['data']['slug']
    match = re.fullmatch(r'([a-f0-9]{8})_simpleled_proxy_setup', slug)
    if not match:
        raise Stop('Требуется установка из репозитория simpleLED Cloud.')
    hostname = match[1] + '-simpleled-cloud'
    addresses = set(socket.gethostbyname_ex(hostname)[2])
    if len(addresses) != 1:
        raise Stop('Не удалось определить единственный адрес приложения.')
    address = IPv4Address(addresses.pop())
    if address not in APP_NET or address in (APP_NET.network_address, APP_NET.broadcast_address):
        raise Stop('Неизвестная сеть приложения.')
    with closing(HTTPConnection(str(address), 8099, timeout=5)) as client:
        client.request('GET', '/setup/check')
        reply = client.getresponse()
        generation = reply.read(33)
        if reply.status != 200 or not re.fullmatch(rb'[a-f0-9]{32}', generation):
            raise Stop('В simpleLED Cloud откройте настройку при ошибке 400 и начните проверку. Вернитесь сюда и нажмите «Проверить снова».')
    return address, generation.decode('ascii')


def plan(state, address):
    if state.get('revert_at') is not None:
        raise Stop('Идёт проверка новых настроек HTTP. Проверьте оба входа до истечения таймера HA. '
                   'При ошибке не подтверждайте изменения и дождитесь отката.')
    if (state.get('pending') or {}).get('error'):
        raise Stop('Home Assistant сообщил об ошибке пробных настроек. Проверьте раздел сети до новой попытки.')
    if state.get('active_config_type') != 'stable' or state['pending'] is not None:
        raise Stop('Сначала проверьте незавершённые настройки HTTP в Home Assistant.')
    config = state['stable'].copy()
    if config.pop('error', None) or config.pop('error_message', None):
        raise Stop('Обнаружена ошибка настроек HTTP.')
    config.pop('created_at', None)
    if config.keys() - HTTP_FIELDS or config.get('server_port') != 8123 or 'ssl_certificate' in config:
        raise Stop('Эта конфигурация HTTP требует отдельной проверки.')
    proxies = config.get('trusted_proxies', [])
    enabled = config.get('use_x_forwarded_for', False)
    if type(enabled) is not bool or not isinstance(proxies, list) or not all(isinstance(p, str) for p in proxies):
        raise Stop('Неизвестный формат настроек прокси.')
    networks = [ip_network(p) for p in proxies]
    if proxies and not enabled:
        raise Stop('Включение старого списка прокси требует отдельной проверки.')
    if any(address in network for network in networks):
        return None
    return dict(config, use_x_forwarded_for=True, trusted_proxies=[*proxies, f'{address}/32'])


def request(ws, number, command, **fields):
    ws.send(json.dumps(dict(id=number, type=command, **fields)))
    reply = json.loads(ws.recv())
    if reply.get('type') != 'result' or reply.get('id') != number or reply.get('success') is not True:
        raise Stop('Home Assistant отклонил запрос. Проверьте настройки HTTP.')
    return reply['result']


def fingerprint(version, address, snapshot):
    payload = json.dumps([version, str(address), snapshot], sort_keys=True, allow_nan=False)
    return sha256(payload.encode()).hexdigest()


def verify_preview(directory, digest):
    try:
        preview = json.loads((directory / 'preview.json').read_text())
        if (preview['digest'] == digest
                and 0 <= time.time() - preview['checked'] < PREVIEW_SECONDS):
            return
    except (OSError, ValueError, TypeError, KeyError):
        pass
    raise Stop('Нет актуальной проверки адреса и настроек. Выключите разрешение и повторите проверку.')


def verify_log(records, address):
    # Core groups distinct messages under a single timestamp. Reject ambiguity.
    candidates = [row for row in records
                  if row.get('name') == 'homeassistant.components.http.forwarded'
                  and any('untrusted proxy' in line for line in row['message'])]
    latest = max(candidates, key=lambda row: row['timestamp'], default=None)
    if not latest or not 0 <= time.time() - latest['timestamp'] < PREVIEW_SECONDS:
        raise Stop('Откройте ссылку из карточки объекта. Если вход работает, настройка не нужна. '
                   'При ошибке 400 вернитесь сюда и нажмите «Проверить снова».')
    if latest['message'] != [f'Received X-Forwarded-For header from an untrusted proxy {address}']:
        raise Stop('Не удалось однозначно подтвердить адрес приложения. Изменения заблокированы.')


def configure(ws, token, apply, directory):
    hello = json.loads(ws.recv())
    if hello.get('type') != 'auth_required' or not re.fullmatch(r'2026\.12\.\d+', hello.get('ha_version', '')):
        raise Stop('Для этой версии Home Assistant автоматическая настройка пока недоступна.')
    ws.send(json.dumps(dict(type='auth', access_token=token)))
    if json.loads(ws.recv()).get('type') != 'auth_ok':
        raise Stop('Home Assistant не предоставил доступ.')
    address, generation = agent_address(token)
    snapshot = request(ws, 1, 'http/config')
    config = plan(snapshot, address)
    if config is None:
        return 'Адрес уже разрешён. Перезапуск не требуется.'
    verify_log(request(ws, 2, 'system_log/list'), address)
    digest = fingerprint(hello['ha_version'], address, [generation, snapshot])
    if not apply:
        with (directory / 'preview.json').open('x') as stream:
            json.dump(dict(digest=digest, checked=time.time()), stream)
        return (f'Home Assistant отклонил запрос от simpleLED Cloud. Адрес совпадает. '
                f'Добавим {address}/32 в доверенные прокси и разрешим передачу адреса клиента. '
                'Прежние правила сохранятся.')
    verify_preview(directory, digest)
    if agent_address(token) != (address, generation) or request(ws, 3, 'http/config') != snapshot:
        raise Stop('Адрес или настройки изменились. Повторите проверку.')
    verify_preview(directory, digest)
    (directory / 'preview.json').unlink()
    print('Проверьте запасной вход и новую ссылку после перезапуска. Подтвердите изменения в HA '
          'в течение пяти минут только при успехе. Иначе дождитесь отката.', flush=True)
    result = request(ws, 4, 'http/config/configure', config=config)
    if result.get('restart') is not True:
        raise Stop('Перезапуск не подтверждён. Проверьте настройки сети.')
    return 'После перезапуска проверьте оба входа и подтвердите настройки в HA в течение пяти минут.'


def run_check(directory, apply):
    from websocket import create_connection

    with closing(create_connection('ws://supervisor/core/websocket', timeout=8,
                                   http_no_proxy=['supervisor'], redirect_limit=0)) as ws:
        return configure(ws, os.environ['SUPERVISOR_TOKEN'], apply, directory)


class Wizard:
    def __init__(self, directory):
        self.directory = directory
        self.deadline = time.monotonic() + 600
        self.nonce = None
        self.finished = False

    def action(self, path, key):
        if self.finished or time.monotonic() >= self.deadline:
            return dict(done=True, message='Сеанс завершён. Откройте настройку заново.')
        if path == '/cancel' and key == 'cancel':
            self.finished = True
            return dict(done=True, message='Настройка отменена. Изменений нет.')
        apply = path == '/apply'
        if apply and self.nonce and key == self.nonce:
            self.finished = True
        elif path != '/preview' or key != 'preview':
            return dict(message='Обновите проверку перед подтверждением.')
        self.nonce = None
        receipt = self.directory / 'preview.json'
        try:
            if not apply:
                receipt.unlink(missing_ok=True)
            message = run_check(self.directory, apply)
            if not apply and receipt.exists():
                self.nonce = secrets.token_hex(24)
            else:
                self.finished = True
        except Stop as exc:
            message = str(exc)
        except Exception:
            message = ('Связь прервалась. Проверьте оба входа и состояние сети HA до повторной попытки.'
                       if apply else 'Проверка недоступна. Убедитесь, что оба приложения работают.')
        return dict(done=self.finished, message=message, nonce=self.nonce)


class Panel(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def serve(self):
        if self.client_address[0] != '172.30.32.2':
            return self.send_error(403)
        if self.command == 'GET' and self.path == '/':
            body = Path(__file__).with_name('wizard.html').read_bytes()
            mime = 'text/html'
        elif self.command == 'POST' and self.headers.get('X-Setup'):
            result = self.server.wizard.action(self.path, self.headers['X-Setup'])
            body = json.dumps(result).encode()
            mime = 'application/json'
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = serve


class IngressServer(HTTPServer):
    def verify_request(self, request, client_address):
        return client_address[0] == '172.30.32.2'


def main():
    os.umask(0o077)
    with TemporaryDirectory() as folder, IngressServer(('0.0.0.0', 8099), Panel) as server:
        server.timeout = 1
        server.wizard = wizard = Wizard(Path(folder))
        print('Откройте веб-интерфейс помощника для проверки. Изменения требуют подтверждения.')
        while not wizard.finished and time.monotonic() < wizard.deadline:
            server.handle_request()


if __name__ == '__main__':
    main()
