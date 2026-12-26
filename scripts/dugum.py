"""Düğüm yazılımını doğru kimlik ve komşu süzgeciyle derler, karta yükler.

Kullanım (proje kökünden):
  python scripts/dugum.py yap 2                       # düğüm 2: herkesi duyar, sensörsüz
  python scripts/dugum.py yap 2 --sensor              # GPS + IMU + INA219 ile (24 baytlık saha raporu)
  python scripts/dugum.py yap 2 --zincir 1,3,2        # masa üstü zincir: her düğüm yalnız komşularını duyar
  python scripts/dugum.py yap 3 --duyar 1,2           # süzgeci elle ver
  python scripts/dugum.py yukle 2 --sn <seri no> --sensor     # derle + yükle (+ --log: 90 sn sonra çıktıyı oku)
  python scripts/dugum.py yap 2 --sensor --periyot 15  # menzil testi: rapor 15 sn'de bir (en az 15, görev çevrimi)
  python scripts/dugum.py yap 2 --sensor --sf 9         # SF9: menzil artar, periyotlar yayın süresine göre otomatik uzar
  python scripts/dugum.py yap 2 --sensor --ui         # + TFT ekran ve tuş takımı (PIN, SOS menüsü, radar)
  python scripts/dugum.py yap 4 --tussuz              # yalnız TFT (tuş takımı yok): PIN istemez, durum sayfaları döner
  python scripts/dugum.py yap 2 --sensor --esp         # + ESP8266 Wi-Fi portalı (USART3: PD8 TX, PD9 RX)
  python scripts/dugum.py liste                       # bu bilgisayardan hangi karta ne yüklendi
  python scripts/dugum.py kartlar                     # bağlı ST-LINK seri numaraları

Düğüm kimliği 2-31 (1 = Pi gateway). Süzgeç yalnızca masa üstü çok sekmeli deney içindir; sahada kullanılmaz
(--zincir/--duyar vermezseniz süzgeç yoktur). YAYIN YAPAR: anten takılı olmadan yüklemeyin."""
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)

from sim import duty_plan  # noqa: E402
BUILD = os.path.join(ROOT, "firmware", "build")
REGISTRY = os.path.join(BUILD, "dugumler.json")
GATEWAY_ID = 1
MAX_ID = 31


def parse_ids(text):
    try:
        ids = [int(x) for x in text.split(",") if x.strip()]
    except ValueError:
        raise ValueError("kimlik listesi sayılardan oluşmalı: " + text)
    for i in ids:
        if not GATEWAY_ID <= i <= MAX_ID:
            raise ValueError(f"kimlik 1-{MAX_ID} arasında olmalı: {i}")
    return ids


def mask_of(ids):
    m = 0
    for i in ids:
        m |= 1 << i
    return m


def chain_hears(chain, node):
    """Zincirde node'un duyacağı kimlikler (listede yanındaki ikisi)."""
    if node not in chain:
        raise ValueError(f"düğüm {node} zincirde yok: {chain}")
    i = chain.index(node)
    return [chain[j] for j in (i - 1, i + 1) if 0 <= j < len(chain)]


def check_node_id(node):
    if not GATEWAY_ID < node <= MAX_ID:
        raise ValueError(f"düğüm kimliği 2-{MAX_ID} olmalı (1 = gateway): {node}")




def build_args(node, sensor=False, hear=None, period_s=None, sf=7, esp=False, ui=False, nokeys=False):
    """build_firmware.py'ye verilecek argümanlar. hear: duyulacak kimlikler listesi veya None (süzgeç yok)."""
    check_node_id(node)
    args = ["loranode", "--lora", f"-DNODE_ID={node}"]
    if sensor:
        args += ["--gps", "--mpu", "--ina", "-DUSE_SENSORS"]
    if esp:
        args.append("-DUSE_ESP")  # ESP8266 Wi-Fi portalı (USART3: PD8 TX, PD9 RX)
    if ui:
        args += ["--ui", "-DUSE_UI"]  # TFT + tuş takımı arayüzü (SPI1, PD0-3/6/7/10/11)
        if nokeys:
            args.append("-DUI_NO_KEYPAD")  # tuş takımı yok: PIN istemez, ekran yalnızca durumu gösterir
    if hear is not None:
        args.append(f"-DHEAR_MASK={mask_of(hear)}u")
    if not 7 <= sf <= 12:
        raise ValueError(f"SF 7-12 arasında olmalı: {sf}")
    minimum = duty_plan.min_report_period_s(sf)
    if period_s is not None and period_s < minimum:
        raise ValueError(f"SF{sf} için rapor periyodu en az {minimum:.1f} sn olmalı (%1 görev çevrimi sınırı)")
    if sf != 7:
        args.append(f"-DLORA_SF={sf}")
        period_s = period_s if period_s is not None else duty_plan.default_report_period_s(sf)
        args.append(f"-DHELLO_PERIOD_MS={duty_plan.default_hello_period_s(sf) * 1000}u")
    if period_s is not None:
        args.append(f"-DDATA_PERIOD_MS={int(period_s * 1000)}u")
    return args


