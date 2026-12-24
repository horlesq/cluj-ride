# Labels windows, doors, balconies and shops in the straightened wall pictures (SegFormer trained on CMP facades, MIT; and OWLv2 for windows and balconies in blocks), on the server's GPU.
#   docker run ... pytorch image: python /w/tools/fac_seg.py [limit]     raw/mly/rect/<n>.jpg -> raw/mly/rect/<n>_f.png (classes 0 to 12) and <n>_o.json (boxes)
import json, os, sys, time
import numpy as np, torch
from PIL import Image
from transformers import SegformerForSemanticSegmentation, Owlv2Processor, Owlv2ForObjectDetection
D = os.environ.get('WALLS', '/w/raw/mly'); R = json.load(open(f'{D}/rect.json')); R = R[:int(sys.argv[1])] if len(sys.argv) > 1 else R; dev = 'cuda'; t0 = time.time()
M = SegformerForSemanticSegmentation.from_pretrained('Xpitfire/segformer-finetuned-segments-cmp-facade').to(dev).eval(); mean, std = torch.tensor([.485, .456, .406], device=dev).view(1, 3, 1, 1), torch.tensor([.229, .224, .225], device=dev).view(1, 3, 1, 1)
OW = os.environ.get('OWL') != '0'
if OW: P = Owlv2Processor.from_pretrained('google/owlv2-base-patch16-ensemble'); O = Owlv2ForObjectDetection.from_pretrained('google/owlv2-base-patch16-ensemble', torch_dtype=torch.float16).to(dev).eval(); Q = [['a window', 'a balcony', 'a door', 'a shop window', 'an air conditioner']]; tq = P.tokenizer(Q[0], padding='max_length', max_length=16, return_tensors='pt').to(dev)
for n, r in enumerate(R):
    f = f"{D}/rect/{r['k']}_{r['i']}"
    if os.path.exists(f + ('_o.json' if OW else '_f.png')): continue
    im = Image.open(f + '.jpg').convert('RGB'); w, h = im.size; s = 640 / h if h > 640 else 1; a = im.resize((max(64, int(w * s) // 32 * 32), max(64, int(h * s) // 32 * 32)), Image.BILINEAR); x = torch.from_numpy(np.asarray(a).copy()).to(dev).permute(2, 0, 1)[None].float() / 255
    with torch.no_grad(), torch.autocast('cuda', torch.float16): y = M(pixel_values=(x - mean) / std).logits
    Image.fromarray(y[0].argmax(0).byte().cpu().numpy()).save(f + '_f.png')
    if OW:
        B = []; W = max(h, 320); step = int(W * .8); xs = list(range(0, max(1, w - int(W * .25)), step))      # square windows along the wall, so the windows stay big enough
        for x0 in xs:
            c = im.crop((x0, 0, x0 + W, W)).resize((960, 960), Image.BILINEAR); t = torch.from_numpy(np.asarray(c).copy()).to(dev).permute(2, 0, 1)[None].half() / 255; t = (t - torch.tensor([.481, .458, .408], device=dev).half().view(1, 3, 1, 1)) / torch.tensor([.269, .261, .276], device=dev).half().view(1, 3, 1, 1)
            with torch.no_grad(): o = O(input_ids=tq.input_ids, attention_mask=tq.attention_mask, pixel_values=t)
            p = o.logits[0].float().sigmoid(); v, l = p.max(-1); k = v > .16; b = o.pred_boxes[0][k].float().cpu().numpy() * W
            for (cx, cy, bw, bh), sc, lb in zip(b, v[k].cpu().numpy(), l[k].cpu().numpy()): B.append([round(float(cx - bw / 2 + x0), 1), round(float(cy - bh / 2), 1), round(float(bw), 1), round(float(bh), 1), round(float(sc), 3), int(lb)])
        json.dump(B, open(f + '_o.json', 'w'))
    if n % 200 == 199: print(n + 1, '/', len(R), round(time.time() - t0), 's', flush=True)
print('done', len(R), round(time.time() - t0), 's')
