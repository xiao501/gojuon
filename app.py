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
    # 筆順範本：全體共用（老師建立一次），每個假名一筆
    conn.execute(
        """CREATE TABLE IF NOT EXISTS templates (
            kana        TEXT PRIMARY KEY,
            strokes     TEXT NOT NULL,       -- 筆跡向量 JSON（含筆順）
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


# PWA 靜態檔（讓「加到主畫面」在同一伺服器可運作）
@app.route("/manifest.json")
def manifest():
    return send_from_directory(BASE, "manifest.json", mimetype="application/manifest+json")


@app.route("/sw.js")
def service_worker():
    return send_from_directory(BASE, "sw.js", mimetype="application/javascript")


@app.route("/icon.svg")
def icon():
    return send_from_directory(BASE, "icon.svg", mimetype="image/svg+xml")


# ─────────────────────────────────────────
# API
# ─────────────────────────────────────────
@app.route("/api/ping")
def ping():
    """前端用來偵測「是否有後端」。"""
    return jsonify({"ok": True})


@app.route("/api/enter", methods=["POST"])
def enter():
    """免密碼：用暱稱進入。沒有這個暱稱就自動建立一份新紀錄。"""
    d = request.get_json(force=True, silent=True) or {}
    u = (d.get("user") or "").strip()
    if not u:
        return jsonify({"ok": False, "error": "請輸入暱稱"})
    conn = get_db()
    row = conn.execute("SELECT record FROM users WHERE username=?", (u,)).fetchone()
    if row:
        rec = json.loads(row["record"])
    else:
        rec = blank_record("")
        conn.execute(
            "INSERT INTO users (username, pass, record, updated_at) VALUES (?, ?, ?, ?)",
            (u, "", json.dumps(rec, ensure_ascii=False), now()),
        )
        conn.commit()
    conn.close()
    return jsonify({"ok": True, "record": rec})


@app.route("/api/save", methods=["POST"])
def save():
    """前端 persist()：整包覆蓋（或建立）該暱稱的紀錄。免密碼，家用區網情境。"""
    d = request.get_json(force=True, silent=True) or {}
    u = (d.get("user") or "").strip()
    rec = d.get("record")
    if not u or not isinstance(rec, dict):
        return jsonify({"ok": False, "error": "資料格式錯誤"})
    # 分數只保留最近 500 筆，避免無限成長
    if isinstance(rec.get("scores"), list):
        rec["scores"] = rec["scores"][-500:]
    conn = get_db()
    exists = conn.execute("SELECT 1 FROM users WHERE username=?", (u,)).fetchone()
    if exists:
        conn.execute(
            "UPDATE users SET record=?, updated_at=? WHERE username=?",
            (json.dumps(rec, ensure_ascii=False), now(), u),
        )
    else:
        conn.execute(
            "INSERT INTO users (username, pass, record, updated_at) VALUES (?, ?, ?, ?)",
            (u, "", json.dumps(rec, ensure_ascii=False), now()),
        )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# ─────────────────────────────────────────
# API：筆順範本（全體共用）
# ─────────────────────────────────────────
@app.route("/api/templates", methods=["GET"])
def get_templates():
    conn = get_db()
    rows = conn.execute("SELECT kana, strokes FROM templates").fetchall()
    conn.close()
    return jsonify({r["kana"]: json.loads(r["strokes"]) for r in rows})


@app.route("/api/templates", methods=["POST"])
def save_template():
    d = request.get_json(force=True, silent=True) or {}
    kana = (d.get("kana") or "").strip()
    strokes = d.get("strokes")
    if not kana or not isinstance(strokes, list):
        return jsonify({"ok": False, "error": "資料格式錯誤"})
    conn = get_db()
    conn.execute(
        """INSERT INTO templates (kana, strokes, updated_at) VALUES (?, ?, ?)
           ON CONFLICT(kana) DO UPDATE SET strokes=excluded.strokes, updated_at=excluded.updated_at""",
        (kana, json.dumps(strokes, ensure_ascii=False), now()),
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
