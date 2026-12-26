# -*- coding: utf-8 -*-
import subprocess
import sys
import os

# ✅ Auto-install missing modules (pip_name: import_name)
REQUIRED_PACKAGES = {
    "pyTelegramBotAPI": "telebot",
    "psutil": "psutil",
    "requests": "requests",
    "flask": "flask",
    "httpx": "httpx",
    "protobuf": "google.protobuf",
    "pycryptodome": "Crypto",
    "urllib3": "urllib3",
    "protobuf-decoder": "protobuf_decoder",
    "aiohttp": "aiohttp",
    "cfonts": "cfonts",
    "edge-tts": "edge_tts",
    "imageio-ffmpeg": "imageio_ffmpeg",
}


def auto_install(pip_name, import_name):
    try:
        __import__(import_name)
    except ModuleNotFoundError:
        print(f"📦 Installing missing package: {pip_name} ...")
        try:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "--no-cache-dir", pip_name]
            )
            print(f"✅ Installed: {pip_name}")
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to install {pip_name}: {e}")


# Auto-install all required modules
for pip_pkg, import_pkg in REQUIRED_PACKAGES.items():
    auto_install(pip_pkg, import_pkg)

# --- After auto-install, import all modules safely ---
import telebot
import zipfile
import tempfile
import shutil
from telebot import types
import time
from datetime import datetime, timedelta
import psutil
import sqlite3
import json
import logging
import threading
import re
import atexit
import requests
from collections import deque
from flask import Flask, jsonify, render_template_string
from threading import Thread

# --- Configuration ---
TOKEN = '9037099103:AAHgJZkNZH8TIhTc2ZHQXLhDcuYhSPqJLr0'  # Replace with your actual token
OWNER_ID = 6499194100  # Replace with your Owner ID
ADMIN_ID = 6499194100  # Replace with your Admin ID
YOUR_USERNAME = '@jubayer_ahmed_34'  # Replace with your Telegram username
UPDATE_CHANNEL = 'https://t.me/mr_ghost34'  # Replace with your update channel link
EMBED_DASHBOARD_DEFAULT_URL = os.environ.get("EMBED_DASHBOARD_URL", "/")

# Folder setup
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_BOTS_DIR = os.path.join(BASE_DIR, 'upload_bots')
IROTECH_DIR = os.path.join(BASE_DIR, 'inf')
DATABASE_PATH = os.path.join(IROTECH_DIR, 'bot_data.db')

# File upload limits
FREE_USER_LIMIT = 3
SUBSCRIBED_USER_LIMIT = 15
ADMIN_LIMIT = 999
OWNER_LIMIT = float('inf')

os.makedirs(UPLOAD_BOTS_DIR, exist_ok=True)
os.makedirs(IROTECH_DIR, exist_ok=True)

bot = telebot.TeleBot(TOKEN)

# --- Data structures ---
bot_scripts = {}
user_subscriptions = {}
user_files = {}
active_users = set()
admin_ids = {ADMIN_ID, OWNER_ID}
bot_locked = False

# --- Web Dashboard Log Buffer ---
LOG_BUFFER = deque(maxlen=250)  # Stores last 250 log lines in memory


class MemoryLogHandler(logging.Handler):
    def emit(self, record):
        try:
            msg = self.format(record)
            LOG_BUFFER.append(msg)
        except Exception:
            pass


# --- Logging Setup ---
log_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)

# Attach memory handler to root logger so all logs show on website
mem_handler = MemoryLogHandler()
mem_handler.setFormatter(log_formatter)
logging.getLogger().addHandler(mem_handler)

# --- Flask Web Dashboard ---
app = Flask('')

DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>CHX Hosting Bot - Live Dashboard</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }
        body { background-color: #0d1117; color: #c9d1d9; padding: 20px; }
        .container { max-width: 1100px; margin: 0 auto; }
        header { display: flex; justify-content: space-between; align-items: center; padding-bottom: 20px; border-bottom: 1px solid #30363d; margin-bottom: 20px; }
        header h1 { color: #58a6ff; font-size: 1.5rem; }
        .status-badge { background: #238636; color: #fff; padding: 5px 12px; border-radius: 20px; font-size: 0.85rem; font-weight: bold; }
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 20px; }
        .card { background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 15px; }
        .card h3 { color: #8b949e; font-size: 0.9rem; margin-bottom: 8px; }
        .card .value { font-size: 1.8rem; font-weight: bold; color: #f0f6fc; }
        .log-section, .embed-section { background: #010409; border: 1px solid #30363d; border-radius: 8px; overflow: hidden; margin-bottom: 20px; }
        .log-header { background: #161b22; padding: 10px 15px; border-bottom: 1px solid #30363d; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; }
        .log-header span { font-weight: bold; color: #58a6ff; }
        .controls { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
        .controls input { background: #0d1117; color: #c9d1d9; border: 1px solid #30363d; padding: 6px 10px; border-radius: 6px; font-size: 0.85rem; min-width: 240px; }
        .controls button, .controls a { background: #21262d; color: #c9d1d9; border: 1px solid #30363d; padding: 6px 10px; border-radius: 6px; cursor: pointer; font-size: 0.8rem; text-decoration: none; }
        .controls button:hover, .controls a:hover { background: #30363d; }
        .countdown { color: #8b949e; font-size: 0.8rem; font-family: monospace; }
        #log-box { height: 420px; overflow-y: auto; padding: 15px; font-family: 'Courier New', Courier, monospace; font-size: 0.85rem; line-height: 1.5; white-space: pre-wrap; }
        .log-info { color: #58a6ff; }
        .log-warn { color: #d29922; }
        .log-err { color: #f85149; }
        .embed-frame-wrap { position: relative; background: #0d1117; height: 560px; }
        #live-dashboard-frame { width: 100%; height: 100%; border: 0; display: none; background: #0d1117; }
        .embed-placeholder { height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; color: #8b949e; gap: 8px; padding: 20px; text-align: center; }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🤖 CHX HOSTING BOT</h1>
            <div class="status-badge" id="bot-status">● Online</div>
        </header>

        <div class="stats-grid">
            <div class="card">
                <h3>Total Users</h3>
                <div class="value" id="total-users">0</div>
            </div>
            <div class="card">
                <h3>Uploaded Files</h3>
                <div class="value" id="total-files">0</div>
            </div>
            <div class="card">
                <h3>Running Scripts</h3>
                <div class="value" id="running-scripts">0</div>
            </div>
            <div class="card">
                <h3>Active Subscriptions</h3>
                <div class="value" id="total-subs">0</div>
            </div>
        </div>

        <div class="embed-section">
            <div class="log-header">
                <span>🌐 Live Link Dashboard (10m Auto-Refresh)</span>
                <div class="controls">
                    <input type="url" id="dashboard-url-input" placeholder="https://example.com/dashboard" />
                    <button onclick="applyDashboardLink()">Load &amp; Start 10m</button>
                    <button onclick="refreshEmbeddedDashboard()">Refresh Now</button>
                    <a id="external-link-btn" href="#" target="_blank" rel="noopener noreferrer">Open External</a>
                    <span class="countdown" id="embed-countdown">Idle</span>
                </div>
            </div>
            <div class="embed-frame-wrap">
                <div class="embed-placeholder" id="embed-placeholder">
                    <div>Enter a dashboard URL and click <strong>Load &amp; Start 10m</strong>.</div>
                    <div style="font-size: 0.85rem;">The live dashboard will stay embedded here and refresh every 10 minutes.</div>
                </div>
                <iframe id="live-dashboard-frame" sandbox="allow-scripts allow-same-origin allow-forms allow-popups"></iframe>
            </div>
        </div>

        <div class="log-section">
            <div class="log-header">
                <span>📜 Live Bot Logs</span>
                <div class="controls">
                    <button onclick="toggleAutoScroll()" id="scroll-btn">Auto-Scroll: ON</button>
                    <button onclick="fetchData()">Refresh Now</button>
                </div>
            </div>
            <div id="log-box">Loading logs...</div>
        </div>
    </div>

    <script>
        const TEN_MINUTES_MS = 10 * 60 * 1000;
        const DEFAULT_EMBED_URL = {{ default_embed_url | tojson }};
        let autoScroll = true;
        let embedRefreshTimer = null;
        let embedCountdownTimer = null;
        let nextEmbedRefreshAt = null;
        let activeEmbedUrl = '';

        function toggleAutoScroll() {
            autoScroll = !autoScroll;
            document.getElementById('scroll-btn').innerText = 'Auto-Scroll: ' + (autoScroll ? 'ON' : 'OFF');
        }

        function colorizeLine(line) {
            const escaped = line.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
            if (escaped.includes('ERROR') || escaped.includes('CRITICAL') || escaped.includes('❌')) {
                return '<span class="log-err">' + escaped + '</span>';
            } else if (escaped.includes('WARNING') || escaped.includes('⚠️')) {
                return '<span class="log-warn">' + escaped + '</span>';
            }
            return '<span class="log-info">' + escaped + '</span>';
        }

        function normalizeUrl(rawUrl) {
            const trimmed = (rawUrl || '').trim();
            if (!trimmed) return '';
            if (trimmed.startsWith('/')) return window.location.origin + trimmed;
            try {
                const parsed = new URL(trimmed);
                if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
                    return parsed.toString();
                }
            } catch (_) {
                return '';
            }
            return '';
        }

        function withCacheBust(url) {
            const sep = url.includes('?') ? '&' : '?';
            return url + sep + '_t=' + Date.now();
        }

        function updateEmbedCountdown() {
            const el = document.getElementById('embed-countdown');
            if (!activeEmbedUrl || !nextEmbedRefreshAt) {
                el.innerText = 'Idle';
                return;
            }
            const remainingMs = Math.max(0, nextEmbedRefreshAt - Date.now());
            const totalSec = Math.floor(remainingMs / 1000);
            const mins = String(Math.floor(totalSec / 60)).padStart(2, '0');
            const secs = String(totalSec % 60).padStart(2, '0');
            el.innerText = `Next refresh: ${mins}:${secs}`;
        }

        function refreshEmbeddedDashboard() {
            if (!activeEmbedUrl) return;
            const frame = document.getElementById('live-dashboard-frame');
            const placeholder = document.getElementById('embed-placeholder');
            placeholder.style.display = 'none';
            frame.style.display = 'block';
            frame.src = withCacheBust(activeEmbedUrl);
            nextEmbedRefreshAt = Date.now() + TEN_MINUTES_MS;
            updateEmbedCountdown();
        }

        function startTenMinuteLinkDashboard(rawUrl) {
            const normalized = normalizeUrl(rawUrl);
            if (!normalized) {
                alert('Please enter a valid http:// or https:// dashboard URL.');
                return;
            }
            activeEmbedUrl = normalized;
            localStorage.setItem('chx_embed_dashboard_url', activeEmbedUrl);
            document.getElementById('dashboard-url-input').value = activeEmbedUrl;
            document.getElementById('external-link-btn').href = activeEmbedUrl;

            if (embedRefreshTimer) clearInterval(embedRefreshTimer);
            if (embedCountdownTimer) clearInterval(embedCountdownTimer);

            refreshEmbeddedDashboard();
            embedRefreshTimer = setInterval(refreshEmbeddedDashboard, TEN_MINUTES_MS);
            embedCountdownTimer = setInterval(updateEmbedCountdown, 1000);
        }

        function applyDashboardLink() {
            const inputVal = document.getElementById('dashboard-url-input').value;
            startTenMinuteLinkDashboard(inputVal);
        }

        async function fetchData() {
            try {
                const res = await fetch('/api/status');
                const data = await res.json();
                document.getElementById('total-users').innerText = data.total_users;
                document.getElementById('total-files').innerText = data.total_files;
                document.getElementById('running-scripts').innerText = data.running_scripts;
                document.getElementById('total-subs').innerText = data.total_subs;
                document.getElementById('bot-status').innerText = data.bot_locked ? '🔒 Locked' : '● Online';
                document.getElementById('bot-status').style.background = data.bot_locked ? '#da3633' : '#238636';

                const logBox = document.getElementById('log-box');
                logBox.innerHTML = data.logs.map(colorizeLine).join('\\n');
                if (autoScroll) {
                    logBox.scrollTop = logBox.scrollHeight;
                }
            } catch (e) {
                console.error('Error fetching logs:', e);
            }
        }

        const savedUrl = localStorage.getItem('chx_embed_dashboard_url');
        const initialUrl = savedUrl || (DEFAULT_EMBED_URL && DEFAULT_EMBED_URL !== '/' ? DEFAULT_EMBED_URL : '');
        if (initialUrl) {
            document.getElementById('dashboard-url-input').value = initialUrl;
            startTenMinuteLinkDashboard(initialUrl);
        }

        fetchData();
        setInterval(fetchData, 2000);
    </script>
</body>
</html>
"""


@app.route('/')
def home():
    return render_template_string(DASHBOARD_HTML, default_embed_url=EMBED_DASHBOARD_DEFAULT_URL)


@app.route('/api/status')
def api_status():
    total_files_records = sum(len(files) for files in user_files.values())
    running_count = len(bot_scripts)
    return jsonify({
        'total_users': len(active_users),
        'total_files': total_files_records,
        'running_scripts': running_count,
        'total_subs': len(user_subscriptions),
        'bot_locked': bot_locked,
        'logs': list(LOG_BUFFER),
    })


def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port, use_reloader=False)


def keep_alive():
    port = int(os.environ.get("PORT", 8080))
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()
    logger.info(f"Flask Web Dashboard started on port {port}.")
# --- End Flask Web Dashboard ---


# --- Command Button Layouts ---
COMMAND_BUTTONS_LAYOUT_USER_SPEC = [
    ["📢 Updates Channel"],
    ["📤 Upload File", "📂 Check Files"],
    ["⚡ Bot Speed", "📊 Statistics"],
    ["📞 Contact Owner"],
]
ADMIN_COMMAND_BUTTONS_LAYOUT_USER_SPEC = [
    ["📢 Updates Channel"],
    ["📤 Upload File", "📂 Check Files"],
    ["⚡ Bot Speed", "📊 Statistics"],
    ["💳 Subscriptions", "📢 Broadcast"],
    ["🔒 Lock Bot", "🟢 Running All Code"],
    ["👑 Admin Panel", "📞 Contact Owner"],
]

# --- Database Setup ---
def init_db():
    logger.info(f"Initializing database at: {DATABASE_PATH}")
    try:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS subscriptions
                     (user_id INTEGER PRIMARY KEY, expiry TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS user_files
                     (user_id INTEGER, file_name TEXT, file_type TEXT,
                      PRIMARY KEY (user_id, file_name))''')
        c.execute('''CREATE TABLE IF NOT EXISTS active_users
                     (user_id INTEGER PRIMARY KEY)''')
        c.execute('''CREATE TABLE IF NOT EXISTS admins
                     (user_id INTEGER PRIMARY KEY)''')
        c.execute('INSERT OR IGNORE INTO admins (user_id) VALUES (?)', (OWNER_ID,))
        if ADMIN_ID != OWNER_ID:
            c.execute('INSERT OR IGNORE INTO admins (user_id) VALUES (?)', (ADMIN_ID,))
        conn.commit()
        conn.close()
        logger.info("Database initialized successfully.")
    except Exception as e:
        logger.error(f"❌ Database initialization error: {e}", exc_info=True)


def load_data():
    logger.info("Loading data from database...")
    try:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()

        c.execute('SELECT user_id, expiry FROM subscriptions')
        for user_id, expiry in c.fetchall():
            try:
                user_subscriptions[user_id] = {'expiry': datetime.fromisoformat(expiry)}
            except ValueError:
                logger.warning(f"⚠️ Invalid expiry date format for user {user_id}: {expiry}. Skipping.")

        c.execute('SELECT user_id, file_name, file_type FROM user_files')
        for user_id, file_name, file_type in c.fetchall():
            if user_id not in user_files:
                user_files[user_id] = []
            user_files[user_id].append((file_name, file_type))

        c.execute('SELECT user_id FROM active_users')
        active_users.update(user_id for (user_id,) in c.fetchall())

        c.execute('SELECT user_id FROM admins')
        admin_ids.update(user_id for (user_id,) in c.fetchall())

        conn.close()
        logger.info(
            f"Data loaded: {len(active_users)} users, {len(user_subscriptions)} subscriptions, {len(admin_ids)} admins."
        )
    except Exception as e:
        logger.error(f"❌ Error loading data: {e}", exc_info=True)


init_db()
load_data()


# --- Helper Functions ---
def get_user_folder(user_id):
    user_folder = os.path.join(UPLOAD_BOTS_DIR, str(user_id))
    os.makedirs(user_folder, exist_ok=True)
    return user_folder


def get_user_file_limit(user_id):
    if user_id == OWNER_ID:
        return OWNER_LIMIT
    if user_id in admin_ids:
        return ADMIN_LIMIT
    if user_id in user_subscriptions and user_subscriptions[user_id]['expiry'] > datetime.now():
        return SUBSCRIBED_USER_LIMIT
    return FREE_USER_LIMIT


def get_user_file_count(user_id):
    return len(user_files.get(user_id, []))


def is_bot_running(script_owner_id, file_name):
    script_key = f"{script_owner_id}_{file_name}"
    script_info = bot_scripts.get(script_key)
    if script_info and script_info.get('process'):
        try:
            proc = psutil.Process(script_info['process'].pid)
            is_running = proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE
            if not is_running:
                logger.warning(f"Process {script_info['process'].pid} for {script_key} not running/zombie. Cleaning up.")
                if 'log_file' in script_info and hasattr(script_info['log_file'], 'close') and not script_info['log_file'].closed:
                    try:
                        script_info['log_file'].close()
                    except Exception as log_e:
                        logger.error(f"Error closing log file: {log_e}")
                if script_key in bot_scripts:
                    del bot_scripts[script_key]
            return is_running
        except psutil.NoSuchProcess:
            logger.warning(f"Process for {script_key} not found (NoSuchProcess). Cleaning up.")
            if 'log_file' in script_info and hasattr(script_info['log_file'], 'close') and not script_info['log_file'].closed:
                try:
                    script_info['log_file'].close()
                except Exception as log_e:
                    logger.error(f"Error closing log file: {log_e}")
            if script_key in bot_scripts:
                del bot_scripts[script_key]
            return False
        except Exception as e:
            logger.error(f"Error checking process status for {script_key}: {e}", exc_info=True)
            return False
    return False


def kill_process_tree(process_info):
    pid = None
    script_key = process_info.get('script_key', 'N/A')
    try:
        if 'log_file' in process_info and hasattr(process_info['log_file'], 'close') and not process_info['log_file'].closed:
            try:
                process_info['log_file'].close()
            except Exception as log_e:
                logger.error(f"Error closing log file for {script_key}: {log_e}")

        process = process_info.get('process')
        if process and hasattr(process, 'pid'):
            pid = process.pid
            if pid:
                try:
                    parent = psutil.Process(pid)
                    children = parent.children(recursive=True)
                    for child in children:
                        try:
                            child.terminate()
                        except psutil.NoSuchProcess:
                            pass
                        except Exception:
                            try:
                                child.kill()
                            except Exception:
                                pass
                    psutil.wait_procs(children, timeout=1)
                    for p in parent.children(recursive=True):
                        try:
                            p.kill()
                        except Exception:
                            pass
                    try:
                        parent.terminate()
                        parent.wait(timeout=1)
                    except psutil.TimeoutExpired:
                        parent.kill()
                    except psutil.NoSuchProcess:
                        pass
                except psutil.NoSuchProcess:
                    pass
    except Exception as e:
        logger.error(f"❌ Unexpected error killing process tree for PID {pid or 'N/A'} ({script_key}): {e}", exc_info=True)


# --- Automatic Package Installation & Script Running ---
def attempt_install_pip(module_name, message):
    package_name = TELEGRAM_MODULES.get(module_name.lower(), module_name)
    if package_name is None:
        logger.info(f"Module '{module_name}' is core. Skipping pip install.")
        return False
    try:
        bot.reply_to(message, f"🐍 Module `{module_name}` not found. Installing `{package_name}`...", parse_mode='Markdown')
        command = [sys.executable, '-m', 'pip', 'install', '--no-cache-dir', package_name]
        logger.info(f"Running install: {' '.join(command)}")
        result = subprocess.run(command, capture_output=True, text=True, check=False, encoding='utf-8', errors='ignore')
        if result.returncode == 0:
            bot.reply_to(message, f"✅ Package `{package_name}` (for `{module_name}`) installed.", parse_mode='Markdown')
            return True
        error_msg = f"❌ Failed to install `{package_name}` for `{module_name}`.\nLog:\n```\n{result.stderr or result.stdout}\n```"
        if len(error_msg) > 4000:
            error_msg = error_msg[:4000] + "\n... (Log truncated)"
        bot.reply_to(message, error_msg, parse_mode='Markdown')
        return False
    except Exception as e:
        bot.reply_to(message, f"❌ Error installing `{package_name}`: {str(e)}")
        return False


def attempt_install_npm(module_name, user_folder, message):
    try:
        bot.reply_to(message, f"🟠 Node package `{module_name}` not found. Installing locally...", parse_mode='Markdown')
        command = ['npm', 'install', module_name]
        result = subprocess.run(command, capture_output=True, text=True, check=False, cwd=user_folder, encoding='utf-8', errors='ignore')
        if result.returncode == 0:
            bot.reply_to(message, f"✅ Node package `{module_name}` installed locally.", parse_mode='Markdown')
            return True
        error_msg = f"❌ Failed to install Node package `{module_name}`.\nLog:\n```\n{result.stderr or result.stdout}\n```"
        if len(error_msg) > 4000:
            error_msg = error_msg[:4000] + "\n... (Log truncated)"
        bot.reply_to(message, error_msg, parse_mode='Markdown')
        return False
    except FileNotFoundError:
        bot.reply_to(message, "❌ Error: 'npm' not found. Ensure Node.js/npm are installed.")
        return False
    except Exception as e:
        bot.reply_to(message, f"❌ Error installing Node package `{module_name}`: {str(e)}")
        return False


def run_script(script_path, script_owner_id, user_folder, file_name, message_obj_for_reply, attempt=1):
    max_attempts = 2
    if attempt > max_attempts:
        bot.reply_to(message_obj_for_reply, f"❌ Failed to run '{file_name}' after {max_attempts} attempts. Check logs.")
        return

    script_key = f"{script_owner_id}_{file_name}"
    logger.info(f"Attempt {attempt} to run Python script: {script_path} (Key: {script_key})")

    try:
        if not os.path.exists(script_path):
            bot.reply_to(message_obj_for_reply, f"❌ Error: Script '{file_name}' not found!")
            if script_owner_id in user_files:
                user_files[script_owner_id] = [f for f in user_files.get(script_owner_id, []) if f[0] != file_name]
            remove_user_file_db(script_owner_id, file_name)
            return

        if attempt == 1:
            check_command = [sys.executable, script_path]
            check_proc = None
            try:
                check_proc = subprocess.Popen(
                    check_command, cwd=user_folder, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, encoding='utf-8', errors='ignore'
                )
                _, stderr = check_proc.communicate(timeout=5)
                if check_proc.returncode != 0 and stderr:
                    match_py = re.search(r"ModuleNotFoundError: No module named '(.+?)'", stderr)
                    if match_py:
                        module_name = match_py.group(1).strip().strip("'\"")
                        if attempt_install_pip(module_name, message_obj_for_reply):
                            bot.reply_to(message_obj_for_reply, f"🔄 Install successful. Retrying '{file_name}'...")
                            time.sleep(2)
                            threading.Thread(
                                target=run_script,
                                args=(script_path, script_owner_id, user_folder, file_name, message_obj_for_reply, attempt + 1)
                            ).start()
                            return
                        bot.reply_to(message_obj_for_reply, f"❌ Install failed. Cannot run '{file_name}'.")
                        return
                    bot.reply_to(
                        message_obj_for_reply,
                        f"❌ Error in script pre-check for '{file_name}':\n```\n{stderr[:500]}\n```",
                        parse_mode='Markdown',
                    )
                    return
            except subprocess.TimeoutExpired:
                if check_proc and check_proc.poll() is None:
                    check_proc.kill()
                    check_proc.communicate()
            except Exception as e:
                bot.reply_to(message_obj_for_reply, f"❌ Unexpected error in script pre-check for '{file_name}': {e}")
                return
            finally:
                if check_proc and check_proc.poll() is None:
                    check_proc.kill()
                    check_proc.communicate()

        log_file_path = os.path.join(user_folder, f"{os.path.splitext(file_name)[0]}.log")
        log_file = open(log_file_path, 'w', encoding='utf-8', errors='ignore')
        startupinfo = None
        creationflags = 0
        if os.name == 'nt':
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE
        process = subprocess.Popen(
            [sys.executable, script_path], cwd=user_folder, stdout=log_file, stderr=log_file,
            stdin=subprocess.PIPE, startupinfo=startupinfo, creationflags=creationflags,
            encoding='utf-8', errors='ignore',
        )
        bot_scripts[script_key] = {
            'process': process,
            'log_file': log_file,
            'file_name': file_name,
            'chat_id': message_obj_for_reply.chat.id,
            'script_owner_id': script_owner_id,
            'start_time': datetime.now(),
            'user_folder': user_folder,
            'type': 'py',
            'script_key': script_key,
        }
        bot.reply_to(message_obj_for_reply, f"✅ Python script '{file_name}' started! (PID: {process.pid})")
    except Exception as e:
        bot.reply_to(message_obj_for_reply, f"❌ Error running Python script '{file_name}': {str(e)}")
        if script_key in bot_scripts:
            kill_process_tree(bot_scripts[script_key])
            del bot_scripts[script_key]


def run_js_script(script_path, script_owner_id, user_folder, file_name, message_obj_for_reply, attempt=1):
    max_attempts = 2
    if attempt > max_attempts:
        bot.reply_to(message_obj_for_reply, f"❌ Failed to run '{file_name}' after {max_attempts} attempts.")
        return

    script_key = f"{script_owner_id}_{file_name}"
    try:
        if not os.path.exists(script_path):
            bot.reply_to(message_obj_for_reply, f"❌ Error: Script '{file_name}' not found!")
            if script_owner_id in user_files:
                user_files[script_owner_id] = [f for f in user_files.get(script_owner_id, []) if f[0] != file_name]
            remove_user_file_db(script_owner_id, file_name)
            return

        if attempt == 1:
            check_proc = None
            try:
                check_proc = subprocess.Popen(
                    ['node', script_path], cwd=user_folder, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, encoding='utf-8', errors='ignore'
                )
                _, stderr = check_proc.communicate(timeout=5)
                if check_proc.returncode != 0 and stderr:
                    match_js = re.search(r"Cannot find module '(.+?)'", stderr)
                    if match_js:
                        module_name = match_js.group(1).strip().strip("'\"")
                        if not module_name.startswith('.') and not module_name.startswith('/'):
                            if attempt_install_npm(module_name, user_folder, message_obj_for_reply):
                                time.sleep(2)
                                threading.Thread(
                                    target=run_js_script,
                                    args=(script_path, script_owner_id, user_folder, file_name, message_obj_for_reply, attempt + 1)
                                ).start()
                                return
                    bot.reply_to(
                        message_obj_for_reply,
                        f"❌ Error in JS script pre-check:\n```\n{stderr[:500]}\n```",
                        parse_mode='Markdown',
                    )
                    return
            except subprocess.TimeoutExpired:
                if check_proc and check_proc.poll() is None:
                    check_proc.kill()
                    check_proc.communicate()
            except FileNotFoundError:
                bot.reply_to(message_obj_for_reply, "❌ Error: 'node' not found.")
                return
            finally:
                if check_proc and check_proc.poll() is None:
                    check_proc.kill()
                    check_proc.communicate()

        log_file_path = os.path.join(user_folder, f"{os.path.splitext(file_name)[0]}.log")
        log_file = open(log_file_path, 'w', encoding='utf-8', errors='ignore')
        process = subprocess.Popen(
            ['node', script_path], cwd=user_folder, stdout=log_file, stderr=log_file,
            stdin=subprocess.PIPE, encoding='utf-8', errors='ignore',
        )
        bot_scripts[script_key] = {
            'process': process,
            'log_file': log_file,
            'file_name': file_name,
            'chat_id': message_obj_for_reply.chat.id,
            'script_owner_id': script_owner_id,
            'start_time': datetime.now(),
            'user_folder': user_folder,
            'type': 'js',
            'script_key': script_key,
        }
        bot.reply_to(message_obj_for_reply, f"✅ JS script '{file_name}' started! (PID: {process.pid})")
    except Exception as e:
        bot.reply_to(message_obj_for_reply, f"❌ Error running JS script '{file_name}': {str(e)}")
        if script_key in bot_scripts:
            kill_process_tree(bot_scripts[script_key])
            del bot_scripts[script_key]


# --- Map import names to actual PyPI package names ---
TELEGRAM_MODULES = {
    'telebot': 'pyTelegramBotAPI',
    'telegram': 'python-telegram-bot',
    'python_telegram_bot': 'python-telegram-bot',
    'aiogram': 'aiogram',
    'pyrogram': 'pyrogram',
    'telethon': 'telethon',
    'telethon.sync': 'telethon',
    'bs4': 'beautifulsoup4',
    'requests': 'requests',
    'httpx': 'httpx',
    'protobuf': 'protobuf',
    'google.protobuf': 'protobuf',
    'crypto': 'pycryptodome',
    'psutil': 'psutil',
    'urllib3': 'urllib3',
    'protobuf_decoder': 'protobuf-decoder',
    'aiohttp': 'aiohttp',
    'cfonts': 'cfonts',
    'edge_tts': 'edge-tts',
    'imageio_ffmpeg': 'imageio-ffmpeg',
    'pillow': 'Pillow',
    'cv2': 'opencv-python',
    'yaml': 'PyYAML',
    'dotenv': 'python-dotenv',
    'dateutil': 'python-dateutil',
    'pandas': 'pandas',
    'numpy': 'numpy',
    'flask': 'Flask',
    'django': 'Django',
    'sqlalchemy': 'SQLAlchemy',
    'asyncio': None, 'json': None, 'datetime': None, 'os': None, 'sys': None,
    're': None, 'time': None, 'math': None, 'random': None, 'logging': None,
    'threading': None, 'subprocess': None, 'zipfile': None, 'tempfile': None,
    'shutil': None, 'sqlite3': None, 'atexit': None,
}

# --- Database Operations ---
DB_LOCK = threading.Lock()


def save_user_file(user_id, file_name, file_type='py'):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute(
                'INSERT OR REPLACE INTO user_files (user_id, file_name, file_type) VALUES (?, ?, ?)',
                (user_id, file_name, file_type),
            )
            conn.commit()
            if user_id not in user_files:
                user_files[user_id] = []
            user_files[user_id] = [(fn, ft) for fn, ft in user_files[user_id] if fn != file_name]
            user_files[user_id].append((file_name, file_type))
        finally:
            conn.close()


def remove_user_file_db(user_id, file_name):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('DELETE FROM user_files WHERE user_id = ? AND file_name = ?', (user_id, file_name))
            conn.commit()
            if user_id in user_files:
                user_files[user_id] = [f for f in user_files[user_id] if f[0] != file_name]
                if not user_files[user_id]:
                    del user_files[user_id]
        finally:
            conn.close()


def add_active_user(user_id):
    active_users.add(user_id)
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR IGNORE INTO active_users (user_id) VALUES (?)', (user_id,))
            conn.commit()
        finally:
            conn.close()


# --- Menu creation ---
def create_main_menu_inline(user_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        types.InlineKeyboardButton('📢 Updates Channel', url=UPDATE_CHANNEL),
        types.InlineKeyboardButton('📤 Upload File', callback_data='upload'),
        types.InlineKeyboardButton('📂 Check Files', callback_data='check_files'),
        types.InlineKeyboardButton('⚡ Bot Speed', callback_data='speed'),
        types.InlineKeyboardButton('📞 Contact Owner', url=f'https://t.me/{YOUR_USERNAME.replace("@", "")}'),
    ]
    if user_id in admin_ids:
        markup.add(buttons[0])
        markup.add(buttons[1], buttons[2])
        markup.add(buttons[3], types.InlineKeyboardButton('💳 Subscriptions', callback_data='subscription'))
        markup.add(
            types.InlineKeyboardButton('📊 Statistics', callback_data='stats'),
            types.InlineKeyboardButton('📢 Broadcast', callback_data='broadcast'),
        )
        markup.add(
            types.InlineKeyboardButton(
                '🔒 Lock Bot' if not bot_locked else '🔓 Unlock Bot',
                callback_data='lock_bot' if not bot_locked else 'unlock_bot',
            ),
            types.InlineKeyboardButton('🟢 Run All User Scripts', callback_data='run_all_scripts'),
        )
        markup.add(types.InlineKeyboardButton('👑 Admin Panel', callback_data='admin_panel'))
        markup.add(buttons[4])
    else:
        markup.add(buttons[0])
        markup.add(buttons[1], buttons[2])
        markup.add(buttons[3])
        markup.add(types.InlineKeyboardButton('📊 Statistics', callback_data='stats'))
        markup.add(buttons[4])
    return markup


def create_reply_keyboard_main_menu(user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    layout_to_use = ADMIN_COMMAND_BUTTONS_LAYOUT_USER_SPEC if user_id in admin_ids else COMMAND_BUTTONS_LAYOUT_USER_SPEC
    for row_buttons_text in layout_to_use:
        markup.add(*[types.KeyboardButton(text) for text in row_buttons_text])
    return markup


def create_control_buttons(script_owner_id, file_name, is_running=True):
    markup = types.InlineKeyboardMarkup(row_width=2)
    if is_running:
        markup.row(
            types.InlineKeyboardButton("🔴 Stop", callback_data=f'stop_{script_owner_id}_{file_name}'),
            types.InlineKeyboardButton("🔄 Restart", callback_data=f'restart_{script_owner_id}_{file_name}'),
        )
        markup.row(
            types.InlineKeyboardButton("🗑️ Delete", callback_data=f'delete_{script_owner_id}_{file_name}'),
            types.InlineKeyboardButton("📜 Logs", callback_data=f'logs_{script_owner_id}_{file_name}'),
        )
    else:
        markup.row(
            types.InlineKeyboardButton("🟢 Start", callback_data=f'start_{script_owner_id}_{file_name}'),
            types.InlineKeyboardButton("🗑️ Delete", callback_data=f'delete_{script_owner_id}_{file_name}'),
        )
        markup.row(types.InlineKeyboardButton("📜 View Logs", callback_data=f'logs_{script_owner_id}_{file_name}'))
    markup.add(types.InlineKeyboardButton("🔙 Back to Files", callback_data='check_files'))
    return markup


def create_admin_panel():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton('➕ Add Admin', callback_data='add_admin'),
        types.InlineKeyboardButton('➖ Remove Admin', callback_data='remove_admin'),
    )
    markup.row(types.InlineKeyboardButton('📋 List Admins', callback_data='list_admins'))
    markup.row(types.InlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main'))
    return markup


def create_subscription_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton('➕ Add Subscription', callback_data='add_subscription'),
        types.InlineKeyboardButton('➖ Remove Subscription', callback_data='remove_subscription'),
    )
    markup.row(types.InlineKeyboardButton('🔍 Check Subscription', callback_data='check_subscription'))
    markup.row(types.InlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main'))
    return markup


# --- File Handling ---
def handle_zip_file(downloaded_file_content, file_name_zip, message):
    user_id = message.from_user.id
    user_folder = get_user_folder(user_id)
    temp_dir = None
    try:
        temp_dir = tempfile.mkdtemp(prefix=f"user_{user_id}_zip_")
        zip_path = os.path.join(temp_dir, file_name_zip)
        with open(zip_path, 'wb') as new_file:
            new_file.write(downloaded_file_content)
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            for member in zip_ref.infolist():
                member_path = os.path.abspath(os.path.join(temp_dir, member.filename))
                if not member_path.startswith(os.path.abspath(temp_dir)):
                    raise zipfile.BadZipFile(f"Zip has unsafe path: {member.filename}")
            zip_ref.extractall(temp_dir)

        extracted_items = os.listdir(temp_dir)
        py_files = [f for f in extracted_items if f.endswith('.py')]
        js_files = [f for f in extracted_items if f.endswith('.js')]
        if 'requirements.txt' in extracted_items:
            bot.reply_to(message, "🔄 Installing Python deps from `requirements.txt`...")
            subprocess.run(
                [sys.executable, '-m', 'pip', 'install', '--no-cache-dir', '-r', os.path.join(temp_dir, 'requirements.txt')],
                check=False,
            )
        if 'package.json' in extracted_items:
            bot.reply_to(message, "🔄 Installing Node deps from `package.json`...")
            subprocess.run(['npm', 'install'], cwd=temp_dir, check=False)

        main_script_name = None
        file_type = None
        for p in ['main.py', 'bot.py', 'app.py']:
            if p in py_files:
                main_script_name = p
                file_type = 'py'
                break
        if not main_script_name:
            for p in ['index.js', 'main.js', 'bot.js', 'app.js']:
                if p in js_files:
                    main_script_name = p
                    file_type = 'js'
                    break
        if not main_script_name:
            if py_files:
                main_script_name = py_files[0]
                file_type = 'py'
            elif js_files:
                main_script_name = js_files[0]
                file_type = 'js'
        if not main_script_name:
            bot.reply_to(message, "❌ No `.py` or `.js` script found in archive!")
            return

        for item_name in os.listdir(temp_dir):
            src_path = os.path.join(temp_dir, item_name)
            dest_path = os.path.join(user_folder, item_name)
            if os.path.isdir(dest_path):
                shutil.rmtree(dest_path)
            elif os.path.exists(dest_path):
                os.remove(dest_path)
            shutil.move(src_path, dest_path)

        save_user_file(user_id, main_script_name, file_type)
        main_script_path = os.path.join(user_folder, main_script_name)
        bot.reply_to(message, f"✅ Files extracted. Starting main script: `{main_script_name}`...", parse_mode='Markdown')
        if file_type == 'py':
            threading.Thread(target=run_script, args=(main_script_path, user_id, user_folder, main_script_name, message)).start()
        elif file_type == 'js':
            threading.Thread(target=run_js_script, args=(main_script_path, user_id, user_folder, main_script_name, message)).start()
    except Exception as e:
        bot.reply_to(message, f"❌ Error processing zip: {str(e)}")
    finally:
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


def handle_js_file(file_path, script_owner_id, user_folder, file_name, message):
    save_user_file(script_owner_id, file_name, 'js')
    threading.Thread(target=run_js_script, args=(file_path, script_owner_id, user_folder, file_name, message)).start()


def handle_py_file(file_path, script_owner_id, user_folder, file_name, message):
    save_user_file(script_owner_id, file_name, 'py')
    threading.Thread(target=run_script, args=(file_path, script_owner_id, user_folder, file_name, message)).start()


# --- Logic Functions ---
def _logic_send_welcome(message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    if bot_locked and user_id not in admin_ids:
        bot.send_message(chat_id, "⚠️ Bot locked by admin. Try later.")
        return
    if user_id not in active_users:
        add_active_user(user_id)
        try:
            bot.send_message(OWNER_ID, f"🎉 New user!\n👤 {message.from_user.first_name}\n🆔 `{user_id}`", parse_mode='Markdown')
        except Exception:
            pass

    file_limit = get_user_file_limit(user_id)
    current_files = get_user_file_count(user_id)
    limit_str = str(file_limit) if file_limit != float('inf') else "Unlimited"
    user_status = "👑 Owner" if user_id == OWNER_ID else ("🛡️ Admin" if user_id in admin_ids else "🆓 Free User")
    if user_id in user_subscriptions and user_subscriptions[user_id]['expiry'] > datetime.now():
        user_status = "⭐ Premium"

    welcome_msg_text = (
        f"〽️ Welcome, {message.from_user.first_name}!\n\n🆔 ID: `{user_id}`\n"
        f"🔰 Status: {user_status}\n📁 Files: {current_files} / {limit_str}\n\n"
        f"🤖 Host & run Python (`.py`) or JS (`.js`) scripts.\n👇 Use buttons below."
    )
    bot.send_message(chat_id, welcome_msg_text, reply_markup=create_reply_keyboard_main_menu(user_id), parse_mode='Markdown')


def _logic_updates_channel(message):
    markup = types.InlineKeyboardMarkup().add(types.InlineKeyboardButton('📢 Updates Channel', url=UPDATE_CHANNEL))
    bot.reply_to(message, "Visit our Updates Channel:", reply_markup=markup)


def _logic_upload_file(message):
    user_id = message.from_user.id
    if bot_locked and user_id not in admin_ids:
        bot.reply_to(message, "⚠️ Bot locked.")
        return
    if get_user_file_count(user_id) >= get_user_file_limit(user_id):
        bot.reply_to(message, "⚠️ File limit reached.")
        return
    bot.reply_to(message, "📤 Send your Python (`.py`), JS (`.js`), or ZIP (`.zip`) file.")


def _logic_check_files(message):
    user_id = message.from_user.id
    user_files_list = user_files.get(user_id, [])
    if not user_files_list:
        bot.reply_to(message, "📂 Your files:\n\n(No files uploaded yet)")
        return
    markup = types.InlineKeyboardMarkup(row_width=1)
    for file_name, file_type in sorted(user_files_list):
        status_icon = "🟢 Running" if is_bot_running(user_id, file_name) else "🔴 Stopped"
        markup.add(types.InlineKeyboardButton(f"{file_name} ({file_type}) - {status_icon}", callback_data=f'file_{user_id}_{file_name}'))
    bot.reply_to(message, "📂 Your files:\nClick to manage.", reply_markup=markup)


def _logic_bot_speed(message):
    start_time_ping = time.time()
    wait_msg = bot.reply_to(message, "🏃 Testing speed...")
    bot.send_chat_action(message.chat.id, 'typing')
    response_time = round((time.time() - start_time_ping) * 1000, 2)
    bot.edit_message_text(f"⚡ API Response Time: {response_time} ms", message.chat.id, wait_msg.message_id)


def _logic_contact_owner(message):
    markup = types.InlineKeyboardMarkup().add(
        types.InlineKeyboardButton('📞 Contact Owner', url=f'https://t.me/{YOUR_USERNAME.replace("@", "")}')
    )
    bot.reply_to(message, "Click to contact Owner:", reply_markup=markup)


def _logic_subscriptions_panel(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required.")
        return
    bot.reply_to(message, "💳 Subscription Management", reply_markup=create_subscription_menu())


def _logic_statistics(message):
    total_users = len(active_users)
    total_files_records = sum(len(files) for files in user_files.values())
    running_bots_count = len(bot_scripts)
    bot.reply_to(
        message,
        f"📊 Bot Statistics:\n\n👥 Total Users: {total_users}\n📂 Total Files: {total_files_records}\n🟢 Running Scripts: {running_bots_count}",
    )


def _logic_broadcast_init(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required.")
        return
    msg = bot.reply_to(message, "📢 Send message to broadcast.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_broadcast_message)


def _logic_toggle_lock_bot(message):
    global bot_locked
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required.")
        return
    bot_locked = not bot_locked
    bot.reply_to(message, f"🔒 Bot has been {'locked' if bot_locked else 'unlocked'}.")


def _logic_admin_panel(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required.")
        return
    bot.reply_to(message, "👑 Admin Panel", reply_markup=create_admin_panel())


def _logic_run_all_scripts(message_or_call):
    admin_user_id = message_or_call.from_user.id
    if admin_user_id not in admin_ids:
        return
    msg_obj = message_or_call if isinstance(message_or_call, telebot.types.Message) else message_or_call.message
    started_count = 0
    for target_user_id, files_for_user in dict(user_files).items():
        user_folder = get_user_folder(target_user_id)
        for file_name, file_type in files_for_user:
            if not is_bot_running(target_user_id, file_name):
                file_path = os.path.join(user_folder, file_name)
                if os.path.exists(file_path):
                    if file_type == 'py':
                        threading.Thread(target=run_script, args=(file_path, target_user_id, user_folder, file_name, msg_obj)).start()
                    elif file_type == 'js':
                        threading.Thread(target=run_js_script, args=(file_path, target_user_id, user_folder, file_name, msg_obj)).start()
                    started_count += 1
                    time.sleep(0.5)
    bot.send_message(msg_obj.chat.id, f"✅ Attempted to start {started_count} scripts.")


# --- Command & Message Handlers ---
@bot.message_handler(commands=['start', 'help'])
def command_send_welcome(message):
    _logic_send_welcome(message)


@bot.message_handler(commands=['status', 'statistics'])
def command_show_status(message):
    _logic_statistics(message)


BUTTON_TEXT_TO_LOGIC = {
    "📢 Updates Channel": _logic_updates_channel,
    "📤 Upload File": _logic_upload_file,
    "📂 Check Files": _logic_check_files,
    "⚡ Bot Speed": _logic_bot_speed,
    "📞 Contact Owner": _logic_contact_owner,
    "📊 Statistics": _logic_statistics,
    "💳 Subscriptions": _logic_subscriptions_panel,
    "📢 Broadcast": _logic_broadcast_init,
    "🔒 Lock Bot": _logic_toggle_lock_bot,
    "🟢 Running All Code": _logic_run_all_scripts,
    "👑 Admin Panel": _logic_admin_panel,
}


@bot.message_handler(func=lambda message: message.text in BUTTON_TEXT_TO_LOGIC)
def handle_button_text(message):
    BUTTON_TEXT_TO_LOGIC[message.text](message)


@bot.message_handler(commands=['ping'])
def ping(message):
    start = time.time()
    msg = bot.reply_to(message, "Pong!")
    bot.edit_message_text(f"Pong! Latency: {round((time.time() - start) * 1000, 2)} ms", message.chat.id, msg.message_id)


@bot.message_handler(content_types=['document'])
def handle_file_upload_doc(message):
    user_id = message.from_user.id
    doc = message.document
    if bot_locked and user_id not in admin_ids:
        bot.reply_to(message, "⚠️ Bot locked.")
        return
    if get_user_file_count(user_id) >= get_user_file_limit(user_id):
        bot.reply_to(message, "⚠️ File limit reached.")
        return
    file_name = doc.file_name
    if not file_name:
        return
    file_ext = os.path.splitext(file_name)[1].lower()
    if file_ext not in ['.py', '.js', '.zip']:
        bot.reply_to(message, "⚠️ Only `.py`, `.js`, `.zip` allowed.")
        return

    try:
        file_info = bot.get_file(doc.file_id)
        content = bot.download_file(file_info.file_path)
        user_folder = get_user_folder(user_id)
        if file_ext == '.zip':
            handle_zip_file(content, file_name, message)
        else:
            file_path = os.path.join(user_folder, file_name)
            with open(file_path, 'wb') as f:
                f.write(content)
            if file_ext == '.js':
                handle_js_file(file_path, user_id, user_folder, file_name, message)
            elif file_ext == '.py':
                handle_py_file(file_path, user_id, user_folder, file_name, message)
    except Exception as e:
        bot.reply_to(message, f"❌ Error handling file: {str(e)}")


# --- Callback Handlers ---
@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    global bot_locked
    data = call.data
    user_id = call.from_user.id
    if bot_locked and user_id not in admin_ids and data not in ['back_to_main', 'speed', 'stats']:
        bot.answer_callback_query(call.id, "⚠️ Bot locked.", show_alert=True)
        return

    if data == 'upload':
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, "📤 Send your `.py`, `.js`, or `.zip` file.")
    elif data == 'check_files':
        bot.answer_callback_query(call.id)
        _logic_check_files(call.message)
    elif data.startswith('file_'):
        _, owner_id_str, fname = data.split('_', 2)
        owner_id = int(owner_id_str)
        if user_id == owner_id or user_id in admin_ids:
            is_run = is_bot_running(owner_id, fname)
            bot.edit_message_text(
                f"⚙️ Controls for `{fname}`\nStatus: {'🟢 Running' if is_run else '🔴 Stopped'}",
                call.message.chat.id, call.message.message_id,
                reply_markup=create_control_buttons(owner_id, fname, is_run), parse_mode='Markdown',
            )
    elif data.startswith('start_'):
        _, owner_id_str, fname = data.split('_', 2)
        owner_id = int(owner_id_str)
        user_folder = get_user_folder(owner_id)
        fpath = os.path.join(user_folder, fname)
        if fname.endswith('.py'):
            threading.Thread(target=run_script, args=(fpath, owner_id, user_folder, fname, call.message)).start()
        else:
            threading.Thread(target=run_js_script, args=(fpath, owner_id, user_folder, fname, call.message)).start()
        bot.answer_callback_query(call.id, f"Starting {fname}...")
    elif data.startswith('stop_'):
        _, owner_id_str, fname = data.split('_', 2)
        key = f"{owner_id_str}_{fname}"
        if key in bot_scripts:
            kill_process_tree(bot_scripts[key])
            del bot_scripts[key]
        bot.answer_callback_query(call.id, f"Stopped {fname}.")
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=create_control_buttons(int(owner_id_str), fname, False))
    elif data.startswith('delete_'):
        _, owner_id_str, fname = data.split('_', 2)
        owner_id = int(owner_id_str)
        key = f"{owner_id}_{fname}"
        if key in bot_scripts:
            kill_process_tree(bot_scripts[key])
            del bot_scripts[key]
        user_folder = get_user_folder(owner_id)
        fpath = os.path.join(user_folder, fname)
        if os.path.exists(fpath):
            os.remove(fpath)
        remove_user_file_db(owner_id, fname)
        bot.answer_callback_query(call.id, f"Deleted {fname}.")
        bot.edit_message_text(f"🗑️ Deleted `{fname}`.", call.message.chat.id, call.message.message_id, parse_mode='Markdown')
    elif data.startswith('logs_'):
        _, owner_id_str, fname = data.split('_', 2)
        log_path = os.path.join(get_user_folder(int(owner_id_str)), f"{os.path.splitext(fname)[0]}.log")
        if os.path.exists(log_path):
            with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()[-3500:] or "(Empty log)"
            bot.send_message(call.message.chat.id, f"📜 Logs for `{fname}`:\n```\n{content}\n```", parse_mode='Markdown')
        else:
            bot.answer_callback_query(call.id, "No logs found.", show_alert=True)
    elif data == 'speed':
        _logic_bot_speed(call.message)
    elif data == 'stats':
        _logic_statistics(call.message)
    elif data == 'back_to_main':
        bot.edit_message_text("〽️ Main Menu", call.message.chat.id, call.message.message_id, reply_markup=create_main_menu_inline(user_id))
    elif data == 'lock_bot' and user_id in admin_ids:
        bot_locked = True
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=create_main_menu_inline(user_id))
    elif data == 'unlock_bot' and user_id in admin_ids:
        bot_locked = False
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=create_main_menu_inline(user_id))
    elif data == 'run_all_scripts' and user_id in admin_ids:
        _logic_run_all_scripts(call)
    elif data == 'admin_panel' and user_id in admin_ids:
        bot.edit_message_text("👑 Admin Panel", call.message.chat.id, call.message.message_id, reply_markup=create_admin_panel())
    elif data == 'subscription' and user_id in admin_ids:
        bot.edit_message_text("💳 Subscription Management", call.message.chat.id, call.message.message_id, reply_markup=create_subscription_menu())


def process_broadcast_message(message):
    if message.from_user.id not in admin_ids:
        return
    if message.text and message.text.lower() == '/cancel':
        bot.reply_to(message, "Broadcast cancelled.")
        return
    for uid in list(active_users):
        try:
            bot.copy_message(uid, message.chat.id, message.message_id)
        except Exception:
            pass
    bot.reply_to(message, "✅ Broadcast finished.")


# --- Cleanup Function ---
def cleanup():
    logger.warning("Shutdown. Cleaning up processes...")
    for key in list(bot_scripts.keys()):
        if key in bot_scripts:
            kill_process_tree(bot_scripts[key])
    logger.warning("Cleanup finished.")


atexit.register(cleanup)

# --- Main Execution ---
if __name__ == '__main__':
    logger.info(
        "=" * 40
        + "\n🤖 Bot Starting Up...\n"
        + f"🐍 Python: {sys.version.split()[0]}\n"
        + f"🔧 Base Dir: {BASE_DIR}\n📁 Upload Dir: {UPLOAD_BOTS_DIR}\n"
        + f"🔑 Owner ID: {OWNER_ID}\n"
        + "=" * 40
    )
    keep_alive()
    logger.info("🚀 Starting polling...")
    while True:
        try:
            bot.infinity_polling(logger_level=logging.INFO, timeout=60, long_polling_timeout=30)
        except Exception as e:
            logger.critical(f"💥 Polling error: {e}", exc_info=True)
            time.sleep(10)
