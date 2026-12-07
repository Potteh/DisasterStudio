"""Optional follower EventSub connection; IRC continues handling other alerts."""
import json, threading, urllib.request, urllib.parse, urllib.error
import websocket

class Follows:
    def __init__(self, emit):
        self.emit=emit; self.stop=threading.Event(); self.ws=None; self.thread=None
    def close(self):
        self.stop.set()
        if self.ws:
            try:self.ws.close()
            except Exception:pass
    def start(self, token, info, channel):
        if self.thread and self.thread.is_alive():return
        if 'moderator:read:followers' not in info.get('scopes',[]):
            self.emit('log','Follower alerts require a new Twitch login with follower permission.');return
        self.stop.clear(); self.thread=threading.Thread(target=self.run,args=(token,info,channel),daemon=True);self.thread.start()
    def run(self, token, info, channel):
        headers={'Authorization':'Bearer '+token,'Client-Id':info['client_id'],'Content-Type':'application/json'}
        def api(path, body=None):
            req=urllib.request.Request('https://api.twitch.tv/helix/'+path,headers=headers,data=json.dumps(body).encode() if body else None)
            with urllib.request.urlopen(req,timeout=12) as r:return json.load(r)
        seen=set(); url='wss://eventsub.wss.twitch.tv/ws'; reconnect=False
        try:
            users=api('users?'+urllib.parse.urlencode({'login':channel}))['data']
            if not users:raise ValueError('Channel not found')
            while not self.stop.is_set():
                ws=websocket.create_connection(url,timeout=15); self.ws=ws
                try:
                    while not self.stop.is_set():
                        msg=json.loads(ws.recv()); meta=msg['metadata']; payload=msg['payload']; kind=meta['message_type']
                        if kind=='session_welcome':
                            session=payload['session']; ws.settimeout((session.get('keepalive_timeout_seconds') or 10)+10)
                            if not reconnect:
                                api('eventsub/subscriptions',{'type':'channel.follow','version':'2','condition':{'broadcaster_user_id':users[0]['id'],'moderator_user_id':info['user_id']},'transport':{'method':'websocket','session_id':session['id']}})
                            self.emit('log','Live follower alerts connected.')
                        elif kind=='notification' and meta.get('subscription_type')=='channel.follow':
                            mid=meta['message_id']
                            if mid not in seen:
                                if len(seen)>=2048:seen.clear()
                                seen.add(mid);self.emit('follow',payload['event']['user_name'])
                        elif kind=='session_reconnect':
                            url=payload['session']['reconnect_url'];reconnect=True;break
                        elif kind=='revocation':raise ValueError('Follower permission revoked; reconnect Twitch.')
                finally:ws.close()
        except Exception as e:
            if not self.stop.is_set():self.emit('log','Follower alerts disconnected: '+(str(e) if isinstance(e,(ValueError,urllib.error.HTTPError)) else type(e).__name__))
        finally:self.ws=None
