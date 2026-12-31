"""Tests what the huts promise, against a server that runs: python3 tests/huts.py [port]"""
import http.client, json, os, signal, subprocess, sys, threading, time
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7474
def call(m, p, b=None, raw=False):
    c = http.client.HTTPConnection('localhost', PORT, timeout=60)
    c.request(m, p, json.dumps(b) if isinstance(b, (dict, list)) else b); r = c.getresponse(); d = r.read(); c.close()
    return (r.status, d) if raw else json.loads(d) if d else None
new = lambda **k: call('POST', '/huts', k)['id']
run = lambda h, cmd, **k: call('POST', f'/huts/{h}/run', {'cmd': cmd, **k})
lives = lambda h: call('GET', f'/huts/{h}')['lives']
end = lambda h: call('DELETE', f'/huts/{h}')
bad = []
def test(f):
    t = time.time()
    try: f(); print('ok   %-62s %5.0f ms' % (f.__doc__, (time.time() - t) * 1e3))
    except Exception as e: bad.append(f.__doc__); print('FAIL %s: %r' % (f.__doc__, e))
def eq(a, b):
    if a != b: raise AssertionError(f'{a!r} is not {b!r}')

@test
def _():
    "names that can't be there don't block a hut"
    h = new(files={'a.txt': '1'}); put = lambda p: call('PUT', f'/huts/{h}/files?path=' + p, 'x', raw=True)[0]
    eq([put('a.txt/b'), put('n' * 300), put('a%00b'), put('')], [500, 500, 400, 400]); r = run(h, 'uname; ls; cat a.txt'); eq((r['code'], r['out']), (0, 'Linux\na.txt\n1')); end(h)
    h = new(); run(h, 'echo a > f; echo b > f/g'); eq(run(h, 'uname; cat f')['out'], 'Linux\na\n'); end(h)
@test
def _():
    "variables that change bash or the tools count, or not, as in bash"
    for e, c, o in (({'POSIXLY_CORRECT': '1'}, 'pwd; echo x > made; ls /work', '/work\nmade\n'), ({'IFS': ','}, 'x=a,b; for i in $x; do echo $i; done', 'a,b\n'), ({'PWD': '/x'}, 'pwd', '/work\n'), ({'OPTIND': '3'}, 'echo $OPTIND', '1\n'), ({'A': 'b c'}, 'echo "$A"', 'b c\n')):
        h = new(env=e); eq(run(h, c)['out'], o); end(h)
@test
def _():
    "a hut can sleep again right after it woke up, many times"
    h = new(only='linux'); run(h, 'echo 0 > /tmp/n')
    for i in range(1, 7): eq(call('POST', f'/huts/{h}/sleep')['lives'], 'asleep'); r = run(h, f'cat /tmp/n; echo {i} > /tmp/n'); eq(r['out'], f'{i - 1}\n'); time.sleep((0, .12, .24)[i % 3])
    call('POST', f'/huts/{h}/sleep'); time.sleep(.8); eq(run(h, 'cat /tmp/n')['out'], '6\n'); end(h)
@test
def _():
    "a script can't lose the wrapper around it"
    h = new(only='linux'); r = run(h, 'set -C; echo x > n; cd /tmp'); eq((r['err'], r['cwd']), ('', '/tmp')); run(h, 'umount /run/hut; rm -rf /run/hut'); r = run(h, 'echo ok; cd /usr'); eq((r['code'], r['out'], r['cwd']), (0, 'ok\n', '/usr'))
    run(h, 'mkdir -p /work/d; ln -s d /work/l; cd /work/l'); eq(run(h, 'pwd; cd ..; pwd')['out'], '/work/l\n/work\n'); end(h)
@test
def _():
    "writing to a link writes the file it leads to"
    h = new(files={'r': 'old'}); run(h, 'ln -s r l'); call('PUT', f'/huts/{h}/files?path=l', 'new'); eq(run(h, 'cat r; readlink l')['out'], 'newl\n'.replace('newl', 'newr')); end(h)
