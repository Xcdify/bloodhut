"""Does the simulation ever say something else than Linux?

Runs scripts twice: in a hut that may simulate, and in one that is real Linux. Compares what they say, how they end, in
which folder, and every file, folder and link that is left. The simulation may leave a script to Linux. It may never
give another answer.

  python3 tests/same.py made 600 [seed]     scripts put together at random
  python3 tests/same.py patterns 600 [seed] random patterns for grep, sed and awk
  python3 tests/same.py numbers 600 [seed]  how awk, jq, printf, sort and bash read and write numbers
  python3 tests/same.py big 600 [seed]      long lines, long lists and deep nesting
  python3 tests/same.py cases FOLDER        the cases of bloodkit (parity/cases)
  python3 tests/same.py list                commands as agents write them (tests/agent.txt), and rare ones (tests/rare.txt)
"""
import collections, glob, http.client, json, os, random, sys, threading, time, urllib.parse
PORT = int(os.environ.get('PORT', 7474)); THREADS = int(os.environ.get('THREADS', 6)); LIMIT = float(os.environ.get('LIMIT', 55))
local = threading.local(); errors = []
def call(m, p, b=None):
    if not hasattr(local, 'c'): local.c = http.client.HTTPConnection('localhost', PORT, timeout=60)
    for again in (1, 0):
        try:
            local.c.request(m, p, b if isinstance(b, bytes) else json.dumps(b) if b is not None else None); r = local.c.getresponse(); d = r.read(); d = json.loads(d) if d else None
            if r.status >= 400: errors.append((m, p[:40], d, (b if isinstance(b, str) else str(b))[:80]))
            return d
        except (http.client.HTTPException, OSError):
            local.c = http.client.HTTPConnection('localhost', PORT, timeout=60)
            if not again: raise
LOOK = r'''cd /work; find . /tmp -mindepth 1 ! -name '.hut*' -printf '%y %p %l\n' | sort; find . /tmp -type f ! -name '.hut*' -exec md5sum {} + | sort; true $RANDOM'''
def both(files, script):
    """Returns why it was left to Linux, or the two answers."""
    h = call('POST', '/huts', {'files': files}); a = call('POST', f"/huts/{h['id']}/run", {'cmd': script, 'timeout_ms': 10000})
    if 'error' in a: return 'error', a, None
    if a['ran'] == 'linux':
        call('DELETE', '/huts/' + h['id']); return a.get('moved', '?'), None, None
    fa = call('POST', f"/huts/{h['id']}/run", {'cmd': LOOK})['out']; call('DELETE', '/huts/' + h['id'])
    if not hasattr(local, 'linux'): local.linux = call('POST', '/huts', {'only': 'linux'})['id']
    call('POST', f'/huts/{local.linux}/run', {'cmd': 'cd /; rm -rf /work /tmp/*; mkdir /work; cd /work'})
    if len(files) and sum(map(len, files.values())) < 60000:
        put = 'cd /work\n' + '\n'.join('mkdir -p -- %s; printf %%s %s > %s' % (q(os.path.dirname(os.path.join('/work', p)) or '/'), q(c), q(os.path.join('/work', p))) for p, c in files.items())
        call('POST', f'/huts/{local.linux}/run', {'cmd': put})
    else:
        for p, c in files.items(): call('PUT', f'/huts/{local.linux}/files?path=' + urllib.parse.quote(p), c.encode())
    b = call('POST', f'/huts/{local.linux}/run', {'cmd': script, 'timeout_ms': 10000}); fb = call('POST', f'/huts/{local.linux}/run', {'cmd': LOOK})['out']
    if 'error' in b: return 'error', {'Linux': b['error']}, None
    pick = lambda r, f: {'code': r['code'], 'out': r['out'], 'err': r['err'], 'cwd': r['cwd'], 'files': f}
    return None, pick(a, fa), pick(b, fb)
