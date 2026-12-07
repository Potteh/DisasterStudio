"""HTTPS release manifest checking. Installation remains user initiated."""
import json, re, urllib.request, urllib.parse
VERSION='0.35'
def version_key(value):
    if not isinstance(value,str) or not re.fullmatch(r'\d+\.\d+(?:\.\d+)?',value): raise ValueError('Invalid release version')
    return tuple((list(map(int,value.split('.')))+[0])[:3])
def https_url(value):
    p=urllib.parse.urlsplit(value)
    if p.scheme!='https' or not p.hostname or p.username or p.password: raise ValueError('HTTPS URL required')
    return value
def check(url):
    with urllib.request.urlopen(https_url(url),timeout=10) as response:
        https_url(response.geturl()); raw=response.read(65537)
    if len(raw)>65536: raise ValueError('Manifest too large')
    data=json.loads(raw); latest=data['version']; link=https_url(data['installer_url'])
    return latest,link,version_key(latest)>version_key(VERSION)
