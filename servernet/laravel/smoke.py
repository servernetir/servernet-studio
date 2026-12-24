"""Install the exact release under a temporary home. Bind to loopback only. No account or network calls."""
import base64
import hashlib
import http.client
import json
import os
import re
import secrets
import socket
import sqlite3
import subprocess
import tempfile
import time
from pathlib import Path

src = Path(__file__).resolve().parent
sha = lambda data: hashlib.sha256(data).hexdigest()
bundle = (src / 'runtime.zip').read_bytes()
php = os.environ.get('PHP_BINARY', 'php')
with tempfile.TemporaryDirectory() as work:
    home = Path(work)
    doc = home / "public_html"
    doc.mkdir()
    instance = secrets.token_hex(16)
    private = home / (".sn-site-" + instance)
    ready = home / 'test.php'
    ready.write_text("<?php $_SERVER['HTTPS']='on'; return false;")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = subprocess.Popen([php, '-S', f'127.0.0.1:{port}', '-t', str(doc), str(ready)],
                              cwd=home, stdout=subprocess.DEVNULL, stderr=open(home/'server.log','wb'))
    cookies = {}

    def fetch(uri, status=200, data=None):
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=30)
        conn.request("GET" if data is None else "POST", uri, data,
                     {"Cookie": "; ".join(k+'='+v for k,v in cookies.items()),
                      "Content-Type": "application/x-www-form-urlencoded"})
        res = conn.getresponse()
        for k, v in res.getheaders():
            if k.lower() == 'set-cookie':
                name, val = v.split(';')[0].split('=',1)
                cookies[name]=val
        body = res.read().decode()
        assert res.status == status, (uri, res.status, body[:100])
        if status == 200:
            assert res.headers.get('X-ServerNet-Site') == release
        return body

    def token(body):
        return re.search(r'name="_token" value="([^"]+)"',body)[1]

    def install(label, corrupt=False):
        global release, staged, pin
        release, pin = secrets.token_hex(16), secrets.token_hex(16)
        staged = f"sn-{release}.php"
        site = {"owner":sha(pin.encode()),"lang":"fa","page":label+'<!--csrf--><!--status-->',
                "labels":dict(inbox="Leads",login="Enter",exit="Exit",ok="Sent",error="Retry")}
        encoded = json.dumps(site,separators=(',',':')).encode()
        (home/('.sn-'+release+'.json')).write_bytes(encoded)
        parts = [bundle[i:i+786432] for i in range(0,len(bundle),786432)]
        for n, data in enumerate(parts):
            (home/f'.sn-{release}-{n}.b64').write_bytes(base64.b64encode(b'wrong' if corrupt else data))
        file = (src/'launcher.php').read_text()
        for k,v in dict(INSTANCE=instance, RELEASE=release, BUNDLE=sha(bundle), PARTS=str(len(parts)),VERSION=sha(encoded)).items():
            file=file.replace('SN_'+k,v)
        (doc/staged).write_text(file)
    try:
        time.sleep(0.5)
        install('broken', True)
        fetch('/'+staged, 503)
        assert not (private/'messages.sqlite').exists()
        (doc/staged).unlink()
        install("HELLO")
        assert "HELLO" in fetch('/'+staged)
        (doc/staged).rename(doc/'index.php')
        body=fetch('/')
        assert 'HELLO' in body
        fetch('/',419,'name=none')
        fetch('/',303,'_token='+token(fetch('/'))+'&name=Test&reply=demo&message=%3Cb%3EHello%3C%2Fb%3E')
        assert 'Sent' in fetch('/')
        def inbox():
            login = fetch('/?inbox=1')
            assert 'Hello' not in login and 'Enter' in login
            fetch('/?inbox=1',303,'_token='+token(login)+'&pin='+pin)
            view=fetch('/?inbox=1')
            assert '&lt;b&gt;Hello&lt;/b&gt;' in view and '<b>Hello</b>' not in view
        inbox()
        old=release
        time.sleep(3)
        (doc/'index.php').rename(home/'old.php')
        install("REVISED")
        assert 'REVISED' in fetch('/'+staged)
        (doc/staged).rename(doc/'index.php')
        inbox()
        (doc/'index.php').rename(home/'revised.php')
        (home/'old.php').rename(doc/'index.php')
        release=old
        time.sleep(3)
        assert 'HELLO' in fetch('/')
        assert sqlite3.connect(private/'messages.sqlite').execute('select count(*) from inquiries').fetchone()[0]==1
        assert sorted(f.name for f in doc.iterdir())==['index.php']
        print('PASS integrity, PHP installation, staged GET, live GET, CSRF, SQLite, inbox, escaping, revision, rollback')
    except BaseException:
        print((home/'server.log').read_text()[-1500:])
        for log in private.glob('*/storage/logs/*.log'):
            print(log.read_text()[:800])
        raise
    finally:
        server.terminate()
        server.wait()
