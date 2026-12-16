"""Pi LoRa sürücüsü ve gateway bağlantısı: sahte çip ile."""
import pytest

from gateway.radio.pingtest import handle
from gateway.radio.run import Link
from gateway.radio.sx127x import ChipNotFound, Config, SX127x
from gateway.receiver.db import Database
from gateway.receiver.report import KIND_STATUS, encode_report
from gateway.receiver.service import Gateway
from sim.lora import DutyCycle
from sim.packet import PacketType
from sim.security import Sender
from sim.wire import decode, encode

KEY = bytes(range(16))  # yalnızca test anahtarı


class FakeChip:
    """Yazmaç düzeyinde sahte SX1278; yayın anında biter."""

    def __init__(self, version=0x12):
        self.version = version
        self.sent = []
        self.reset()

    def reset(self):
        self.regs = bytearray(128)
        self.fifo = bytearray(256)
        self.regs[0x42] = self.version

    def xfer(self, data):
        reg, value, write = data[0] & 0x7F, data[1], data[0] & 0x80
        out = 0
        if reg == 0x00:
            ptr = self.regs[0x0D]
            self.regs[0x0D] = (ptr + 1) & 0xFF
            if write:
                self.fifo[ptr] = value
            else:
                out = self.fifo[ptr]
        elif not write:
            out = self.regs[reg]
        elif reg == 0x12:
            self.regs[reg] &= ~value & 0xFF
        else:
            self.regs[reg] = value
            if reg == 0x01 and value & 0x07 == 3:
                self.sent.append(bytes(self.fifo[: self.regs[0x22]]))
                self.regs[0x12] |= 0x08
        return bytes([0, out])

    def inject(self, data, pkt_rssi=60, snr_raw=20, crc_ok=True):
        self.fifo[: len(data)] = data
        self.regs[0x10], self.regs[0x13] = 0, len(data)
        self.regs[0x1A], self.regs[0x19] = pkt_rssi, snr_raw
        self.regs[0x12] |= 0x40 | (0 if crc_ok else 0x20)


def make(config=None, **chip_args):
    chip = FakeChip(**chip_args)
    radio = SX127x(chip.xfer, chip.reset, config)
    return chip, radio


def test_begin_matches_c_driver_registers():
    chip, radio = make()
    radio.begin()
    frf = (433_175_000 << 19) // 32_000_000
    assert bytes(chip.regs[6:9]) == frf.to_bytes(3, "big")
    assert chip.regs[0x1D] == 0x72 and chip.regs[0x1E] == 0x74 and chip.regs[0x39] == 0x12


def test_power_clamped_and_band_enforced():
    chip, radio = make(Config(power_dbm=18))
    radio.begin()
    assert chip.regs[0x09] == 0x80 | 8
    with pytest.raises(ValueError):
        make(Config(freq_hz=868_100_000))[1].begin()


def test_chip_not_found():
    with pytest.raises(ChipNotFound):
        make(version=0x00)[1].begin()


def test_receive_and_negative_snr():
    chip, radio = make()
    radio.begin()
    radio.start_rx()
    assert radio.poll() is None
    chip.inject(b"abc", pkt_rssi=20, snr_raw=0xF0)
    assert radio.poll() == ("rx", b"abc", -141, -4.0)
    chip.inject(b"abc", crc_ok=False)
    assert radio.poll() == ("crc_error",)


def node_report():
    pkt = Sender(2, KEY).seal(1, 1, PacketType.DATA, encode_report(KIND_STATUS, 10, 20, 90, 0, ""), ttl=8)
    return encode(pkt)


def test_link_stores_report_and_sends_ack():
    chip, radio = make()
    radio.begin()
    radio.start_rx()
    db = Database()
    link = Link(radio, Gateway(db, KEY, persist=False), hello_period=1000.0)
    link.step(0.0)  # ilk HELLO
    link.step(0.1)  # yayın bitti
    assert decode(chip.sent[0]).ptype == PacketType.HELLO
    chip.inject(node_report())
    link.step(1.0)
    assert decode(chip.sent[1]).ptype == PacketType.ACK
    assert link.stats["rx"] == 1 and link.stats["tx"] == 2


def test_link_respects_duty_cycle():
    chip, radio = make()
    radio.begin()
    radio.start_rx()
    link = Link(radio, Gateway(Database(), KEY, persist=False), duty=DutyCycle(limit=0.0))
    link.step(0.0)
    assert chip.sent == [] and link.stats["duty_wait"] == 1


def test_pingtest_replies_pong():
    chip, radio = make()
    radio.begin()
    radio.start_rx()
    assert handle(radio) is None
    chip.inject(b"AFET ping 7")
    assert handle(radio)[0] == "AFET ping 7"
    assert chip.sent == [b"pong 7"]


def test_rangetest_summary_and_parse():
    from gateway.radio.rangetest import parse_ping, summarize

    assert parse_ping(b"AFET ping 12") == 12
    assert parse_ping(b"AFET ping x") is None
    assert parse_ping(b"pong 3") is None
    row = summarize("3m", [(1, -40.0, 9.5), (2, -42.0, 10.0), (4, -44.0, 9.0)])
    assert row == "3m,3,4,0.75,-42.0,-44,-40,9.5"
    assert summarize("9m", []) == "9m,0,0,0.00,,,,"


def test_link_hear_filter_drops_other_nodes():
    chip, radio = make()
    radio.begin()
    radio.start_rx()
    db = Database()
    link = Link(radio, Gateway(db, KEY, persist=False), hello_period=1000.0, hear=[3])
    link.step(0.0)
    link.step(0.1)
    sent_before = len(chip.sent)
    chip.inject(node_report())  # son sekme 2: duyulmamalı
    link.step(1.0)
    assert link.stats["filtered"] == 1 and link.stats["rx"] == 0 and len(chip.sent) == sent_before


def test_link_recovers_lost_radio():
    chip, radio = make()
    radio.begin()
    radio.start_rx()
    link = Link(radio, Gateway(Database(), KEY, persist=False), hello_period=1000.0)
    link.step(0.0)
    link.step(0.1)
    chip.version = 0x00  # modül koptu
    chip.reset()
    link.step(1.0)
    assert not link.radio_ok and link.stats["faults"] == 1
    link.step(2.0)  # hâlâ kopuk: arıza bir kez sayılır
    assert link.stats["faults"] == 1
    chip.version = 0x12
    link.step(3.0)
    assert link.radio_ok and chip.regs[0x01] == 0x85  # LoRa sürekli alım
