"""Measures a running Bloodhut from the outside, over HTTP on this computer: python3 bench/speed.py [port]

A start is counted as aisandboxbench and ComputeSDK count it: from asking for a sandbox until its first command has
answered. Theirs goes over the internet, this one doesn't.
"""
import http.client, json, os, platform, socket, statistics as st, subprocess, sys, threading, time
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7474
local = threading.local()
def conn():
    c = http.client.HTTPConnection('localhost', PORT, timeout=60); c.connect(); c.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1); return c
def call(m, p, b=None):
    if not hasattr(local, 'c'): local.c = conn()
    local.c.request(m, p, json.dumps(b) if b is not None else None); d = local.c.getresponse().read(); return json.loads(d) if d else None
def ms(f, *a): t = time.perf_counter(); r = f(*a); return (time.perf_counter() - t) * 1e3, r
R = {}
def note(name, x, digits=2):
    x = sorted(x); R[name] = {'median': round(st.median(x), 3), 'p95': round(x[max(0, int(len(x) * .95) - 1)], 3), 'min': round(x[0], 3), 'max': round(x[-1], 3), 'n': len(x)}
    print(f"{name:<58} median {st.median(x):8.{digits}f} ms   p95 {R[name]['p95']:8.{digits}f}   n={len(x)}")
def new(**k): return call('POST', '/huts', k)
def end(h): call('DELETE', '/huts/' + h)
def ready(n=4, t=5):
    e = time.time() + t
    while call('GET', '/health')['ready'] < n and time.time() < e: time.sleep(.01)
def burst(n, body):
    """n huts at the same moment, each from a visitor of its own."""
    out = []; ids = []; go = threading.Barrier(n + 1)
    def one():
        c = conn(); b = json.dumps(body); go.wait(); t = time.perf_counter(); c.request('POST', '/huts', b); r = json.loads(c.getresponse().read()); out.append((time.perf_counter() - t) * 1e3); assert r['first']['code'] == 0 and r['lives'] == ('linux' if 'only' in body else 'simulated'), r; ids.append(r['id']); c.close()
    ts = [threading.Thread(target=one) for _ in range(n)]; [t.start() for t in ts]; go.wait(); t = time.perf_counter(); [x.join() for x in ts]; all_ = (time.perf_counter() - t) * 1e3
    for i in ids: end(i)
    return out, all_
print(platform.machine(), subprocess.check_output(['sysctl', '-n', 'machdep.cpu.brand_string'], text=True).strip() if sys.platform == 'darwin' else '', 'load', '%.1f' % os.getloadavg()[0]); R['load before'] = os.getloadavg()[0]
x = []
for _ in range(400): t, r = ms(lambda: new(cmd='echo hello | tr a-z A-Z')); x.append(t); assert r['first']['out'] == 'HELLO\n' and r['lives'] == 'simulated'; end(r['id'])
note('simulated: new hut + first command', x, 3)
h = new()['id']; note('simulated: next command', [ms(call, 'POST', f'/huts/{h}/run', {'cmd': 'echo hello | tr a-z A-Z'})[0] for _ in range(1000)], 3); end(h)
x = []
for _ in range(40): ready(); t, r = ms(lambda: new(only='linux', cmd='uname -s')); x.append(t); assert r['first']['out'] == 'Linux\n'; end(r['id'])
note('Linux: new hut + first command, a machine was waiting', x)
x = []
for _ in range(20):
    # Empties the shelf first.
    ready(1); held = [new(only='linux')['id'] for _ in range(6)]; t, r = ms(lambda: new(only='linux', cmd='uname -s')); x.append(t); end(r['id']); [end(i) for i in held]
note('Linux: the same, a machine had to be made', x)
files = {f'src/f{i}.py': 'print("hello")\n' * 40 for i in range(20)}; x = []
for _ in range(30): ready(); h = new(files=files, cmd='ls src | wc -l')['id']; t, r = ms(call, 'POST', f'/huts/{h}/run', {'cmd': 'python3 src/f7.py | tail -1'}); x.append(t); assert r['out'] == 'hello\n' and r['moved']; end(h)
note('from simulated to Linux, with 20 files, and run Python', x)
h = new(only='linux')['id']
for c, k in (('true', 'Linux: bash'), ('python3 -c 1', 'Linux: Python starts'), ('node -e 0', 'Linux: Node starts'), ('git --version', 'Linux: git')):
    [call('POST', f'/huts/{h}/run', {'cmd': c}) for _ in range(3)]; note(k, [ms(call, 'POST', f'/huts/{h}/run', {'cmd': c})[0] for _ in range(40)])
call('POST', f'/huts/{h}/run', {'cmd': 'nohup python3 -c "import time; x=list(range(10**6)); open(\'/tmp/up\',\'w\').write(\'1\'); time.sleep(999)" >/dev/null 2>&1 & sleep 0.5'}); x = []
def forked(): c = call('POST', f'/huts/{h}/fork', {'count': 1})['huts'][0]['id']; r = call('POST', f'/huts/{c}/run', {'cmd': 'pgrep -c python3'}); assert r['out'] == '1\n'; return c
for _ in range(20): t, c = ms(forked); x.append(t); end(c)
note('Linux: copy of a running hut + first command', x); x = []
def woken(): r = call('POST', f'/huts/{h}/run', {'cmd': 'pgrep -c python3'}); assert r['out'] == '1\n'
for _ in range(15): r = call('POST', f'/huts/{h}/sleep'); assert r['lives'] == 'asleep', r; time.sleep(.5); x.append(ms(woken)[0])
note('Linux: asleep, and awake + first command', x); end(h)
for n, k, b in ((100, 'simulated', {'cmd': 'echo hi | wc -c'}), (100, 'Linux', {'only': 'linux', 'cmd': 'uname -s'})):
    a = []; w = []
    for _ in range(3): ready(); time.sleep(.5); o, t = burst(n, b); a += o; w.append(t)
    note(f'100 at once, {k}: new hut + first command', a); R[f'100 at once, {k}: until the last'] = [round(t, 1) for t in w]; print(f"{'':<58} the last one after {st.median(w):.0f} ms")
R['load after'] = os.getloadavg()[0]; json.dump(R, open(os.environ.get('OUT', os.path.join(os.path.dirname(__file__), 'speed.json')), 'w'), indent=1); print('load', '%.1f' % os.getloadavg()[0])
