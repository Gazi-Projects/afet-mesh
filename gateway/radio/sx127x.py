"""SX1278 (Ra-02, 433 MHz) LoRa sürücüsü; firmware/drivers/sx127x/sx127x.c ile aynı mantık.

SPI ve RESET dışarıdan verilir: Pi'de hw.py, testlerde sahte çip.
Yasal sınır (BTK Tablo-1, madde 15a): 433,05-434,79 MHz, 10 mW e.r.p.
"""
from dataclasses import dataclass

MAX_DBM = 10
FREQ_MIN_HZ = 433_050_000
FREQ_MAX_HZ = 434_790_000
MAX_PAYLOAD = 255

REG_FIFO, REG_OP_MODE, REG_FRF_MSB, REG_PA_CONFIG, REG_OCP, REG_LNA = 0x00, 0x01, 0x06, 0x09, 0x0B, 0x0C
REG_FIFO_ADDR_PTR, REG_FIFO_TX_BASE, REG_FIFO_RX_BASE, REG_FIFO_RX_CURRENT = 0x0D, 0x0E, 0x0F, 0x10
REG_IRQ_FLAGS, REG_RX_NB_BYTES, REG_MODEM_STAT, REG_PKT_SNR, REG_PKT_RSSI = 0x12, 0x13, 0x18, 0x19, 0x1A
REG_MODEM_CONFIG1, REG_MODEM_CONFIG2, REG_PREAMBLE_MSB, REG_PAYLOAD_LENGTH = 0x1D, 0x1E, 0x20, 0x22
REG_MODEM_CONFIG3, REG_SYNC_WORD, REG_DIO_MAPPING1, REG_VERSION, REG_PA_DAC = 0x26, 0x39, 0x40, 0x42, 0x4D

MODE_LORA, MODE_SLEEP, MODE_STDBY, MODE_TX, MODE_RX_CONT = 0x80, 0x00, 0x01, 0x03, 0x05
IRQ_RX_DONE, IRQ_CRC_ERR, IRQ_TX_DONE = 0x40, 0x20, 0x08
CHIP_VERSION = 0x12


class ChipNotFound(RuntimeError):
    pass


@dataclass
class Config:
    freq_hz: int = 433_175_000
    sf: int = 7
    bw_hz: int = 125_000
    cr: int = 5  # 4/5 ... 4/8
    power_dbm: int = MAX_DBM
    sync_word: int = 0x12
    preamble: int = 8

    def validate(self):
        if not (7 <= self.sf <= 12 and 5 <= self.cr <= 8 and self.bw_hz in (125_000, 250_000, 500_000)):
            raise ValueError("SF, CR veya bant genişliği geçersiz")
        half = self.bw_hz // 2
        if self.freq_hz - half < FREQ_MIN_HZ or self.freq_hz + half > FREQ_MAX_HZ:
            raise ValueError("frekans 433,05-434,79 MHz dışına taşıyor")


