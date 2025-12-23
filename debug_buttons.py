import asyncio, json, os
from telethon import TelegramClient
import socks

def build_proxy_tuple(proxy):
    if not proxy:
        return None
    import socks as _socks
    return (_socks.SOCKS5, proxy['host'], int(proxy['port']), True, proxy.get('username'), proxy.get('password'))

async def main():
    with open('accounts.json', 'r', encoding='utf-8') as f:
        accounts = json.load(f)
    acc = accounts[0] 
    session_path = os.path.join('sessions', acc['session'])
    proxy = build_proxy_tuple(acc.get('proxy'))
    client = TelegramClient(session_path, acc['api_id'], acc['api_hash'], proxy=proxy) if proxy else TelegramClient(session_path, acc['api_id'], acc['api_hash'])
    await client.start()
    chat = input("target chat (@username или id): ").strip()
    mid = input("message id (число) или пусто для последнего: ").strip()
    if mid == "":
        msgs = await client.get_messages(chat, limit=1)
        if not msgs:
            print("Сообщения не найдены")
            await client.disconnect()
            return
        msg = msgs[0]
    else:
        msg = await client.get_messages(chat, ids=int(mid))
    print("=== Сообщение ===")
    print("ID:", msg.id)
    print("Текст:", msg.message)
    print("Кнопки:")
    if not msg.buttons:
        print("Кнопок нет.")
    else:
        for row in msg.buttons:
            for button in row:
                print("----")
                print("Текст:", getattr(button, "text", None))
                print("URL:", getattr(button, "url", None))
                print("Data (callback):", getattr(button, "data", None))
    await client.disconnect()

if __name__ == '__main__':
    asyncio.run(main())
