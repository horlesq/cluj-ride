import * as THREE from 'three';

// Every lit material goes through city(): it adds the baked light map to three's standard shading.
// The map (part of every tile, tools/city.py) stores for each spot: R = height up to which it is in the sun's shade,
// G = how much sky it sees, B = ground height, in metres above uLY, A = light of the street lamps on the ground (evening). Near the player real shadow maps take over from R.
// Its texture repeats: it holds the loaded tiles around the player (src/tiles.js). Things further away use { far: true } and are simply in the sun.
export const U = {
  uLight: { value: null }, uSplat: { value: null }, uLB: { value: new THREE.Vector4() }, uLY: { value: 0 }, uSunC: { value: new THREE.Vector3() }, uSR: { value: 70 }, uSunD: { value: new THREE.Vector3(0, 1, 0) }, uTime: { value: 0 }, uHead: { value: Array.from({ length: globalThis.matchMedia?.('(pointer: coarse)').matches ? 2 : 7 }, () => new THREE.Vector4(0, -999, 0, 0)) },
};
const HEADS = globalThis.matchMedia?.('(pointer: coarse)').matches ? 2 : 7; // headlights that light the ground
export const NIGHT = (() => { try { return (new URLSearchParams(location.search).get('t') || localStorage.getItem('cr-time')) === 'evening'; } catch { return false; } })(); // chosen in the menu, fixed for the visit

export function setupLight(city) { const a = THREE.MathUtils.degToRad(city.sun[0]), e = THREE.MathUtils.degToRad(city.sun[1]); U.uLY.value = city.base; U.uSunD.value.set(Math.sin(a) * Math.cos(e), Math.sin(e), -Math.cos(a) * Math.cos(e)).normalize(); }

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
    f = rep(f, '#include <common>', `#include <common>\nvarying vec3 vCW; uniform sampler2D uLight; uniform vec4 uLB; uniform float uLY, uSR, uTime; uniform vec3 uSunC, uSunD; uniform vec4 uHead[ ${HEADS} ];\n${NOISE}\n${o.head || ''}`);
    if (o.map) f = rep(f, '#include <map_fragment>', o.map);
    if (o.color) f = rep(f, '#include <color_fragment>', o.color);
    if (o.rough) f = rep(f, '#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>\n${o.rough}`);
    if (o.metal) f = rep(f, '#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>\n${o.metal}`);
    if (o.normal) f = rep(f, '#include <normal_fragment_maps>', `#include <normal_fragment_maps>\n${o.normal}`);
    if (o.emissive) f = rep(f, '#include <emissivemap_fragment>', o.emissive);
    f = rep(f, '#include <lights_fragment_begin>', `
vec3 cN = inverseTransformDirection( normal, viewMatrix );
${o.far ? 'float cSun = 1., cFar = 1., cAO = 1.; vec4 cL = vec4( 0. );' : `vec4 cL = texture2D( uLight, ( vCW.xz + cN.xz * ${o.push || '1.1'} - uLB.xy ) * uLB.zw );
float cSun = smoothstep( -.5, .6, vCW.y + .35 - uLY - cL.r ), cFar = smoothstep( uSR * .78, uSR, distance( vCW.xz, uSunC.xz ) );
float cAO = mix( cL.g, 1., smoothstep( 0., 15., vCW.y - uLY - cL.b ) ); cAO = cAO * .82 + .18;`}
${LIGHTS}`);
    f = rep(f, '#include <aomap_fragment>', `reflectedLight.indirectDiffuse *= cAO; reflectedLight.indirectSpecular *= mix( .3, 1., cAO );\n${o.after || ''}${NIGHT && !o.far ? `
{ float lh = vCW.y - uLY - cL.b; vec3 lit = vec3( 1., .68, .36 ) * cL.a * 2.6 * smoothstep( 8.6, 4.2, lh ) * mix( .42, 1., clamp( cN.y * .5 + .5, 0., 1. ) );
for ( int i = 0; i < ${HEADS}; i ++ ) { vec4 h = uHead[ i ]; if ( h.y < -900. ) continue; vec3 d = vCW - h.xyz; vec2 a = vec2( sin( h.w ), cos( h.w ) ); float f = dot( d.xz, a ), s = dot( d.xz, vec2( a.y, - a.x ) ); if ( f < .1 || f > 34. ) continue; float w = .45 + f * .22; lit += vec3( 1., .93, .8 ) * 2.2 * smoothstep( .1, 1.6, f ) * exp( - f * .095 ) * exp( - s * s / ( w * w ) ) * exp( - max( 0., d.y - .1 ) * .8 ) * ( .35 + .65 * max( 0., - dot( cN, normalize( d ) ) ) ); }
reflectedLight.indirectDiffuse += lit * diffuseColor.rgb; }` : ''}`);
    f = rep(f, '#include <fog_fragment>', `#ifdef USE_FOG
{ float d = vFogDepth, k = .93 * ( 1. - exp( - d * d * 2.2e-8 - d * 1.05e-4 ) ); vec3 dir = normalize( vCW - cameraPosition ); float s = pow( max( dot( dir, uSunD ), 0. ), 5. );
gl_FragColor.rgb = mix( gl_FragColor.rgb, mix( fogColor, vec3( 1., .87, .69 ), s * .65 ), k ); }
#endif`);
    sh.vertexShader = v; sh.fragmentShader = f;
  };
  mat.customProgramCacheKey = () => `city:${o.key || ''}`;
  return mat;
}

/** Layers of equal square images stacked in one strip -> array texture. */
export const arrayTexture = (im, { srgb = false, aniso = 8 } = {}) => finish(new THREE.DataArrayTexture(im.data, im.width, im.width, im.height / im.width), srgb, aniso);
/** The same with one channel: depth of the facade pictures. */
export function heightTexture(im) { const n = im.width * im.height, d = new Uint8Array(n); for (let i = 0; i < n; i++) d[i] = im.data[i * 4]; const t = finish(new THREE.DataArrayTexture(d, im.width, im.width, im.height / im.width), false, 1); t.format = THREE.RedFormat; t.unpackAlignment = 1; t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping; return t; }
function finish(t, srgb, aniso) {
  t.format = THREE.RGBAFormat; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = aniso; if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.needsUpdate = true;
  t.onUpdate = () => { t.image.data = null; t.onUpdate = null; }; // free the CPU copy
  return t;
}
