import json, urllib.request, urllib.parse, urllib.error, time
import keyring
SERVICE='DisasterBot'
DEFAULT_CLIENT_ID='c5sbwmcuoqoiyh27j6d17wq1v518dd'
SCOPES={'chat:read','chat:edit'}
def request(path, data=None, token=None):
    headers={'Authorization':'OAuth '+token} if token else {}
    req=urllib.request.Request('https://id.twitch.tv/oauth2/'+path, data=urllib.parse.urlencode(data).encode() if data is not None else None, headers=headers)
    try:
        with urllib.request.urlopen(req,timeout=15) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        try: msg=json.load(e).get('message','Request rejected')
        except Exception: msg='Request rejected'
        raise ValueError(f'{e.code}: {msg}') from None

def validate(token, client=None):
    info=request('validate',token=token)
    if not SCOPES.issubset(info.get('scopes',[])): raise ValueError('Token lacks chat:read or chat:edit permission.')
    if client and info.get('client_id')!=client: raise ValueError('Token belongs to a different Twitch application.')
    if not info.get('login'): raise ValueError('A user access token is required.')
    return info

def load(client):
    raw=keyring.get_password(SERVICE,client)
    return json.loads(raw) if raw else None

def store(client, tokens): keyring.set_password(SERVICE,client,json.dumps(tokens))
def forget(client):
    try: keyring.delete_password(SERVICE,client)
    except keyring.errors.PasswordDeleteError: pass

def renew(client, tokens):
    try:
        info=validate(tokens['access_token'],client)
        if info.get('expires_in',0)>120: return tokens,info
    except ValueError as e:
        if not str(e).startswith('401:'): raise
    if not tokens.get('refresh_token'): raise ValueError('Session expired. Log in again.')
    new=request('token',{'client_id':client,'grant_type':'refresh_token','refresh_token':tokens['refresh_token']})
    new.setdefault('refresh_token',tokens['refresh_token']); info=validate(new['access_token'],client); store(client,new); return new,info

def device_login(client, notify, stop):
    d=request('device',{'client_id':client,'scopes':' '.join(sorted(SCOPES | {'moderator:read:followers','channel:manage:broadcast','channel:read:stream_key'}))})
    notify(d['verification_uri'],d['user_code']); interval=max(5,int(d.get('interval',5))); deadline=time.monotonic()+int(d['expires_in'])
    while time.monotonic()<deadline and not stop.wait(interval):
        try: tokens=request('token',{'client_id':client,'device_code':d['device_code'],'grant_type':'urn:ietf:params:oauth:grant-type:device_code','scopes':' '.join(sorted(SCOPES | {'moderator:read:followers','channel:manage:broadcast','channel:read:stream_key'}))})
        except ValueError as e:
            msg=str(e).lower()
            if 'authorization_pending' in msg or 'authorization pending' in msg: continue
            if 'slow_down' in msg or 'slow down' in msg: interval+=5; continue
            raise
        info=validate(tokens['access_token'],client); store(client,tokens); return tokens,info
    raise ValueError('Login canceled or expired.')

def stream_key(client, token, info):
    current=validate(token,client)
    if current.get('user_id')!=info.get('user_id'):
        raise ValueError('Account changed. Sign in again.')
    if 'channel:read:stream_key' not in current.get('scopes',[]):
        raise ValueError('Sign in again to grant stream key permission.')
    url='https://api.twitch.tv/helix/streams/key?'+urllib.parse.urlencode({'broadcaster_id':current['user_id']})
    req=urllib.request.Request(url,headers={'Client-Id':client,'Authorization':'Bearer '+token})
    try:
        with urllib.request.urlopen(req,timeout=15) as response:
            key=json.load(response)['data'][0]['stream_key']
    except Exception:
        raise ValueError('Twitch stream key retrieval failed. Reconnect or use a manual key.') from None
    return key
