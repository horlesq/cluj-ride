import * as THREE from 'three';
import { city as lit, NIGHT } from './shading.js';

// Shaders of walls and roofs. Windows, gates and shopfronts are baked Blender models (tools/blender/facades.py)
// placed bay by bay in the wall shader, with relief and depth.
export function roofMaterial(tex) {
  return lit(new THREE.MeshStandardMaterial({ roughness: .85, shadowSide: THREE.DoubleSide }), { key: 'roof', uniforms: { tAlb: { value: tex.surfAlb }, tNor: { value: tex.surfNor } }, vertexHead: 'attribute vec4 rcl; flat varying float vL; varying vec3 vRN, vRC;', vertex: 'vL = rcl.w; vRC = rcl.rgb / 255.; vRN = normal;', head: 'precision highp sampler2DArray; uniform sampler2DArray tAlb, tNor; flat varying float vL; varying vec3 vRN, vRC; vec3 rT, rB, rN;', map: `
vec3 n0 = normalize( vRN ); rT = n0.y > .995 ? vec3( 1, 0, 0 ) : normalize( vec3( n0.z, 0., - n0.x ) ); rB = cross( n0, rT );
vec2 p = vec2( dot( vCW, rT ), dot( vCW, rB ) ); vec3 a = texture( tAlb, vec3( p.x / 2.6, - p.y / 2.6, vL ) ).rgb; rN = texture( tNor, vec3( p.x / 2.6, - p.y / 2.6, vL ) ).rgb - .5;
float big = vnoise( vCW.xz / 6. ) * .6 + vnoise( vCW.xz / 1.7 ) * .4; diffuseColor.rgb *= vL < 5. ? a / .4 * .8 : a / vec3( .2, .075, .045 ) * vec3( .62, .62, .6 ); if ( vL > 9.5 && vL < 10.5 ) diffuseColor.rgb = a; diffuseColor.rgb *= mix( .62, 1.16, big );`, color: 'if ( ! ( vL > 9.5 && vL < 10.5 ) ) diffuseColor.rgb *= vRC; float rl = dot( diffuseColor.rgb, vec3( .3, .59, .11 ) ); diffuseColor.rgb = mix( vec3( rl ) * vec3( 1.06, 1., .94 ), diffuseColor.rgb, vL < 5. ? 1. : .62 ) * 1.05;', normal: 'normal = normalize( normal + ( viewMatrix * vec4( ( rT * rN.x + rB * rN.y ) * 1.3 * exp( - vFogDepth * .015 ), 0. ) ).xyz );' });
}

