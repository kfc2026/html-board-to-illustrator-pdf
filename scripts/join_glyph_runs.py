#!/usr/bin/env python3
"""Join Chrome per-glyph Tj runs into one TJ per word.

Chrome prints letter-spacing as `<glyph> Tj` plus `tx 0 Td`. Illustrator then
makes one text frame per letter. This merges a horizontal run into a single TJ
and then emits a Td that moves the text line matrix onto the last glyph, so the
following Td does not jump back to the start of the line.

Exits with status 1 if any character origin moves by more than 0.4 pt.
"""
import io
import re
import sys

import fitz
from fontTools.ttLib import TTFont

SHIFT_LIMIT = 0.4
pat_show = re.compile(
    r"<([0-9A-Fa-f]{4})>\s*Tj(?:\s+([+-]?(?:\d+\.\d*|\.\d+|\d+))\s+([+-]?(?:\d+\.\d*|\.\d+|\d+))\s+Td)?"
)
pat_tf = re.compile(r"/F\d+\s+([+-]?(?:\d+\.\d*|\.\d+|\d+))\s+Tf")


def load_width(doc):
    font_xref = None
    for xref in range(1, doc.xref_length()):
        try:
            obj = doc.xref_object(xref)
        except Exception:
            continue
        if "/FontFile2" in obj and "/FontName" in obj:
            match = re.search(r"/FontFile2\s+(\d+)\s+0\s+R", obj)
            if match:
                font_xref = int(match.group(1))
                break
    if font_xref is None:
        raise SystemExit("no embedded TrueType FontFile2")
    font = TTFont(io.BytesIO(doc.xref_stream(font_xref)))
    upem = font["head"].unitsPerEm
    hmtx = font["hmtx"]
    order = font.getGlyphOrder()

    def width1000(gid):
        if 0 <= gid < len(order):
            return hmtx[order[gid]][0] / upem * 1000.0
        return 1000.0

    return width1000


def merge_body(body, width1000):
    matches = list(pat_show.finditer(body))
    if not matches:
        return body, 0
    groups = []
    cur = [matches[0]]
    for match in matches[1:]:
        prev = cur[-1]
        gap = body[prev.end() : match.start()]
        linked = (
            prev.group(2) is not None
            and abs(float(prev.group(3))) < 1e-3
            and gap.strip() == ""
        )
        if linked:
            cur.append(match)
        else:
            groups.append(cur)
            cur = [match]
    groups.append(cur)

    merged = 0
    out = []
    last = 0
    for group in groups:
        out.append(body[last : group[0].start()])
        if len(group) < 2:
            out.append(body[group[0].start() : group[-1].end()])
            last = group[-1].end()
            continue
        sizes = list(pat_tf.finditer(body[: group[0].start()]))
        if not sizes or float(sizes[-1].group(1)) == 0:
            out.append(body[group[0].start() : group[-1].end()])
            last = group[-1].end()
            continue
        font_size = float(sizes[-1].group(1))
        parts = []
        advance = 0.0
        for index, match in enumerate(group):
            gid = int(match.group(1), 16)
            parts.append("<%04X>" % gid)
            if index < len(group) - 1:
                tx = float(match.group(2))
                advance += tx
                kern = width1000(gid) - tx * 1000.0 / font_size
                if abs(kern) >= 0.05:
                    parts.append("%.2f" % kern)
        last_match = group[-1]
        end = last_match.end()
        if last_match.group(2) is not None:
            end = last_match.start() + last_match.group(0).rfind("Tj") + 2
        out.append("[" + " ".join(parts) + "] TJ")
        out.append(" %.4f 0 Td" % advance)
        last = end
        merged += 1
    out.append(body[last:])
    return "".join(out), merged


def rewrite(data, width1000):
    text = data.decode("latin1")
    total = 0

    def repl(match):
        nonlocal total
        body, count = merge_body(match.group(1), width1000)
        total += count
        return "BT" + body + "ET"

    return re.sub(r"BT(.*?)ET", repl, text, flags=re.S).encode("latin1"), total


def characters(page):
    found = []
    for block in page.get_text("rawdict")["blocks"]:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                for char in span.get("chars") or []:
                    found.append((char["c"], char["origin"][0], char["origin"][1]))
    return found


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: join_glyph_runs.py in.pdf out.pdf")
    source, dest = sys.argv[1], sys.argv[2]
    original = fitz.open(source)
    edited = fitz.open(source)
    width1000 = load_width(edited)
    runs = 0
    for xref in range(1, edited.xref_length()):
        try:
            data = edited.xref_stream(xref)
        except Exception:
            continue
        if not data or b"BT" not in data or b"Tj" not in data:
            continue
        updated, count = rewrite(data, width1000)
        if count:
            edited.update_stream(xref, updated)
            runs += count
    problems = []
    for index in range(original.page_count):
        before = characters(original[index])
        after = characters(edited[index])
        if len(before) != len(after):
            problems.append("page %d char count %d -> %d" % (index + 1, len(before), len(after)))
            continue
        for left, right in zip(before, after):
            if left[0] != right[0]:
                problems.append("page %d character order changed near %r" % (index + 1, left[0]))
                break
            if abs(right[1] - left[1]) > SHIFT_LIMIT or abs(right[2] - left[2]) > SHIFT_LIMIT:
                problems.append(
                    "page %d %r moved by %.2f, %.2f pt"
                    % (index + 1, left[0], right[1] - left[1], right[2] - left[2])
                )
                break
    if problems:
        print("\n".join(problems[:20]), file=sys.stderr)
        raise SystemExit(1)
    edited.save(dest, garbage=4, deflate=True)
    print("joined %d runs, %d pages, wrote %s" % (runs, edited.page_count, dest))


if __name__ == "__main__":
    main()
