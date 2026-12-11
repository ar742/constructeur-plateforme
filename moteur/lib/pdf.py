"""Lire le texte d'un PDF sans rien installer : utilisé quand « pdftotext » manque.

Lecture simple (texte courant, français) : suffisante pour classer un document, pas pour le recopier.
Les PDF chiffrés ou faits d'images donnent des pages vides.
"""
import re
import unicodedata
import zlib
from html.entities import name2codepoint

GLYPHES = dict({k: chr(v) for k, v in name2codepoint.items()}, space=" ", period=".", comma=",", hyphen="-", colon=":", semicolon=";", parenleft="(", parenright=")",
               quoteright="’", quoteleft="‘", quotesingle="'", endash="–", emdash="—", ff="ff", fi="fi", fl="fl", ffi="ffi", ffl="ffl", question="?", exclam="!", slash="/",
               bracketleft="[", bracketright="]", percent="%", plus="+", equal="=", guillemotleft="«", guillemotright="»", dotlessi="ı", grave="`", acute="´", circumflex="ˆ",
               zero="0", one="1", two="2", three="3", four="4", five="5", six="6", seven="7", eight="8", nine="9")


def _deflate(b):
    try:
        return zlib.decompressobj().decompress(b)
    except zlib.error:
        try:
            return zlib.decompressobj(-15).decompress(b[2:])
        except zlib.error:
            return b""


