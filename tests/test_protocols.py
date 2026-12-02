import random

from cashlane.protocols import cctalk, ssp


# ---------------------------------------------------------------- SSP
def test_ssp_sync_matches_itl_guide_example():
    # GA973 section 3.3: sync to a validator on address 0.
    assert ssp.packet(True, 0, bytes([ssp.SYNC])) == bytes.fromhex("7F 80 01 11 65 82")


def test_ssp_crc_matches_crate_vector():
    assert ssp.crc16(bytes([0x80, 0x01, 0x11])) == 0x8265


def test_ssp_stuffing_round_trip():
    data = bytes([ssp.OK, 0x7F, 0x7F, 0x01, 0x7F])
    raw = ssp.packet(False, 0, data)
    assert raw.count(b"\x7f") > 4  # stuffed
    (p,) = ssp.Reader().feed(raw)
    assert p.data == data and p.address == 0 and p.seq is False


def test_ssp_reader_handles_split_and_back_to_back_packets():
    rng = random.Random(1)
    pkts = [ssp.packet(bool(i % 2), 0, bytes(rng.randrange(256) for _ in range(rng.randrange(1, 20))))
            for i in range(50)]
    stream = b"".join(pkts)
    reader, got, i = ssp.Reader(), [], 0
    while i < len(stream):
        n = rng.randrange(1, 7)
        got += reader.feed(stream[i:i + n])
        i += n
    assert len(got) == 50 and reader.bad == 0


def test_ssp_reader_drops_bad_crc():
    raw = bytearray(ssp.packet(True, 0, bytes([ssp.POLL])))
    raw[-1] ^= 0xFF
    reader = ssp.Reader()
    assert reader.feed(bytes(raw)) == [] and reader.bad == 1


def test_ssp_parse_events_from_guide_example():
    # "OK, Credit Ch. 3 & Stacking  [F0] [EE 03 CC]"
    assert ssp.parse_events(bytes([0xEE, 0x03, 0xCC])) == [(ssp.EV_CREDIT, 3), (ssp.EV_STACKING, None)]


# ---------------------------------------------------------------- ccTalk
def test_cctalk_checksum_vectors_from_crate():
    assert cctalk.checksum(bytes([2, 0, 1, 242])) == 11
    assert cctalk.checksum(bytes([1, 3, 2, 0, 78, 97, 188])) == 143


def test_cctalk_wikipedia_example_frame():
    # Request equipment category id to address 2: "2 0 1 245 8"
    assert cctalk.frame(2, 1, cctalk.REQUEST_EQUIPMENT_CATEGORY) == bytes([2, 0, 1, 245, 8])


def test_cctalk_reader_resyncs_after_garbage():
    good = cctalk.frame(1, 2, 0, b"ABC")
    frames = cctalk.Reader().feed(b"\x99\x01" + good + good[:3])
    assert len(frames) == 1 and frames[0].data == b"ABC"


def test_coin_ids():
    assert cctalk.coin_value_from_id("EU200A") == 200
    assert cctalk.coin_value_from_id("EU005A") == 5
    assert cctalk.coin_value_from_id("......") is None
    assert cctalk.coin_id_for(50) == "EU050A"
