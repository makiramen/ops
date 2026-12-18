"""fz_crypt.py: keeps the Frozen ramen feeds private in a public repo (18 Dec 2026, Michael: "we will make this private").

Two layers.
1. Feed files at rest (kobas, shopify, rtg, meta, asana, visits): AES-256-GCM, written as <name>.enc.json. The key is derived
   from the Actions secret passed in FROZEN_STATE_SECRET (the workflow passes SHOPIFY_CLIENT_SECRET, so no new secret is
   needed). Only the workflow can read them back. If that secret is ever rotated the files cannot be opened and every
   pull simply starts again (Kobas re-reads its history, Shopify its last 60 days, older weeks come from Matt's sheet).
2. The tab's data (data.enc.json): AES-256-GCM under a one off key that is wrapped with the RSA public key in
   key.pub.pem. The matching private key sits in key.enc.json, itself locked with the tab password (PBKDF2), so the page
   opens it in the browser once the password is typed. The workflow never holds the password or the private key.
Outside GitHub Actions with no secret set (a laptop test), feed files are read and written as plain .json.
"""
import base64, hashlib, hmac, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
b64 = lambda b: base64.b64encode(b).decode()


def _key():
    s = os.environ.get('FROZEN_STATE_SECRET', '').strip()
    return hmac.new(s.encode(), b'maki-frozen-state-v1', hashlib.sha256).digest() if s else None


def _enc_path(path): return (path[:-5] if path.endswith('.json') else path) + '.enc.json'


def load(path, default=None):
    """Read a feed: the encrypted file when it can be opened, else a plain file left from before, else default."""
    k, enc = _key(), _enc_path(path)
    if k and os.path.exists(enc):
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            e = json.load(open(enc))
            return json.loads(AESGCM(k).decrypt(base64.b64decode(e['iv']), base64.b64decode(e['ct']), None))
        except Exception as ex:
            print(f'{os.path.basename(enc)} cannot be opened ({type(ex).__name__}), starting again', file=sys.stderr)
    if os.path.exists(path):
        try: return json.load(open(path, encoding='utf-8'))
        except Exception as ex: print(f'{os.path.basename(path)} unreadable: {ex}', file=sys.stderr)
    return default


def save(path, obj):
    """Write a feed encrypted and remove any plain copy. Plain only on a laptop with no secret."""
    k = _key()
    raw = json.dumps(obj, separators=(',', ':'), ensure_ascii=False).encode()
    if not k:
        if os.environ.get('GITHUB_ACTIONS'): raise RuntimeError('FROZEN_STATE_SECRET not set: refusing to write a private feed in the clear')
        open(path + '.tmp', 'wb').write(raw); os.replace(path + '.tmp', path); return path
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    iv = os.urandom(12); enc = _enc_path(path)
    json.dump({'v': 1, 'alg': 'AES-256-GCM', 'iv': b64(iv), 'ct': b64(AESGCM(k).encrypt(iv, raw, None))}, open(enc + '.tmp', 'w'))
    os.replace(enc + '.tmp', enc)
    if os.path.exists(path): os.remove(path)
    return enc


def seal_public(obj, out, pub=None):
    """Encrypt the tab's data for the page: only the tab password (through key.enc.json) opens it."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    pk = serialization.load_pem_public_key(open(pub or os.path.join(HERE, 'key.pub.pem'), 'rb').read())
    dk, iv = os.urandom(32), os.urandom(12)
    raw = json.dumps(obj, separators=(',', ':'), ensure_ascii=False).encode()
    wrapped = pk.encrypt(dk, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    json.dump({'v': 1, 'alg': 'RSA-OAEP-256+AES-256-GCM', 'k': b64(wrapped), 'iv': b64(iv), 'ct': b64(AESGCM(dk).encrypt(iv, raw, None))},
              open(out + '.tmp', 'w'))
    os.replace(out + '.tmp', out)