class SX127x:
    def __init__(self, xfer, reset, config=None):
        """xfer(bytes) -> aynı uzunlukta bytes (NSS çağrı boyunca düşük); reset() çipi sıfırlar."""
        self.xfer = xfer
        self.reset = reset
        self.cfg = config or Config()
        self.tx_busy = False

    def read(self, reg):
        return self.xfer(bytes([reg & 0x7F, 0]))[1]

    def write(self, reg, value):
        self.xfer(bytes([reg | 0x80, value & 0xFF]))

    def _mode(self, mode):
        self.write(REG_OP_MODE, MODE_LORA | mode)

    def begin(self):
        cfg = self.cfg
        cfg.validate()
        self.reset()
        version = self.read(REG_VERSION)
        if version != CHIP_VERSION:
            raise ChipNotFound(f"sürüm yazmacı 0x{version:02X}, beklenen 0x12: kablo, besleme veya SPI ayarı")
        self._mode(MODE_SLEEP)  # LoRa moduna geçiş yalnızca uykuda yapılır
        self._mode(MODE_STDBY)
        frf = (cfg.freq_hz << 19) // 32_000_000
        for i, shift in enumerate((16, 8, 0)):
            self.write(REG_FRF_MSB + i, frf >> shift)
        bw_code = {125_000: 7, 250_000: 8, 500_000: 9}[cfg.bw_hz]
        self.write(REG_MODEM_CONFIG1, (bw_code << 4) | ((cfg.cr - 4) << 1))
        self.write(REG_MODEM_CONFIG2, (cfg.sf << 4) | 0x04)
        slow = (1 << cfg.sf) / cfg.bw_hz > 0.016
        self.write(REG_MODEM_CONFIG3, (0x08 if slow else 0) | 0x04)
        self.write(REG_PREAMBLE_MSB, cfg.preamble >> 8)
        self.write(REG_PREAMBLE_MSB + 1, cfg.preamble)
        self.write(REG_SYNC_WORD, cfg.sync_word)
        self.write(REG_OCP, 0x2B)
        self.write(REG_LNA, 0x23)
        self.write(REG_FIFO_TX_BASE, 0)
        self.write(REG_FIFO_RX_BASE, 0)
        self.set_power(cfg.power_dbm)
        self.tx_busy = False

    def set_power(self, dbm):
        dbm = max(2, min(MAX_DBM, dbm))
        self.write(REG_PA_CONFIG, 0x80 | (dbm - 2))  # Ra-02 PA_BOOST çıkışını kullanır
        self.write(REG_PA_DAC, 0x84)
        self.cfg.power_dbm = dbm
        return dbm

    def start_rx(self):
        self.write(REG_IRQ_FLAGS, 0xFF)
        self.write(REG_DIO_MAPPING1, 0x00)
        self._mode(MODE_RX_CONT)

    def send(self, data):
        """Yayını başlatır. Yayın sürüyorsa False döner; bitişi poll() bildirir."""
        if not 0 < len(data) <= MAX_PAYLOAD:
            raise ValueError("kare boyu 1-255 bayt olmalı")
        if self.tx_busy:
            return False
        self._mode(MODE_STDBY)
        self.write(REG_IRQ_FLAGS, 0xFF)
        self.write(REG_FIFO_ADDR_PTR, 0)
        for b in data:
            self.write(REG_FIFO, b)
        self.write(REG_PAYLOAD_LENGTH, len(data))
        self.write(REG_DIO_MAPPING1, 0x40)
        self._mode(MODE_TX)
        self.tx_busy = True
        return True

    def poll(self):
        """None, ("tx_done",), ("crc_error",) veya ("rx", kare, rssi_dbm, snr_db) döner."""
        irq = self.read(REG_IRQ_FLAGS)
        if irq & IRQ_TX_DONE:
            self.write(REG_IRQ_FLAGS, IRQ_TX_DONE)
            self.tx_busy = False
            self.start_rx()
            return ("tx_done",)
        if irq & IRQ_RX_DONE:
            self.write(REG_IRQ_FLAGS, 0xFF)
            if irq & IRQ_CRC_ERR:
                return ("crc_error",)
            n = self.read(REG_RX_NB_BYTES)
            self.write(REG_FIFO_ADDR_PTR, self.read(REG_FIFO_RX_CURRENT))
            data = bytes(self.read(REG_FIFO) for _ in range(n))
            raw = self.read(REG_PKT_SNR)
            snr = (raw - 256 if raw > 127 else raw) / 4
            rssi = -157 + self.read(REG_PKT_RSSI) + min(snr, 0)
            return ("rx", data, rssi, snr)
        return None

    def health(self):
        """(sağlam_mı, sürüm, mod). Sürüm yanlışsa SPI/besleme kopuk; LoRa biti silinmişse çip sıfırlanmış."""
        version, op_mode = self.read(REG_VERSION), self.read(REG_OP_MODE)
        return version == CHIP_VERSION and bool(op_mode & MODE_LORA), version, op_mode

    def channel_busy(self):
        return bool(self.read(REG_MODEM_STAT) & 0x03)
