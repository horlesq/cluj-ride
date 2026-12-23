# Labels the Mapillary photos (sky, building, road, tree, car ...) with Mask2Former trained on Cityscapes, on the server's GPU.
#   docker run ... pytorch image: python /w/tools/mly_seg.py     reads /w/raw/mly/img/*.jpg, writes /w/raw/mly/seg/<id>.png (long side 1024; panoramas 1536 x 768, 255 = below the view)
import json, math, os, time
import numpy as np, torch, torch.nn.functional as F
from PIL import Image
from transformers import Mask2FormerForUniversalSegmentation
D = '/w/raw/mly'; os.makedirs(f'{D}/seg', exist_ok=True); dev = 'cuda'; m = Mask2FormerForUniversalSegmentation.from_pretrained('facebook/mask2former-swin-small-cityscapes-semantic').to(dev).eval()
mean, std = torch.tensor([.485, .456, .406], device=dev).view(3, 1, 1), torch.tensor([.229, .224, .225], device=dev).view(3, 1, 1); C = json.load(open(f'{D}/cams.json')); ids = [i for i in json.load(open(f'{D}/fetch.json')) if os.path.exists(f'{D}/img/{i}.jpg') and not os.path.exists(f'{D}/seg/{i}.png')][:int(os.environ.get('LIMIT', 99999))]


def run(x):
    with torch.no_grad(), torch.autocast('cuda', torch.float16): r = m(pixel_values=(x - mean) / std)
    return torch.einsum('bqc,bqhw->bchw', r.class_queries_logits.float().softmax(-1)[..., :-1], r.masks_queries_logits.float().sigmoid())


N, FOV, PITCH, W, H = 704, 100, 12, 1536, 768; f = N / 2 / math.tan(math.radians(FOV / 2)); p = math.radians(PITCH); y, x = torch.meshgrid(torch.arange(N) + .5 - N / 2, torch.arange(N) + .5 - N / 2, indexing='ij'); ray = torch.stack([x, -y, torch.full_like(x, f)], -1); ray /= ray.norm(dim=-1, keepdim=True); ray = torch.stack([ray[..., 0], ray[..., 1] * math.cos(p) + ray[..., 2] * math.sin(p), ray[..., 2] * math.cos(p) - ray[..., 1] * math.sin(p)], -1); G = []
for k in range(4): a = math.radians(90 * k); X = ray[..., 0] * math.cos(a) + ray[..., 2] * math.sin(a); Z = ray[..., 2] * math.cos(a) - ray[..., 0] * math.sin(a); G.append(torch.stack([torch.atan2(X, Z) / math.pi, -torch.asin(ray[..., 1].clamp(-1, 1)) / (math.pi / 2)], -1))
G = torch.stack(G).to(dev); lon = (torch.arange(W) + .5) / W * 2 * math.pi - math.pi; lat = math.pi / 2 - (torch.arange(H) + .5) / H * math.pi; la, lo = torch.meshgrid(lat, lon, indexing='ij'); d = torch.stack([la.cos() * lo.sin(), la.sin(), la.cos() * lo.cos()], -1); view = torch.round(lo / (math.pi / 2)).long() % 4; a = view * math.pi / 2; X = d[..., 0] * a.cos() - d[..., 2] * a.sin(); Z = d[..., 2] * a.cos() + d[..., 0] * a.sin(); Y2 = d[..., 1] * math.cos(p) - Z * math.sin(p); Z2 = Z * math.cos(p) + d[..., 1] * math.sin(p); u = X / Z2 * f / (N / 2); v = -Y2 / Z2 * f / (N / 2); ok = ((Z2 > 0) & (u.abs() < 1) & (v.abs() < 1)).to(dev); back = torch.stack([u, v], -1).to(dev); view = view.to(dev); t0 = time.time(); n = 0; print('to do', len(ids), flush=True)
for i in ids:
    try: im = Image.open(f'{D}/img/{i}.jpg').convert('RGB')
    except Exception: continue
    if C[i]['cam']['projection_type'] in ('spherical', 'equirectangular'):
        t = torch.from_numpy(np.array(im)).to(dev).permute(2, 0, 1).float()[None] / 255; vw = F.grid_sample(t.expand(4, -1, -1, -1), G, align_corners=False, padding_mode='border'); s = torch.cat([run(vw[b:b + 2]) for b in (0, 2)]); e = torch.zeros(s.shape[1], H, W, device=dev)
        for k in range(4): e += F.grid_sample(s[k:k + 1], back[None], align_corners=False)[0] * (view == k)
        l = e.argmax(0).to(torch.uint8); l[~ok] = 255
    else:
        k = 1024 / max(im.size); w, h = (round(q * k / 32) * 32 for q in im.size); t = torch.from_numpy(np.array(im.resize((w, h), Image.BILINEAR))).to(dev).permute(2, 0, 1).float()[None] / 255; l = F.interpolate(run(t), (h, w), mode='bilinear')[0].argmax(0).to(torch.uint8)
    Image.fromarray(l.cpu().numpy()).save(f'{D}/seg/{i}.png'); n += 1
    if n % 100 == 0: print(n, round((time.time() - t0) / n, 2), 's each', flush=True)
print('done', n)