@test
def _():
    "the machine server can break: huts live on, and new ones come"
    h = new(only='linux'); run(h, 'echo kept > /tmp/k; sleep 300 > /dev/null 2>&1 &'); front = subprocess.check_output(['lsof', '-ti', f'tcp:{PORT}', '-sTCP:LISTEN']).split()[0]; server = [int(p) for p in subprocess.check_output(['pgrep', '-P', front, '-f', 'mitosis serve machines']).split()]
    eq(len(server), 1); os.kill(server[0], signal.SIGKILL); time.sleep(1.5)
    eq(run(h, 'cat /tmp/k; pgrep -c sleep')['out'], 'kept\n1\n'); k = new(only='linux'); eq(run(k, 'uname')['out'], 'Linux\n'); end(k); end(h)
@test
def _():
    "a long script moves to Linux with its files"
    h = new(files={'keep': 'k\n'}); s = '# ' + 'x' * 300_000 + '\nuname; cat keep; mkdir -p d; cd d'; r = run(h, s)
    eq((r['ran'], r['out'], r['cwd']), ('linux', 'Linux\nk\n', '/work/d')); r = run(h, s.replace('cat keep', 'cat ../keep')); eq(r['out'], 'Linux\nk\n'); end(h)
@test
def _():
    "a command that is stopped while the hut moves to Linux costs no files"
    h = new(files={f'f{i}': 'x' * 200_000 for i in range(20)}); eq(run(h, 'cp f0 g')['ran'], 'simulated')
    r = run(h, 'python3 -c "import time; time.sleep(5)"', timeout_ms=1); eq(r['timed_out'], True); eq(run(h, 'ls | wc -l; cat f* g | wc -c')['out'], '21\n4200000\n'); end(h)
@test
def _():
    "reading and writing files while the hut moves to Linux"
    h = new(files={'a': 'first'}); got = []
    ts = [threading.Thread(target=run, args=(h, 'uname'))] + [threading.Thread(target=lambda i=i: got.append((call('PUT', f'/huts/{h}/files?path=n{i}', f'v{i}', raw=True)[0], call('GET', f'/huts/{h}/files?path=n{i}', raw=True)[1], call('GET', f'/huts/{h}/files?path=a', raw=True)[1]))) for i in range(8)]
    [t.start() for t in ts]; [t.join() for t in ts]; eq(sorted(got), sorted((204, f'v{i}'.encode(), b'first') for i in range(8)))
    eq(run(h, 'uname; cat n* | wc -c')['out'], 'Linux\n16\n'); end(h)
@test
def _():
    "a hut whose folder is gone goes on in /work"
    for only in ('', 'linux'):
        h = new(only=only); run(h, 'mkdir d; cd d'); run(h, 'rm -r ../d'); r = run(h, 'pwd; echo ok'); eq((r['out'], r['cwd']), ('/work\nok\n', '/work')); eq(run(h, 'cd ..; pwd')['out'], '/\n'); end(h)
@test
def _():
    "a command that changes its channels or traces itself says what it would say in bash"
    h = new(only='linux'); r = run(h, 'exec 2>&1; echo a; echo b >&2; cd /tmp'); eq((r['out'], r['err'], r['cwd']), ('a\nb\n', '', '/tmp'))
    r = run(h, 'set -x; echo hi'); eq((r['out'], r['err']), ('hi\n', '+ echo hi\n'))
    r = run(h, 'exec 1>&- 2>&-; cd /'); eq((r['code'], r['cwd']), (0, '/')); r = run(h, 'cd /usr; exit 7'); eq((r['code'], r['cwd']), (7, '/usr'))
    r = run(h, "echo \"$0 $# $BASH_ENV$HUT_CWD$HUT_END$OLDPWD.\"; env | grep -c HUT"); eq(r['out'], 'bash 0 .\n0\n'); end(h)