export function wallMaterial(tex, q) {
  return lit(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .92, shadowSide: THREE.DoubleSide }), {
    key: `wall${q.parallax ? 'P' : ''}`, uniforms: { fAlb: { value: tex.facAlb }, fNor: { value: tex.facNor }, fMsk: { value: tex.facMsk }, fHgt: { value: tex.facH || null }, tAlb: { value: tex.surfAlb } },
    vertexHead: 'attribute vec2 fuv; attribute vec4 aA, aG, aU; varying vec2 vF; varying vec3 vWN; flat varying vec4 vA, vG, vU2;', vertex: 'vF = fuv * .01; vA = aA * vec4( .001, 1., .001, .001 ); vG = aG; vU2 = aU; vWN = normal;',
    head: `precision highp sampler2DArray; uniform sampler2DArray fAlb, fNor, fMsk, ${q.parallax ? 'fHgt, ' : ''}tAlb; varying vec2 vF; varying vec3 vWN; flat varying vec4 vA, vG, vU2; vec3 wN; float wR, wG, wO, wE = 0.;
float layerAt( float fl, float b, float nb, float sd ) {
  float r = h11( b * 3.71 + sd * 17.3 ), c = floor( ( nb - .5 ) * .5 );
  if ( fl < .5 ) return b == floor( nb * h11( sd * 5.1 ) ) ? vG.w : r < .5 ? vG.x : r < .8 ? vG.y : vG.z;
  if ( vU2.z > 1.5 ) { float s4 = floor( sd ) * 9.1, a = h11( mod( b, 4. ) * 2.3 + s4 ), sh = ( vU2.z - 2. ) * .01, rk = .5; for ( int j = 0; j < 4; j ++ ) if ( h11( float( j ) * 2.3 + s4 ) < a ) rk += 1.; return rk < sh * 4. + ( sh > .06 ? .3 : 0. ) ? vU2.y : h11( b + fl * 7.7 + sd ) < .22 ? vU2.w : vU2.x; }
  if ( vU2.z > .5 ) return fl < 1.5 && ( b == c || ( nb > 6.5 && ( b == 1. || b == nb - 2. ) ) ) ? vU2.w : fl > 1.5 ? vU2.y : vU2.x;
  return vU2.x; }`,
    map: `
vec3 Nw = normalize( vWN ), Rw = vec3( Nw.z, 0., - Nw.x ); vec4 msk = vec4( 1., .46, .5, 0. ); vec3 tile = vec3( .9 ), tn = vec3( .5, .5, 1. ); wN = vec3( 0. ); wG = 0.; wO = 1.;
float nb = floor( vA.y / 64. ), lv = vA.y - nb * 64., fh = vA.x, bay = abs( vA.w ), lay = 255.; bool plain = vA.w < 0.; vec2 P = vF; float flr = 0., bi = 0., gh = P.y < 0. && ! plain ? vCW.y - uLY - texture2D( uLight, ( vCW.xz + Nw.xz * 1.5 - uLB.xy ) * uLB.zw ).b : P.y; // gh: metres above the street, also where the ground falls away below the ground floor
if ( nb > .5 ) { vec2 dx = dFdx( P ), dy = dFdy( P );
  vec2 u = vec2( P.x / bay, P.y / fh );
  bi = floor( u.x ); flr = floor( u.y );
  bool inBay = u.x > 0. && bi < nb; if ( inBay && flr < lv ) lay = u.y > 0. ? layerAt( flr, bi, nb, vA.z ) : vU2.x;
  if ( inBay && u.y < 0. ) { // on a slope: more floors below the ground floor, as far as they fit above the ground
    vec2 gw = vCW.xz + Rw.xz * ( bi + .5 - u.x ) * bay + Nw.xz * 1.5; float lift = vCW.y - P.y - uLY - texture2D( uLight, ( gw - uLB.xy ) * uLB.zw ).b;
    if ( - flr * fh > lift + .35 || fh > 5. || ( lay > 6.5 && lay < 11.5 ) || lay == 14. || lay == 17. || lay == 18. || lay == 19. || lay == 21. || lay == 24. || lay > 26.5 ) lay = 255.; else if ( lay < 5.5 ) lay = 6.; }
  { if ( lay < 200. ) {
    vec2 s = vec2( 1. / bay, 1. / fh ), gx = dx * s, gy = dy * s, f = fract( u ); gx.y = - gx.y; gy.y = - gy.y;
    ${q.parallax ? `float dist = length( vViewPosition ); if ( dist < 34. ) { float hl = min( dist * .04, 1.4 ); vec3 V = normalize( cameraPosition - vCW ); vec2 dir = - vec2( dot( V, Rw ), V.y ) / max( dot( V, Nw ), .3 ) * s; float h0 = 0., d0 = 0., t = 0.; for ( int i = 0; i < 9; i ++ ) { t = float( i ) * .055 - .06; float d = .5 - textureLod( fHgt, vec3( clamp( f.x + dir.x * t, .003, .997 ), 1. - clamp( f.y + dir.y * t, .003, .997 ), lay ), hl ).r; if ( d <= t ) { float lo = h0, hi = t; for ( int j = 0; j < 5; j ++ ) { float m = ( lo + hi ) * .5, e = .5 - textureLod( fHgt, vec3( clamp( f.x + dir.x * m, .003, .997 ), 1. - clamp( f.y + dir.y * m, .003, .997 ), lay ), hl ).r; if ( e <= m ) hi = m; else lo = m; } t = hi; break; } h0 = t; d0 = d; } f = clamp( f + dir * t * smoothstep( 34., 22., dist ), .003, .997 ); }` : ''}
    vec3 uv = vec3( f.x, 1. - f.y, lay ); tile = textureGrad( fAlb, uv, gx, gy ).rgb; tn = textureGrad( fNor, uv, gx, gy ).rgb; msk = textureGrad( fMsk, uv, gx, gy ); } } }
vec2 W0 = vec2( dot( vCW, Rw ), vCW.y ); vec3 pl = texture( tAlb, vec3( W0 / 3.1, 12. ) ).rgb / .62; float dirt = vnoise( vec2( W0.x * .7, W0.y * .22 ) ) * .6 + vnoise( W0 * .33 ) * .4;
float age = vColor.a; pl = mix( vec3( 1. ), pl, .22 + .5 * age ); vec3 tint = vColor.rgb * pl * mix( 1. - .1 * age, 1.02 + .04 * age, dirt ); if ( ! plain ) { tint *= mix( .8, 1., smoothstep( -.3, 1.4, gh + dirt * .8 ) ); if ( P.y < 0. && gh < .7 && lay > 200. ) { tint = vec3( .33, .31, .28 ) * pl; msk.r = 1.; } }
wG = smoothstep( .62, .9, msk.g ); wO = tn.b; diffuseColor.rgb = plain ? tint : tile * mix( vec3( 1. ), tint, msk.r ) * mix( .45, 1., wO );
if ( wG > 0. ) { float r = h11( bi * 1.3 + flr * 7.1 + vA.z * 3. ); bool shop = ( lay > 7.5 && lay < 10.5 ) || lay == 24.; wE = shop ? wG * smoothstep( .15, .5, r ) * .62 : 0.; if ( shop ) { float q = h11( floor( bi * .34 ) * 5.3 + vA.z * 11. ); vec3 c = diffuseColor.rgb; float g = dot( c, vec3( .3, .5, .2 ) ); c = q < .18 ? mix( vec3( g ), c.grb, .55 ) : q < .38 ? mix( vec3( g ), c, .22 ) * vec3( 1.15, 1.1, 1. ) : q < .55 ? mix( vec3( .46, .43, .38 ), c, .45 ) : q < .7 ? vec3( g ) * vec3( .55, .62, .75 ) + .02 : q < .85 ? mix( vec3( .5, .42, .3 ), c, .35 ) : c; diffuseColor.rgb = mix( diffuseColor.rgb, c, wG ); } diffuseColor.rgb *= mix( 1., shop ? .5 : mix( .1, .42, r * r ), wG ); }
wN = Rw * ( tn.x - .5 ) * 2. + vec3( 0., ( tn.y - .5 ) * 2., 0. ); float dv = length( vViewPosition ); wN *= mix( 1., .25, smoothstep( 25., 110., dv ) ); wR = mix( clamp( msk.g * 2., .3, 1. ), mix( .07, .3, smoothstep( 20., 120., dv ) ), wG );`,
    color: ' ', rough: 'roughnessFactor = plain ? .85 : wR;', metal: 'metalnessFactor = wG * .12;', emissive: NIGHT ? 'if ( wG > 0. ) { bool sh = ( lay > 7.5 && lay < 10.5 ) || lay == 24.; float q = h11( bi * 7.31 + flr * 3.17 + floor( vA.z * 9. ) * 1.7 ); float on = sh ? 1. : step( q, .46 ); vec3 tone = mix( vec3( 1., .62, .3 ), vec3( .85, .9, 1. ), step( .4, q ) * ( sh ? 0. : 1. ) ); totalEmissiveRadiance += on * wG * ( sh ? diffuseColor.rgb * 3.2 * vec3( 1., .8, .55 ) : ( diffuseColor.rgb * 3. + .1 ) * tone * ( .5 + q * 1.4 ) ); }' : 'totalEmissiveRadiance += diffuseColor.rgb * vec3( 1., .82, .58 ) * wE;', normal: 'normal = normalize( normal * ( 1. - .85 * min( 1., dot( wN, wN ) ) ) + ( viewMatrix * vec4( wN, 0. ) ).xyz * ( 1. - wG ) );', after: 'reflectedLight.indirectDiffuse *= mix( .5, 1., wO ); reflectedLight.indirectSpecular *= 1. + wG * 1.3;', push: '1.5',
  });
}

