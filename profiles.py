import copy, json, math
from pathlib import Path

PROFILE_KEYS=('qt_capture','stream','replay')
SCENE_KEYS=('scenes','selected')

def snapshot(data,keys):
    return {k:copy.deepcopy(data[k]) for k in keys if k in data}

def validate_collection(value):
    if not isinstance(value,dict) or not isinstance(value.get('scenes'),dict) or not value['scenes'] or value.get('selected') not in value['scenes']:
        raise ValueError('Invalid scene collection')
    for name,items in value['scenes'].items():
        if not isinstance(name,str) or not name.strip() or not isinstance(items,list): raise ValueError('Invalid scene')
        for item in items:
            if not isinstance(item,dict) or any(not isinstance(item.get(k),str) for k in ('name','kind','value')) or item['kind'] not in ('Capture','Image','Video','Text','Browser'): raise ValueError('Invalid source')
            if any(type(item.get(k)) not in (int,float) or not math.isfinite(item[k]) or abs(item[k])>4 for k in ('x','y','w','h')) or min(item['w'],item['h'])<=0: raise ValueError('Invalid source dimensions')
            if any(type(item.get(k)) is not bool for k in ('visible','locked')): raise ValueError('Invalid source flags')
    return snapshot(value,SCENE_KEYS)

class Collections:
    def __init__(self,data):
        self.data=data
        self.store=data.setdefault('collections_v31',{})
        for group,keys in [('profiles',PROFILE_KEYS),('scenes',SCENE_KEYS)]:
            self.store.setdefault(group,{'Default':snapshot(data,keys)})
            self.store.setdefault(group+'_active','Default')
    def keys(self,group): return PROFILE_KEYS if group=='profiles' else SCENE_KEYS
    def active(self,group): return self.store[group+'_active']
    def names(self,group): return list(self.store[group])
    def save_current(self,group): self.store[group][self.active(group)]=snapshot(self.data,self.keys(group))
    def create(self,group,name,duplicate=True,value=None):
        name=name.strip()
        if not name or name in self.store[group]: raise ValueError('Choose a unique name')
        self.save_current(group)
        if value is None:
            value=snapshot(self.data,self.keys(group)) if duplicate else ({'scenes':{'Gameplay':[]},'selected':'Gameplay'} if group=='scenes' else {})
        self.store[group][name]=copy.deepcopy(value)
    def switch(self,group,name):
        self.save_current(group)
        value=copy.deepcopy(self.store[group][name])
        for k in self.keys(group): self.data.pop(k,None)
        self.data.update(value); self.store[group+'_active']=name
    def rename(self,group,name,new):
        new=new.strip()
        if not new or new in self.store[group]: raise ValueError('Choose a unique name')
        self.save_current(group); self.store[group][new]=self.store[group].pop(name)
        if self.active(group)==name:self.store[group+'_active']=new
    def delete(self,group,name):
        if name==self.active(group):raise ValueError('Switch away from the active item before deleting')
        del self.store[group][name]
    def export_scenes(self,path,name):
        self.save_current('scenes'); Path(path).write_text(json.dumps({'format':'DisasterStudio-scenes-1','collection':self.store['scenes'][name]},indent=2),encoding='utf-8')
    def import_scenes(self,path,name):
        p=Path(path)
        if p.stat().st_size>5_000_000:raise ValueError('Collection too large')
        obj=json.loads(p.read_text(encoding='utf-8'))
        if obj.get('format')!='DisasterStudio-scenes-1':raise ValueError('Unsupported collection format')
        self.create('scenes',name,value=validate_collection(obj.get('collection')))
