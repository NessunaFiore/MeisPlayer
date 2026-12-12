"""Genera los fixtures LRC (texto y binarios). Ejecutar: python test/fixtures/lrc/_generate.py"""
import os

D = os.path.dirname(os.path.abspath(__file__))


def w(name, data):
    mode = "wb" if isinstance(data, bytes) else "w"
    kw = {} if isinstance(data, bytes) else {"encoding": "utf-8", "newline": ""}
    with open(os.path.join(D, name), mode, **kw) as f:
        f.write(data)


BASIC = "[00:01.5]uno\n[00:02.50]dos\n[00:03.500]tres\n[00:04]cuatro\n"
w("decimals.lrc", BASIC)
w("multi_tags.lrc", "[00:12.00][01:30.50] estribillo\n[00:20.00]verso\n")
w("offset_positive.lrc", "[offset:+500]\n[00:10.00]linea\n")
w("offset_negative.lrc", "[offset:-500]\n[00:10.00]linea\n")
w("enhanced.lrc", "[00:10.00] <00:10.00> Hola <00:10.50> mundo <00:11.00>\n[00:12.00]sin palabras\n")
w("bom_utf8.lrc", b"\xef\xbb\xbf" + "[00:01.00]canci\u00f3n \u00f1and\u00fa\n".encode("utf-8"))
w("crlf.lrc", "[00:01.00]a\r\n[00:02.00]b\r\n")
w("unordered.lrc", "[00:30.00]tercera\n[00:10.00]primera\n[00:20.00]segunda\n")
w("corrupt.lrc", "[00:xx] mala\n[00:05.00]buena\n[99\n<<<>>>\n[00:06.00]otra buena\n")
w("empty.lrc", "")
w("metadata_only.lrc", "[ar:Artista]\n[ti:Titulo]\n[al:Album]\n[au:Autor]\n[by:Yo]\n[length:03:45]\n[re:x]\n[ve:1.0]\n")
w("instrumental.lrc", "[00:05.00]hola\n[00:10.00]\n[00:15.00]adios\nsin marca\n")
w("utf16_le_bom.lrc", b"\xff\xfe" + "[00:01.00]caf\u00e9\n".encode("utf-16-le"))
w("utf16_le_nobom.lrc", "[00:01.00]caf\u00e9\n".encode("utf-16-le"))
w("cp1252.lrc", "[00:01.00]ma\u00f1ana caf\u00e9\n".encode("cp1252"))
