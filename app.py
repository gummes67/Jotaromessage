import os
import json
import hmac
import hashlib
import sqlite3
import threading
import time
from urllib.parse import parse_qsl

from flask import Flask, request, jsonify, render_template_string
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "data.sqlite3"))
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
WEBAPP_URL = os.environ.get("WEBAPP_URL", "").strip()
ADMIN_ID = os.environ.get("ADMIN_ID", "").strip()

app = Flask(__name__)
bot = telebot.TeleBot(BOT_TOKEN) if BOT_TOKEN else None

PAGE = r"""
<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>Jotaro</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{--bg:#0c0b12;--panel:#171522;--panel2:#201d2e;--purple:#9b6cff;--text:#f5f2ff;--muted:#9690a8}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 50% -15%,#38245c 0%,var(--bg) 48%);color:var(--text);font:15px Arial,sans-serif;min-height:100vh}
.wrap{max-width:520px;margin:auto;padding:22px 16px 100px}.top{display:flex;justify-content:space-between;align-items:center;margin:5px 2px 22px}
.brand{font-size:20px;font-weight:800;letter-spacing:.3px}.badge{color:#cdb9ff;background:#30234a;padding:8px 12px;border-radius:20px;font-size:12px}
.hero{background:linear-gradient(135deg,#342052,#1b1728 70%);border:1px solid #574078;border-radius:22px;padding:24px 20px;box-shadow:0 12px 40px #0005;animation:rise .55s ease both}
.label{color:#c3b5dc;font-size:13px}.balance{font-size:38px;font-weight:800;margin:10px 0 4px}.balance span{color:#c5a8ff}.muted{color:var(--muted);font-size:13px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:16px}.card{background:var(--panel);border:1px solid #292537;border-radius:18px;padding:17px;min-height:102px;animation:rise .5s ease both}
.card b{display:block;font-size:16px;margin-bottom:8px}.section{margin-top:25px;font-size:18px;font-weight:750}.wide{margin-top:12px;background:var(--panel);border:1px solid #292537;border-radius:18px;padding:18px}
button{border:0;color:white;background:linear-gradient(100deg,#8252d6,#a16cff);padding:13px 16px;border-radius:13px;font-weight:700;width:100%;font-size:14px;cursor:pointer;transition:transform .15s,filter .15s}
button:active{transform:scale(.97);filter:brightness(1.2)}input,textarea{width:100%;background:#100f18;border:1px solid #393248;border-radius:12px;padding:13px;color:white;margin:8px 0 12px;font:inherit}
.nav{position:fixed;bottom:0;left:0;right:0;background:#11101aee;backdrop-filter:blur(18px);border-top:1px solid #302b3c;display:flex;justify-content:center;z-index:5}
.navinner{width:100%;max-width:520px;display:flex;justify-content:space-around;padding:10px 4px calc(10px + env(safe-area-inset-bottom))}
.nav button{background:transparent;color:#8f899f;width:20%;padding:8px 2px;font-size:11px;font-weight:600}.nav button.active{color:#c4a7ff}.nav .ico{display:block;font-size:19px;margin-bottom:5px}
.page{display:none;animation:page .25s ease}.page.active{display:block}.notice{padding:13px;border-radius:13px;background:#211c30;color:#cbb9ed;font-size:13px;line-height:1.45}
@keyframes rise{from{opacity:0;transform:translateY(13px)}to{opacity:1;transform:translateY(0)}}
@keyframes page{from{opacity:0;transform:translateX(8px)}to{opacity:1;transform:translateX(0)}}
</style>
</head>
<body>
<div class="wrap">
 <div class="top"><div class="brand">JOTARO</div><div class="badge" id="status">Telegram Mini App</div></div>
 <section class="page active" id="home">
  <div class="hero"><div class="label">Баланс Stars</div><div class="balance"><span id="balance">0</span></div><div class="muted">Ваш внутренний баланс приложения</div></div>
  <div class="grid"><div class="card"><b id="refCount">0</b><div class="muted">Приглашено друзей</div></div><div class="card"><b id="earned">0</b><div class="muted">Начислено Stars</div></div></div>
  <div class="section">Добро пожаловать</div><div class="wide"><div class="notice">Здесь будут отображаться ваш баланс, приглашения и обновления проекта.</div></div>
 </section>
 <section class="page" id="earn">
  <div class="section">Приглашения</div><div class="wide"><div class="muted">Ваша реферальная ссылка</div><input id="refLink" readonly value="Загрузка..."><button onclick="copyRef()">Скопировать ссылку</button></div>
  <div class="wide"><b>Статистика</b><p class="muted">Приглашённые пользователи: <b id="refCount2">0</b></p><p class="muted">Начислено: <b id="earned2">0 Stars</b></p></div>
 </section>
 <section class="page" id="mail">
  <div class="section">Рассылка</div><div class="wide"><div class="notice">Раздел предназначен для уведомлений. Сообщения могут получать только пользователи, которые сами запустили бота и согласились на уведомления.</div><p class="muted">Управление рассылками доступно администратору отдельно.</p></div>
 </section>
 <section class="page" id="support">
  <div class="section">Поддержка</div><div class="wide"><div class="muted">Опишите вопрос — сообщение будет передано администратору.</div><textarea id="supportText" rows="4" maxlength="1500" placeholder="Ваше сообщение..."></textarea><button onclick="sendSupport()">Отправить</button><p class="muted" id="supportResult"></p></div>
 </section>
 <section class="page" id="profile">
  <div class="section">Профиль</div><div class="wide"><b id="userName">Пользователь Telegram</b><p class="muted" id="userId">ID: —</p><p class="muted">Статус: подключён через Telegram Mini App</p></div>
 </section>
</div>
<div class="nav"><div class="navinner">
 <button class="active" data-page="home"><span class="ico">⌂</span>Главная</button>
 <button data-page="earn"><span class="ico">↗</span>Заработок</button>
 <button data-page="mail"><span class="ico">▤</span>Рассылка</button>
 <button data-page="support"><span class="ico">✉</span>Поддержка</button>
 <button data-page="profile"><span class="ico">◎</span>Профиль</button>
</div></div>
<script>
const tg=window.Telegram?.WebApp; if(tg){tg.ready();tg.expand();}
let userData=null;
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json','X-Telegram-Init-Data':tg?.initData||''},body:body?JSON.stringify(body):undefined});const d=await r.json();if(!r.ok)throw new Error(d.error||'Ошибка');return d;}
async function load(){try{userData=await api('/api/me');document.getElementById('balance').textContent=userData.balance;document.getElementById('refCount').textContent=userData.referrals;document.getElementById('refCount2').textContent=userData.referrals;document.getElementById('earned').textContent=userData.referral_earned;document.getElementById('earned2').textContent=userData.referral_earned+' Stars';document.getElementById('refLink').value=userData.referral_link;document.getElementById('userName').textContent=userData.name||'Пользователь Telegram';document.getElementById('userId').textContent='ID: '+userData.id;document.getElementById('status').textContent='Подключено';}catch(e){document.getElementById('status').textContent='Нет авторизации';document.getElementById('balance').textContent='—';}}
document.querySelectorAll('.nav button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.nav button').forEach(x=>x.classList.remove('active'));b.classList.add('active');document.querySelectorAll('.page').forEach(x=>x.classList.remove('active'));document.getElementById(b.dataset.page).classList.add('active');}));
async function copyRef(){const v=document.getElementById('refLink').value;try{await navigator.clipboard.writeText(v);alert('Ссылка скопирована');}catch(e){alert(v);}}
async function sendSupport(){const t=document.getElementById('supportText').value.trim();if(!t)return;try{await api('/api/support',{message:t});document.getElementById('supportText').value='';document.getElementById('supportResult').textContent='Сообщение отправлено.';}catch(e){document.getElementById('supportResult').textContent=e.message;}}
load();
</script>
</body></html>
"""

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY, username TEXT, first_name TEXT,
            balance REAL NOT NULL DEFAULT 0, referrals INTEGER NOT NULL DEFAULT 0,
            referral_earned REAL NOT NULL DEFAULT 0, referrer_id INTEGER,
            created_at INTEGER NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS support(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, message TEXT, created_at INTEGER)""")

def verify_init_data(init_data):
    if not BOT_TOKEN or not init_data:
        return None
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = pairs.pop("hash", None)
        if not received_hash:
            return None
        data_check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calculated = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calculated, received_hash):
            return None
        auth_date = int(pairs.get("auth_date", "0"))
        if time.time() - auth_date > 86400:
            return None
        return json.loads(pairs["user"])
    except Exception:
        return None

def current_user():
    return verify_init_data(request.headers.get("X-Telegram-Init-Data", ""))

@app.get("/")
def index():
    return render_template_string(PAGE)

@app.get("/health")
def health():
    return jsonify(ok=True)

@app.get("/api/me")
def me():
    u = current_user()
    if not u:
        return jsonify(error="Откройте приложение через Telegram."), 401
    uid = int(u["id"])
    with db() as c:
        c.execute("""INSERT OR IGNORE INTO users(id,username,first_name,created_at)
                     VALUES(?,?,?,?)""", (uid, u.get("username",""), u.get("first_name",""), int(time.time())))
        c.execute("UPDATE users SET username=?, first_name=? WHERE id=?",
                  (u.get("username",""), u.get("first_name",""), uid))
        row = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    bot_name = os.environ.get("BOT_USERNAME", "Jotaromessage_bot").lstrip("@")
    return jsonify(id=uid, name=u.get("first_name",""), balance=row["balance"],
                   referrals=row["referrals"], referral_earned=row["referral_earned"],
                   referral_link=f"https://t.me/{bot_name}?start=ref_{uid}")

@app.post("/api/support")
def support():
    u = current_user()
    if not u:
        return jsonify(error="Нет авторизации Telegram."), 401
    message = (request.json or {}).get("message", "").strip()[:1500]
    if not message:
        return jsonify(error="Введите сообщение."), 400
    with db() as c:
        c.execute("INSERT INTO support(user_id,message,created_at) VALUES(?,?,?)",
                  (int(u["id"]), message, int(time.time())))
    if bot and ADMIN_ID.isdigit():
        try:
            bot.send_message(int(ADMIN_ID), f"Сообщение поддержки от {u.get('first_name','')} (ID {u['id']}):\n\n{message}")
        except Exception:
            pass
    return jsonify(ok=True)

def start_bot():
    if not bot:
        return
    @bot.message_handler(commands=["start"])
    def start(message):
        args = message.text.split(maxsplit=1)
        if len(args) > 1 and args[1].startswith("ref_"):
            try:
                referrer = int(args[1][4:])
                uid = message.from_user.id
                if referrer != uid:
                    with db() as c:
                        exists = c.execute("SELECT id FROM users WHERE id=?", (uid,)).fetchone()
                        c.execute("""INSERT OR IGNORE INTO users(id,username,first_name,referrer_id,created_at)
                                     VALUES(?,?,?,?,?)""",
                                  (uid, message.from_user.username or "", message.from_user.first_name or "", referrer, int(time.time())))
                        if not exists:
                            c.execute("UPDATE users SET referrals=referrals+1 WHERE id=?", (referrer,))
            except Exception:
                pass
        if WEBAPP_URL.startswith("https://"):
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("Открыть приложение", web_app=WebAppInfo(url=WEBAPP_URL)))
            bot.send_message(message.chat.id, "Добро пожаловать! Нажмите кнопку ниже, чтобы открыть приложение.", reply_markup=markup)
        else:
            bot.send_message(message.chat.id, "Бот запущен. Администратор ещё не настроил HTTPS-ссылку Mini App.")
    bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)

init_db()
if bot:
    threading.Thread(target=start_bot, daemon=True).start()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