const TEX = `precision highp sampler2DArray; uniform sampler2DArray tAlb, tNor;
vec3 gN; float gR;
void surf( vec2 p, float l, float scale, float k, inout vec3 a, inout vec3 n, inout float r ) { vec2 q = p / scale; a = texture( tAlb, vec3( q, l ) ).rgb; vec3 t = texture( tNor, vec3( q, l ) ).rgb; n = vec3( ( t.x - .5 ) * k, 0., ( .5 - t.y ) * k ); r = t.z; }`;

function terrain(tex) {
  return lit(new THREE.MeshStandardMaterial({ roughness: 1, polygonOffset: true, polygonOffsetFactor: 2, polygonOffsetUnits: 6 }), { key: 'terrain', uniforms: { tAlb: { value: tex.surfAlb }, tNor: { value: tex.surfNor } }, head: `${TEX}\nuniform sampler2D uSplat;`, map: `
vec3 sp = texture2D( uSplat, ( vCW.xz - uLB.xy ) * uLB.zw ).rgb; vec2 p = vCW.xz; float big = vnoise( p / 19. ) * .6 + vnoise( p / 5.3 ) * .4;
vec3 a1, a2, a3, n1, n2, n3; float r1, r2, r3; surf( p, 6., 2.2, .9, a1, n1, r1 ); surf( p.yx, 7., 3.7, 1.4, a2, n2, r2 ); surf( p, 8., 2.9, .8, a3, n3, r3 );
a1 *= mix( vec3( .78, .82, .7 ), vec3( 1.18, 1.1, .92 ), big ); if ( sp.b > .5 ) a1 *= .86 + .2 * step( .5, fract( p.x / 9. ) );
float lawn = clamp( sp.r * 1.15 - smoothstep( .45, .95, big ) * ( 1. - sp.r * .8 ) * .8, 0., 1. ), path = smoothstep( .35, .65, sp.g + ( vnoise( p * 1.7 ) - .5 ) * .35 );
diffuseColor.rgb = mix( mix( a2, a1, lawn ), a3, path ); gN = mix( mix( n2, n1, lawn ), n3, path ); gR = 1.;`, normal: 'normal = normalize( normal + ( viewMatrix * vec4( gN * exp( - vFogDepth * .02 ), 0. ) ).xyz );' });
}
function street(tex) {
  return lit(new THREE.MeshStandardMaterial({ roughness: 1, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }), { key: 'street', uniforms: { tAlb: { value: tex.surfAlb }, tNor: { value: tex.surfNor } }, vertexHead: 'attribute vec4 lay; flat varying float vL;', vertex: 'vL = lay.x;', head: `${TEX}\nflat varying float vL;`, map: `
float side = step( 15.5, vL ), l = vL - 16. * side; vec2 p = mix( vCW.xz, vec2( vCW.x + vCW.z, vCW.y ), side ); float sc = l < .5 ? 5.2 : l < 1.5 ? 2.3 : l < 2.5 ? 1.75 : l < 3.5 ? 1.7 : l < 4.5 ? 4. : 3.1;
vec3 a; surf( p, l, sc, l < .5 ? .7 : l > 1.5 && l < 2.5 ? 1.7 : 1., a, gN, gR ); float big = vnoise( vCW.xz / 13. ), mid = vnoise( vCW.xz / 2.7 );
if ( l < .5 ) { vec3 b, n; float r; surf( vCW.zx * .83 + 7.3, 0., 8.7, .5, b, n, r ); a = mix( a, b, .5 ) * mix( .84, 1.12, big ) * mix( .94, 1.05, mid ); a *= 1. - .16 * smoothstep( .72, .78, vnoise( vCW.xz / vec2( 7., 9. ) + 31. ) ); }
else a *= mix( .86, 1.08, big ) * mix( .95, 1.04, mid );
if ( l > 2.5 && l < 3.5 ) a *= 1. - .35 * smoothstep( .47, .5, abs( fract( ( vCW.x + vCW.z ) * .71 ) - .5 ) );
diffuseColor.rgb = a; gN *= 1. - side;`, rough: 'roughnessFactor = clamp( gR * 1.05, .45, 1. );', normal: `if ( vL > 15.5 ) normal = normalize( cross( dFdx( vViewPosition ), dFdy( vViewPosition ) ) ); else normal = normalize( normal + ( viewMatrix * vec4( gN * exp( - vFogDepth * .025 ), 0. ) ).xyz );` });
}