@test
def _():
    "a program that is written again stays a program"
    h = new(files={'x.sh': '#!/bin/sh\necho 1\n'}); run(h, 'chmod 755 x.sh'); call('PUT', f'/huts/{h}/files?path=x.sh', '#!/bin/sh\necho 2\n'); eq(run(h, './x.sh; stat -c %a x.sh')['out'], '2\n755\n'); end(h)
@test
def _():
    "what is too long to give back is marked as cut"
    h = new(only='linux'); r = run(h, 'head -c 20000000 /dev/zero | tr "\\0" a'); eq((r['cut'], run(h, 'echo a')['cut']), (True, False)); end(h)
@test
def _():
    "strange links, and pages of other websites, get no further than the door"
    h = new(files={'a': '1'})
    for p in ('%a', '%', '%zz', '%25%'): call('GET', f'/huts/{h}/files?path=' + p, raw=True)
    s = __import__('socket').create_connection(('localhost', PORT)); s.sendall(f'GET /huts/{h}/files?path=%a\u00e9 HTTP/1.1\r\nHost: localhost\r\n\r\n'.encode()); assert b'404' in s.recv(400).split(b'\r\n')[0]; s.close()
    def ask(path='/huts', **k):
        c = http.client.HTTPConnection('localhost', PORT, timeout=9); c.request('GET', path, headers={a.replace('_', '-'): b for a, b in k.items()}); return c.getresponse().status
    eq([ask(), ask(Sec_Fetch_Site='same-origin'), ask(Sec_Fetch_Site='none'), ask(Sec_Fetch_Site='cross-site'), ask(Sec_Fetch_Site='same-site'), ask(Origin='https://example.com'), ask(Host='example.com'), ask('/', Sec_Fetch_Site='cross-site'), ask('/', Host='example.com')], [200, 200, 200, 403, 403, 403, 403, 200, 403]); end(h)
@test
def _():
    "a hut that can't get its files isn't left behind"
    n = len(call('GET', '/huts')['huts']); r = call('POST', '/huts', {'files': {'/proc/nope/x': 'a'}}); assert 'error' in r, r; eq(len(call('GET', '/huts')['huts']), n)
@test
def _():
    "files, links and the folder come along to Linux"
    h = new(files={'src/a.txt': 'one\n', '/tmp/t': 'tmp'})
    eq(run(h, 'mkdir -p "deep/er dir/x" empty; echo "é ü" > "deep/er dir/y z"; ln -s src/a.txt link; cd deep')['ran'], 'simulated')
    r = run(h, 'uname -s; pwd; cat ../link "er dir/y z" /tmp/t; ls -A .. ; ls -d ../empty; test -d "er dir/x" && echo dir')
    eq(r['ran'], 'linux'); eq(r['out'], 'Linux\n/work/deep\none\né ü\ntmpdeep\nempty\nlink\nsrc\n../empty\ndir\n'); eq(r['cwd'], '/work/deep'); end(h)
@test
def _():
    "a half-done simulated run leaves no traces"
    h = new(); run(h, 'echo keep > a; mkdir d; ln -s a l')
    r = run(h, 'echo gone > a; rm -r d; mkdir e; rm l; echo n > new; cd /tmp; python3 -c "import os; print(sorted(os.listdir(\'/work\')), open(\'/work/a\').read())"')
    eq(r['out'], "['a', 'e', 'new'] gone\n\n"); end(h)   # Linux did the whole run, once
    h = new(only='simulated'); run(h, 'echo keep > a; mkdir d; ln -s a l')
    eq(run(h, 'echo gone > a; rm -r d; mkdir e; rm l; echo n > new; cd /tmp; python3 -c 1')['ran'], 'nowhere')
    eq(run(h, 'cat a l; ls; pwd')['out'], 'keep\nkeep\na\nd\nl\n/work\n'); end(h)
@test
def _():
    "a path through a folder that is not there goes to Linux"
    h = new(files={'a': '1\n', 'd/b': '2\n'}); eq(run(h, 'cat d/../a; cd d; cat ../a')['ran'], 'simulated')
    r = run(h, 'cat x/../a || echo no'); eq((r['ran'], r['out']), ('linux', 'no\n')); end(h)
