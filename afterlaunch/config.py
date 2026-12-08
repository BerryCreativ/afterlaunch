"""Settings from the environment (and an optional .env file). Keys are never printed or written to disk."""
import os
import re
from dataclasses import dataclass, field


def _load_dotenv(path=".env"):
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _read_file(path):
    with open(os.path.expanduser(path), encoding="utf-8") as f:
        return f.read().strip()


@dataclass
class Settings:
    mode: str = "mock"            # mock | live
    tier: str = "pro"             # pro | demo
    api_key: str = field(default="", repr=False)
    rpc_url: str = field(default="https://api.mainnet-beta.solana.com", repr=False)
    pause: float = 0.0

    @property
    def cg_base(self):
        if self.tier == "demo":
            return "https://api.coingecko.com/api/v3/onchain"
        return "https://pro-api.coingecko.com/api/v3/onchain"

    def cg_headers(self):
        h = {"accept": "application/json", "user-agent": "afterlaunch/0.1"}
        if self.mode == "live" and self.api_key:
            h["x-cg-demo-api-key" if self.tier == "demo" else "x-cg-pro-api-key"] = self.api_key
        return h

    def redact(self, text):
        text = str(text)
        for secret in (self.api_key, self.rpc_url if "api-key" in self.rpc_url else ""):
            if secret:
                text = text.replace(secret, "[redacted]")
        return re.sub(r"(api-key=)[^&\s]+", r"\1[redacted]", text)


def load_settings(mode=None):
    _load_dotenv()
    key = os.environ.get("COINGECKO_API_KEY", "").strip()
    key_file = os.environ.get("COINGECKO_API_KEY_FILE", "").strip()
    if not key and key_file:
        key = _read_file(key_file)
    tier = (os.environ.get("COINGECKO_API_TIER", "pro").strip().lower() or "pro").replace("analyst", "pro")
    forced = (mode or os.environ.get("AFTERLAUNCH_MODE", "")).strip().lower()
    m = forced if forced in ("mock", "live") else ("live" if key else "mock")
    if m == "live" and not key:
        raise SystemExit("live mode needs COINGECKO_API_KEY or COINGECKO_API_KEY_FILE (the megafilter endpoint needs a paid or hackathon key)")
    rpc = os.environ.get("SOLANA_RPC_URL", "").strip()
    rpc_key_file = os.environ.get("SOLANA_RPC_KEY_FILE", "").strip()
    if not rpc and rpc_key_file:
        rpc = "https://mainnet.helius-rpc.com/?api-key=" + _read_file(rpc_key_file)
    rpc = rpc or "https://api.mainnet-beta.solana.com"
    pause = 0.13 if m == "live" else 0.0
    return Settings(mode=m, tier=tier, api_key=key, rpc_url=rpc, pause=pause)
