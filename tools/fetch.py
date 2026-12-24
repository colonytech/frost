#!/usr/bin/env python3
"""fetch.py VERSION [LOADER] [--assets]: what frost asks the game's keepers for, checked as it comes.

    the game       the version's own list, its client, the names its keepers publish for it and every library it names, from the keepers of the game
    the loader     fabric's list for that version and every library it names
    the assets     with --assets, the index and every object in it

every file that comes with a name for its bytes is held against that name before it is kept. what is kept lies in .build/game,
which is never part of this repository. one line is printed: how many files, how many bytes, how many were held against a name."""
import concurrent.futures as cf, hashlib, json, sys, time, urllib.request
from pathlib import Path

root = Path(__file__).resolve().parents[1]; out = root / '.build/game'
args = [a for a in sys.argv[1:] if not a.startswith('--')]; version = args[0]; loader = args[1] if len(args) > 1 else None
LIST = 'https://piston-meta.mojang.com/mc/game/version_manifest_v2.json'
FABRIC = 'https://meta.fabricmc.net/v2/versions/loader/%s/%s/profile/json'

def get(url):
    for turn in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'frost'}), timeout=60) as r: return r.read()
        except Exception as e:
            err = e; time.sleep(1 + turn)
    raise SystemExit(f'{url.split("/")[2]}: did not answer ({type(err).__name__})')

def take(job):
    url, path, name = job; path = out / path
    if path.exists() and (name is None or hashlib.sha1(path.read_bytes()).hexdigest() == name): return (0, path.stat().st_size, name is not None)
    b = get(url)
    if name is not None and hashlib.sha1(b).hexdigest() != name: raise SystemExit(f'{path.name}: its bytes are not the ones named')
    path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(b); return (1, len(b), name is not None)

def maven(name):
    g, a, v = name.split(':')[:3]
    return f"{g.replace('.', '/')}/{a}/{v}/{a}-{v}.jar"

out.mkdir(parents=True, exist_ok=True)
entry = next(v for v in json.loads(get(LIST))['versions'] if v['id'] == version)
vj = get(entry['url'])
if hashlib.sha1(vj).hexdigest() != entry['sha1']: raise SystemExit('the version list: its bytes are not the ones named')
(out / 'version.json').write_bytes(vj); V = json.loads(vj)
jobs = [(V['downloads']['client']['url'], 'client.jar', V['downloads']['client']['sha1'])]
if 'client_mappings' in V['downloads']: jobs.append((V['downloads']['client_mappings']['url'], 'client.txt', V['downloads']['client_mappings']['sha1']))
for lib in V['libraries']:
    a = lib.get('downloads', {}).get('artifact')
    if a: jobs.append((a['url'], 'libraries/' + a['path'], a['sha1']))
if loader:
    fj = get(FABRIC % (version, loader)); (out / 'fabric.json').write_bytes(fj)
    for lib in json.loads(fj)['libraries']:
        url = lib['url'].rstrip('/') + '/' + maven(lib['name'])
        jobs.append((url, 'libraries/' + maven(lib['name']), lib.get('sha1') or get(url + '.sha1').decode().split()[0]))
if '--assets' in sys.argv:
    ix = V['assetIndex']; b = get(ix['url'])
    if hashlib.sha1(b).hexdigest() != ix['sha1']: raise SystemExit('the asset index: its bytes are not the ones named')
    (out / 'assets/indexes').mkdir(parents=True, exist_ok=True); (out / f"assets/indexes/{ix['id']}.json").write_bytes(b)
    for h in sorted({o['hash'] for o in json.loads(b)['objects'].values()}):
        jobs.append((f'https://resources.download.minecraft.net/{h[:2]}/{h}', f'assets/objects/{h[:2]}/{h}', h))
jobs = list({j[1]: j for j in jobs}.values())
with cf.ThreadPoolExecutor(12) as ex: got = list(ex.map(take, jobs))
face = {'version': version, 'loader': loader, 'java': V.get('javaVersion', {}).get('majorVersion'), 'main': V.get('mainClass'), 'assets': V['assetIndex']['id'],
        'files': len(got), 'bytes': sum(g[1] for g in got), 'held': sum(g[2] for g in got), 'came now': sum(g[0] for g in got)}
(out / 'fetch.json').write_text(json.dumps(face, indent=1))
print(f"fetch: {version}{' with fabric ' + loader if loader else ''}: {face['files']} files, {face['bytes']} bytes, {face['held']} of {face['files']} held against the name of their bytes, java {face['java']}, asset index {face['assets']}")
