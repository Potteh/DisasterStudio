"""Twitch Helix channel metadata editor. Network operations run off the GUI thread."""
import json, urllib.request, urllib.parse, urllib.error, threading, queue
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import *

def api(session, path, params, body=None):
    token, info = session
    url = 'https://api.twitch.tv/helix/' + path + '?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={'Authorization':'Bearer '+token,'Client-Id':info['client_id'],'Content-Type':'application/json'}, data=json.dumps(body).encode() if body is not None else None, method='PATCH' if body is not None else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            raw=response.read(); return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        try: msg=json.load(exc).get('message','Request rejected')
        except Exception: msg='Request rejected'
        raise ValueError(f'Twitch {exc.code}: {msg}') from None

def payload(title, game, language, tags):
    title=title.strip(); tags=[x.strip() for x in tags.split(',') if x.strip()]
    if not title or len(title)>140: raise ValueError('Title must contain 1–140 characters.')
    if len(tags)>10 or any(len(t)>25 or any(c.isspace() for c in t) for t in tags): raise ValueError('Use up to 10 tags, each at most 25 characters and without spaces.')
    if len(set(t.casefold() for t in tags))!=len(tags): raise ValueError('Remove duplicate tags.')
    return dict(title=title,game_id=game,broadcaster_language=language.strip(),tags=tags)

def open_manager(app):
    session=getattr(app,'channel_session',None)
    if not session: QMessageBox.warning(app,'Channel management','Log in with your broadcaster Twitch account first.'); return
    token,info=session
    if 'channel:manage:broadcast' not in info.get('scopes',[]): QMessageBox.warning(app,'Channel management','Disconnect and log in with Twitch again to grant channel:manage:broadcast.'); return
    if app.cfg.get('channel','').lower()!=info['login'].lower(): QMessageBox.warning(app,'Channel management','The connected channel must match your broadcaster account.'); return
    d,l=app.form('Twitch channel management'); d.resize(550,420)
    l.addRow('Broadcaster',QLabel(info['login'])); title=QLineEdit(); title.setMaxLength(140); l.addRow('Stream title',title)
    category=QLabel('Not loaded'); l.addRow('Current category',category); search=QLineEdit(); l.addRow('Find category',search); results=QComboBox(); l.addRow('Search results',results)
    language=QLineEdit(); l.addRow('Language code (e.g. en)',language); tags=QLineEdit(); l.addRow('Tags (comma separated)',tags); status=QLabel('Loading channel…'); status.setWordWrap(True); l.addRow(status)
    q=queue.Queue(); state={'busy':False,'loaded':False,'game':''}; params={'broadcaster_id':info['user_id']}
    def run(kind,fn):
        if state['busy']: return
        if getattr(app,'channel_session',None) is not session: status.setText('Session changed. Reopen this window.'); return
        state['busy']=True; status.setText('Contacting Twitch…'); update_buttons()
        def work():
            try:q.put((kind,fn(),None))
            except Exception as e:q.put((kind,None,str(e)))
        threading.Thread(target=work,daemon=True).start()
    def load():run('load',lambda:api(session,'channels',params)['data'][0])
    def find():
        query=search.text().strip()
        if query:run('search',lambda:api(session,'search/categories',{'query':query,'first':25})['data'])
    def save():
        try:
            body=payload(title.text(),results.currentData() if results.currentIndex()>0 else state['game'],language.text(),tags.text())
            if not body['broadcaster_language']:raise ValueError('Enter a language code.')
        except ValueError as e:status.setText(str(e));return
        run('save',lambda:api(session,'channels',params,body))
    refresh=app.button('Refresh from Twitch',load); find_button=app.button('Search categories',find); save_button=app.button('Update Twitch channel',save); l.addRow(find_button); l.addRow(refresh); l.addRow(save_button)
    def update_buttons():
        refresh.setEnabled(not state['busy']); find_button.setEnabled(not state['busy']); save_button.setEnabled(state['loaded'] and not state['busy'])
    def poll():
        try:kind,data,error=q.get_nowait()
        except queue.Empty:return
        state['busy']=False
        if error:status.setText(error)
        elif kind=='load':
            state.update(loaded=True,game=data.get('game_id','')); title.setText(data.get('title','')); category.setText(data.get('game_name') or 'None'); language.setText(data.get('broadcaster_language','')); tags.setText(', '.join(data.get('tags',[]))); results.clear(); results.addItem('Keep current category'); status.setText('Channel loaded.')
        elif kind=='search':
            results.clear(); results.addItem('Keep current category')
            for item in data:results.addItem(item['name'],item['id'])
            status.setText(f'{len(data)} categories found. Select one to apply.')
        elif kind=='save':
            status.setText('Channel updated successfully.'); app.log('Twitch channel metadata updated.'); load()
        update_buttons()
    timer=QTimer(d); timer.timeout.connect(poll); timer.start(100); load(); d.exec(); timer.stop()
