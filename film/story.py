"""Runs the story of the film in a real hut, and keeps what it said: python3 film/story.py [port]"""
import http.client, json, os, random, sys
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7474
def call(m, p, b=None):
    c = http.client.HTTPConnection('localhost', PORT, timeout=60); c.request(m, p, json.dumps(b) if b is not None else None); d = c.getresponse().read(); c.close(); return json.loads(d) if d else None
r = random.Random(7); towns = ['Berlin', 'Lisbon', 'Utrecht', 'Ghent', 'Porto']
sales = 'town,amount\n' + ''.join(f'{r.choices(towns, [5, 3, 4, 2, 2])[0]},{r.randint(20, 400)}\n' for _ in range(4000))
report = '''import csv, collections
total = collections.Counter()
for row in csv.DictReader(open("sales.csv")): total[row["town"]] += int(row["amount"])
town, amount = total.most_common(1)[0]
print(f"{town} sold most: {amount:,}")
'''
h = call('POST', '/huts', {'files': {'sales.csv': sales, 'report.py': report}})['id']; out = []
for c in ('ls', 'grep -c Berlin sales.csv', 'python3 report.py', 'docker run --rm alpine echo hello'):
    x = call('POST', f'/huts/{h}/run', {'cmd': c}); assert x['code'] == 0, x; out.append({'cmd': c, 'out': x['out'].strip(), 'ran': x['ran'], 'ms': round(x['us'] / 1000, 2)}); print(out[-1])
call('DELETE', f'/huts/{h}'); json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'story.json'), 'w'), indent=1)
