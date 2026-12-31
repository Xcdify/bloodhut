"""How much memory does a hut take that does nothing? python3 bench/memory.py [port]"""
import concurrent.futures as cf, http.client, json, os, re, subprocess, sys, threading, time
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7474
local = threading.local()
def call(m, p, b=None):
    if not hasattr(local, 'c'): local.c = http.client.HTTPConnection('localhost', PORT, timeout=60)
    local.c.request(m, p, json.dumps(b) if b is not None else None); d = local.c.getresponse().read(); return json.loads(d) if d else None
def pids(what): return [int(x) for x in subprocess.run(['pgrep', '-f', what], capture_output=True, text=True).stdout.split()]
def own(ps):
    """Memory that belongs to these programs alone, in MB, as the kernel counts it. A machine's own memory is part of it."""
    t = subprocess.run(['footprint', *[a for p in ps for a in ('-p', str(p))]], capture_output=True, text=True).stdout
    found = re.findall(r'phys_footprint:\s*([\d.]+)\s*(KB|MB|GB)', t); assert len(found) == len(ps), (len(found), len(ps))
    return sum(float(x) * {'KB': 1 / 1024, 'MB': 1, 'GB': 1024}[u] for x, u in found)
with cf.ThreadPoolExecutor(8) as ex:
    mine = pids('bloodhut-quick') + pids('bloodhut --data'); a = own(mine); n = 5000
    ids = [r['id'] for r in ex.map(lambda i: call('POST', '/huts', {'cmd': 'mkdir -p src; echo "print(1)" > src/a.py; ls'}), range(n))]
    b = own(mine); R = {'simulated, KB per hut': round((b - a) * 1024 / n, 1), 'simulated huts': n}; print(f'simulated: {(b - a) * 1024 / n:.1f} KB for each of {n} huts with a small file ({a:.0f} MB before, {b:.0f} MB after)')
    list(ex.map(lambda i: call('DELETE', '/huts/' + i), ids))
    machines = lambda: pids('mitosis serve')
    time.sleep(1); p0 = set(machines()); n = 40
    ids = [r['id'] for r in ex.map(lambda i: call('POST', '/huts', {'only': 'linux', 'cmd': 'mkdir -p src; echo "print(1)" > src/a.py; ls'}), range(n))]
    time.sleep(2); p1 = [p for p in machines() if p not in p0]; m = own(p1); R |= {'Linux, MB per machine after one command': round(m / len(p1), 1), 'machines': len(p1)}; print(f'Linux: {m / len(p1):.1f} MB for each of {len(p1)} machines that ran one command')
    list(ex.map(lambda i: call('DELETE', '/huts/' + i), ids))
json.dump(R, open(os.path.join(os.path.dirname(__file__), 'memory.json'), 'w'), indent=1)
