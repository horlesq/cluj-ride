# The chosen wall photos in the form tools/fac_seg.py reads: 32 px per metre, 1 m under and 3 m over the wall -> raw/pano/lay
import json, pathlib, cv2, numpy as np
R = pathlib.Path(__file__).resolve().parent.parent; D = R / 'raw/pano'; O = D / 'lay'; (O / 'rect').mkdir(parents=True, exist_ok=True); out = []
for w in json.loads((D / 'walls125.json').read_text()):
    im = cv2.imread(str(D / 'walls' / f"{w['k']}.jpg"))
    if w['k'] == '3245': a = im.shape[1]; n = a - int(.875 * a); im[:, int(.875 * a):] = im[:, int(.74 * a):int(.74 * a) + n][:, ::-1]      # a traffic light in front: covered with the wall next to it
    h0 = im.shape[0] / 40; nx, ny = int(w['L'] * 32), int(h0 * 32); p = cv2.resize(im, (nx, ny), interpolation=cv2.INTER_AREA); c = np.zeros((ny + 128, nx, 3), np.uint8); c[96:96 + ny] = p; lb = np.full(c.shape[:2], 254, np.uint8); lb[96:96 + ny] = 2
    cv2.imwrite(str(O / 'rect' / f"{w['k']}_0.jpg"), c); cv2.imwrite(str(O / 'rect' / f"{w['k']}_0.png"), lb); out.append(dict(k=w['k'], i=0, good=1, dens=40, cos=1, h=h0))
(O / 'rect.json').write_text(json.dumps(out)); print(len(out), 'walls')
