"""Bottom captions (reel-bottom-captions skill): 2-6 word chunks, no commas/full stops, numbers as digits."""
import re

MAX_CHARS = 34


def build(words, replacements=(), off_ranges=(), breaks=()):
    """words: [(word, start, end)]; returns [[start, end, text]]."""
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        txt = " ".join(words[j][0] for j in cur)
        nxt_gap = words[i + 1][1] - w[2] if i + 1 < len(words) else 9
        hard = re.search(r"[.?!]$", w[0]) is not None
        soft = re.search(r"[,;:]$", w[0]) is not None
        if hard or (i in breaks and len(cur) >= 2) or (soft and len(cur) >= 2) or len(cur) >= 6 or len(txt) >= MAX_CHARS or (nxt_gap > 0.25 and len(cur) >= 2):
            chunks.append(cur); cur = []
    if cur:
        if chunks and len(cur) == 1 and len(" ".join(words[j][0] for j in chunks[-1] + cur)) <= MAX_CHARS + 6:
            chunks[-1] += cur
        else:
            chunks.append(cur)
    out = []
    for k, ch in enumerate(chunks):
        t = " ".join(words[j][0] for j in ch)
        t = re.sub(r"[,.;:](?=\s|$)", "", t)
        for a, b in replacements:
            t = re.sub(r"\b" + re.escape(a) + r"\b", b, t, flags=re.I)
        s = words[ch[0]][1]; e = words[ch[-1]][2]
        nxt = words[chunks[k + 1][0]][1] if k + 1 < len(chunks) else e + 0.6
        end = nxt if nxt - e < 0.35 else e + 0.15
        if any(a <= s < b for a, b in off_ranges):
            continue
        out.append([round(s, 3), round(max(end, s + 0.35), 3), t])
    return out
