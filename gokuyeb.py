#!/usr/bin/env python3
"""PIN CHAT - Single-File Python 3 App (HTTP on 127.0.0.1:8080)"""

from __future__ import annotations

import http.server
import json
import os
import queue
import re
import secrets
import signal
import socket
import socketserver
import sqlite3
import threading
import webbrowser
from http import cookies
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", "8080"))
ALLOWED_PIN = "079"
MAX_PFP_DATA_LEN = 750_000

try:
    DB_PATH = Path(__file__).resolve().with_name("pinchat.db")
except NameError:
    DB_PATH = Path.cwd() / "pinchat.db"

db_lock = threading.Lock()
admit_lock = threading.Lock()
sse_lock = threading.Lock()
sse_clients: dict[int, list[queue.Queue]] = {}
SERVER_REF = None

HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>PIN CHAT (079)</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--sub:#eef0f4;--fg:#111827;--mut:#6b7280;--bd:#e5e7eb;--me:#111827;--mefg:#fff;--err:#dc2626}
[data-theme="dark"]{--bg:#0b0c10;--card:#14161d;--sub:#1e212b;--fg:#f3f4f6;--mut:#9ca3af;--bd:#272a36;--me:#f3f4f6;--mefg:#0b0c10;--err:#ef4444}
*{box-sizing:border-box}
html,body{height:100%;margin:0;background:var(--bg);color:var(--fg);font:15px/1.4 system-ui,sans-serif}
.s{display:none;height:100%;flex-direction:column}
.s.on{display:flex}
.box{margin:auto;width:min(92vw,370px);background:var(--card);border:1px solid var(--bd);border-radius:18px;padding:24px;text-align:center}
input,button{font:inherit;color:inherit;border-radius:12px;border:1px solid var(--bd);padding:10px 12px;background:var(--sub)}
.box input{width:100%;margin:6px 0}
.pin{text-align:center;font-size:28px;font-weight:700;letter-spacing:.35em}
button.p{background:var(--me);color:var(--mefg);border:0;width:100%;margin-top:8px;cursor:pointer;font-weight:600}
button.sm{padding:6px 10px;font-size:13px;cursor:pointer}
button.off{color:var(--err);border-color:var(--err)}
.err{color:var(--err);min-height:1.3em;font-size:13px;margin:4px 0}
.av{width:34px;height:34px;border-radius:50%;object-fit:cover;background:var(--sub);border:1px solid var(--bd);display:inline-flex;align-items:center;justify-content:center;font-weight:700;font-size:13px;flex-shrink:0}
.av.lg{width:72px;height:72px;font-size:22px;margin:0 auto 10px}
header{display:flex;align-items:center;gap:8px;padding:10px 12px;background:var(--card);border-bottom:1px solid var(--bd)}
header .meta{flex:1;min-width:0}
header .meta b{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
header small{color:var(--mut);font-size:12px}
#log{flex:1;overflow-y:auto;padding:12px;display:flex;flex-direction:column;gap:8px;max-width:860px;width:100%;margin:0 auto}
.mw{display:flex;gap:8px;align-items:flex-end;max-width:84%}
.mw.me{align-self:flex-end;flex-direction:row-reverse}
.m{background:var(--card);border:1px solid var(--bd);border-radius:16px;padding:8px 12px;word-break:break-word}
.mw.me .m{background:var(--me);color:var(--mefg);border-color:transparent}
.m .u{font-size:11px;opacity:.7;font-weight:600}
.m .t{font-size:10px;opacity:.6;text-align:right;margin-top:3px}
.q{border-left:3px solid currentColor;padding:2px 6px;margin:3px 0;font-size:12px;opacity:.82;cursor:pointer}
.bar{display:flex;gap:6px;margin-top:6px}
.bar button{padding:3px 8px;font-size:12px;cursor:pointer}
#rp{display:none;padding:6px 14px;background:var(--sub);border-top:1px solid var(--bd);font-size:13px;justify-content:space-between;align-items:center}
#rp.on{display:flex}
form{display:flex;gap:8px;padding:10px 12px;background:var(--card);border-top:1px solid var(--bd);max-width:860px;width:100%;margin:0 auto}
form input{flex:1}
#drawer-bg{display:none;position:fixed;inset:0;background:rgba(0,0,0,.5);z-index:40}
#drawer-bg.on{display:block}
#drawer{position:fixed;top:0;bottom:0;left:0;width:min(82vw,300px);background:var(--card);border-right:1px solid var(--bd);z-index:50;transform:translateX(-100%);transition:transform .2s;display:flex;flex-direction:column;padding:14px}
#drawer.on{transform:translateX(0)}
#tlist{flex:1;overflow-y:auto;margin-top:12px;display:flex;flex-direction:column;gap:6px}
.ti{display:flex;align-items:center;gap:6px;padding:8px 10px;border-radius:10px;border:1px solid var(--bd);background:var(--sub);cursor:pointer}
.ti.active{border-color:var(--fg);font-weight:600}
.ti span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14px}
.modal{display:none;position:fixed;inset:0;background:rgba(0,0,0,.6);z-index:60;align-items:center;justify-content:center;padding:16px}
.modal.on{display:flex}
.mcard{background:var(--card);border:1px solid var(--bd);border-radius:18px;padding:20px;width:min(92vw,360px);text-align:center}
</style>
</head>
<body>
<div class="s on" id="s-join">
  <div class="box">
    <div style="display:flex;justify-content:space-between;margin-bottom:8px">
      <button class="sm off" id="off-1" type="button">Switch Off</button>
      <button class="sm" id="theme" type="button">Theme</button>
    </div>
    <h1 style="margin:4px 0">PIN CHAT</h1>
    <p style="color:var(--mut);margin:0 0 14px;font-size:14px">Enter PIN to open chat.</p>
    <div id="join-pfp-prev" style="margin:6px auto"></div>
    <input type="file" id="join-pfp-pick" accept="image/jpeg,image/png,image/webp" hidden>
    <div style="display:flex;gap:6px;justify-content:center;margin-bottom:6px">
      <button class="sm" id="join-pfp-btn" type="button">Add PFP (optional)</button>
      <button class="sm off" id="join-pfp-clr" type="button">Clear</button>
    </div>
    <input id="pin" class="pin" inputmode="numeric" maxlength="3" placeholder="000">
    <input id="uname" maxlength="24" placeholder="Your username">
    <div class="err" id="jerr"></div>
    <button class="p" id="go" type="button">Enter</button>
  </div>
</div>

<div class="s" id="s-full">
  <div class="box">
    <h1>ROOM FULL</h1>
    <p style="color:var(--mut)">This chat already has two participants.<br>You cannot access this conversation right now.</p>
    <button class="p" onclick="show('s-join')" type="button">Back</button>
  </div>
</div>

<div class="s" id="s-off">
  <div class="box">
    <h1>SERVER OFF</h1>
    <p style="color:var(--mut)">Chats saved and background Python server stopped.</p>
  </div>
</div>

<div class="s" id="s-chat">
  <header>
    <button class="sm" id="menu-btn" type="button" title="Saved Chats">Menu</button>
    <div id="peer-av-slot"></div>
    <div class="meta"><b id="title">PIN CHAT</b><small id="status">Connecting...</small></div>
    <button class="sm" id="prof-btn" type="button">Profile</button>
    <button class="sm" id="lv" type="button">Exit</button>
    <button class="sm off" id="off-2" type="button">Off</button>
  </header>
  <div id="log"></div>
  <div id="rp"><span id="rpt"></span><button class="sm" id="rpc" type="button">x</button></div>
  <form id="f"><input id="txt" maxlength="2000" placeholder="Message" autocomplete="off"><button class="p" style="width:auto;margin:0" type="submit">Send</button></form>
</div>

<div id="drawer-bg"></div>
<aside id="drawer">
  <div style="display:flex;justify-content:space-between;align-items:center">
    <b>Saved Chats</b>
    <button class="sm" id="drawer-close" type="button">x</button>
  </div>
  <button class="p" id="new-chat-btn" type="button">+ New Chat</button>
  <div id="tlist"></div>
</aside>

<div class="modal" id="m-prof">
  <div class="mcard">
    <h3 style="margin:0 0 10px">Your Profile</h3>
    <div id="pfp-preview"></div>
    <input type="file" id="pfp-pick" accept="image/jpeg,image/png,image/webp" hidden>
    <div style="display:flex;gap:8px;justify-content:center;margin:8px 0">
      <button class="sm" id="pfp-choose" type="button">Upload PFP</button>
      <button class="sm off" id="pfp-remove" type="button">Remove</button>
    </div>
    <input id="prof-name" style="width:100%;margin:8px 0" maxlength="24" placeholder="Username">
    <div class="err" id="perr"></div>
    <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:8px">
      <button class="sm" id="prof-cancel" type="button">Cancel</button>
      <button class="p" id="prof-save" style="width:auto;margin:0" type="button">Save</button>
    </div>
  </div>
</div>

<script>
const $=id=>document.getElementById(id);
let me=null,es=null,replyTo=null,threads=[],activeTid=null,pendingPfp=undefined,joinPfp=null;
const setTheme=t=>{document.documentElement.setAttribute('data-theme',t);localStorage.setItem('t',t);};
setTheme(localStorage.getItem('t')||(matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light'));
$('theme').onclick=()=>setTheme(document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark');
const show=id=>document.querySelectorAll('.s').forEach(s=>s.classList.toggle('on',s.id===id));
$('pin').oninput=()=>{$('pin').value=$('pin').value.replace(/[^0-9]/g,'').slice(0,3);};

function avEl(pfp,name,lg=false){
  if(pfp){
    const img=document.createElement('img');
    img.className='av'+(lg?' lg':'');img.src=pfp;img.alt=name||'';return img;
  }
  const d=document.createElement('div');
  d.className='av'+(lg?' lg':'');d.textContent=(name||'?').slice(0,2).toUpperCase();return d;
}

function toggleDrawer(on){
  $('drawer').classList.toggle('on',on);
  $('drawer-bg').classList.toggle('on',on);
}
$('menu-btn').onclick=()=>{renderThreads();toggleDrawer(true);};
$('drawer-bg').onclick=()=>toggleDrawer(false);
$('drawer-close').onclick=()=>toggleDrawer(false);

async function shutdownServer(){
  if(!confirm('Save all chats and switch off the background server?'))return;
  if(es)es.close();
  await fetch('/api/shutdown',{method:'POST'}).catch(()=>{});
  show('s-off');
}
$('off-1').onclick=shutdownServer;
$('off-2').onclick=shutdownServer;

$('join-pfp-prev').append(avEl(null,'?',true));
$('join-pfp-btn').onclick=()=>$('join-pfp-pick').click();
$('join-pfp-clr').onclick=()=>{
  joinPfp=null;$('join-pfp-prev').innerHTML='';
  $('join-pfp-prev').append(avEl(null,$('uname').value||'?',true));
};
$('join-pfp-pick').onchange=e=>{
  const f=e.target.files[0];if(!f)return;
  if(f.size>524288){$('jerr').textContent='Max PFP size is 512 KB.';return;}
  const rd=new FileReader();
  rd.onload=()=>{
    joinPfp=rd.result;$('jerr').textContent='';$('join-pfp-prev').innerHTML='';
    $('join-pfp-prev').append(avEl(joinPfp,$('uname').value||'?',true));
  };
  rd.readAsDataURL(f);
};
$('go').onclick=async()=>{
  $('jerr').textContent='';
  const pin=$('pin').value,username=$('uname').value.trim();
  const r=await fetch('/api/join',{
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({pin,username,pfp:joinPfp})
  });
  const j=await r.json();
  if(r.ok){me=j.me;openStream();}
  else if(j.error==='ROOM FULL')show('s-full');
  else $('jerr').textContent=j.error||'Failed to join.';
};

function openStream(){
  if(es)es.close();
  const q=activeTid?`?thread_id=${activeTid}`:'';
  es=new EventSource('/api/events'+q);
  es.onmessage=ev=>{
    const m=JSON.parse(ev.data);
    if(m.t==='hello'){
      me=m.me;threads=m.threads||[];activeTid=m.thread_id;
      renderThreads();
      const cur=threads.find(t=>t.id===activeTid);
      $('title').textContent=cur?cur.title:'PIN CHAT';
      $('log').innerHTML='';show('s-chat');
      m.msgs.forEach(x=>$('log').append(msgEl(x)));
      $('log').scrollTop=$('log').scrollHeight;
    }else if(m.t==='msg'){
      if(m.msg.thread_id===activeTid){
        $('log').append(msgEl(m.msg));$('log').scrollTop=$('log').scrollHeight;
      }
      const th=threads.find(t=>t.id===m.msg.thread_id);
      if(th&&m.thread_title)th.title=m.thread_title;
      const cur=threads.find(t=>t.id===activeTid);
      if(cur)$('title').textContent=cur.title;
      renderThreads();
    }else if(m.t==='hidden'){
      document.querySelector(`[data-id="${m.id}"]`)?.remove();
    }else if(m.t==='profile'){
      if(me&&m.participant.id===me.id){me=m.participant;}
      document.querySelectorAll(`[data-s="${m.participant.id}"] .u`).forEach(u=>u.textContent=m.participant.username);
      document.querySelectorAll(`[data-s="${m.participant.id}"] .av`).forEach(old=>old.replaceWith(avEl(m.participant.pfp,m.participant.username)));
    }else if(m.t==='threads'){
      threads=m.threads||[];
      const cur=threads.find(t=>t.id===activeTid);
      if(!cur&&threads.length)switchThread(threads[0].id);
      else{if(cur)$('title').textContent=cur.title;renderThreads();}
    }else if(m.t==='presence'){
      const peer=m.participants.find(p=>p.id!==me.id);
      $('peer-av-slot').innerHTML='';
      $('peer-av-slot').append(peer?avEl(peer.pfp,peer.username):avEl(null,'079'));
      $('status').textContent=peer?`${peer.username} (${peer.online?'online':'offline'})`:'Waiting for other participant...';
    }
  };
  es.onerror=()=>{$('status').textContent='Reconnecting...';};
}

function renderThreads(){
  const box=$('tlist');box.innerHTML='';
  threads.forEach(t=>{
    const row=document.createElement('div');
    row.className='ti'+(t.id===activeTid?' active':'');
    const sp=document.createElement('span');sp.textContent=t.title;
    row.onclick=()=>{toggleDrawer(false);if(t.id!==activeTid)switchThread(t.id);};
    const rn=document.createElement('button');rn.className='sm';rn.textContent='Rename';rn.type='button';
    rn.onclick=async e=>{
      e.stopPropagation();
      const nt=prompt('Rename chat:',t.title);if(!nt||!nt.trim())return;
      await fetch('/api/threads/rename',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:t.id,title:nt.trim()})});
    };
    const dl=document.createElement('button');dl.className='sm off';dl.textContent='Del';rn.type='button';
    dl.onclick=async e=>{
      e.stopPropagation();
      if(!confirm(`Delete "${t.title}"?`))return;
      await fetch('/api/threads/delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:t.id})});
    };
    row.append(sp,rn,dl);box.append(row);
  });
}

function switchThread(tid){
  activeTid=tid;replyTo=null;$('rpc').click();openStream();
}

$('new-chat-btn').onclick=async()=>{
  const title=prompt('Chat title (optional):','New Chat');
  if(title===null)return;
  const r=await fetch('/api/threads',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:title.trim()||'New Chat'})});
  const j=await r.json();
  if(r.ok){toggleDrawer(false);switchThread(j.thread.id);}
};

