#!/usr/bin/env python3
"""Interactive bot setup. No token in arguments, output, shell history or files."""
import argparse
import getpass
import json
import re
import sys
import urllib.error
import urllib.request
import warnings


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('discover', 'test'))
    args = parser.parse_args()
    if not sys.stdin.isatty():
        sys.exit('Run interactively in a terminal.')
    # Fail closed instead of falling back to an echoed password prompt.
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        token = getpass.getpass('Cassette bot token (hidden): ').strip()
    if not re.fullmatch(r'[0-9]{5,20}:[A-Za-z0-9_-]{20,100}', token):
        sys.exit('Invalid token format.')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def api(method, payload=None):
        request = urllib.request.Request(
            f'https://api.telegram.org/bot{token}/{method}',
            data=json.dumps(payload or {}).encode(),
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        try:
            with opener.open(request, timeout=10) as response:
                result = json.load(response)
        except urllib.error.HTTPError as error:
            # Never print the exception, URL or API response body.
            sys.exit(f'Telegram {method} failed (HTTP {error.code}).')
        except Exception:
            sys.exit(f'Telegram {method} failed (connection or response error).')
        if not isinstance(result, dict) or result.get('ok') is not True:
            sys.exit(f'Telegram {method} rejected the request.')
        return result.get('result')

    bot = api('getMe')
    print('Bot: @' + bot['username'])
    if args.action == 'discover':
        updates = api('getUpdates', {'timeout': 0, 'limit': 100})
        groups = set()
        for update in updates:
            for key in ('message', 'my_chat_member'):
                chat = update.get(key, {}).get('chat', {})
                chat_id = str(chat.get('id', ''))
                if chat.get('type') in ('group', 'supergroup') and re.fullmatch(r'-[1-9][0-9]{0,15}', chat_id):
                    groups.add(chat_id)
        if not groups:
            print('No group updates. Add the bot and send /start@' + bot['username'] + ' in the group, then retry.')
            return
        for chat_id in sorted(groups):
            print('Group CHAT_ID: ' + chat_id)
        return

    chat_id = input('Private group CHAT_ID: ').strip()
    if not re.fullmatch(r'-[1-9][0-9]{0,15}', chat_id):
        sys.exit('Expected a negative numeric group ID.')
    chat = api('getChat', {'chat_id': chat_id})
    if chat.get('type') not in ('group', 'supergroup') or chat.get('username') or chat.get('active_usernames'):
        sys.exit('Destination is not a private group. No message sent.')
    print('Group verified: ' + str(chat.get('title', '')).replace('\n', ' ').replace('\r', ' '))
    if input('Send one synthetic test message? [y/N]: ').lower() != 'y':
        return
    api('sendMessage', {'chat_id': chat_id, 'text': 'Cassette.by: test notification (no customer data).',
                        'protect_content': True, 'link_preview_options': {'is_disabled': True}})
    print('Telegram accepted the test message. Verify it in the private group.')


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit('Cancelled.')
    except Exception:
        sys.exit('Setup failed. No credentials printed.')
