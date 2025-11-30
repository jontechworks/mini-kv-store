import os
import sys
import requests

# Default node (can be overridden with NODE env var)
BASE_URL = os.environ.get("NODE", "http://localhost:5000")


def usage():
    print("Usage:")
    print("  python kv.py set <key> <value>")
    print("  python kv.py get <key>")
    print("  python kv.py keys")
    print()
    print("Optional: set NODE env var to choose node, e.g.:")
    print('  NODE=http://localhost:5001 python kv.py get color')
    print("  python kv.py delete <key>")

def main():
    if len(sys.argv) < 2:
        usage()
        return

    cmd = sys.argv[1]

    if cmd == "set":
        if len(sys.argv) not in (4, 5):
            usage()
            return
        key = sys.argv[2]
        value = sys.argv[3]
        params = {"key": key, "value": value}
        if len(sys.argv) == 5:
            params["ttl"] = sys.argv[4]
        r = requests.post(f"{BASE_URL}/set", params=params)
        print(r.json())

    elif cmd == "get":
        if len(sys.argv) != 3:
            usage()
            return
        key = sys.argv[2]
        r = requests.get(f"{BASE_URL}/get", params={"key": key})
        print(r.json())

    elif cmd == "keys":
        r = requests.get(f"{BASE_URL}/keys")
        print(r.json())

    elif cmd == "delete":
        if len(sys.argv) != 3:
            usage()
            return
        key = sys.argv[2]
        r = requests.post(f"{BASE_URL}/delete", params={"key": key})
        print(r.json())
    
    else:
        usage()


if __name__ == "__main__":
    main()