function msgEl(x){
  const wrap=document.createElement('div');
  wrap.className='mw'+(x.sender_id===me.id?' me':'');
  wrap.dataset.id=x.id;wrap.dataset.s=x.sender_id;
  wrap.append(avEl(x.sender_pfp,x.sender_name));

  const d=document.createElement('div');d.className='m';
  const u=document.createElement('div');u.className='u';u.textContent=x.sender_name;d.append(u);
  if(x.reply_to){
    const q=document.createElement('div');q.className='q';
    q.textContent=`${x.reply_name||'User'}: ${(x.reply_content||'').slice(0,70)}`;
    q.onclick=e=>{e.stopPropagation();document.querySelector(`[data-id="${x.reply_to}"]`)?.scrollIntoView({behavior:'smooth'});};
    d.append(q);
  }
  const c=document.createElement('div');c.textContent=x.content;d.append(c);
  const t=document.createElement('div');t.className='t';
  t.textContent=new Date(x.created_at*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});
  d.append(t);
  d.onclick=()=>{
    const ex=d.querySelector('.bar');if(ex)return ex.remove();
    document.querySelectorAll('.bar').forEach(n=>n.remove());
    const bar=document.createElement('div');bar.className='bar';
    const r=document.createElement('button');r.textContent='Reply';
    r.onclick=e=>{
      e.stopPropagation();replyTo=x.id;
      $('rpt').textContent=`Replying to ${x.sender_name}: ${x.content.slice(0,50)}`;
      $('rp').classList.add('on');bar.remove();$('txt').focus();
    };
    const del=document.createElement('button');del.textContent='DELETE FOR ME';
    del.onclick=e=>{
      e.stopPropagation();
      fetch('/api/hide',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:x.id})});
    };
    bar.append(r,del);d.append(bar);
  };
  wrap.append(d);return wrap;
}

