import { world } from './headless.mjs';
// The rider passes along a main street at speed; a car comes out of a side street. How often do they touch? node tools/pullout.mjs
const W=await world({seed:4}),T=W.traffic,b=W.bike,N=W.city.nodes; b.ride_('moto');
for(const speed of [6,12,19,30]){let n=0,hit=0,near=0;
for(const [x,z] of [[683,2229],[2007,-960],[-2476,1630],[-226,1668],[2226,415],[-1000,-850]]){await W.place(x,z);
 const J=[];for(const [node,inn] of T.inn){const [X,Z]=N[node];if(Math.hypot(X-x,Z-z)>420)continue;const main=inn.filter(l=>l.rank>=3&&l.rank<6&&!l.cyc&&l.L>30&&!l.sig&&l.k===0),side=inn.filter(l=>l.rank<3&&!l.cyc&&l.L>30&&!l.sig);if(main.length&&side.length)J.push([main[0],side[0]]);}
 for(const [m,s] of J.slice(0,14)){T.reset();T.first=false;for(const c of T.cars)c.on=false;const c=T.cars[1];const out=(T.out.get(m.to)||[]).filter(q=>q.to!==m.from).sort((p,q)=>Math.abs(Math.sin((p.h0-m.h1)/2))-Math.abs(Math.sin((q.h0-m.h1)/2)))[0];if(!out||Math.cos(out.h0-m.h1)<.8)continue;
  for(const dt of [0,.8,1.6]){const back=14+dt*4;Object.assign(c,{on:true,way:[],off:0,sig:0,jam:0,free:0,pass:0,go:null,tn:null,cur:null,l:s,s:Math.max(1,s.L-back),v:6,next:null,wait:0,honk:0});s.cars.length=0;s.cars.push(c);const at=(l,q)=>{let i=1;while(i<l.d.length-1&&l.d[i]<q)i++;const t=(q-l.d[i-1])/(l.d[i]-l.d[i-1]||1),A=l.pts[i-1],B=l.pts[i];return[A[0]+(B[0]-A[0])*t,A[1]+(B[1]-A[1])*t,Math.atan2(B[0]-A[0],B[1]-A[1])];};const p=at(s,c.s);c.x=p[0];c.z=p[1];c.h=p[2];c.y=W.city.ground.top(c.x,c.z);
   let d=-Math.max(20,speed*2.6),ok=0,mn=9;for(let i=0;i<60*8&&d<18;i++){d+=speed/60;const q=d<0?at(m,Math.max(0,m.L+d)):at(out,d);if(d<0&&m.L+d<0){q[0]-=Math.sin(q[2])*-(m.L+d);q[1]-=Math.cos(q[2])*-(m.L+d);}b.pos.x=q[0];b.pos.z=q[1];b.h=q[2];b.v=speed;b.u=0;b.y=W.city.ground.top(q[0],q[1]);const e=T.update(1/60,b,[]);for(const o of T.cars)if(o!==c&&o.on)T.drop(o);if(e&&e.car===c)ok=1;if(c.on)mn=Math.min(mn,Math.hypot(c.x-q[0],c.z-q[1]));}
   n++;hit+=ok;if(!ok&&mn<2.8)near++;if(c.on)T.drop(c);b.v=speed;}}
}
console.log(`rider at ${(speed*3.6).toFixed(0)} km/h: ${n} times, hit ${hit}, closer than 2.8 m ${near}`);}
