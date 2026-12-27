"""Create an original caption, encode PGS/DVD packets, decode and OCR locally."""

import argparse
import json
import struct
import subprocess
import time
from itertools import groupby
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CAPTION = "Lanterns brighten the orchard."


def packet(pts, kind, data):
    return b"PG" + struct.pack(">IIBH", pts, pts, kind, len(data)) + data


def fixture(font):
    w, h = 480, 52
    img = Image.new("1", (w, h))
    ImageDraw.Draw(img).text((5, 5), CAPTION, font=ImageFont.truetype(str(font), 26), fill=1)
    coded = bytearray()
    for y in range(h):
        for pixel, group in groupby(img.crop((0, y, w, y + 1)).getdata()):
            n = sum(1 for _ in group)
            if pixel:
                coded.extend(b"\x01" * n)
            elif n < 64:
                coded.extend((0, n))
            else:
                coded.extend((0, 0x40 | (n >> 8), n & 255))
        coded.extend((0, 0))
    obj = struct.pack(">HBB", 0, 0, 0xC0) + (len(coded) + 4).to_bytes(3, "big")
    obj += struct.pack(">HH", w, h) + coded
    canvas = struct.pack(">HHB", 720, 480, 0x10)
    pcs = (
        canvas + struct.pack(">HBBBB", 0, 0x80, 0, 0, 1) + struct.pack(">HBBHH", 0, 0, 0, 100, 360)
    )
    clear = canvas + struct.pack(">HBBBB", 1, 0, 0, 0, 0)
    window = b"\1" + struct.pack(">BHHHH", 0, 100, 360, w, h)
    palette = bytes([0, 0, 0, 16, 128, 128, 0, 1, 235, 128, 128, 255])
    return (
        b"".join(
            packet(0, k, data)
            for k, data in ((0x16, pcs), (0x17, window), (0x14, palette), (0x15, obj), (0x80, b""))
        )
        + packet(180000, 0x16, clear)
        + packet(180000, 0x80, b"")
    )


def main(a):
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    pg = out / "test.sup"
    dvd = out / "dvd.mks"
    pg.write_bytes(fixture(a.font))
    ff = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error"]
    subprocess.run(
        [
            *ff,
            "-fix_sub_duration",
            "-i",
            str(pg),
            "-map",
            "0:s:0",
            "-c:s",
            "dvdsub",
            "-f",
            "matroska",
            str(dvd),
        ],
        check=True,
        timeout=30,
    )
    report = []
    for src in (pg, dvd):
        start = time.perf_counter()
        image = out / (src.stem + ".png")
        subprocess.run(
            [
                *ff,
                "-f",
                "lavfi",
                "-i",
                "color=black:s=720x480:d=2",
                "-canvas_size",
                "720x480",
                "-i",
                str(src),
                "-filter_complex",
                "[0:v][1:s]overlay,crop=480:52:100:360",
                "-ss",
                "0.5",
                "-frames:v",
                "1",
                str(image),
            ],
            check=True,
            timeout=30,
        )
        decoded = time.perf_counter()
        read = subprocess.check_output(
            [
                str(a.tesseract),
                str(image),
                "stdout",
                "--tessdata-dir",
                str(a.tessdata),
                "--psm",
                "7",
                "-l",
                "eng",
            ],
            stderr=subprocess.DEVNULL,
            timeout=30,
            text=True,
        ).strip()
        report.append(
            dict(
                container=src.suffix,
                exact=read == CAPTION,
                decoded_s=decoded - start,
                ocr_s=time.perf_counter() - decoded,
                recognized=read,
            )
        )
    print(json.dumps(report))
    (out / "summary.json").write_text(json.dumps(report))
    if not all(r["exact"] for r in report):
        raise SystemExit("Caption mismatch")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("font", "tesseract", "tessdata", "output"):
        p.add_argument(arg, type=Path)
    main(p.parse_args())
