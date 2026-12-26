import webbrowser
from urllib.request import urlopen
from waitress import create_server
from app import app, create_tables
from gateway import gateway

url='http://127.0.0.1:5781/'
try:
    server=create_server(gateway(app),host='127.0.0.1',port=5781)
except OSError:
    with urlopen(url+'api/v1/health',timeout=2) as response:
        import json
        if json.load(response).get('status')!='ok':
            raise RuntimeError('Port 5781 is occupied')
    webbrowser.open(url)
else:
    create_tables()
    print('HR Helper   '+url+'   Ctrl+C to stop', flush=True)
    webbrowser.open(url)
    server.run()
