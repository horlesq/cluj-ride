# Puts pictures from tools/gpu.sh together: grid.py out.jpg columns name name ...
import pathlib, sys; from PIL import Image
D = str(pathlib.Path(__file__).resolve().parents[2] / '.tools/cluj-gpu') + '/'; o, c, n = sys.argv[1], int(sys.argv[2]), sys.argv[3:]; I = [Image.open(D + f + '.jpg') for f in n]; w = 1900 // c; I = [i.resize((w, round(i.height * w / i.width)), Image.LANCZOS) for i in I]; h = max(i.height for i in I); s = Image.new('RGB', (w * c + 6 * (c - 1), (h + 6) * -(-len(I) // c)))
for k, i in enumerate(I): s.paste(i, (k % c * (w + 6), k // c * (h + 6)))
s.save(o, quality=88)
