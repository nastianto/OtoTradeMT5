import sys, os, threading, time
base = os.path.dirname(os.path.abspath(__file__))
backend = os.path.join(base, 'backend')
if backend not in sys.path:
    sys.path.insert(0, backend)
if getattr(sys, 'frozen', False):
    meipass = sys._MEIPASS
    for p in (meipass, os.path.join(meipass, 'backend')):
        if p not in sys.path:
            sys.path.insert(0, p)

import uvicorn
from app.main import app

def start_server():
    uvicorn.run(app, host='127.0.0.1', port=8010, log_level='warning')

if __name__ == '__main__':
    t = threading.Thread(target=start_server, daemon=True)
    t.start()
    time.sleep(4)
    import webview
    webview.create_window('OtoTrade MT5', 'http://127.0.0.1:8010', width=1280, height=820)
    webview.start()