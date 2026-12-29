"""Private loopback client. Only this process knows the random server key."""
from pathlib import Path
import json, secrets, socket, subprocess, time, urllib.request

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtime"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Model:
    def __enter__(self):
        port = free_port()
        self.url = f"http://127.0.0.1:{port}"
        self.key = secrets.token_hex(24)
        self.client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.log = open(ROOT / "model.log", "w", encoding="utf-8")
        self.proc = subprocess.Popen([
            str(RUNTIME / "llama-server.exe"), "-m", str(RUNTIME / "qwen.gguf"),
            "-t", "6", "-c", "2048", "-np", "1", "--port", str(port),
            "--host", "127.0.0.1", "--no-webui", "--api-key", self.key],
            cwd=RUNTIME, stdout=self.log, stderr=subprocess.STDOUT)
        for _ in range(300):
            if self.proc.poll() is not None:
                break
            try:
                if self.request("/health")["status"] == "ok":
                    return self
            except OSError:
                time.sleep(.2)
        self.__exit__()
        raise RuntimeError("Local model failed to start. See model.log in the project folder.")

    def __exit__(self, *args):
        self.proc.terminate()
        self.proc.wait(timeout=10)
        self.log.close()

    def request(self, path, data=None):
        req = urllib.request.Request(self.url + path,
            json.dumps(data).encode() if data is not None else None,
            {"Authorization":"Bearer " + self.key, "Content-Type":"application/json"})
        with self.client.open(req, timeout=1 if path=="/health" else 90) as r:
            return json.load(r)

    def select(self, prompt, choices, seed):
        # GBNF only constrains syntax / available action IDs. It never supplies a test label.
        assert choices and all(c in "ABCDEN" for c in choices)
        chat = ("<|im_start|>system\nYou schedule university rooms. Answer with one allowed letter."
                "<|im_end|>\n<|im_start|>user\n" + prompt + "\nAllowed: " + " ".join(choices)
                + "<|im_end|>\n<|im_start|>assistant\n")
        r = self.request("/completion", dict(prompt=chat, grammar="root ::= ["+"".join(choices)+"]",
                    seed=seed, temperature=.65, top_p=.95, n_predict=2, cache_prompt=False))
        result = r["content"].strip()
        if result not in choices:
            raise ValueError("Unexpected model response")
        return dict(prompt=prompt, allowed=choices, answer=result, seed=seed,
                    tokens=r["tokens_evaluated"]+r["tokens_predicted"])