@test
def _():
    "a crash of the simulation is not noticed: the hut goes on in Linux"
    h = new(files={'in.txt': '3\n1\n2\n'}); run(h, 'sort in.txt > out.txt; mkdir d; cd d'); run(h, 'echo x > y')
    os.kill(int(subprocess.check_output(['pgrep', '-nf', 'bloodhut-quick'])), 0)
    for p in subprocess.check_output(['pgrep', '-f', 'bloodhut-quick']).split(): os.kill(int(p), signal.SIGKILL)
    r = run(h, 'pwd; cat ../out.txt y'); eq(r['out'], '/work/d\n1\n2\n3\nx\n'); eq(r['ran'], 'linux'); end(h)
    h = new(cmd='echo again'); eq(lives(h), 'simulated'); end(h)
@test
def _():
    "a copy of a simulated hut goes its own way"
    h = new(); run(h, 'echo 1 > n'); k = call('POST', f'/huts/{h}/fork', {'count': 3})['huts']; eq(len(k), 3)
    for i, c in enumerate(k): run(c['id'], f'echo {i} >> n')
    eq([run(c['id'], 'cat n')['out'] for c in k], ['1\n0\n', '1\n1\n', '1\n2\n']); eq(run(h, 'cat n')['out'], '1\n')
    for c in k: end(c['id'])
    end(h)
@test
def _():
    "a copy of a Linux hut has the programs that were running"
    h = new(only='linux'); run(h, 'nohup sh -c "i=0; while :; do i=\\$((i+1)); echo \\$i > /tmp/n; sleep 0.05; done" >/dev/null 2>&1 &'); time.sleep(.4)
    c = call('POST', f'/huts/{h}/fork', {'count': 2})['huts']; eq(len(c), 2)
    a = int(run(c[0]['id'], 'cat /tmp/n')['out']); time.sleep(.3); b = int(run(c[0]['id'], 'cat /tmp/n')['out'])
    if not b > a > 3: raise AssertionError((a, b))
    run(c[0]['id'], 'echo mine > /work/x'); eq(run(c[1]['id'], 'ls /work')['out'], '')
    for x in c: end(x['id'])
    end(h)
@test
def _():
    "a hut wakes up with its memory, files and folder"
    h = new(only='linux'); run(h, 'cd /tmp; echo secret > /dev/shm/m; nohup sleep 1000 >/dev/null 2>&1 & cd /tmp; echo f > f')
    eq(call('POST', f'/huts/{h}/sleep')['lives'], 'asleep')
    r = run(h, 'cat /dev/shm/m f; pgrep -c sleep; pwd'); eq(r['out'], 'secret\nf\n1\n/tmp\n'); eq(lives(h), 'linux'); end(h)
@test
def _():
    "a command that takes too long is stopped, and says so"
    h = new(); t = time.time(); r = run(h, 'echo a; sleep 30', timeout_ms=500); eq((r['timed_out'], r['code']), (True, 124))
    if time.time() - t > 5: raise AssertionError('slow')
    end(h)
@test
def _():
    "files of any kind go in and out"
    d = bytes(range(256)) * 5000; h = new()
    eq(call('PUT', f'/huts/{h}/files?path=b%20c.bin', d, raw=True)[0], 204); eq(lives(h), 'simulated')
    eq(call('GET', f'/huts/{h}/files?path=/work/b%20c.bin', raw=True)[1], d)
    r = run(h, 'wc -c < "b c.bin"; md5sum < "b c.bin"'); import hashlib; eq(r['out'], f'{len(d)}\n{hashlib.md5(d).hexdigest()}  -\n')
    eq(call('GET', f'/huts/{h}/files?path=b%20c.bin', raw=True)[1], d)
    eq(call('PUT', f'/huts/{h}/files?path=n/e/w', b'x' * 9_000_000, raw=True)[0], 204); eq(run(h, 'wc -c n/e/w')['out'], '9000000 n/e/w\n')
    eq(call('GET', f'/huts/{h}/files?path=nope', raw=True)[0], 404); end(h)
    h = new(cmd='echo x > x'); eq(call('GET', f'/huts/{h}/files?path=nope', raw=True)[0], 404); eq(lives(h), 'simulated')
    eq(call('GET', f'/huts/{h}/files?path=/etc/hostname', raw=True)[1], b'hut\n'); eq(lives(h), 'linux'); eq(run(h, 'cat x')['out'], 'x\n'); end(h)
