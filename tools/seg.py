# Labels every panorama (sky, building, road, person ...) with Mask2Former trained on Cityscapes. Runs in the PyTorch container on the server's GPU.
#   python seg.py   reads /w/raw/pano/sd/*.jpg, writes /w/raw/pano/seg/<id>.png (1024 x 512 equirectangular class ids, 255 = below the view)
import glob, os, math, sys, time
import numpy as np, torch
import torch.nn.functional as F
from PIL import Image
from transformers import AutoImageProcessor, Mask2FormerForUniversalSegmentation
NAME = 'facebook/mask2former-swin-small-cityscapes-semantic'; D = '/w/raw/pano'; N = 704; FOV = 100; PITCH = 12; W, H = 1024, 512
dev = 'cuda'; m = Mask2FormerForUniversalSegmentation.from_pretrained(NAME).to(dev).eval(); print(m.config.id2label)
f = N / 2 / math.tan(math.radians(FOV / 2)); y, x = torch.meshgrid(torch.arange(N) + .5 - N / 2, torch.arange(N) + .5 - N / 2, indexing='ij'); ray = torch.stack([x, -y, torch.full_like(x, f)], -1); ray /= ray.norm(dim=-1, keepdim=True); p = math.radians(PITCH)
ray = torch.stack([ray[..., 0], ray[..., 1] * math.cos(p) + ray[..., 2] * math.sin(p), ray[..., 2] * math.cos(p) - ray[..., 1] * math.sin(p)], -1)
grids = []
for k in range(4): a = math.radians(90 * k); X = ray[..., 0] * math.cos(a) + ray[..., 2] * math.sin(a); Z = ray[..., 2] * math.cos(a) - ray[..., 0] * math.sin(a); grids.append(torch.stack([torch.atan2(X, Z) / math.pi, -torch.asin(ray[..., 1].clamp(-1, 1)) / (math.pi / 2)], -1))
grids = torch.stack(grids).to(dev)
# equirectangular -> view lookup
lon = (torch.arange(W) + .5) / W * 2 * math.pi - math.pi; lat = math.pi / 2 - (torch.arange(H) + .5) / H * math.pi; la, lo = torch.meshgrid(lat, lon, indexing='ij'); d = torch.stack([la.cos() * lo.sin(), la.sin(), la.cos() * lo.cos()], -1); view = torch.round(lo / (math.pi / 2)).long() % 4; a = view * math.pi / 2; X = d[..., 0] * a.cos() - d[..., 2] * a.sin(); Z = d[..., 2] * a.cos() + d[..., 0] * a.sin(); Y = d[..., 1]; Y2 = Y * math.cos(p) - Z * math.sin(p); Z2 = Z * math.cos(p) + Y * math.sin(p); u = X / Z2 * f / (N / 2); v = -Y2 / Z2 * f / (N / 2); ok = (Z2 > 0) & (u.abs() < 1) & (v.abs() < 1); back = torch.stack([u, v], -1).to(dev); view = view.to(dev); ok = ok.to(dev)
mean, std = torch.tensor([.485, .456, .406], device=dev).view(3, 1, 1), torch.tensor([.229, .224, .225], device=dev).view(3, 1, 1); import json; fs = [f'{D}/sd/{i}.jpg' for i in json.load(open('/w/build/ids_sd.json')) if os.path.exists(f'{D}/sd/{i}.jpg')]; t0 = time.time(); n = 0
for i, fn in enumerate(fs):
    o = f'{D}/seg/{os.path.basename(fn)[:-4]}.png'
    if os.path.exists(o): continue
    im = torch.from_numpy(np.asarray(Image.open(fn).convert('RGB'))).to(dev).permute(2, 0, 1).float()[None] / 255; vw = F.grid_sample(im.expand(4, -1, -1, -1), grids, align_corners=False, padding_mode='border'); out = []
    with torch.no_grad(), torch.autocast('cuda', torch.float16):
        for b in range(0, 4, 2): r = m(pixel_values=(vw[b:b + 2] - mean) / std); s = torch.einsum('bqc,bqhw->bchw', r.class_queries_logits.float().softmax(-1)[..., :-1], r.masks_queries_logits.float().sigmoid()); out.append(s)
    s = torch.cat(out).float(); e = torch.zeros(s.shape[1], H, W, device=dev)
    for k in range(4): e += F.grid_sample(s[k:k + 1], back[None], align_corners=False)[0] * (view == k)
    l = e.argmax(0).to(torch.uint8); l[~ok] = 255; Image.fromarray(l.cpu().numpy()).save(o); n += 1
    if n % 100 == 0: print(n, round((time.time() - t0) / n, 2), 's each', flush=True)
print('done', n)
