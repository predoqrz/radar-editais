"""Etapa 4: conta, em cada PDF baixado, quantas páginas não têm texto (candidatas a OCR)."""

from pathlib import Path

from pypdf import PdfReader

PASTA = Path("data/editais")
MINIMO = 50  # página com menos caracteres que isso conta como "sem texto"


def main():
    total_pag = total_vazias = 0
    for pdf in sorted(PASTA.glob("*.pdf")):
        try:
            paginas = PdfReader(pdf).pages
            chars = [len((p.extract_text() or "").strip()) for p in paginas]
        except Exception as erro:
            print(f"{pdf.name[:30]:<30}  ERRO: {erro}")
            continue
        vazias = sum(1 for c in chars if c < MINIMO)
        total_pag += len(chars)
        total_vazias += vazias
        print(f"{pdf.name[:30]:<30}  {len(chars):>4} pág  {vazias:>4} sem texto  {sum(chars):>8} caracteres")
    print(f"\nTotal: {total_pag} páginas, {total_vazias} sem texto")


if __name__ == "__main__":
    main()