@test
def _():
    "many commands in one hut at the same time"
    h = new(); out = []
    def one(i): out.append(run(h, f'echo {i} >> log; python3 -c "print({i})"')['out'])
    ts = [threading.Thread(target=one, args=(i,)) for i in range(12)]; [t.start() for t in ts]; [t.join() for t in ts]
    eq(sorted(map(int, out)), list(range(12))); eq(sorted(map(int, run(h, 'cat log')['out'].split())), list(range(12))); end(h)
@test
def _():
    "an environment is the same in both worlds"
    h = new(env={'NAME': 'Ada L', 'X': '1=2'}); c = 'echo "$NAME|$X|$HOME|$USER|$PATH|$LANG|$PWD|$0|$#|$UNSET|"'
    a = run(h, c); b = run(h, c + '; true $RANDOM'); eq((a['ran'], b['ran']), ('simulated', 'linux')); eq(a['out'], b['out']); end(h)
@test
def _():
    "the internet works in Linux, and can be left out"
    h = new(cmd='python3 -c 1'); eq(run(h, 'curl -s -o /dev/null -w "%{http_code}" https://deb.debian.org/', timeout_ms=15000)['out'], '200'); end(h)
    h = new(internet=False, only='linux'); r = run(h, 'curl -s -m 2 https://deb.debian.org/ || echo no'); eq(r['out'], 'no\n'); end(h)
@test
def _():
    "a long history ends in Linux, and nothing happens twice"
    h = new()
    for i in range(2010): r = run(h, 'echo x >> log')
    eq(lives(h), 'linux'); eq(run(h, 'wc -l < log')['out'], '2010\n'); end(h)
    h = new(); d = b'y' * 4_000_000
    for i in range(12): call('PUT', f'/huts/{h}/files?path=f', d + b'%d' % i, raw=True)
    eq(lives(h), 'linux'); eq(run(h, 'tail -c 2 f')['out'], '11'); end(h)
@test
def _():
    "a hut in which a command runs is not put to sleep"
    h = new(only='linux'); t = threading.Thread(target=run, args=(h, 'sleep 1; echo ok > /work/ok')); t.start(); time.sleep(.3)
    eq(call('POST', f'/huts/{h}/sleep', raw=True)[0], 500); t.join(); eq(call('POST', f'/huts/{h}/sleep')['lives'], 'asleep'); eq(run(h, 'cat ok')['out'], 'ok\n'); end(h)
@test
def _():
    "silent visitors don't keep others out"
    import socket; quiet = [socket.create_connection(('localhost', PORT)) for _ in range(260)]; t = time.time()
    h = new(cmd='echo hi'); end(h); took = time.time() - t; [q.close() for q in quiet]
    if took > 20: raise AssertionError(took)
@test
def _():
    "strangers and nonsense are refused"
    c = http.client.HTTPConnection('localhost', PORT); c.request('GET', '/huts', headers={'Origin': 'https://evil.example'}); eq(c.getresponse().status, 403)
    for host in ('evil.example', 'localhost.evil.example', '127.0.0.1.evil.example:7474'): c = http.client.HTTPConnection('localhost', PORT); c.request('GET', '/huts', headers={'Host': host}); eq(c.getresponse().status, 403)
    eq(call('POST', '/huts/nope/run', {'cmd': 'ls'}, raw=True)[0], 404); eq(call('POST', '/huts', '{"cmd":', raw=True)[0], 400); eq(call('GET', '/x', raw=True)[0], 404)
print('\n%s' % ('All good.' if not bad else f'{len(bad)} failed'))
sys.exit(1 if bad else 0)
