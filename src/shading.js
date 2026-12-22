import * as THREE from 'three';

// Every lit material goes through city(): it adds the baked light map to three's standard shading.
// The map (public/data/light.webp, tools/city.py) stores for each spot: R = height up to which it is in the sun's shade,
// G = how much sky it sees, B = ground height. Near the player real shadow maps take over from R.
export const U = {
  uLight: { value: null }, uLB: { value: new THREE.Vector4() }, uLY: { value: 0 }, uSunC: { value: new THREE.Vector3() }, uSR: { value: 70 }, uSunD: { value: new THREE.Vector3(0, 1, 0) }, uTime: { value: 0 },
};

export function setupLight(city) {
  const im = city.light, t = new THREE.DataTexture(new Uint8Array(im.data.buffer), im.width, im.height, THREE.RGBAFormat);
  t.minFilter = t.magFilter = THREE.LinearFilter; t.needsUpdate = true; U.uLight.value = t;
  const [x0, z0] = city.bounds; U.uLB.value.set(x0, z0, 1 / (im.width * 1.5), 1 / (im.height * 1.5)); U.uLY.value = city.terrain.min;
  const a = THREE.MathUtils.degToRad(city.sun[0]), e = THREE.MathUtils.degToRad(city.sun[1]); U.uSunD.value.set(Math.sin(a) * Math.cos(e), Math.sin(e), -Math.cos(a) * Math.cos(e)).normalize();
}

export const NOISE = `
float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float h11(float p) { p = fract(p * .1031); p *= p + 33.33; p *= p + p; return fract(p); }
float vnoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }`;

const SHADOW = 'directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap[ i ], directionalLightShadow.shadowMapSize, directionalLightShadow.shadowIntensity, directionalLightShadow.shadowBias, directionalLightShadow.shadowRadius, vDirectionalShadowCoord[ i ] ) : 1.0;';
let LIGHTS = THREE.ShaderChunk.lights_fragment_begin;
if (!LIGHTS.includes(SHADOW)) console.error('three.js changed its light shader: update src/shading.js');
LIGHTS = LIGHTS.replace(SHADOW, `{ float rt = ( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap[ i ], directionalLightShadow.shadowMapSize, directionalLightShadow.shadowIntensity, directionalLightShadow.shadowBias, directionalLightShadow.shadowRadius, vDirectionalShadowCoord[ i ] ) : cSun; cSun = mix( rt, cSun, cFar ); }`);
{ // the static term applies to the sun itself, with or without a shadow map
  const i = LIGHTS.indexOf('#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )'), j = LIGHTS.indexOf('RE_Direct(', i);
  LIGHTS = `${LIGHTS.slice(0, j)}directLight.color *= cSun; ${LIGHTS.slice(j)}`;
}

