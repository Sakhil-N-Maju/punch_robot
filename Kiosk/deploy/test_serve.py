import json, os, tempfile, threading, urllib.error, urllib.request
from serve import make_server

with tempfile.TemporaryDirectory() as d:
    store = os.path.join(d, "g.jsonl")
    server = make_server(d, store, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/api/grievance" % server.server_port

    def post(body, ctype="application/json"):
        req = urllib.request.Request(url, body, {"Content-Type": ctype})
        try:
            return urllib.request.urlopen(req).status
        except urllib.error.HTTPError as e:
            return e.code

    assert post(json.dumps({"id": "G1", "description": "fan broken", "x": 1}).encode()) == 204
    assert post(b'{"description": ""}') == 400
    assert post(b"nope") == 400
    assert post(b"{}", "text/plain") == 415
    saved = [json.loads(line) for line in open(store)]
    assert len(saved) == 1 and saved[0]["description"] == "fan broken" and "x" not in saved[0]
    assert os.stat(store).st_mode & 0o777 == 0o600
    server.shutdown()
    print("serve: ok")
