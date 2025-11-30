from flask import Flask, request, jsonify
import os
import requests
import json
import time

app = Flask(__name__)

# -----------------------------
# Persistence helpers
# -----------------------------
PORT = int(os.environ.get("PORT", "5000"))
DATA_FILE = f"data_{PORT}.json"  # one file per node

def load_store():
    if not os.path.exists(DATA_FILE):
        return {}
    try:
        with open(DATA_FILE, "r") as f:
            raw = json.load(f)
    except Exception as e:
        print(f"[WARN] Failed to load {DATA_FILE}: {e}")
        return {}

    # Normalize: ensure every value is {"value": ..., "expires_at": ...}
    if not isinstance(raw, dict):
        return {}

    store = {}
    for k, v in raw.items():
        if isinstance(v, dict) and "value" in v:
            store[k] = {
                "value": v["value"],
                "expires_at": v.get("expires_at"),
            }
        else:
            store[k] = {
                "value": v,
                "expires_at": None,
            }
    return store

def save_store(store):
    try:
        with open(DATA_FILE, "w") as f:
            json.dump(store, f)
    except Exception as e:
        print(f"[WARN] Failed to save {DATA_FILE}: {e}")

# In-memory key–value store (backed by file)
store = load_store()

# Read config from environment variables
peers_env = os.environ.get("PEERS", "")
PEERS = [p for p in peers_env.split(",") if p]

def cleanup_expired():
    now = time.time()
    expired = [k for k, v in store.items()
               if v.get("expires_at") is not None and v["expires_at"] <= now]
    if not expired:
        return
    for k in expired:
        del store[k]
    save_store(store)

@app.route("/set", methods=["POST"])
def set_value():
    cleanup_expired()

    key = request.args.get("key")
    value = request.args.get("value")
    ttl_str = request.args.get("ttl")

    if not key or not value:
        return jsonify({"error": "key and value required"}), 400

    expires_at = None
    if ttl_str:
        try:
            ttl = int(ttl_str)
            if ttl > 0:
                expires_at = time.time() + ttl
        except ValueError:
            pass  # ignore bad ttl

    # 1) Write locally
    store[key] = {"value": value, "expires_at": expires_at}
    save_store(store)

    # 2) Replicate to peers (include ttl if given)
    params = {"key": key, "value": value}
    if ttl_str:
        params["ttl"] = ttl_str

    for peer in PEERS:
        try:
            requests.post(
                f"{peer}/replicate",
                params=params,
                timeout=0.5,
            )
        except Exception as e:
            print(f"[WARN] Failed to replicate to {peer}: {e}")

    resp = {"status": "ok", "key": key, "value": value, "peers": PEERS}
    if ttl_str:
        resp["ttl"] = ttl_str
    return jsonify(resp)


@app.route("/replicate", methods=["POST"])
def replicate():
    """
    Internal endpoint called by other nodes.
    It writes the key/value but does NOT forward again
    (to avoid infinite loops).
    """
    cleanup_expired()

    key = request.args.get("key")
    value = request.args.get("value")
    ttl_str = request.args.get("ttl")

    if not key or not value:
        return jsonify({"error": "key and value required"}), 400

    expires_at = None
    if ttl_str:
        try:
            ttl = int(ttl_str)
            if ttl > 0:
                expires_at = time.time() + ttl
        except ValueError:
            pass

    store[key] = {"value": value, "expires_at": expires_at}
    save_store(store)

    return jsonify({"status": "replicated", "key": key, "value": value})


@app.route("/delete", methods=["POST"])
def delete_value():
    key = request.args.get("key")

    if not key:
        return jsonify({"error": "key required"}), 400

    existed = key in store

    # 1) Delete locally
    if existed:
        del store[key]
        save_store(store)

    # 2) Replicate delete to peers
    for peer in PEERS:
        try:
            requests.post(
                f"{peer}/replicate_delete",
                params={"key": key},
                timeout=0.5,
            )
        except Exception as e:
            print(f"[WARN] Failed to replicate delete to {peer}: {e}")

    return jsonify({"status": "deleted" if existed else "not_found", "key": key})


@app.route("/replicate_delete", methods=["POST"])
def replicate_delete():
    """
    Internal endpoint called by other nodes for deletes.
    Does NOT forward again (to avoid loops).
    """
    key = request.args.get("key")
    if not key:
        return jsonify({"error": "key required"}), 400

    if key in store:
        del store[key]
        save_store(store)

    return jsonify({"status": "replicated_delete", "key": key})






@app.route("/get", methods=["GET"])
def get_value():
    cleanup_expired()

    key = request.args.get("key")
    if key not in store:
        return jsonify({"error": "key not found"}), 404

    entry = store[key]
    return jsonify({"key": key, "value": entry["value"]})


@app.route("/keys")
def list_keys():
    cleanup_expired()
    return jsonify({"keys": list(store.keys())})


@app.route("/info")
def info():
    return jsonify({"port": PORT, "peers": PEERS})



@app.route("/")
def index():
    # Serve static/index.html
    return app.send_static_file("index.html")


if __name__ == "__main__":
    print(f"Starting node on port {PORT} with peers: {PEERS}")
    app.run(host="0.0.0.0", port=PORT)
