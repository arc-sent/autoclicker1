# register_sessions.py
import asyncio, json, os
from telethon import TelegramClient
import socks

def build_proxy_tuple(proxy):
    if not proxy:
        return None
    typ = proxy.get('type','socks5').lower()
    if typ.startswith('socks'):
        return (socks.SOCKS5, proxy['host'], int(proxy['port']), True, proxy.get('username'), proxy.get('password'))
    return None

async def create_session(acc, sessions_dir='sessions'):
    os.makedirs(sessions_dir, exist_ok=True)
    session_path = os.path.join(sessions_dir, acc['session'])
    proxy_tuple = build_proxy_tuple(acc.get('proxy'))
    client = TelegramClient(session_path, acc['api_id'], acc['api_hash'], proxy=proxy_tuple) if proxy_tuple else TelegramClient(session_path, acc['api_id'], acc['api_hash'])
    print(f"Создаём сессию {acc['session']} для номера {acc['phone']} (session file: {session_path})")
    try:
        await client.start(phone=acc['phone'])
        me = await client.get_me()
        print(f"Успешно: вошли как {me.username or me.first_name} (id={me.id})")
    except Exception as e:
        print("Ошибка при логине:", e)
    finally:
        await client.disconnect()

async def main():
    with open('accounts.json', 'r', encoding='utf-8') as f:
        accounts = json.load(f)
    for acc in accounts:
        await create_session(acc)

if __name__ == '__main__':
    asyncio.run(main())
