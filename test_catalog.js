const {test}=require('node:test');
const assert=require('node:assert/strict');
const c=require('./catalog.js');
const routes=require('./moto-trip-catalog.json').map(c.validate);
test('three imports: counts, lengths and continuity',()=>{
  assert.equal(routes.length,3);
  assert.deepEqual(routes.map(r=>r.points),[1698,5902,11289]);
  assert.deepEqual(routes.map(r=>r.closed),[true,false,false]);
  assert.deepEqual(routes.map(r=>Math.round(r.distanceKm)),[79,240,508]);
  for(const r of routes){assert.equal(r.validated,false);assert.ok(Math.abs(c.length(r.pts)-r.distanceKm)<.01);}
});
test('restarting a loop preserves all segments; open routes retain original departure',()=>{
  for(const r of routes)for(const p of r.places){
    const pts=c.rotate(r.pts,p.index,r.closed);
    if(r.closed){assert.deepEqual(pts[0],r.pts[p.index]);assert.deepEqual(pts[0],pts.at(-1));}
    else assert.deepEqual(pts,r.pts);
    assert.ok(Math.abs(c.length(pts)-r.distanceKm)<.01);
    const steps=c.steps(pts);
    assert.equal(steps[0].instruction,'Départ');
    assert.equal(steps.at(-1).instruction,'Arrivée');
    assert.ok(steps.every(s=>Number.isFinite(s.distance)&&s.distance>=0));
    assert.ok(Math.abs(steps.reduce((n,s)=>n+s.distance,0)-r.distanceKm)<.01);
  }
});
