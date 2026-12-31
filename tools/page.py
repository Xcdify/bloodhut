"""Puts web/page.html, with its font, into front/src/page.blood. Run this after a change in web/."""
import base64, os
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
page = open(here + '/web/page.html', encoding='utf-8').read().replace('FONT', 'data:font/woff2;base64,' + base64.b64encode(open(here + '/web/gabarito.woff2', 'rb').read()).decode(), 1)
text = page.replace('\\', '\\\\').replace('"', '\\"').replace('$', '$$')
open(here + '/front/src/page.blood', 'w', encoding='utf-8').write('namespace bloodhut\n\n// Made by tools/page.py from web/page.html. Change it there.\npub const PAGE: str = "' + text + '"\n')
