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
import sys
import time

DATA = Path('/data')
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
            raise Stop('Откройте simpleLED Cloud и нажмите «Настроить удалённый доступ». Затем повторите проверку.')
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
    digest = fingerprint(hello['ha_version'], address, [generation, snapshot])
    if not apply:
        with (directory / 'preview.json').open('x') as stream:
            json.dump(dict(digest=digest, checked=time.time()), stream)
        return (f'Проверка завершена без изменений. Сверьте {address}/32 с адресом прокси в журнале HA. '
                'При совпадении разрешите перезапуск и запустите помощник до конца отсчёта в основном приложении.')
    verify_preview(directory, digest)
    if agent_address(token) != (address, generation) or request(ws, 2, 'http/config') != snapshot:
        raise Stop('Адрес или настройки изменились. Повторите проверку.')
    verify_preview(directory, digest)
    (directory / 'preview.json').unlink()
    print('Проверьте запасной вход и новую ссылку после перезапуска. Подтвердите изменения в HA '
          'в течение пяти минут только при успехе. Иначе дождитесь отката.', flush=True)
    result = request(ws, 3, 'http/config/configure', config=config)
    if result.get('restart') is not True:
        raise Stop('Перезапуск не подтверждён. Проверьте настройки сети.')
    return 'После перезапуска проверьте оба входа и подтвердите настройки в HA в течение пяти минут.'


def consume(directory):
    marker = directory / 'consumed'
    options = json.loads((directory / 'options.json').read_text())
    if options['apply_and_restart'] is False:
        (directory / 'preview.json').unlink(missing_ok=True)
        marker.unlink(missing_ok=True)
        return False
    if options['apply_and_restart'] is not True:
        raise Stop('Проверьте параметры помощника.')
    try:
        marker.touch(exist_ok=False)
    except FileExistsError:
        raise Stop('Разрешение использовано. Отключите его и запустите проверку заново.') from None
    return True


def main():
    from websocket import create_connection

    os.umask(0o077)
    apply = consume(DATA)
    token = os.environ['SUPERVISOR_TOKEN']
    with closing(create_connection('ws://supervisor/core/websocket', timeout=8,
                                   http_no_proxy=['supervisor'], redirect_limit=0)) as ws:
        print(configure(ws, token, apply, DATA), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Stop as exc:
        sys.exit(str(exc))
    except Exception:
        sys.exit('Связь прервана или формат данных неизвестен. Проверьте настройки сети HA перед повтором.')