$('prof-btn').onclick=()=>{
  pendingPfp=undefined;$('perr').textContent='';
  $('prof-name').value=me?.username||'';$('pfp-preview').innerHTML='';$('pfp-preview').append(avEl(me?.pfp,me?.username,true));$('m-prof').classList.add('on');
};
$('pfp-choose').onclick=()=>$('pfp-pick').click();$('pfp-pick').onchange=e=>{
  const f=e.target.files[0];if(!f)return;
  if(f.size>524288){$('perr').textContent='Max PFP size is 512 KB.';return;}
  const rd=new FileReader();
  rd.onload=()=>{
    pendingPfp=rd.result;$('perr').textContent='';$('pfp-preview').innerHTML='';$('pfp-preview').append(avEl(pendingPfp,$('prof-name').value,true));
  };
  rd.readAsDataURL(f);
};
$('pfp-remove').onclick=()=>{
  pendingPfp=null;$('pfp-preview').innerHTML='';
  $('pfp-preview').append(avEl(null,$('prof-name').value,true));
};
$('prof-cancel').onclick=()=>$('m-prof').classList.remove('on');
$('prof-save').onclick=async()=>{$('perr').textContent='';
  const payload={username:$('prof-name').value.trim()};
  if(pendingPfp!==undefined)payload.pfp=pendingPfp;
  const r=await fetch('/api/profile',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  const j=await r.json();
  if(!r.ok){$('perr').textContent=j.error||'Failed to save.';return;}$('m-prof').classList.remove('on');
};

$('rpc').onclick=()=>{replyTo=null;$('rp').classList.remove('on');};$('f').onsubmit=async e=>{
  e.preventDefault();const content=$('txt').value.trim();if(!content||!activeTid)return;
  $('txt').value='';const rt=replyTo;$('rpc').click();
  await fetch('/api/send',{
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({thread_id:activeTid,content,replyTo:rt})
  });
};
fetch('/api/me').then(r=>r.json()).then(j=>{if(j.seated&&j.me){me=j.me;openStream();}}).catch(()=>{});
$('lv').onclick=async()=>{
  if(es)es.close();
  await fetch('/api/leave',{method:'POST'});
  show('s-join');
};
</script>
</body>
</html>
"""


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = FULL")
    return conn


DB = get_db()


def init_db() -> None:
    with db_lock:
        DB.executescript(
            """
            CREATE TABLE IF NOT EXISTS participants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT UNIQUE NOT NULL,
                username TEXT NOT NULL,
                pfp TEXT,
                seated INTEGER NOT NULL DEFAULT 1,
                online INTEGER NOT NULL DEFAULT 1,
                last_seen INTEGER NOT NULL DEFAULT (strftime('%s','now'))
            );
            CREATE TABLE IF NOT EXISTS threads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                created_at INTEGER NOT NULL DEFAULT (strftime('%s','now')),
                updated_at INTEGER NOT NULL DEFAULT (strftime('%s','now'))
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id INTEGER NOT NULL DEFAULT 1 REFERENCES threads(id) ON DELETE CASCADE,
                sender_id INTEGER NOT NULL REFERENCES participants(id),
                content TEXT NOT NULL,
                reply_to INTEGER REFERENCES messages(id),
                created_at INTEGER NOT NULL DEFAULT (strftime('%s','now'))
            );
            CREATE TABLE IF NOT EXISTS hidden (
                message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
                participant_id INTEGER NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
                PRIMARY KEY (message_id, participant_id)
            );
            """
        )
        p_cols = {r["name"] for r in DB.execute("PRAGMA table_info(participants)").fetchall()}
        if "pfp" not in p_cols:
            DB.execute("ALTER TABLE participants ADD COLUMN pfp TEXT")
        m_cols = {r["name"] for r in DB.execute("PRAGMA table_info(messages)").fetchall()}
        if "thread_id" not in m_cols:
            DB.execute("ALTER TABLE messages ADD COLUMN thread_id INTEGER NOT NULL DEFAULT 1")
        if DB.execute("SELECT count(*) AS c FROM threads").fetchone()["c"] == 0:
            DB.execute("INSERT INTO threads(id, title) VALUES (1, 'General Chat')")
        DB.execute("UPDATE participants SET seated=0, online=0")
        DB.commit()


def clean_name(name: str) -> str:
    return re.sub(r"[\r\n\t]", " ", str(name or "")).strip()[:24]


def valid_pfp(pfp: str | None) -> bool:
    if pfp is None:
        return True
    if not isinstance(pfp, str) or len(pfp) > MAX_PFP_DATA_LEN:
        return False
    return bool(re.match(r"^data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$", pfp))


def broadcast(event: dict) -> None:
    data = f"data: {json.dumps(event)}\n\n".encode("utf-8")
    with sse_lock:
        for q_list in sse_clients.values():
            for q in list(q_list):
                q.put(data)


def send_to(pid: int, event: dict) -> None:
    data = f"data: {json.dumps(event)}\n\n".encode("utf-8")
    with sse_lock:
        for q in list(sse_clients.get(pid, [])):
            q.put(data)


def list_threads() -> list[dict]:
    with db_lock:
        rows = DB.execute(
            "SELECT id, title, updated_at FROM threads ORDER BY updated_at DESC, id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def presence_payload() -> dict:
    with db_lock:
        rows = DB.execute(
            "SELECT id, username, pfp, online FROM participants WHERE seated=1 ORDER BY id ASC"
        ).fetchall()
    return {"t": "presence", "participants": [dict(r) for r in rows]}


def fetch_messages(pid: int, thread_id: int) -> list[dict]:
    with db_lock:
        rows = DB.execute(
            """
            SELECT m.id, m.thread_id, m.sender_id, p.username AS sender_name, p.pfp AS sender_pfp,
                   m.content, m.reply_to, m.created_at,
                   rm.content AS reply_content, rp.username AS reply_name
            FROM messages m
            JOIN participants p ON p.id = m.sender_id
            LEFT JOIN messages rm ON rm.id = m.reply_to
            LEFT JOIN participants rp ON rp.id = rm.sender_id
            WHERE m.thread_id = ?
              AND NOT EXISTS (
                SELECT 1 FROM hidden h WHERE h.message_id = m.id AND h.participant_id = ?
              )
            ORDER BY m.id ASC
            """,
            (thread_id, pid),
        ).fetchall()
    return [dict(r) for r in rows]


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:
        pass

    def get_sid(self) -> str | None:
        raw = self.headers.get("Cookie", "")
        c = cookies.SimpleCookie()
        try:
            c.load(raw)
        except Exception:
            return None
        if "pinchat_sid" in c:
            val = c["pinchat_sid"].value
            if re.fullmatch(r"[a-f0-9]{48}", val):
                return val
        return None

    def read_json(self) -> dict:
        length = min(int(self.headers.get("Content-Length", "0") or 0), 1_048_576)
        body = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(body.decode("utf-8"))

    def send_json(self, code: int, payload: dict, cookie_sid: str | None = None) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if cookie_sid:
            self.send_header(
                "Set-Cookie",
                f"pinchat_sid={cookie_sid}; HttpOnly; SameSite=Lax; Path=/; Max-Age=31536000",
            )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        if parsed.path in ("/", "/index.html"):
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/me":
            sid = self.get_sid()
            if not sid:
                return self.send_json(200, {"seated": False})
            with db_lock:
                row = DB.execute(
                    "SELECT id, username, pfp FROM participants WHERE session_id=? AND seated=1",
                    (sid,),
                ).fetchone()
            return self.send_json(200, {"seated": bool(row), "me": dict(row) if row else None})

        if parsed.path == "/api/events":
            sid = self.get_sid()
            if not sid:
                return self.send_json(401, {"error": "Unauthorized"})
            with db_lock:
                p = DB.execute(
                    "SELECT id, username, pfp FROM participants WHERE session_id=? AND seated=1",
                    (sid,),
                ).fetchone()
                if p:
                    DB.execute(
                        "UPDATE participants SET online=1, last_seen=strftime('%s','now') WHERE id=?",
                        (p["id"],),
                    )
                    DB.commit()
            if not p:
                return self.send_json(403, {"error": "Unauthorized"})

            threads = list_threads()
            req_tid = (qs.get("thread_id") or [None])[0]
            tid = int(req_tid) if req_tid and req_tid.isdigit() else threads[0]["id"]
            if not any(t["id"] == tid for t in threads):
                tid = threads[0]["id"]

            pid = p["id"]
            q: queue.Queue = queue.Queue()
            with sse_lock:
                sse_clients.setdefault(pid, []).append(q)

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            try:
                hello = {
                    "t": "hello",
                    "me": dict(p),
                    "thread_id": tid,
                    "threads": threads,
                    "msgs": fetch_messages(pid, tid),
                }
                self.wfile.write(f"data: {json.dumps(hello)}\n\n".encode("utf-8"))
                self.wfile.flush()
                broadcast(presence_payload())
                while True:
                    try:
                        chunk = q.get(timeout=15)
                        self.wfile.write(chunk)
                        self.wfile.flush()
                    except queue.Empty:
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
            except Exception:
                pass
            finally:
                with sse_lock:
                    q_list = sse_clients.get(pid, [])
                    if q in q_list:
                        q_list.remove(q)
                    still_online = len(q_list) > 0
                if not still_online:
                    with db_lock:
                        DB.execute(
                            "UPDATE participants SET online=0, last_seen=strftime('%s','now') WHERE id=? AND seated=1",
                            (pid,),
                        )
                        DB.commit()
                    broadcast(presence_payload())
            return

        self.send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path == "/api/shutdown":
            with db_lock:
                DB.commit()
                DB.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            self.send_json(200, {"ok": True})
            if SERVER_REF is not None:
                threading.Thread(target=SERVER_REF.shutdown, daemon=True).start()
            return

        try:
            body = self.read_json()
        except Exception:
            return self.send_json(400, {"error": "Invalid JSON"})

        if parsed.path == "/api/join":
            pin = str(body.get("pin", ""))
            name = clean_name(body.get("username", ""))
            pfp = body.get("pfp", None)
            if pin != ALLOWED_PIN:
                return self.send_json(400, {"error": "Invalid PIN"})
            if not name:
                return self.send_json(400, {"error": "Please enter a username."})
            if not valid_pfp(pfp):
                return self.send_json(400, {"error": "Invalid PFP or too large (max 512 KB)."})

            sid = self.get_sid()
            new_cookie = None
            with admit_lock, db_lock:
                existing = (
                    DB.execute("SELECT * FROM participants WHERE session_id=?", (sid,)).fetchone()
                    if sid
                    else None
                )
                if not existing or not existing["seated"]:
                    cnt = DB.execute("SELECT count(*) AS c FROM participants WHERE seated=1").fetchone()["c"]
                    if cnt >= 2:
                        return self.send_json(409, {"error": "ROOM FULL"})
                if existing:
                    DB.execute(
                        "UPDATE participants SET seated=1, online=1, username=?, pfp=COALESCE(?, pfp), last_seen=strftime('%s','now') WHERE id=?",
                        (name, pfp, existing["id"]),
                    )
                    me_row = DB.execute("SELECT id, username, pfp FROM participants WHERE id=?", (existing["id"],)).fetchone()
                else:
                    if not sid:
                        sid = secrets.token_hex(24)
                        new_cookie = sid
                    cur = DB.execute(
                        "INSERT INTO participants(session_id, username, pfp, seated, online) VALUES (?,?,?,1,1)",
                        (sid, name, pfp),
                    )
                    me_row = DB.execute("SELECT id, username, pfp FROM participants WHERE id=?", (cur.lastrowid,)).fetchone()
                DB.commit()
            return self.send_json(200, {"ok": True, "me": dict(me_row)}, cookie_sid=new_cookie)

        sid = self.get_sid()
        if not sid:
            return self.send_json(401, {"error": "Session expired"})
        with db_lock:
            p = DB.execute(
                "SELECT id, username, pfp FROM participants WHERE session_id=? AND seated=1", (sid,)
            ).fetchone()
        if not p:
            return self.send_json(403, {"error": "Unauthorized"})
        pid = p["id"]

        if parsed.path == "/api/profile":
            name = clean_name(body.get("username", p["username"]))
            if not name:
                return self.send_json(400, {"error": "Username cannot be empty."})
            pfp = body.get("pfp", p["pfp"]) if "pfp" in body else p["pfp"]
            if not valid_pfp(pfp):
                return self.send_json(400, {"error": "Invalid image or too large (max 512 KB)."})
            with db_lock:
                DB.execute("UPDATE participants SET username=?, pfp=? WHERE id=?", (name, pfp, pid))
                DB.commit()
                upd = dict(DB.execute("SELECT id, username, pfp FROM participants WHERE id=?", (pid,)).fetchone())
            broadcast({"t": "profile", "participant": upd})
            broadcast(presence_payload())
            return self.send_json(200, {"ok": True, "participant": upd})

        if parsed.path == "/api/threads":
            title = re.sub(r"[\r\n\t]", " ", str(body.get("title", "New Chat"))).strip()[:60] or "New Chat"
            with db_lock:
                cur = DB.execute("INSERT INTO threads(title) VALUES (?)", (title,))
                th = dict(DB.execute("SELECT id, title, updated_at FROM threads WHERE id=?", (cur.lastrowid,)).fetchone())
                DB.commit()
            broadcast({"t": "threads", "threads": list_threads()})
            return self.send_json(200, {"ok": True, "thread": th})

        if parsed.path == "/api/threads/rename":
            tid = int(body.get("id", 0) or 0)
            title = re.sub(r"[\r\n\t]", " ", str(body.get("title", ""))).strip()[:60]
            if not tid or not title:
                return self.send_json(400, {"error": "Invalid title"})
            with db_lock:
                DB.execute("UPDATE threads SET title=?, updated_at=strftime('%s','now') WHERE id=?", (title, tid))
                DB.commit()
            broadcast({"t": "threads", "threads": list_threads()})
            return self.send_json(200, {"ok": True})

        if parsed.path == "/api/threads/delete":
            tid = int(body.get("id", 0) or 0)
            with db_lock:
                DB.execute("DELETE FROM threads WHERE id=?", (tid,))
                if DB.execute("SELECT count(*) AS c FROM threads").fetchone()["c"] == 0:
                    DB.execute("INSERT INTO threads(title) VALUES ('General Chat')")
                DB.commit()
            broadcast({"t": "threads", "threads": list_threads()})
            return self.send_json(200, {"ok": True})

        if parsed.path == "/api/send":
            content = str(body.get("content", "")).strip()[:2000]
            tid = int(body.get("thread_id", 0) or 0)
            if not content or not tid:
                return self.send_json(400, {"error": "Empty message"})
            reply_to = body.get("replyTo")
            with db_lock:
                th = DB.execute("SELECT id, title FROM threads WHERE id=?", (tid,)).fetchone()
                if not th:
                    return self.send_json(404, {"error": "Chat not found"})
                rt = None
                if reply_to:
                    r = DB.execute("SELECT id FROM messages WHERE id=? AND thread_id=?", (int(reply_to), tid)).fetchone()
                    rt = r["id"] if r else None
                cur = DB.execute(
                    "INSERT INTO messages(thread_id, sender_id, content, reply_to) VALUES (?,?,?,?)",
                    (tid, pid, content, rt),
                )
                new_title = None
                if th["title"] in ("New Chat", "General Chat"):
                    new_title = content[:36] + ("..." if len(content) > 36 else "")
                    DB.execute(
                        "UPDATE threads SET title=?, updated_at=strftime('%s','now') WHERE id=?",
                        (new_title, tid),
                    )
                else:
                    DB.execute("UPDATE threads SET updated_at=strftime('%s','now') WHERE id=?", (tid,))
                row = DB.execute(
                    """
                    SELECT m.id, m.thread_id, m.sender_id, p.username AS sender_name, p.pfp AS sender_pfp,
                           m.content, m.reply_to, m.created_at,
                           rm.content AS reply_content, rp.username AS reply_name
                    FROM messages m
                    JOIN participants p ON p.id = m.sender_id
                    LEFT JOIN messages rm ON rm.id = m.reply_to
                    LEFT JOIN participants rp ON rp.id = rm.sender_id
                    WHERE m.id = ?
                    """,
                    (cur.lastrowid,),
                ).fetchone()
                DB.commit()
            broadcast({"t": "msg", "msg": dict(row), "thread_title": new_title})
            return self.send_json(200, {"ok": True})

        if parsed.path == "/api/hide":
            msg_id = int(body.get("id", 0) or 0)
            with db_lock:
                DB.execute(
                    "INSERT OR IGNORE INTO hidden(message_id, participant_id) VALUES (?,?)",
                    (msg_id, pid),
                )
                DB.commit()
            send_to(pid, {"t": "hidden", "id": msg_id})
            return self.send_json(200, {"ok": True})

        if parsed.path == "/api/leave":
            with db_lock:
                DB.execute("UPDATE participants SET seated=0, online=0 WHERE id=?", (pid,))
                DB.commit()
            broadcast(presence_payload())
            return self.send_json(200, {"ok": True})

        return self.send_json(404, {"error": "Not found"})


class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


if __name__ == "__main__":
    init_db()
    SERVER_REF = ThreadedHTTPServer((HOST, PORT), Handler)
    url = f"http://127.0.0.1:{PORT}"
    try:
        _s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        _s.connect(("8.8.8.8", 80))
        wifi_ip = _s.getsockname()[0]
        _s.close()
    except Exception:
        wifi_ip = "127.0.0.1"
    print(f"PIN CHAT running (PIN: {ALLOWED_PIN})")
    print(f"  This phone : {url}")
    print(f"  Same Wi-Fi : http://{wifi_ip}:{PORT}")
    print("Use the 'Switch Off' button in the app to save & stop the server.")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()

    def _graceful(*_):
        threading.Thread(target=SERVER_REF.shutdown, daemon=True).start()

    for _sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(_sig, _graceful)
        except Exception:
            pass
    try:
        SERVER_REF.serve_forever()
    finally:
        with db_lock:
            DB.commit()
            DB.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        DB.close()
        print("PIN CHAT server stopped cleanly.")
