"""Validação de imagens das fontes locais pelo CONTEÚDO (assinatura dos primeiros bytes).

Só formatos raster passivos são aceitos: PNG, JPEG, GIF, WebP e BMP. SVG (pode conter
script) e qualquer outro conteúdo são recusados. O tipo MIME enviado ao navegador vem da
assinatura real, não da extensão — por isso arquivos `.latex` do enem-api que na verdade
são GIF (ex.: ENEM 2018/136) podem ser exibidos com `image/gif`.
"""
from pathlib import Path

# Extensões aceitas na rota /img; o conteúdo ainda precisa passar pela assinatura.
EXTENSOES_ROTA = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".latex"}


def tipo_por_assinatura(cabecalho: bytes):
    if cabecalho.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if cabecalho.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if cabecalho.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(cabecalho) >= 12 and cabecalho[:4] == b"RIFF" and cabecalho[8:12] == b"WEBP":
        return "image/webp"
    if cabecalho.startswith(b"BM") and len(cabecalho) >= 14:
        return "image/bmp"
    return None


def tipo_do_arquivo(caminho):
    """MIME pela assinatura, ou None se não for imagem raster aceita / não existir."""
    try:
        with open(caminho, "rb") as f:
            return tipo_por_assinatura(f.read(16))
    except OSError:
        return None


def problema_de_imagem(caminho):
    """None se a imagem local é exibível; senão uma descrição curta do problema."""
    p = Path(caminho)
    if p.suffix.lower() not in EXTENSOES_ROTA:
        return f"formato não suportado no protótipo ({p.suffix or 'sem extensão'}): {p.name}"
    if not p.is_file():
        return f"arquivo ausente na pasta local: {p.name}"
    if tipo_do_arquivo(p) is None:
        return f"conteúdo não reconhecido como imagem PNG/JPEG/GIF/WebP/BMP: {p.name}"
    return None
