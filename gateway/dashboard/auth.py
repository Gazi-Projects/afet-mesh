"""Panel parolası: oturum çerezi (HMAC imzalı, süreli) ve yanlış deneme sınırı.

Parola `.env` içindeki AFET_PANEL_PAROLA'dır (repoya girmez). Oturum çerezi "bitiş.imza" biçimindedir; imza, sunucunun
açılışta ürettiği rastgele anahtarla HMAC-SHA256'dır. Sunucu yeniden başlayınca oturumlar kapanır.
Sınır: bağlantı http'dir (TLS yok); Wi-Fi bağlantısı WPA2 ile şifrelidir, ama aynı ağdaki biri parolayı bilmeden panele giremez."""
import hashlib
import hmac
import secrets
import time

COOKIE = "afet_oturum"
MIN_PASSWORD = 8


class PanelAuth:
    def __init__(self, password, clock=time.time, ttl_s=12 * 3600, max_fail=5, window_s=60.0, lock_s=300.0, secret=None):
        if len(password) < MIN_PASSWORD:
            raise ValueError(f"panel parolası en az {MIN_PASSWORD} karakter olmalı")
        self._pw = hashlib.sha256(password.encode("utf-8")).digest()
        self._secret = secret or secrets.token_bytes(32)
        self.clock, self.ttl_s = clock, ttl_s
        self.max_fail, self.window_s, self.lock_s = max_fail, window_s, lock_s
        self._fails = {}   # istemci -> yanlış deneme zamanları
        self._locked = {}  # istemci -> kilidin biteceği an

    # ---- parola ve deneme sınırı ----
    def locked(self, who):
        until = self._locked.get(who)
        if until is None:
            return False
        if self.clock() >= until:
            del self._locked[who]
            self._fails.pop(who, None)
            return False
        return True

    def check_password(self, who, password):
        """True = doğru. Yanlışlar sayılır; pencere içinde max_fail yanlıştan sonra istemci lock_s boyunca kilitlenir.
        Kilitliyken doğru parola da kabul edilmez."""
        if self.locked(who):
            return False
        ok = hmac.compare_digest(hashlib.sha256(password.encode("utf-8")).digest(), self._pw)
        now = self.clock()
        if ok:
            self._fails.pop(who, None)
            return True
        recent = [t for t in self._fails.get(who, []) if now - t < self.window_s] + [now]
        self._fails[who] = recent
        if len(recent) >= self.max_fail:
            self._locked[who] = now + self.lock_s
        return False

    # ---- oturum çerezi ----
    def _sign(self, exp):
        return hmac.new(self._secret, str(exp).encode(), hashlib.sha256).hexdigest()

    def make_cookie(self):
        exp = int(self.clock() + self.ttl_s)
        return f"{exp}.{self._sign(exp)}"

    def valid_cookie(self, value):
        try:
            exp_s, sig = value.split(".", 1)
            exp = int(exp_s)
        except (ValueError, AttributeError):
            return False
        return hmac.compare_digest(sig, self._sign(exp)) and self.clock() < exp