class Pdf:
    def __init__(self, brut):
        self.obj, self.flux = {}, {}
        for m in re.finditer(rb"(\d+)\s+\d+\s+obj\b(.*?)(?=\bendobj\b|\d+\s+\d+\s+obj\b)", brut, re.S):
            n, c = int(m.group(1)), m.group(2)
            k = re.search(rb"stream\r?\n", c)
            if k and b"<<" in c[:k.start()]:
                fin = brut.find(b"endstream", m.start(2) + k.end())
                self.flux[n] = brut[m.start(2) + k.end():fin if fin > 0 else m.end()]
                c = c[:k.start()]
            self.obj[n] = c
        for n in [n for n, c in self.obj.items() if b"/ObjStm" in c]:
            d = self.contenu(n)
            m = re.search(rb"/First\s+(\d+)", self.obj[n])
            if not d or not m:
                continue
            p = int(m.group(1))
            t = [int(x) for x in d[:p].split() if x.isdigit()]
            paires = list(zip(t[::2], t[1::2]))
            for i, (num, pos) in enumerate(paires):
                fin = paires[i + 1][1] if i + 1 < len(paires) else len(d) - p
                self.obj.setdefault(num, d[p + pos:p + fin])
        self.chiffre = bool(re.search(rb"/Encrypt\s+\d+\s+\d+\s+R", brut[-4000:]) or re.search(rb"/Encrypt\s+\d+\s+\d+\s+R", brut[:4000]))
        self.polices = {}

    def contenu(self, n):
        c, d = self.obj.get(n, b""), self.flux.get(n)
        if d is None:
            return b""
        if b"FlateDecode" in c:
            return _deflate(d)
        return b"" if b"/Filter" in c else d

    @staticmethod
    def _bloc(c, i):
        """Le dictionnaire << … >> qui commence à i."""
        p = 0
        for m in re.finditer(rb"<<|>>", c[i:]):
            p += 1 if m.group() == b"<<" else -1
            if not p:
                return c[i:i + m.end()]
        return c[i:]

    def sous(self, c, cle):
        """Valeur-dictionnaire d'une clé : écrite sur place ou renvoyée à un autre objet."""
        m = re.search(rb"/" + cle + rb"\s*(?:(\d+)\s+\d+\s+R|(<<))", c)
        if not m:
            return b""
        return self.obj.get(int(m.group(1)), b"") if m.group(1) else self._bloc(c, m.start(2))

    def pages(self):
        ordre, vus = [], set()

        def descendre(n, ress):
            if n in vus or len(vus) > 20000:
                return
            vus.add(n)
            c = self.obj.get(n, b"")
            r = self.sous(c, b"Resources") or ress
            m = re.search(rb"/Kids\s*\[(.*?)\]", c, re.S)
            if m:
                for x in re.findall(rb"(\d+)\s+\d+\s+R", m.group(1)):
                    descendre(int(x), r)
            elif re.search(rb"/Type\s*/Page\b(?!s)", c) or b"/Contents" in c:
                ordre.append((c, r))
        for n, c in self.obj.items():
            m = re.search(rb"/Type\s*/Catalog\b", c) and re.search(rb"/Pages\s+(\d+)\s+\d+\s+R", c)
            if m:
                descendre(int(m.group(1)), b"")
        if not ordre:
            ordre = [(c, self.sous(c, b"Resources")) for n, c in sorted(self.obj.items()) if re.search(rb"/Type\s*/Page\b(?!s)", c)]
        return ordre

    def police(self, n):
        if n in self.polices:
            return self.polices[n]
        c = self.obj.get(n, b"")
        table, large = {}, b"/Type0" in c
        m = re.search(rb"/ToUnicode\s+(\d+)\s+\d+\s+R", c)
        if m:
            cm = self.contenu(int(m.group(1)))

            def uni(h):
                h = re.sub(rb"\s", b"", h)
                try:
                    return bytes.fromhex(h.decode()).decode("utf-16-be", "ignore")
                except ValueError:
                    return ""
            for b in re.findall(rb"beginbfchar(.*?)endbfchar", cm, re.S):
                for x, y in re.findall(rb"<([0-9A-Fa-f\s]+)>\s*<([0-9A-Fa-f\s]*)>", b):
                    table[int(x.replace(b" ", b""), 16)] = uni(y)
            for b in re.findall(rb"beginbfrange(.*?)endbfrange", cm, re.S):
                for x, y, z, l in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(?:<([0-9A-Fa-f\s]+)>|\[(.*?)\])", b, re.S):
                    a, f = int(x, 16), min(int(y, 16), int(x, 16) + 65535)
                    if z:
                        u = uni(z)
                        for i in range(a, f + 1):
                            if u:
                                table[i] = u[:-1] + chr(min(ord(u[-1]) + i - a, 0x10FFFF))
                    else:
                        for i, h in enumerate(re.findall(rb"<([0-9A-Fa-f\s]*)>", l)):
                            table[a + i] = uni(h)
        elif not large:
            enc = self.sous(c, b"Encoding") or c
            base = "mac_roman" if b"MacRoman" in c + enc else "cp1252"
            table = {i: bytes([i]).decode(base, "ignore") for i in range(32, 256)}
            m = re.search(rb"/Differences\s*\[(.*?)\]", enc, re.S)
            if m:
                i = 0
                for x in re.findall(rb"\d+|/[^\s/\[\]]+", m.group(1)):
                    if x[:1] == b"/":
                        nom = x[1:].decode("latin-1").split(".")[0]
                        if nom in GLYPHES or len(nom) == 1:
                            table[i] = GLYPHES.get(nom, nom)
                        i += 1
                    else:
                        i = int(x)
        self.polices[n] = (table, large)
        return self.polices[n]

    def texte(self, c, ress):
        refs = re.search(rb"/Contents\s*(?:(\d+)\s+\d+\s+R|\[(.*?)\])", c, re.S)
        if not refs:
            return ""
        L = [refs.group(1)] if refs.group(1) else re.findall(rb"(\d+)\s+\d+\s+R", refs.group(2))
        if len(L) == 1 and int(L[0]) not in self.flux:      # le renvoi mène à un tableau
            L = re.findall(rb"(\d+)\s+\d+\s+R", self.obj.get(int(L[0]), b""))
        d = b"\n".join(self.contenu(int(x)) for x in L)
        polices = {k.decode("latin-1"): int(v) for k, v in re.findall(rb"/([^\s/<>\[\]()]+)\s+(\d+)\s+\d+\s+R", self.sous(ress, b"Font"))}
        table, large, out, pile, tableau, taille, x0 = {}, False, [], [], None, 1.0, None

        def dec(b):
            if large:
                s = "".join(table.get(int.from_bytes(b[i:i + 2], "big"), "") for i in range(0, len(b) - 1, 2))
            else:
                s = "".join(table.get(x, "") for x in b)
            return s
        JETON = rb"\((?:\\.|[^\\()]|\((?:\\.|[^\\()])*\))*\)|<[0-9A-Fa-f\s]*>|\[|\]|/[^\s/<>\[\]()]+|[+-]?\d*\.?\d+|[A-Za-z'\"*]+"
        for j in re.findall(JETON, d, re.S):
            p = j[:1]
            if p == b"(":
                s = re.sub(rb"\\([0-7]{1,3}|\r?\n|.)", lambda m: bytes([int(m.group(1), 8) & 255]) if m.group(1)[:1] in b"01234567" else {b"n": b"\n", b"r": b"\r", b"t": b"\t"}.get(m.group(1), b"" if m.group(1) in (b"\n", b"\r\n") else m.group(1)), j[1:-1], flags=re.S)
                (pile if tableau is None else tableau).append(dec(s))
            elif p == b"<":
                h = re.sub(rb"\s", b"", j[1:-1])
                (pile if tableau is None else tableau).append(dec(bytes.fromhex((h + b"0" * (len(h) % 2)).decode())))
            elif p == b"[":
                tableau = []
            elif p == b"]":
                pile.append(tableau or [])
                tableau = None
            elif p == b"/":
                pile.append(j[1:].decode("latin-1"))
            elif re.fullmatch(rb"[+-]?\d*\.?\d+", j):
                (pile if tableau is None else tableau).append(float(j))
            else:
                o = j.decode("latin-1")
                if o == "Tf" and len(pile) >= 2:
                    table, large = self.police(polices.get(str(pile[-2]), -1))
                elif o in ("Tj", "'", '"') and pile and isinstance(pile[-1], str):
                    out.append(("\n" if o != "Tj" else "") + pile[-1])
                elif o == "TJ" and pile and isinstance(pile[-1], list):
                    out.append("".join(x if isinstance(x, str) else " " if x < -180 else "" for x in pile[-1]))
                elif o in ("Td", "TD") and len(pile) >= 2 and isinstance(pile[-1], float):
                    out.append("\n" if abs(pile[-1]) > 0.5 else " ")
                elif o == "T*":
                    out.append("\n")
                elif o == "Tm" and len(pile) >= 6 and isinstance(pile[-1], float):
                    out.append(" " if x0 is not None and abs(pile[-1] - x0) < 0.5 else "\n")
                    x0 = pile[-1]
                elif o == "ET":
                    out.append(" ")
                pile = []
        t = unicodedata.normalize("NFKC", "".join(out))
        # accents tapés à part (documents anciens) : « ´e » → « é »
        for a, b in (("´", "\u0301"), ("`", "\u0300"), ("ˆ", "\u0302"), ("¨", "\u0308"), ("¸", "\u0327")):
            t = re.sub(re.escape(a) + r" ?([a-zA-Z])", lambda m: m.group(1) + b, t)
        return re.sub(r" *\n\s*", "\n", re.sub(r"[ \t]+", " ", unicodedata.normalize("NFC", t))).strip()


def pages(chemin, maximum=400):
    """Liste des textes des pages (chaîne vide pour une page en image)."""
    with open(chemin, "rb") as f:
        p = Pdf(f.read())
    if p.chiffre:
        return [""]
    out = []
    for c, r in p.pages()[:maximum]:
        try:
            out.append(p.texte(c, r))
        except (ValueError, IndexError, RecursionError):
            out.append("")
    return out or [""]