def loose(x): return {**x, 'out': '\n'.join(sorted(x['out'].split('\n')))}
def go(cases, name):
    t0 = time.time(); it = iter(enumerate(cases)); lock = threading.Lock(); n = collections.Counter(); why = collections.Counter(); wrong = []
    def work():
        while time.time() - t0 < LIMIT:
            with lock:
                try: i, (files, script) = next(it)
                except StopIteration: break
            left, a, b = both(files, script)
            with lock:
                n['all'] += 1
                if left == 'error': n['wrong'] += 1; wrong.append((i, files, script, a, None))
                elif left is not None: n['left'] += 1; why[left[:46]] += 1
                elif a == b: n['same'] += 1
                elif b['code'] == 124: n['too slow for Linux'] += 1
                # Linux lists folders in the order of its disk, which can be any order.
                elif ('find' in script or 'grep' in script) and (loose(a) == loose(b) or '-exec cat' in script): n['same but for the order of files'] += 1
                else: n['wrong'] += 1; wrong.append((i, files, script, a, b))
        if hasattr(local, 'linux'): call('DELETE', '/huts/' + local.linux)
    ts = [threading.Thread(target=work) for _ in range(THREADS)]; [t.start() for t in ts]; [t.join() for t in ts]
    for i, files, script, a, b in wrong[:int(os.environ.get('SHOW', 12))]:
        print(f'\n--- {name} {i}: {script}')
        if b is None: print('   ', a); continue
        for k in a:
            if a[k] == b[k]: continue
            x, y = str(a[k]).split('\n'), str(b[k]).split('\n'); j = next((j for j, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
            print(f'    {k}, line {j + 1}: simulated {x[j:j + 2]}\n    {" " * len(k)}          Linux     {y[j:j + 2]}')
    print(f"\n{name}: {n['all']} scripts in {time.time() - t0:.0f} s. " + ', '.join(f'{v} {k}' for k, v in n.items() if k != 'all'))
    print('left because of: ' + ', '.join(f'{k} {v}' for k, v in why.most_common(18)))
    for e in errors[:9]: print('the server failed:', *e)
    return n['wrong']

# Scripts at random, from what the simulation says it can do.
W = ['alpha', 'beta', 'Gamma', 'delta', 'a b', 'x-1', 'foo.bar', '10', '9', '-3', '007', '', 'Alpha', 'beta2', 'a,b,c', 'k=v', 'TODO fix', '\tTab', '  lead', 'trail  ', '1.5', '2e3', '+5', '-0.5', '1.50', '9007199254740993', '9007199254740992', '12a', '%d', '\\n', '$x', '*', '[z]', '"q"', "it's", '#c', '/p/q']
U = ['é', 'Ünïcode', '日本', '🙂 ok', 'naïve café']
def text(r, uni):
    n = r.choice([0, 1, 2, 3, 5, 8, 12]); w = W + (U if uni else []); sep = r.choice([' ', ',', ':', '\t', '  '])
    return '\n'.join(sep.join(r.choice(w) for _ in range(r.randint(0, 4))) for _ in range(n)) + ('\n' if n and r.random() < .85 else '')
F = ['a.txt', 'b.txt', 'c.log', 'dir/d.txt', 'dir/e.md', 'dir/sub/f.txt', '.hidden', 'sp ace.txt']
def q(s): return "'" + s.replace("'", "'\\''") + "'"
def src(r): return r.choice(['a.txt', 'b.txt', 'c.log', 'dir/d.txt', '"sp ace.txt"', '*.txt', 'dir/*', 'nope.txt', './a.txt', 'dir', '/work/b.txt', 'dir/../a.txt'])
def pat(r): return r.choice(['a', 'alpha', '^a', 'a$', '[0-9]', '[0-9]+', '.', 'a.*b', 'TODO', '\\.', 'b*', '[[:space:]]', '(a|b)', '^$', '\\bfoo', 'x\\|y', '[^a-z]', 'ta', '-3', '^[[:upper:]]'])
def flt(r):
    k = r.randint(0, 9)
    if k == 0: return 'grep %s %s' % (r.choice(['', '-i', '-v', '-c', '-n', '-o', '-E', '-w', '-x', '-F', '-in', '-vn', '-m 1', '-A1', '-B1', '-C 1', '-q', '-Eo', '-e ta -e a', '-oE', '-nE']), q(pat(r)))
    if k == 1: return 'sed %s %s' % (r.choice(['', '-n', '-E', '-n -E', '-r']), q(r.choice(['s/a/X/', 's/a/X/g', '2p', '1,3p', '$p', '/a/d', '/^$/d', 's/[0-9]+/N/g', 's/\\(a\\)/<\\1>/', 's/(a)/<\\1>/', '2d', '$d', '1!d', 's/a/&&/2', '/a/,/b/p', 'y/abc/xyz/', 's|/|-|g', '1i top', '$a end', '2c mid', 's/A/b/I', '=', '2q', 's/^/> /', 's/ *$//', '/TODO/s/a/b/', 'n;d', 'G', '1~2d', 's/x*/-/g'])))
    if k == 2: return 'awk %s %s' % (r.choice(['', '-F,', '-F:', "-F'\\t'", '-v n=2']), q(r.choice(['{print $1}', '{print $NF}', '{print NR": "$0}', 'NR==2', 'END{print NR}', '{s+=$1} END{print s}', '$1>5', '{print length($0)}', '/a/{print $2}', '{print $1,$2}', 'NF', '{$1="x"; print}', '{printf "%s-%d\\n",$1,NR}', 'BEGIN{print 1/3; print 1e6; print 100000000}', '{print toupper($0)}', '{print substr($0,2,3)}', '{n=split($0,a,","); print n,a[1]}', '{gsub(/a/,"b"); print}', '!s[$0]++', '{print ($1<$2)}', '{print index($0,"a")}', 'NR%2', '{print -$1, $1+0, $1""}', '{x=$1; if(x~/^[0-9]+$/) print x*2; else print "no"}', 'BEGIN{printf "%5.2f|%-5s|%05d|%x|%c\\n",3.14159,"ab",42,255,65}', '{print tolower($1) "." NF}', '$0=="alpha"', '{ $3=""; print }', 'BEGIN{for(i=0;i<3;i++) printf "%d ",i; print ""}'])))
    return r.choice(['sort %s' % r.choice(['', '-r', '-n', '-u', '-rn', '-k2', '-k1,1', '-t, -k2', '-f', '-nr -k2', '-V', '-b', '-s -k1,1', '-t: -k2n', '-uf', '-k2,2 -k1,1r']), 'uniq %s' % r.choice(['', '-c', '-d', '-u']), 'cut %s' % r.choice(["-d' ' -f1", '-d, -f2', '-c1-3', '-c2', "-d' ' -f2-", '-f1', '-d: -f1,3', '-c-2', "-d' ' -f1 -s", '-b1-2', '-c3-']), 'tr %s' % r.choice(['a-z A-Z', '-d a', "-s ' '", "' ' '\\n'", "-d '\\n'", "-c 'a-z\\n' _", '[:upper:] [:lower:]', "-cd '0-9\\n'", "-s 'a-z'", 'abc x', "'[:space:]' _"]), 'head %s' % r.choice(['', '-n 2', '-2', '-n1', '-c 5', '-n -1', '-n 0']), 'tail %s' % r.choice(['', '-n 2', '-2', '-n +2', '-c 4', '-n1', '-n +0', '-c +3']), 'wc %s' % r.choice(['', '-l', '-w', '-c', '-lw']), 'cat %s' % r.choice(['', '-n', '-b', '-s', '-']), 'tac', 'rev', 'nl', 'paste -s', "paste -sd, -", 'fold -w 5', 'tee out.txt', 'xargs', 'xargs -n1', 'xargs -n 2 echo +', 'xargs -I{} echo "<{}>"', 'base64', 'md5sum', 'sha256sum', 'fold -s -w 8', 'cat', 'nl -ba'])
def cmdline(r):
    k = r.random()
    if k < .45: return ' | '.join([r.choice(['cat ' + src(r), 'cat ' + src(r), 'echo ' + q(r.choice(W)), 'printf %s ' + q(r.choice(W)), 'ls ' + r.choice(['', '-1', '-a', '-A', 'dir', '-R', '-d *', '-r', '-p', '-ar', '-dr dir a.txt']), "printf '%s\\n' " + ' '.join(q(r.choice(W)) for _ in range(3)), 'find . ' + r.choice(['', '-type f', '-name "*.txt"', '-maxdepth 1', '-type d', '-iname "*.MD"', '! -name "*.txt"', '-path "*sub*"', '-mindepth 2', '-empty', '-name "*.txt" -o -name "*.md"', '-type f -exec cat {} \\;', '-type f -exec wc -c {} +', '-name "*.txt" -exec grep -l a {} \\;']) + ' | sort', 'seq ' + r.choice(['5', '2 6', '1 2 9', '5 -1 1', '-w 8 11', '3 1', '-2 2', '1 3', '-s, 3']), 'grep -rn %s %s | sort' % (q(pat(r)), r.choice(['.', 'dir', '--include="*.txt" .', '-l .', '-h dir', '-c dir', '--exclude-dir=sub .']))])] + [flt(r) for _ in range(r.choice([0, 1, 1, 2, 3]))])
    if k < .6: return '%s %s' % (flt(r), src(r)) if r.random() < .8 else '%s %s %s' % (flt(r), src(r), src(r))
    if k < .8: return r.choice(['mkdir %s new' % r.choice(['', '-p']), 'mkdir -p n1/n2/n3', 'touch t1 dir/t2', 'rm %s %s' % (r.choice(['', '-f', '-r', '-rf']), src(r)), 'cp %s %s' % (src(r), r.choice(['copy', 'dir', 'dir/new', 'nope/x'])), 'cp -r dir %s' % r.choice(['dir2', 'dir/sub', 'new']), 'mv %s %s' % (src(r), r.choice(['moved', 'dir', 'dir/sub/z', 'b.txt'])), 'mv dir %s' % r.choice(['dirx', 'n1']), 'ln -s %s l1' % r.choice(['a.txt', 'dir', 'nope']), 'ln -sf b.txt l1', 'readlink l1', 'cat l1', 'rmdir %s' % r.choice(['dir', 'new', 'n1']), 'cd %s' % r.choice(['dir', 'dir/sub', '..', '.', 'nope', '-', '/tmp', '/work']), 'pwd', 'echo x > %s' % r.choice(['a.txt', 'dir/n', 'nope/n', 'dir', '"sp ace.txt"', 'l1', '/tmp/t']), 'echo y >> %s' % r.choice(['a.txt', 'new.txt', 'dir/n']), 'sed -i %s %s' % (q(r.choice(['s/a/A/', '1d', '/x/d', 's/$/;/', '2i ins'])), src(r)), 'basename %s .txt' % src(r), 'dirname dir/sub/f.txt', 'realpath %s' % src(r), 'diff a.txt b.txt', 'diff -q a.txt a.txt', 'diff -r dir dir2', 'comm a.txt b.txt', 'comm -12 a.txt b.txt', 'paste a.txt b.txt', 'paste -d, a.txt b.txt', 'wc -l *.txt', 'find . -name "*.log" -delete', 'cat < a.txt', 'wc -l < b.txt', 'cat a.txt b.txt > both', 'cat <<E\nv=$v $((1+2))\n  x\nE', "cat <<'E'\n$v `x`\nE", 'cat <<< "$v"', 'ls dir > list; cat list', 'cat nope 2>/dev/null', 'ls nope a.txt 2>&1', 'cat nope 2> err; cat err', '{ echo 1; echo 2 >&2; } 2>&1', '(cd dir; pwd); pwd', 'grep -q a a.txt && echo yes || echo no', 'head -n1 a.txt b.txt', 'tail -n1 a.txt b.txt', 'mapfile -t arr < a.txt; echo ${#arr[@]} "${arr[0]}"', 'while read -r l; do echo "[$l]"; done < a.txt', 'while IFS=, read -r x y; do echo "$y-$x"; done < b.txt', 'for f in *; do [ -f "$f" ] && echo "f $f"; done', 'for f in *.txt; do wc -l < "$f"; done', 'find . -type f | sort | while read -r f; do basename "$f"; done', 'jq . <<< \'{"b":[1,2,{"c":null}],"a":"x"}\'', "echo '[3,1,2]' | jq -c 'sort'", "echo '{\"a\":{\"b\":2}}' | jq -r .a.b", "echo '[{\"n\":1,\"s\":\"x\"},{\"n\":2,\"s\":\"y\"}]' | jq -r '.[] | \"\\(.n) \\(.s)\"'", "echo '[1,2,3]' | jq 'map(.*2) | add'"])
    return r.choice(['v=%s; echo "$v" "${#v}" "${v^^}"' % q(r.choice(W)), 'v=foo.bar.txt; echo ${v%.*} ${v##*.} ${v%%.*} ${v#*.} ${v/o/0} ${v//o/0} ${v:2:3} ${v: -3}', 'echo $((%d %s %d))' % (r.randint(-9, 99), r.choice(['+', '-', '*', '/', '%', '<<', '&', '|', '^', '**', '<', '==']), r.randint(1, 9)), 'for i in {1..%d}; do printf "%%s " $i; done; echo' % r.randint(1, 5), 'echo {a,b}{1,2} {01..03} {c..a}', 'i=0; while [ $i -lt 3 ]; do i=$((i+1)); [ $i -eq 2 ] && continue; echo $i; done', 'f() { local x=$1; echo "f:$x:$#"; return 3; }; f "a b" c; echo $?', 'case %s in a*) echo A;; [0-9]*) echo N;; *) echo O;; esac' % q(r.choice(W)), 'a=(x "y z" w); echo "${a[@]}" ${#a[@]} "${a[1]}"; a+=(q); echo ${a[-1]}; for e in "${a[@]}"; do echo "<$e>"; done', 'declare -A m; m[k]=1; m[j]=2; echo ${m[k]} ${#m[@]}', '[[ %s =~ ^([a-z]+) ]] && echo "${#v}m" || echo n' % q(r.choice(W)), 'x=5; ((x+=2)); echo $x; ((x>6)) && echo big', 'set -e; false; echo never', 'set -euo pipefail; echo a | grep b | cat; echo never', 'false || echo $?; true && echo $?', 'echo "$(echo a; echo b)" $(echo a; echo b)', 'echo ${nope:-def} ${nope-d2} ${v:+alt} "${nope}"', 'printf "%5s|%-5s|%05d|%.2f|%x|%o|%c\\n" ab cd 42 3.14159 255 8 xyz', "printf '%s,' a b c; echo", 'echo a; exit %d; echo b' % r.randint(0, 5), 'echo -n a; echo b; echo -e "a\\tb\\nc"', '[ %s = %s ] && echo eq' % (q(r.choice(W)), q(r.choice(W))), 'test 10 -gt 9 && echo gt; [ a \\< b ] && echo lt; [ -z "" ] && echo z', 'IFS=:; v=a:b:c; for p in $v; do echo $p; done', 'read -r a b <<< "x y z"; echo "$b/$a"', 'unset v; echo "${v-unset}"', 'v=1; (v=2; echo $v); echo $v', 'x=$(cat a.txt | wc -l); echo "n=$x"', 'if grep -q a a.txt; then echo t; elif true; then echo e; fi', 'eval "echo hi"', 'echo $RANDOM > /dev/null', 'true; echo ${PIPESTATUS[0]}', 'printf -v z "%03d" 7; echo $z', 'shopt -s nullglob; echo *.none x', 'echo *.none', 'echo "a\\b" \'a\\b\' a\\ b', 'a="1 2"; echo $a "$a"', 'until false; do echo once; break; done', 'for ((i=0;i<3;i++)); do echo -n $i; done; echo', 'let "y=3*4"; echo $y', 'getopts ab: o -b val; echo $o $OPTARG', 'echo ~', 'echo "${a:=set}" $a', 'echo $(( 1 ? 2 : 3 )) $((!0)) $((~5)) $((0x1f)) $((010))', 'v="A b"; echo ${v,,} ${v^} "${v@Q}"', "echo 'don'\\''t'", 'echo a > "$(echo f)"; cat f', ': ${1:-x}; echo $?', 'trap "echo bye" EXIT; echo hi'])
def made(n, seed):
    for i in range(n):
        r = random.Random(seed * 1_000_003 + i); uni = r.random() < float(os.environ.get('UNI', .2))
        files = {f: text(r, uni) for f in F if r.random() < .8}
        parts = [cmdline(r) for _ in range(r.choice([1, 1, 2, 3, 4]))]; s = parts[0]
        for p in parts[1:]: s += r.choice(['; ', '\n', ' && ', ' || ', '\n']) + p if '<<' not in s else '\n' + p
        yield files, s
def regex(r, deep=0):
    out = ''
    for _ in range(r.randint(1, 4)):
        k = r.random()
        if k < .5: x = r.choice(['a', 'b', 'c', 'ab', 'foo', '1', '-', ' '])
        elif k < .62: x = '.'
        elif k < .8: x = r.choice(['[ab]', '[^a]', '[a-c]', '[0-9]', '[[:alpha:]]', '[[:digit:]]', '[^ ]', '[a-z0-9_]', '\\w', '\\s', '\\.', '[.]', '[]a]', '[a-]', '\\S', '\\W'])
        elif k < .95 and deep < 2: x = '(' + regex(r, deep + 1) + (('|' + regex(r, deep + 1)) if r.random() < .3 else '') + ')'
        else: x = r.choice(['\\b', '\\<', '\\>', 'a'])
        if r.random() < .35 and not x.startswith(('\\b', '\\<', '\\>')): x += r.choice(['*', '+', '?', '{2}', '{1,2}', '{0,1}', '*', '+'])
        out += x
    if not deep: out = ('^' if r.random() < .15 else '') + out + ('$' if r.random() < .15 else '')
    return out
def patterns(n, seed):
    for i in range(n):
        r = random.Random(seed * 7_000_003 + i); e = regex(r); lines = '\n'.join(''.join(r.choice(['a', 'b', 'c', 'ab', 'foo', '1', '2', '-', ' ', '.', '_', 'A', 'x']) for _ in range(r.randint(0, 9))) for _ in range(r.randint(1, 6))) + '\n'
        t = e.replace('/', '')
        yield {'f': lines}, r.choice([lambda: 'grep -E %s f; echo $?' % q(e), lambda: 'grep -oE %s f; echo $?' % q(e), lambda: 'grep -cE %s f' % q(e), lambda: 'grep -vE %s f' % q(e), lambda: 'grep -wE %s f' % q(e), lambda: 'grep -xE %s f' % q(e), lambda: 'grep -iE %s f' % q(e), lambda: 'grep %s f' % q(e), lambda: 'sed -E %s f' % q('s/%s/[&]/' % t), lambda: 'sed -E %s f' % q('s/%s/[&]/g' % t), lambda: 'sed -E %s f' % q('s/%s/<\\1>/' % t), lambda: 'sed -n -E %s f' % q('/%s/p' % t), lambda: 'sed %s f' % q('s/%s/[&]/g' % t), lambda: 'awk %s f' % q('/%s/' % t), lambda: 'awk %s f' % q('{gsub(/%s/,"X"); print}' % t), lambda: 'awk %s f' % q('{print match($0,/%s/), RSTART, RLENGTH}' % t), lambda: 'awk %s f' % q('{n=split($0,p,/%s/); print n, p[1]}' % t), lambda: 'awk -F%s %s f' % (q(t), q('{print NF, $2}')), lambda: 'while read -r l; do [[ $l =~ %s ]] && echo "${BASH_REMATCH[0]}"; done < f' % e.replace(' ', '\\ '), lambda: 'while read -r l; do [[ $l =~ a(b*)c? ]] && echo y || echo n; done < f'])()
def big(n, seed):
    for i in range(n):
        r = random.Random(seed * 11_000_027 + i); k = r.choice([50, 500, 1900, 2100, 4097, 9000, 10001, 20000, 70000]); line = ''.join(r.choice(['foo', 'a', 'b', ' ', 'bar', '1']) for _ in range(k // 2)); many = '\n'.join(r.choice(['a', 'b 2', 'foo', '10', '9', 'x y z']) for _ in range(k)) + '\n'
        yield {'l': line + '\n', 'm': many, 's/n': many[:300]}, r.choice([lambda: "grep -o 'foo.*bar' l | wc -c", lambda: "grep -c 'a.*b.*foo' l", lambda: "sed 's/a.*b/X/' l | wc -c", lambda: "sed 's/foo/X/g' l | md5sum", lambda: "grep -o foo l | wc -l", lambda: 'for i in {1..%d}; do echo $i; done | tail -1' % k, lambda: 'echo {1..%d} | wc -w' % k, lambda: 'seq %d | tail -1' % k, lambda: "printf 'x%%.0s' {1..%d} | wc -c" % k, lambda: "printf '%%s\\n' $(cat m) | sort | uniq -c", lambda: 'sort m | uniq -c | sort -rn', lambda: 'sort -n m | md5sum', lambda: "awk '{s+=$2} END{print s, NR}' m", lambda: 'wc m; wc l', lambda: 'x=$(cat l); echo ${#x}', lambda: 'x=$(cat m); echo "$x" | tail -2', lambda: 'head -c %d l | wc -c' % (k // 3), lambda: 'tail -c %d l | md5sum' % (k // 3), lambda: 'tac m | head -2', lambda: 'cut -c1-20 l; cut -d" " -f2 m | sort -u', lambda: "tr a-z A-Z < l | md5sum", lambda: 'i=0; while [ $i -lt %d ]; do i=$((i+1)); done; echo $i' % k, lambda: 'while read -r a; do echo "$a"; done < m | md5sum', lambda: 'cat m m m m > n; wc -l n; rm m', lambda: "printf '%%%dd' 7 | wc -c" % k, lambda: "printf '%%.%df' 1.5" % (k % 40), lambda: 'mkdir -p %s && find . -type d | wc -l' % '/'.join('d%d' % j for j in range(k % 60)), lambda: 'for i in $(seq %d); do echo $i > s/f$i; done; ls s | wc -l; cat s/* | md5sum' % (k % 700), lambda: 'cat m | xargs -n 3 | md5sum', lambda: 'cat m | xargs | wc -c', lambda: 'base64 l | md5sum', lambda: 'base64 -w 0 l | base64 -d | md5sum', lambda: 'grep -n foo m | tail -1; grep -v a m | wc -l', lambda: "sed -n '$p' m; sed -n '%d,+2p' m" % (k // 2), lambda: 'nl m | tail -1; cat -n m | tail -1', lambda: 'paste -sd, m | md5sum', lambda: 'rev l | md5sum', lambda: "jq -n '[range(%d)] | length'" % k, lambda: 'v=abc; echo "${v:%d:%d}"' % (r.randint(-4, 4), r.randint(-4, 4)), lambda: 'f() { [ $1 -gt 0 ] && f $(($1-1)) || echo end; }; f %d' % (k % 90), lambda: 'echo $((2**%d))' % r.randint(0, 70), lambda: 'a=(); for i in {1..%d}; do a+=($i); done; echo ${#a[@]} ${a[-1]}' % (k % 3000), lambda: 'x=ab; for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14; do x=$x$x; done; echo ${#x}; echo "$x" | md5sum'])()
def number(r):
    k = r.random(); x = str(r.randint(0, r.choice([9, 99, 9999, 10**6, 10**9, 10**15, 10**16, 10**19, 10**22])))
    if k < .35: pass
    elif k < .7: x += '.' + str(r.randint(0, 10 ** r.randint(1, 9))).zfill(r.randint(1, 9))
    elif k < .8: x = '0.' + '0' * r.randint(0, 7) + str(r.randint(1, 999))
    elif k < .88: x = str(r.randint(1, 99)) + 'e' + str(r.randint(-8, 22))
    elif k < .94: x = str(r.choice([0, 1, 2, 3, 7, 10, 100, 1000, 0.1, 0.2, 0.5, 1.1, 2.5]))
    return ('-' if r.random() < .15 else '') + x
def numbers(n, seed):
    for i in range(n):
        r = random.Random(seed * 13_000_027 + i); num = lambda: number(r); a, b, c = num(), num(), num(); op = r.choice(['+', '-', '*', '/', '%', '^', '<', '==']); f = r.choice(['%d', '%i', '%s', '%f', '%.2f', '%.0f', '%5.1f', '%e', '%.3e', '%g', '%.10g', '%x', '%o', '%05d', '%-8d|', '%c', '%+d', '%.3s'])
        rows = '\n'.join(num() + ' ' + num() for _ in range(r.randint(1, 5))) + '\n'; j = json.dumps
        yield {'n': rows, 'j': '{"a":%s,"b":[%s,%s],"id":%s,"s":"%s"}\n' % (a.lstrip('0') if a.startswith('0') and a[1:2].isdigit() else a, b, c, num(), num())}, r.choice([lambda: "awk 'BEGIN{print %s, %s}'" % (a, b), lambda: "awk 'BEGIN{print (%s) %s (%s)}'" % (a, op, b), lambda: "awk '{print $1+$2, $1*$2, $1-$2}' n", lambda: "awk '{s+=$1} END{print s, s/NR}' n", lambda: "awk 'BEGIN{printf \"%s\\n\", %s}'" % (f, a), lambda: "awk '{printf \"%%.2f %%d\\n\", $1, $2}' n", lambda: "awk '$1>$2' n", lambda: "awk '{print int($1), sqrt($2*$2)}' n", lambda: "awk '{if($1==$2) print \"eq\"; else print ($1<$2), $1\"\" < $2\"\"}' n", lambda: "awk '{m=$1>m?$1:m} END{print m}' n", lambda: "awk '{print $1/3}' n", lambda: "awk '{x=x $1; print length($1), substr($1,2)}' n", lambda: "jq . j", lambda: "jq -c .b j", lambda: "jq .id j", lambda: "jq '.a+.b[0]' j", lambda: "jq '.a*.b[1]' j", lambda: "jq '.b|add' j", lambda: "jq '.b|add/length' j", lambda: "jq '.b|sort,min,max' j", lambda: "jq '.a|floor' j", lambda: "jq '.s|tonumber' j", lambda: "jq '.a|tostring' j", lambda: "jq '.a>.b[0], .a==.b[1]' j", lambda: "jq -n '%s %s %s'" % (a.lstrip('-') , r.choice('+-*/'), b.lstrip('-')), lambda: "jq '.a/3' j", lambda: "jq '.b[0] % 7' j", lambda: "sort -n n", lambda: "sort -k2,2n n", lambda: "sort -rn n | head -1", lambda: "printf '%s\\n' %s" % (f, a), lambda: "printf '%%.3f %%d\\n' %s %s" % (b, r.randint(-10**6, 10**6)), lambda: 'echo $((%s))' % ' '.join([str(r.randint(-10**r.randint(1, 18), 10**r.randint(1, 18))), r.choice(['+', '-', '*', '/', '%', '&', '|', '^', '<<', '>>', '**', '<', '==', '&&', '||']), str(r.randint(0, 70))]), lambda: 'x=%s; [ "$x" -gt 5 ] && echo gt; [[ $x -lt 5 ]] && echo lt; echo $?' % r.choice([a.split('.')[0].split('e')[0], '08', '0x10', '']), lambda: 'seq %d %d | tail -1' % (r.randint(-5, 5), r.randint(-5, 3000)), lambda: "cut -d' ' -f1 n | paste -sd+ | tr -d '\\n' | wc -c", lambda: "wc -c n; head -c %d n" % r.randint(0, 9), lambda: "awk -v x=%s 'BEGIN{print x, x+0, x*2}'" % a, lambda: "awk 'BEGIN{x=\"%s\"; print x+0, -x, x==%s}'" % (a, a), lambda: "awk '{a[$1]=$2; n++} END{print n, length(a)}' n", lambda: "grep -c '^-' n; grep -Eo '[0-9]+' n | sort -n | uniq -c | sort -rn | head -3"])()
def cases(folder):
    for f in sorted(glob.glob(folder + '/*.json')):
        d = json.load(open(f)); base = d.get('files', {}) if isinstance(d, dict) else {}
        for c in (d['cases'] if isinstance(d, dict) else d):
            if c.get('stdin') or c.get('env'): continue
            x = {**base, **(c.get('files') or {})}
            if all(isinstance(v, str) for v in x.values()): yield x, c['script']
if __name__ == '__main__':
    what = sys.argv[1]
    if what == 'made': sys.exit(1 if go(made(int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 1), 'made') else 0)
    if what in ('patterns', 'big', 'numbers'): sys.exit(1 if go({'patterns': patterns, 'big': big, 'numbers': numbers}[what](int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 1), what) else 0)
    if what == 'cases': sys.exit(1 if go(cases(sys.argv[2]), 'cases') else 0)
    if what == 'list':
        L = [l.rstrip('\n') for f in ('agent.txt', 'rare.txt') for l in open(os.path.join(os.path.dirname(__file__), f)) if l.strip() and not l.startswith('#')]
        r = random.Random(5); files = {f: text(r, False) for f in F}; files.update({'package.json': '{\n  "name": "app",\n  "version": "1.2.0",\n  "scripts": {"test": "jest", "build": "tsc"}\n}\n', 'src/index.ts': 'import { a } from "./a";\n// TODO: tidy\nexport function main() {\n  return a(1);\n}\n', 'src/a.ts': 'export const a = (n: number) => n + 1; // TODO\n', 'README.md': '# App\n\nRun `npm test`.\n'})
        sys.exit(1 if go(((files, l.replace('\\n', '\n') if '<<' in l and '<<<' not in l else l) for l in L), 'list') else 0)