function fenceMaterial() { // see-through bars from a small painted picture
  const cv = document.createElement('canvas'); cv.width = 128; cv.height = 128; const g = cv.getContext('2d'); g.clearRect(0, 0, 128, 128); g.fillStyle = '#2c3231'; for (let i = 0; i < 8; i++) g.fillRect(i * 16 + 6, 6, 4, 122); g.fillRect(0, 14, 128, 6); g.fillRect(0, 104, 128, 6); g.fillRect(0, 0, 9, 128); const t = new THREE.CanvasTexture(cv); t.wrapS = THREE.RepeatWrapping; t.anisotropy = 8; t.colorSpace = THREE.SRGBColorSpace;
  const m = lit(new THREE.MeshStandardMaterial({ map: t, alphaTest: .35, side: THREE.DoubleSide, roughness: .6, metalness: .3 }), { key: 'fence' }); m.depthMat = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: t, alphaTest: .35 }); return m;
}
/** Everything the worker's meshes are drawn with, by the name it gives them. */
export function tileMaterials(tex, q) {
  const paint = lit(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .75, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4, transparent: true }), { key: 'mark', after: 'diffuseColor.a = smoothstep( .16, .42, vnoise( vCW.xz * 6. ) * .6 + vnoise( vCW.xz * 1.3 ) * .5 );' }); paint.depthWrite = false;
  return { wall: wallMaterial(tex, q), roof: roofMaterial(tex), terrain: terrain(tex), street: street(tex), fence: fenceMaterial(), paint, rails: lit(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .3, metalness: .85, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 }), { key: 'rail' }),
    bridge: lit(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .9, side: THREE.DoubleSide }), { key: 'bridge' }),
    water: lit(new THREE.MeshStandardMaterial({ color: 0x24382c, roughness: .07, metalness: .0, envMapIntensity: 1.6 }), { key: 'water', normal: `{ vec2 p = vCW.xz; float t = uTime, k = exp( - vFogDepth * .012 ); vec2 q = vec2( vnoise( p * .9 + vec2( t * .7, t * .3 ) ) - vnoise( p * .9 + vec2( t * .7 + .35, t * .3 ) ), vnoise( p * 2.1 - vec2( t * .4, t * .9 ) ) - vnoise( p * 2.1 - vec2( t * .4, t * .9 - .35 ) ) ); q += .4 * vec2( vnoise( p * 5. + t ) - .5, vnoise( p * 5.3 - t * 1.2 ) - .5 ); normal = normalize( normal + ( viewMatrix * vec4( q.x * .15 * k, 0., q.y * .15 * k, 0. ) ).xyz ); }`, after: 'reflectedLight.indirectSpecular *= 1.5;' }),
    gwall: lit(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .95, side: THREE.DoubleSide }), { key: 'gwall', uniforms: { tAlb: { value: tex.surfAlb } }, head: 'precision highp sampler2DArray; uniform sampler2DArray tAlb;', color: `#include <color_fragment>
{ float bd = step( vColor.a, .9 ), gr = step( vColor.r * 1.25, vColor.g ) * ( 1. - bd ); vec3 fn = inverseTransformDirection( normalize( vNormal ), viewMatrix ); vec2 tn = floor( normalize( vec2( - fn.z, fn.x ) + 1e-6 ) * 64. + .5 ) / 64.; float al = dot( vCW.xz, tn ); vec2 q = abs( fn.y ) > .6 ? vCW.xz : vec2( al, vCW.y );
if ( bd > .5 ) { float u = al / .16, fw = fwidth( u ), id = floor( u ), e = abs( fract( u ) - .5 ), far = clamp( fw * 1.6, 0., 1. ); diffuseColor.rgb *= mix( ( .84 + .3 * h11( id + 40. ) ) * ( 1. - .7 * smoothstep( .45 - fw, .47, e ) ), .9, far ) * ( .9 + .2 * vnoise( vec2( u * 3., vCW.y * .8 ) ) ); }
else if ( gr > .5 ) { vec3 lf = texture( tAlb, vec3( q / 1.1, 6. ) ).rgb; float n = vnoise( q * 9. ), fz = clamp( fwidth( q.x + q.y ) * 9., 0., 1. ); diffuseColor.rgb = mix( diffuseColor.rgb, lf * vec3( .62, .8, .5 ), .72 ) * mix( .5 + .9 * n * n, .8, fz ) * ( .8 + .4 * vnoise( q * 1.6 ) ); }
else { vec3 pl = texture( tAlb, vec3( q / 2.4, 12. ) ).rgb / .62; diffuseColor.rgb *= mix( vec3( 1. ), pl, .75 ) * ( .8 + .28 * vnoise( vec2( q.x * 1.3, q.y * .5 ) ) ); vec2 jw = vec2( fwidth( al ), fwidth( vCW.y ) ) + .008, jd = abs( fract( vec2( al / 2.2, vCW.y * 2. ) ) - .5 ), jl = smoothstep( vec2( .5 ) - jw * vec2( .9, 4. ), vec2( .5 ), jd ); if ( abs( fn.y ) < .6 ) diffuseColor.rgb *= 1. - .4 * max( jl.x, jl.y ) * exp( - vFogDepth * .03 ); } }` }),
    wires: new THREE.LineBasicMaterial({ color: 0x1b1d20, transparent: true, opacity: .62 }) };
}
/** The distance: satellite colours on the ground, plain houses with a hint of windows. */
export function farMaterials(far, hills, bounds) {
  const [x0, z0, x1, z1] = bounds, O = 8000, ground = (t, a, b, c, d) => lit(new THREE.MeshStandardMaterial({ roughness: 1 }), { far: true, key: 'farground', uniforms: { tFar: { value: t }, uF: { value: new THREE.Vector4(a, b, 1 / (c - a), 1 / (d - b)) } }, head: 'uniform sampler2D tFar; uniform vec4 uF;', map: 'vec3 sat = texture2D( tFar, ( vCW.xz - uF.xy ) * uF.zw ).rgb; diffuseColor.rgb = sat * mix( .85, 1.15, vnoise( vCW.xz / 23. ) );' });
  return { farGround: ground(far, x0, z0, x1, z1), farHills: ground(hills, x0 - O, z0 - O, x1 + O, z1 + O), farHouse: lit(new THREE.MeshStandardMaterial({ roughness: .9, side: THREE.DoubleSide }), { far: true, key: 'farhouse', vertexHead: 'attribute vec4 ck; varying vec3 vCk; flat varying float vKd;', vertex: 'vCk = pow( ck.rgb / 255., vec3( 2.2 ) ); vKd = ck.w;', head: 'varying vec3 vCk; flat varying float vKd; float vFw = 0.;', map: `diffuseColor.rgb = vCk * .92; vec3 fN = normalize( cross( dFdx( vCW ), dFdy( vCW ) ) ); if ( vKd < 2.5 && vKd > .5 ) { float d = length( vViewPosition ), u = dot( vCW.xz, vec2( - fN.z, fN.x ) ), wy = smoothstep( .25, .35, abs( fract( vCW.y / 3. ) - .5 ) ), wx = smoothstep( .2, .3, abs( fract( u / 3.2 ) - .5 ) ); ${NIGHT ? 'float lw = ( 1. - max( wx, wy ) ) * step( h11( floor( u / 3.2 ) * 7.1 + floor( vCW.y / 3. ) * 13.7 ), .42 ); vFw = lw * ( 1. - smoothstep( 500., 1100., d ) ) + .07 * smoothstep( 300., 1100., d );' : ''} diffuseColor.rgb *= mix( .62 + .38 * max( wx, wy ), .84, smoothstep( 500., 1400., d ) ); }`, emissive: NIGHT ? 'totalEmissiveRadiance += vec3( 1., .6, .28 ) * vFw * .8;' : undefined, normal: '{ vec3 n = normalize( cross( dFdx( vViewPosition ), dFdy( vViewPosition ) ) ); normal = dot( n, vViewPosition ) < 0. ? - n : n; }' }) };
}
