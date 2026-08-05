# -*- coding: utf-8 -*-
"""
五十音手寫練習系統 —— 後端伺服器
================================
本地執行，手機連桌機 IP 即可使用。
資料存於本地 SQLite 檔案 (gojuon.db)，完全不上傳雲端。

執行方式：
    python app.py

啟動後會顯示網址，手機連同一 Wi-Fi 輸入該網址即可使用。
（若直接用瀏覽器打開 index.html 或放上 GitHub Pages，前端會自動改用
  瀏覽器本機儲存，不需要這個伺服器。）
"""

import os
import sys
import json
import socket
import sqlite3
from datetime import datetime

from flask import Flask, request, jsonify, send_from_directory

# Windows 主控台預設可能是 cp950，直接 print emoji／中文會編碼錯誤，強制改用 UTF-8
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "gojuon.db")

# static_folder=None：只由下方路由提供 index.html 與 API，不自動開放其他檔案
app = Flask(__name__, static_folder=None)


# ─────────────────────────────────────────
# 資料庫
# ─────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """建立使用者資料表（若不存在）。

    每個使用者一列，練習紀錄整包存成 JSON（record 欄位），
    結構與前端完全一致：{pass, created, total, romaTry, romaOk, scores, days, chars}
    """
    conn = get_db()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS users (
            username    TEXT PRIMARY KEY,
            pass        TEXT NOT NULL,       -- 前端算好的 SHA-256 雜湊
            record      TEXT NOT NULL,       -- 練習紀錄 JSON
            updated_at  TEXT NOT NULL
        )"""
    )
    conn.commit()
    conn.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def blank_record(pass_hash):
    return {
        "pass": pass_hash,
        "created": int(datetime.now().timestamp() * 1000),
        "total": 0,
        "romaTry": 0,
        "romaOk": 0,
        "scores": [],
        "days": {},
        "chars": {},
    }


# ─────────────────────────────────────────
# 前端頁面
# ─────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory(BASE, "index.html")


# ─────────────────────────────────────────
# API
# ─────────────────────────────────────────
@app.route("/api/ping")
def ping():
    """前端用來偵測「是否有後端」。"""
    return jsonify({"ok": True})


@app.route("/api/register", methods=["POST"])
def register():
    d = request.get_json(force=True, silent=True) or {}
    u = (d.get("user") or "").strip()
    p = d.get("pass") or ""
    if len(u) < 2 or not p:
        return jsonify({"ok": False, "error": "帳號至少 2 個字，且需有密碼"})
    conn = get_db()
    if conn.execute("SELECT 1 FROM users WHERE username=?", (u,)).fetchone():
        conn.close()
        return jsonify({"ok": False, "error": "此帳號已存在，請直接登入"})
    rec = blank_record(p)
    conn.execute(
        "INSERT INTO users (username, pass, record, updated_at) VALUES (?, ?, ?, ?)",
        (u, p, json.dumps(rec, ensure_ascii=False), now()),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "record": rec})


@app.route("/api/login", methods=["POST"])
def login():
    d = request.get_json(force=True, silent=True) or {}
    u = (d.get("user") or "").strip()
    p = d.get("pass") or ""
    conn = get_db()
    row = conn.execute(
        "SELECT pass, record FROM users WHERE username=?", (u,)
    ).fetchone()
    conn.close()
    if not row:
        return jsonify({"ok": False, "error": "查無此帳號，請先註冊"})
    if row["pass"] != p:
        return jsonify({"ok": False, "error": "密碼錯誤"})
    return jsonify({"ok": True, "record": json.loads(row["record"])})


@app.route("/api/save", methods=["POST"])
def save():
    """前端 persist()：驗證密碼後，整包覆蓋該使用者的紀錄。"""
    d = request.get_json(force=True, silent=True) or {}
    u = (d.get("user") or "").strip()
    p = d.get("pass") or ""
    rec = d.get("record")
    if not isinstance(rec, dict):
        return jsonify({"ok": False, "error": "資料格式錯誤"})
    conn = get_db()
    row = conn.execute("SELECT pass FROM users WHERE username=?", (u,)).fetchone()
    if not row or row["pass"] != p:
        conn.close()
        return jsonify({"ok": False, "error": "驗證失敗"})
    # 分數只保留最近 500 筆，避免無限成長
    if isinstance(rec.get("scores"), list):
        rec["scores"] = rec["scores"][-500:]
    # 密碼不由這支 API 變更，維持資料庫既有的雜湊
    rec["pass"] = row["pass"]
    conn.execute(
        "UPDATE users SET record=?, updated_at=? WHERE username=?",
        (json.dumps(rec, ensure_ascii=False), now(), u),
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# ─────────────────────────────────────────
# 啟動
# ─────────────────────────────────────────
def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


if __name__ == "__main__":
    init_db()
    ip = get_local_ip()
    port = 5001  # 用 5001，避免和家庭記帳系統的 5000 衝突
    print("=" * 50)
    print("  🈵 五十音手寫練習系統已啟動！")
    print("=" * 50)
    print(f"  本機開啟：http://127.0.0.1:{port}")
    print(f"  手機開啟：http://{ip}:{port}")
    print(f"  （手機需連同一個 Wi-Fi）")
    print("=" * 50)
    print("  按 Ctrl+C 可停止程式")
    print("=" * 50)
    app.run(host="0.0.0.0", port=port, debug=False)
