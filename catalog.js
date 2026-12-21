/* Catalogue Moto-Trip : tracés fournis, jamais assimilés à un roadbook vérifié. */
const MotoCatalog=(()=>{
  const rad=Math.PI/180;
  const normalize=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim().toLowerCase();
  function decode(s){
    let out=[],pos=0,last=[0,0];
    while(pos<s.length){
      for(let j=0;j<2;j++){
        let n=0,shift=0,b;
        do { if(pos>=s.length||shift>30)throw Error('Tracé invalide'); b=s.charCodeAt(pos++)-63;if(b<0||b>63)throw Error('Tracé invalide');n+=(b&31)*2**shift;shift+=5; }while(b>=32);
        last[j]+=n%2?-(n+1)/2:n/2;
      }
      out.push(last.map(v=>v/100000));
    }
    return out;
  }
  function dist(a,b){
    const h=Math.sin((b[1]-a[1])*rad/2)**2+Math.cos(a[1]*rad)*Math.cos(b[1]*rad)*Math.sin((b[0]-a[0])*rad/2)**2;
    return 6371*2*Math.asin(Math.min(1,Math.sqrt(h)));
  }
  function length(pts){return pts.slice(1).reduce((s,p,i)=>s+dist(pts[i],p),0)}
  function rotate(pts,index,closed){
    if(!closed||!index)return pts.slice();
    const ring=pts.slice(0,-1),k=index%ring.length;
    return ring.slice(k).concat(ring.slice(0,k),[ring[k]]);
  }
  function bearing(a,b){
    const p=a[1]*rad,q=b[1]*rad,d=(b[0]-a[0])*rad;
    return Math.atan2(Math.sin(d)*Math.cos(q),Math.cos(p)*Math.sin(q)-Math.sin(p)*Math.cos(q)*Math.cos(d))/rad;
  }
  function steps(pts){
    const out=[{distance:0,direction:'↑',instruction:'Départ'}];
    let acc=0;
    for(let i=1;i<pts.length;i++){
      acc+=dist(pts[i-1],pts[i]);
      if(i===pts.length-1){out.push({distance:acc,direction:'⚑',instruction:'Arrivée'});break;}
      if(dist(pts[i-1],pts[i])===0||dist(pts[i],pts[i+1])===0)continue;
      const turn=((bearing(pts[i],pts[i+1])-bearing(pts[i-1],pts[i])+540)%360)-180;
      if(Math.abs(turn)>=40&&acc>=.05){out.push({distance:acc,direction:turn>0?'→':'←',instruction:'Changement de cap à vérifier'});acc=0;}
    }
    return out;
  }
  function validate(r){
    const pts=decode(r.geometry);
    if(pts.length!==r.points||pts.length<2||pts.some(p=>Math.abs(p[0])>180||Math.abs(p[1])>90)||Math.abs(length(pts)-r.distanceKm)>.01||
      r.closed!==(dist(pts[0],pts.at(-1))===0)||r.places.some(p=>!Number.isInteger(p.index)||p.index<0||p.index>=pts.length))throw Error('Catalogue incohérent');
    return {...r,pts};
  }
  function preview(canvas,pts){
    const c=canvas.getContext('2d');if(!c)return;
    const w=canvas.width,h=canvas.height,cos=Math.cos(pts[0][1]*rad),xs=pts.map(p=>p[0]*cos),ys=pts.map(p=>p[1]);
    const minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys);
    const scale=Math.min((w-32)/Math.max(maxX-minX,.00001),(h-32)/Math.max(maxY-minY,.00001));
    const xy=i=>[w/2+(xs[i]-(minX+maxX)/2)*scale,h/2-(ys[i]-(minY+maxY)/2)*scale];
    c.clearRect(0,0,w,h);c.fillStyle='#19201c';c.fillRect(0,0,w,h);
    c.strokeStyle='#e6bc76';c.lineWidth=2;c.lineJoin='round';c.beginPath();
    for(let i=0;i<pts.length;i++){const [x,y]=xy(i);i?c.lineTo(x,y):c.moveTo(x,y);}c.stroke();
    for(const [i,color] of [[pts.length-1,'#e6bc76'],[0,'#83d0a6']]){const [x,y]=xy(i);c.fillStyle=color;c.beginPath();c.arc(x,y,5,0,Math.PI*2);c.fill();}
    c.fillStyle='#f6f2e8';c.font='14px system-ui';c.fillText('N ↑',w-37,20);
  }
  let pending;
  function load(){return pending??=(fetch('./moto-trip-catalog.json').then(r=>{if(!r.ok)throw Error('Catalogue indisponible');return r.json()}).then(rs=>rs.map(validate)).catch(e=>{pending=null;throw e}));}
  const el=(tag,txt)=>{const n=document.createElement(tag);if(txt!==undefined)n.textContent=txt;return n};
  const km=n=>n.toLocaleString('fr-FR',{minimumFractionDigits:1,maximumFractionDigits:1})+' km';
  function card(r,city,gps){
    const box=el('section');box.className='catalog-card';
    box.append(el('h3',r.name),el('p',km(r.distanceKm)+' · '+(r.days===2?'2 jours':r.closed?'Boucle':'Parcours')));
    const detail=r.closed?'Boucle fermée · départ modulable':r.start+' → '+r.end+' · tracé non fermé ('+km(r.gapKm)+' à vol d’oiseau)';
    box.append(el('small',detail),el('p','Source : '+r.source+' · roadbook à vérifier'));
    let opts=r.closed?r.places:[{name:r.start,index:0}];
    const label=el('label','Départ : '),select=el('select');select.style.maxWidth='100%';
    for(const p of opts){const o=el('option',p.name);o.value=String(p.index);select.append(o);}
    if(gps&&r.closed)select.value=String(opts.slice().sort((a,b)=>dist(r.pts[a.index],gps)-dist(r.pts[b.index],gps))[0].index);
    else if(r.closed&&city){const p=opts.find(p=>normalize(p.name)===normalize(city));if(p)select.value=String(p.index);else select.value='0';}
    else select.value='0';
    select.disabled=!r.closed;label.append(select);box.append(label);
    const canvas=el('canvas');canvas.width=640;canvas.height=300;canvas.style.cssText='width:100%;height:auto;display:block;margin:10px 0;border-radius:8px';canvas.setAttribute('role','img');canvas.setAttribute('aria-label','Aperçu du tracé GPS, nord en haut, sans fond cartographique');
    box.append(canvas,el('small','Aperçu GPS sans fond de carte · vert : départ · doré : arrivée'));
    const draw=()=>preview(canvas,rotate(r.pts,Number(select.value),r.closed));draw();select.onchange=draw;
    const button=el('button','Préparer le roadbook');button.className='primary';button.style.marginTop='12px';
    button.onclick=()=>{
      if(!confirm('Créer des indications de cap à vérifier ? Le roadbook actuel sera remplacé.'))return;
      try{
        const pts=rotate(r.pts,Number(select.value),r.closed),name=r.name+' · '+select.selectedOptions[0].textContent;
        localStorage.setItem('classic-editor',JSON.stringify({name,steps:steps(pts)}));
        localStorage.setItem('classic-imported','1');
        location.href='roadbook.html';
      }catch(e){alert('Impossible de préparer le roadbook : '+e.message);}
    };
    box.append(button);return box;
  }
  let requestId=0;
  async function show(city='',gps=null){
    const request=++requestId;
    const out=document.getElementById('results'),select=document.getElementById('city');
    out.textContent='Recherche…';
    try{
      const data=await load();
      if(request!==requestId)return;
      const names=[...new Set(data.flatMap(r=>r.places.map(p=>p.name)))].sort((a,b)=>a.localeCompare(b,'fr'));
      for(const n of names)if(![...select.options].some(o=>o.value===n))select.append(el('option',n));
      let found=data.filter(r=>!city||r.places.some(p=>normalize(p.name)===normalize(city)));
      if(gps)found=found.map(r=>({r,d:Math.min(...r.pts.map(p=>dist(p,gps)))})).filter(x=>x.d<=50).sort((a,b)=>a.d-b.d).map(x=>x.r);
      out.replaceChildren();
      if(!found.length){out.textContent='Aucun tracé Moto-Trip correspondant.';return;}
      for(const r of found)out.append(card(r,city,gps));
    }catch(e){if(request===requestId)out.textContent='Catalogue Moto-Trip indisponible : '+e.message;}
  }
  return {decode,dist,length,rotate,steps,validate,show};
})();
if(typeof module!=='undefined')module.exports=MotoCatalog;
