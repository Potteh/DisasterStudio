"""Opt-in trusted local Python extensions, API version 1."""
import importlib.util
import json
import re
import time
from pathlib import Path

class API:
    def __init__(self, manager, name):
        self._manager = manager
        self.name = name
        self.commands = {}
        self.hooks = {}
        self.settings = dict(manager.config.get('settings', {}).get(name, {}))
    def command(self, name, callback, cooldown=10):
        if not re.fullmatch(r'!\w+', name) or not callable(callback):
            raise ValueError('Invalid command')
        self.commands[name.lower()] = (callback, max(1, float(cooldown)))
    def on(self, event, callback):
        if event not in ('chat', 'follow', 'alert_notice', 'online', 'offline') or not callable(callback):
            raise ValueError('Invalid event')
        self.hooks.setdefault(event, []).append(callback)
    def send(self, message):
        return self._manager.send(str(message))
    def log(self, message):
        self._manager.log(f'Plugin {self.name}: {message}')

class Plugins:
    def __init__(self, folder, config, send, log):
        self.folder = Path(folder); self.folder.mkdir(parents=True, exist_ok=True)
        self.config = config; self.send = send; self.log = log
        self.active = {}; self.last = {}; self.errors = {}
    def available(self):
        return sorted(p.stem for p in self.folder.glob('*.py') if re.fullmatch(r'[A-Za-z0-9_-]+', p.stem))
    def load(self, name):
        if name not in self.available() or name in self.active: return
        try:
            api = API(self, name)
            spec = importlib.util.spec_from_file_location('ds_extension_'+name, self.folder/(name+'.py'))
            module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
            module.setup(api)
            self.active[name] = (module, api); self.errors.pop(name, None)
        except Exception as exc:
            self.errors[name] = str(exc); self.log(f'Plugin {name} failed: {exc}')
    def unload(self, name):
        item = self.active.pop(name, None)
        if item:
            try:
                if hasattr(item[0], 'teardown'): item[0].teardown()
            except Exception as exc: self.log(f'Plugin {name} teardown failed: {exc}')
    def close(self):
        for name in list(self.active): self.unload(name)
    def dispatch(self, event, payload):
        for name, (_, api) in list(self.active.items()):
            try:
                for callback in api.hooks.get(event, []): callback(payload)
                if event == 'chat' and not payload.get('self') and not payload.get('blocked'):
                    cmd = payload['message'].split(' ', 1)[0].lower()
                    if cmd in api.commands and not payload.get('builtin'):
                        callback, cooldown = api.commands[cmd]; key = (name, cmd); now = time.monotonic()
                        if now-self.last.get(key, -1e9) >= cooldown:
                            self.last[key] = now; callback(payload)
            except Exception as exc:
                self.errors[name] = str(exc); self.log(f'Plugin {name} disabled after error: {exc}'); self.unload(name)
