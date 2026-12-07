import sqlite3, time, re

class Loyalty:
 def __init__(self,app,path):
  self.app=app; self.cfg=app.cfg.setdefault('loyalty',{}); self.db=sqlite3.connect(path); self.db.execute('CREATE TABLE IF NOT EXISTS balances(channel TEXT, user TEXT, points INTEGER NOT NULL CHECK(points>=0), PRIMARY KEY(channel,user))'); self.db.commit(); self.last={}; self.replies=[]
 def balance(self,c,u):
  row=self.db.execute('SELECT points FROM balances WHERE channel=? AND user=?',(c,u)).fetchone(); return row[0] if row else 0
 def adjust(self,c,u,n):
  with self.db:
   self.db.execute('INSERT INTO balances VALUES(?,?,?) ON CONFLICT(channel,user) DO UPDATE SET points=max(0,points+?)',(c,u,max(0,n),n))
  return self.balance(c,u)
 def top(self,c):return self.db.execute('SELECT user,points FROM balances WHERE channel=? ORDER BY points DESC,user LIMIT 100',(c,)).fetchall()
 def receive(self,line):
  if not self.cfg.get('enabled'):return
  m=re.match(r'(?:@([^ ]+) )?:([^! ]+)!\S+ PRIVMSG #(\S+) :(.*)',line)
  if not m:return
  raw,u,c,msg=m.groups(); u=u.lower(); c=c.lower()
  if c!=self.app.cfg['channel'].lower() or u in {c,self.app.cfg['username'].lower()}:return
  if self.app.cfg['moderation'] and any(w.casefold() in msg.casefold() for w in self.app.cfg['banned']):return
  tags=dict(x.split('=',1) for x in (raw or '').split(';') if '=' in x); roles={x.split('/')[0] for x in tags.get('badges','').split(',')}; now=time.monotonic(); key=(c,u)
  if now-self.last.get(key,-1e12)>=self.cfg.get('interval',300):
   bonus=max([0]+[self.cfg.get(r,0) for r in ('subscriber','vip','moderator') if r in roles or r=='subscriber' and 'founder' in roles]); self.adjust(c,u,self.cfg.get('rate',10)+bonus); self.last[key]=now
  cmd,_,arg=msg.strip().partition(' '); currency=self.cfg.get('currency','Disaster Coins'); reply=None
  if cmd.lower()=='!points':reply=f'{u}: {self.balance(c,u)} {currency}'
  elif cmd.lower()=='!top':reply='Leaderboard: '+', '.join(f'{n}: {p}' for n,p in self.top(c)[:5])
  elif cmd.lower()=='!rank':
   rank=self.db.execute('SELECT count(*)+1 FROM balances WHERE channel=? AND points>?',(c,self.balance(c,u))).fetchone()[0]; reply=f'{u}: rank #{rank}'
  elif cmd.lower()=='!redeem':
   import os
   reward=self.cfg.get('reward',{}); cost=reward.get('cost',100)
   if arg.strip().casefold()==reward.get('name','sound').casefold() and os.path.isfile(reward.get('sound','')):
    if self.balance(c,u)>=cost and self.app.active and self.app.alerts.cfg.get('enabled'):
     self.adjust(c,u,-cost); self.app.alerts.push('Reward',u,dict(enabled=True,sound=reward['sound'],message='{user} redeemed a reward!',volume=reward.get('volume',70))); reply=f'{u} redeemed {arg}!'
    else:reply=f'{u}: insufficient points or alerts unavailable.'
  if reply and len(self.replies)<20:self.replies.append((now,c,reply))
 def tick(self):
  while self.replies:
   t,c,msg=self.replies[0]
   if time.monotonic()-t>30 or c!=self.app.cfg['channel']:self.replies.pop(0); continue
   if self.app.send(msg):self.replies.pop(0)
   break
