import * as THREE from 'three';

// CC0 textures from Poly Haven (public/tex). Colour maps are sRGB, normal maps linear.
const loader = new THREE.TextureLoader();
let maxAniso = 4;
export function setAnisotropy(n) { maxAniso = Math.min(8, n); }

const cache = new Map();
export function tex(name, kind = 'diff') {
  const key = name + kind;
  if (cache.has(key)) return cache.get(key);
  const file = kind === 'diff' ? `${name}_diff_1k.jpg` : `${name}_nor_gl_1k.jpg`;
  const t = loader.load(`tex/${file}`);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = maxAniso;
  if (kind === 'diff') t.colorSpace = THREE.SRGBColorSpace;
  cache.set(key, t);
  return t;
}

export function waitForTextures() {
  return Promise.all([...cache.values()].map((t) => (t.image ? Promise.resolve() : new Promise((r) => {
    const check = () => (t.image ? r() : setTimeout(check, 50));
    check();
  }))));
}
