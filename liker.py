import asyncio, json, os, random, time, traceback
from telethon import TelegramClient
from telethon.tl.functions.messages import GetBotCallbackAnswerRequest
from telethon.errors import FloodWaitError, RPCError
import socks

STATE_FILE = 'state.json'
SESSIONS_DIR = 'sessions'
STOP_TEXT = "Недостаточно лайков 💔"

def build_proxy_tuple(proxy):
    if not proxy:
        return None
    return (socks.SOCKS5, proxy['host'], int(proxy['port']), True, proxy.get('username'), proxy.get('password'))

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_state(state):
    with open(STATE_FILE, 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

async def find_target_message(client, cfg):
    async for m in client.iter_messages(cfg['target_chat'], limit=100):
        if getattr(m, 'buttons', None):
            for row in m.buttons:
                for button in row:
                    bdata = getattr(button, 'data', b'')
                    if bdata and (
                        bdata.lower().startswith(cfg['like_data_substring'].encode())
                        or bdata.lower() == b'show_relevant_profile'
                    ):
                        print(f"[DEBUG] Найдено сообщение с кнопкой: ID {m.id}")
                        return m
    print("[DEBUG] Сообщение с кнопкой не найдено")
    return None

async def try_click_like(client, cfg, message):
    if not message or not getattr(message, 'buttons', None):
        return False, "no_buttons"

    peer = await client.get_input_entity(cfg['target_chat'])
    like_button = None
    skip_button = None

    for row in message.buttons:
        for button in row:
            bdata = getattr(button, 'data', None)
            if bdata:
                if bdata.lower().startswith(cfg['like_data_substring'].encode()):
                    like_button = button
                elif bdata.lower() == b'show_relevant_profile':
                    skip_button = button

    target_button = like_button or skip_button
    if not target_button:
        return False, "no_target_button"

    try:
        await client(GetBotCallbackAnswerRequest(
            peer=peer,
            msg_id=message.id,
            data=target_button.data
        ))
        return True, f"clicked_{target_button.text}"
    except FloodWaitError as e:
        return False, f"flood_{e.seconds}"
    except Exception as e:
        traceback.print_exc()
        return False, f"err_{e}"

async def account_worker(acc, cfg, stop_at, state):
    session_path = os.path.join(SESSIONS_DIR, acc['session'])
    proxy = build_proxy_tuple(acc.get('proxy'))

    client = TelegramClient(
        session_path,
        acc['api_id'],
        acc['api_hash'],
        proxy=proxy
    )

    await client.connect()
    if not await client.is_user_authorized():
        print(f"[{acc['session']}] НЕ авторизован")
        await client.disconnect()
        return

    print(f"[{acc['session']}] Воркер запущен")
    likes_done = 0
    state.setdefault(acc['session'], [])

    while likes_done < cfg.get('max_likes_per_account', 3) and time.time() < stop_at:
        try:
            msg = await find_target_message(client, cfg)

            # ❗ ЕСЛИ СООБЩЕНИЕ С КНОПКОЙ НЕ НАЙДЕНО — ВЫЗЫВАЕМ /search
            if not msg:
                print(f"[{acc['session']}] Нет сообщений с кнопками — отправляю /search")
                await client.send_message(cfg['target_chat'], '/search')

            else:
                # ⛔ ОСТАНОВКА ПО ЛИМИТУ ЛАЙКОВ
                if isinstance(msg.text, str) and msg.text.startswith(STOP_TEXT):
                    print(f"[{acc['session']}] '{STOP_TEXT}' — воркер остановлен")
                    break

                if msg.id in state[acc['session']]:
                    print(f"[{acc['session']}] Сообщение {msg.id} уже обработано")
                else:
                    ok, reason = await try_click_like(client, cfg, msg)
                    if ok:
                        likes_done += 1
                        state[acc['session']].append(msg.id)
                        save_state(state)
                        print(f"[{acc['session']}] Лайк успешно ({likes_done})")
                    else:
                        print(f"[{acc['session']}] Ошибка: {reason}")

        except FloodWaitError as e:
            print(f"[{acc['session']}] FloodWait {e.seconds}s")
            await asyncio.sleep(e.seconds + 5)
        except RPCError:
            traceback.print_exc()
        except Exception:
            traceback.print_exc()

        await asyncio.sleep(
            random.uniform(cfg.get('min_delay', 60), cfg.get('max_delay', 180))
            + random.uniform(0.5, 3.5)
        )

    await client.disconnect()
    print(f"[{acc['session']}] Воркер завершён. Лайков: {likes_done}")

async def main():
    with open('config.json', 'r', encoding='utf-8') as f:
        cfg = json.load(f)
    with open('accounts.json', 'r', encoding='utf-8') as f:
        accounts = json.load(f)

    state = load_state()
    stop_at = time.time() + cfg.get('runtime_seconds', 3600)

    tasks = []
    for acc in accounts:
        tasks.append(asyncio.create_task(account_worker(acc, cfg, stop_at, state)))
        await asyncio.sleep(random.uniform(1, 4))

    await asyncio.gather(*tasks)

if __name__ == '__main__':
    asyncio.run(main())
