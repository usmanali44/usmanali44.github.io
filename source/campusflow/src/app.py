"""CampusFlow local web UI. All state and model calls stay on this machine."""
import argparse, json, threading, webbrowser, secrets, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from agents import CASES, METHODS, Memory, Scheduler, scenario, validate
from local_model import Model, ROOT, free_port
from benchmark import benchmark, reference

WEB = ROOT / "src"
DB = ROOT / "episodes.sqlite"
MUTEX = threading.Lock()
STATUS = {"running":False, "done":0, "error":""}
KEY = secrets.token_hex(16)


def load_results(folder):
    path = ROOT / folder / "summary.json"
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else []


def run_batch():
    try:
        benchmark(model,ROOT/"rerun",lambda n: STATUS.update(done=n))
    except Exception as e:
        STATUS.update(error=str(e))
        traceback.print_exc()
    finally:
        STATUS.update(running=False)
        MUTEX.release()


def api(path, payload):
    if path=="/status":
        return dict(**STATUS, latest=[] if STATUS["running"] else load_results("rerun"))
    if path=="/replay":
        with open(ROOT/"evidence"/"traces.jsonl",encoding="utf8") as f:
            for line in f:
                r=json.loads(line)
                if r["case"]==payload["case"] and r["method"]==payload["method"] and r["seed"]==payload["seed"]:
                    return r
        raise ValueError("Run not found.")
    if path=="/init":
        mem=Memory(DB)
        try:
            return dict(methods=METHODS,cases=[scenario(i) for i in range(len(CASES))],
                        memory=mem.recent(), summary=load_results("evidence"))
        finally:
            mem.db.close()
    if not MUTEX.acquire(False):
        raise ValueError("Model busy. Wait for the current task to finish.")
    if path=="/batch":
        STATUS.update(running=True,done=0,error="")
        threading.Thread(target=run_batch,daemon=True).start()
        return STATUS
    mem=Memory(DB)
    try:
        if path=="/clear":
            mem.clear()
            return []
        if path=="/run":
            req=validate(payload["request"])
            method=METHODS.index(payload["method"])
            seed=int(payload["seed"])
            if not 0 <= seed <= 99999:
                raise ValueError("Seed must be 0 to 99999.")
            row=Scheduler(req,mem,model,seed).run(method)
            row.update(target=reference(req),memory=mem.recent())
            return row
        raise ValueError("Unknown action")
    finally:
        mem.db.close()
        MUTEX.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def output(self,data,kind="application/json",code=200):
        if not isinstance(data,bytes):
            data=json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type",kind+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != self.server.address:
            return self.send_error(403)
        assets={"/":"index.html","/ui.js":"ui.js","/style.css":"style.css",
                "/campus.svg":"campus.svg","/architecture.svg":"architecture.svg"}
        if self.path not in assets:
            return self.send_error(404)
        file=WEB/assets[self.path]
        mime={".html":"text/html",".js":"text/javascript",".css":"text/css",".svg":"image/svg+xml"}
        self.output(file.read_bytes().replace(b"__KEY__",KEY.encode()),mime[file.suffix])

    def do_POST(self):
        if self.headers.get("Host") != self.server.address or self.headers.get("X-Session")!=KEY:
            return self.send_error(403)
        try:
            n=int(self.headers.get("Content-Length","0"))
            if n>16000 or n<=0:
                raise ValueError("Invalid request length")
            data=json.loads(self.rfile.read(n))
            self.output(api(self.path,data))
        except Exception as e:
            traceback.print_exc()
            self.output({"error":str(e)},code=400)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--port",type=int,default=0)
    opt=parser.parse_args()
    print("Starting the local Qwen model. Keep this window open.",flush=True)
    with Model() as model, ThreadingHTTPServer(("127.0.0.1",opt.port),Handler) as server:
        server.address=f"127.0.0.1:{server.server_port}"
        url="http://"+server.address
        print("Open "+url+"   |   Press Ctrl+C here to stop.",flush=True)
        if not opt.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Session closed.")

