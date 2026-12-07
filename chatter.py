import re, time, collections

def entrance_rule(cfg,user,tags):
 rules=cfg.get('entrances',{})
 badges={x.split('/')[0] for x in tags.get('badges','').split(',')}
 for key in ['user:'+user.casefold()]+['role:'+r for r,match in [('moderator','moderator' in badges),('vip','vip' in badges),('subscriber',bool(badges & {'subscriber','founder'}))] if match]:
  rule=rules.get(key,{})
  if rule.get('enabled'):return key,rule
 return None,None

class Chatter:
 def __init__(self,app):
  self.app=app; self.seen=set(); self.pending=collections.deque(maxlen=100); self.cfg=app.cfg.setdefault('chatter',{})
 def reset(self):
  self.seen.clear(); self.pending.clear()
 def receive(self,line):
  m=re.match(r'(?:@([^ ]+) )?:([^! ]+)!\S+ PRIVMSG #(\S+) :(.*)',line)
  if not m:return
  raw,user,channel,msg=m.groups(); tags=dict(x.split('=',1) for x in (raw or '').split(';') if '=' in x)
  if user.casefold() in {self.app.cfg['username'].casefold(),channel.casefold()}:return
  if self.app.cfg['moderation'] and any(w.casefold() in msg.casefold() for w in self.app.cfg['banned']):return
  key=(channel.casefold(),tags.get('user-id') or user.casefold())
  if key in self.seen:return
  self.seen.add(key)
  kind='New chatter' if tags.get('first-msg')=='1' else 'Returning chatter'
  key,rule=entrance_rule(self.cfg,user,tags)
  p=rule if rule is not None else self.cfg.get(kind,{})
  if not p.get('enabled',False):return
  self.app.alerts.push("Entrance",user,p.get("alert",{})) if rule is not None else self.app.alerts.push(kind,user)
  message=p.get('message','').replace('{user}',user).replace('{channel}',channel)
  if message.strip():self.pending.append((time.monotonic()+p.get('delay',0),channel,message))
 def tick(self):
  now=time.monotonic()
  for item in list(self.pending):
   due,channel,msg=item
   if channel!=self.app.cfg['channel'] or now>due+120:self.pending.remove(item); continue
   if now>=due and self.app.send(msg):self.pending.remove(item); break