/** opts: vertexHead, vertex (after begin_vertex), head, map, rough, metal, normal, emissive, after: GLSL pieces; uniforms; key: cache name */
export function city(mat, o = {}) {
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, U, o.uniforms);
    let v = sh.vertexShader, f = sh.fragmentShader; const rep = (s, a, b) => { if (!s.includes(a)) console.warn('shader piece missing', a, o.key); return s.replace(a, b); };
    v = rep(v, '#include <common>', `#include <common>\nvarying vec3 vCW; uniform float uTime;\n${o.vertexHead || ''}`);
    if (o.beginNormal) v = rep(v, '#include <beginnormal_vertex>', o.beginNormal);
    if (o.begin) v = rep(v, '#include <begin_vertex>', o.begin); if (o.vertex) v = rep(v, '#include <begin_vertex>', `#include <begin_vertex>\n${o.vertex}`);
    v = rep(v, '#include <fog_vertex>', `#include <fog_vertex>\n{ vec4 cw = vec4( transformed, 1.0 );\n#ifdef USE_INSTANCING\ncw = instanceMatrix * cw;\n#endif\nvCW = ( modelMatrix * cw ).xyz; }`);
    f = rep(f, '#include <common>', `#include <common>\nvarying vec3 vCW; uniform sampler2D uLight; uniform vec4 uLB; uniform float uLY, uSR, uTime; uniform vec3 uSunC, uSunD;\n${NOISE}\n${o.head || ''}`);
    if (o.map) f = rep(f, '#include <map_fragment>', o.map);
    if (o.color) f = rep(f, '#include <color_fragment>', o.color);
    if (o.rough) f = rep(f, '#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>\n${o.rough}`);
    if (o.metal) f = rep(f, '#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>\n${o.metal}`);
    if (o.normal) f = rep(f, '#include <normal_fragment_maps>', `#include <normal_fragment_maps>\n${o.normal}`);
    if (o.emissive) f = rep(f, '#include <emissivemap_fragment>', o.emissive);
    f = rep(f, '#include <lights_fragment_begin>', `
vec3 cN = inverseTransformDirection( normal, viewMatrix );
vec3 cL = texture2D( uLight, ( vCW.xz + cN.xz * ${o.push || '1.1'} - uLB.xy ) * uLB.zw ).rgb;
float cSun = smoothstep( -.5, .6, vCW.y + .35 - uLY - cL.r * 127.5 ), cFar = smoothstep( uSR * .78, uSR, distance( vCW.xz, uSunC.xz ) );
float cAO = mix( cL.g, 1., smoothstep( 0., 15., vCW.y - uLY - cL.b * 127.5 ) ); cAO = cAO * .82 + .18;
${LIGHTS}`);
    f = rep(f, '#include <aomap_fragment>', `reflectedLight.indirectDiffuse *= cAO; reflectedLight.indirectSpecular *= mix( .3, 1., cAO );\n${o.after || ''}`);
    f = rep(f, '#include <fog_fragment>', `#ifdef USE_FOG
{ float d = vFogDepth, k = 1. - exp( - d * d * 5.2e-7 - d * 2.4e-4 ); vec3 dir = normalize( vCW - cameraPosition ); float s = pow( max( dot( dir, uSunD ), 0. ), 5. );
gl_FragColor.rgb = mix( gl_FragColor.rgb, mix( fogColor, vec3( 1., .87, .69 ), s * .65 ), k ); }
#endif`);
    sh.vertexShader = v; sh.fragmentShader = f;
  };
  mat.customProgramCacheKey = () => `city:${o.key || ''}`;
  return mat;
}

/** Layers of equal square images stacked in one strip -> array texture. scale: 1, 2 or 4 (smaller for weak GPUs). */
export function arrayTexture(im, { srgb = false, scale = 1, aniso = 8 } = {}) {
  if (Array.isArray(im)) { // single pages instead of a strip
    const w = im[0].width, k = w / scale, data = new Uint8Array(k * k * 4 * im.length); im.forEach((p, i) => { let d = p.data; if (scale > 1) { const a = document.createElement('canvas'); a.width = a.height = w; a.getContext('2d').putImageData(p, 0, 0); const b = document.createElement('canvas'); b.width = b.height = k; const g = b.getContext('2d', { willReadFrequently: true }); g.imageSmoothingQuality = 'high'; g.drawImage(a, 0, 0, k, k); d = g.getImageData(0, 0, k, k).data; } data.set(d, i * k * k * 4); });
    return finish(new THREE.DataArrayTexture(data, k, k, im.length), srgb, aniso);
  }
  const n = im.width / scale, layers = im.height / im.width; let data = new Uint8Array(im.data.buffer);
  if (scale > 1) {
    const cv = document.createElement('canvas'); cv.width = im.width; cv.height = im.height; cv.getContext('2d').putImageData(im, 0, 0);
    const c2 = document.createElement('canvas'); c2.width = n; c2.height = n * layers; const g = c2.getContext('2d', { willReadFrequently: true }); g.imageSmoothingQuality = 'high'; g.drawImage(cv, 0, 0, n, n * layers); data = new Uint8Array(g.getImageData(0, 0, n, n * layers).data.buffer);
  }
  return finish(new THREE.DataArrayTexture(data, n, n, layers), srgb, aniso);
}
function finish(t, srgb, aniso) {
  t.format = THREE.RGBAFormat; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = aniso; if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.needsUpdate = true;
  t.onUpdate = () => { t.image.data = null; t.onUpdate = null; }; // free the CPU copy
  return t;
}