def parse_options(argv):
    """argv: node numarasından sonraki seçenekler. Dönüş: (sensor, hear, sn, log, chain, period_s, sf)"""
    sensor = "--sensor" in argv
    log = "--log" in argv
    sn = hear = chain = None
    if "--sn" in argv:
        sn = argv[argv.index("--sn") + 1]
    if "--duyar" in argv:
        hear = parse_ids(argv[argv.index("--duyar") + 1])
    if "--zincir" in argv:
        chain = parse_ids(argv[argv.index("--zincir") + 1])
    period = float(argv[argv.index("--periyot") + 1]) if "--periyot" in argv else None
    if hear is not None and chain is not None:
        raise ValueError("--duyar ve --zincir birlikte verilmez")
    sf = int(argv[argv.index("--sf") + 1]) if "--sf" in argv else 7
    return sensor, hear, sn, log, chain, period, sf


def run(cmd):
    r = subprocess.run([sys.executable, *cmd], cwd=ROOT, capture_output=True, text=True, errors="replace")
    if r.returncode:
        sys.exit((r.stdout + r.stderr)[-1500:])
    return r.stdout


def build(node, sensor, hear, period=None, sf=7, esp=False, ui=False, nokeys=False):
    run([os.path.join("scripts", "build_firmware.py"), *build_args(node, sensor, hear, period, sf, esp, ui, nokeys)])
    for ext in ("bin", "elf"):
        shutil.copyfile(os.path.join(BUILD, f"loranode.{ext}"), os.path.join(BUILD, f"dugum-{node}.{ext}"))
    mask = "yok" if hear is None else ",".join(map(str, hear))
    print(f"derlendi: dugum-{node}.bin  (kimlik {node}, duyduğu: {mask}, sensör: {'var' if sensor else 'yok'}, portal: {'var' if esp else 'yok'}, ekran: {'var' if ui else 'yok'}, SF{sf})")


def remember(sn, node, sensor, hear, sf=7):
    reg = {}
    if os.path.exists(REGISTRY):
        with open(REGISTRY, encoding="utf-8") as f:
            reg = json.load(f)
    reg[sn or "?"] = {"dugum": node, "sensor": sensor, "duyar": hear, "sf": sf, "zaman": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(REGISTRY, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=1)


def main():
    argv = sys.argv[1:]
    if not argv or argv[0] not in ("yap", "yukle", "liste", "kartlar"):
        sys.exit(__doc__)
    cmd = argv[0]
    if cmd == "kartlar":
        subprocess.run([sys.executable, os.path.join("scripts", "flash.py"), "--list"], cwd=ROOT)
        return
    if cmd == "liste":
        if not os.path.exists(REGISTRY):
            sys.exit("kayıt yok")
        with open(REGISTRY, encoding="utf-8") as f:
            for sn, v in json.load(f).items():
                print(f"kart {sn}: düğüm {v['dugum']}, sensör {'var' if v['sensor'] else 'yok'}, duyar {v['duyar']}, SF{v.get('sf', 7)}, {v['zaman']}")
        return
    node = int(argv[1])
    try:
        sensor, hear, sn, log, chain, period, sf = parse_options(argv[2:])
        if chain is not None:
            hear = chain_hears(chain, node)
            print(f"zincir {chain}: gateway'i şu seçenekle başlatın: --hear {','.join(map(str, chain_hears(chain, GATEWAY_ID)))}")
        nokeys = "--tussuz" in argv
        build(node, sensor, hear, period, sf, "--esp" in argv, "--ui" in argv or nokeys, nokeys)
        if sf != 7:
            print(f"SF{sf}: gateway'i de --sf {sf} ile başlatın; SF farklıysa düğümler birbirini duymaz")
    except ValueError as e:
        sys.exit("HATA: " + str(e))
    if cmd == "yukle":
        if sn is None:
            sys.exit("HATA: --sn gerekli (kartlar komutuyla seri numaralarına bakın); yanlış karta yüklemeyi önler")
        run([os.path.join("scripts", "flash.py"), "dugum-" + str(node), "--sn", sn])
        remember(sn, node, sensor, hear, sf)
        print(f"karta yüklendi: sn {sn} = düğüm {node}. Karta etiket yapıştırın.")
        if log:
            print(run([os.path.join("scripts", "flash.py"), "dugum-" + str(node), "--log-only", "--sn", sn, "--wait", "90"]))


if __name__ == "__main__":
    main()
