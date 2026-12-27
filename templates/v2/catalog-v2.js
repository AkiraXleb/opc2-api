/* OPC2 normalized catalog, content-addressed offline cache. */
const OPC2V2=(()=>{
 const MODE="review";
 const BETA=MODE==="beta";
 const DB=BETA?"opc2-beta-v1":"opc2-catalog-v2-"+MODE; const encoder=new TextDecoder("utf-8",{fatal:true});
 const db=()=>new Promise((resolve,reject)=>{const r=indexedDB.open(DB,1);r.onupgradeneeded=()=>r.result.createObjectStore("objects");r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error)});
 async function access(mode,key,val){const d=await db();try{return await new Promise((resolve,reject)=>{const tx=d.transaction("objects",mode),s=tx.objectStore("objects"),r=mode==="readonly"?s.get(key):s.put(val,key);tx.oncomplete=()=>resolve(r.result);tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error)})}finally{d.close()}}
 async function hash(b){return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",b)),x=>x.toString(16).padStart(2,"0")).join("")}
 function validate(m){if(m.schema_version!=="2.0"||m.mode!==MODE||!m.files?.sources)throw Error("Manifiesto incompatible");for(const v of Object.values(m.files)){if(!/^[a-f0-9]{64}$/.test(v.sha256)||v.path!=="objects/"+v.sha256+".json"||!Number.isInteger(v.bytes)||v.bytes<1||v.bytes>25*1024*1024)throw Error("Objeto no válido")}return m}
 async function object(meta,offline,counts){let b;try{b=await access("readonly",meta.sha256)}catch{}if(b&&b.byteLength===meta.bytes&&await hash(b)===meta.sha256){counts.reused++;return JSON.parse(encoder.decode(b))}if(offline)throw Error("Objeto no disponible en caché");const r=await fetch(meta.path,{cache:"no-cache"});if(!r.ok)throw Error("HTTP "+r.status);b=await r.arrayBuffer();if(b.byteLength!==meta.bytes||await hash(b)!==meta.sha256)throw Error("SHA-256 incorrecto");const result=JSON.parse(encoder.decode(b));counts.downloaded++;try{await access("readwrite",meta.sha256,b)}catch{counts.cacheFailures++}return result}
 async function snapshot(m,offline,progress){validate(m);const entries=Object.entries(m.files),data={},counts={downloaded:0,reused:0,cacheFailures:0};let cursor=0,loaded=0;await Promise.all(Array.from({length:4},async()=>{while(cursor<entries.length){const [key,meta]=entries[cursor++];data[key]=await object(meta,offline,counts);progress(++loaded,entries.length)}}));const editions={},titles={};for(const [k,v] of Object.entries(data)){if(k.startsWith("editions/"))Object.assign(editions,v);if(k.startsWith("titles/"))Object.assign(titles,v)}if(Object.keys(editions).length!==m.edition_count||Object.keys(titles).length!==m.title_count)throw Error("Recuentos incompatibles");return {manifest:m,editions,titles,registry:data.sources,counts,offline}}
 async function invalidateCache(m){
  const d=await db();
  try{await new Promise((resolve,reject)=>{
   const tx=d.transaction("objects","readwrite"),store=tx.objectStore("objects");
   const active=new Set(m?Object.values(m.files).map(v=>v.sha256):[]);
   const request=store.openCursor();
   request.onsuccess=()=>{const cursor=request.result;if(!cursor)return;if(!active.has(cursor.key))cursor.delete();cursor.continue()};
   tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error);
  })}finally{d.close()}
 }
 async function load(progress){
  let r;
  try{r=await fetch("index.json",{cache:"no-store"})}catch(err){
   if(BETA)throw err;
   const m=await access("readonly","manifest").catch(()=>null);
   if(!m)throw err;
   return snapshot(m,true,progress);
  }
  if(!BETA&&(r.status===429||r.status>=500)){
   const cached=await access("readonly","manifest").catch(()=>null);
   if(cached)return snapshot(cached,true,progress);
   throw Error("HTTP "+r.status);
  }
  let m;
  try{if(!r.ok)throw Error("HTTP "+r.status);m=validate(await r.json())}catch(err){
   await invalidateCache(null).catch(()=>{});throw err;
  }
  // A current manifest supersedes withdrawn objects and any offline fallback.
  let cacheFailure=false;
  try{await invalidateCache(m)}catch{cacheFailure=true}
  const s=await snapshot(m,false,progress);
  if(cacheFailure)s.counts.cacheFailures++;
  if(!BETA&&!s.counts.cacheFailures){try{await access("readwrite","manifest",m)}catch{s.counts.cacheFailures++}}
  return s;
 }
 function resolve(e,t,registry,editions){const clone=x=>JSON.parse(JSON.stringify(x));const g=clone({serial:e.serial,region:e.region,name:t.name,...e.values});for(const f of e.shared_original)g[f]=clone(t.defaults[f]);g.sources=e.sources.map(s=>({...registry[s.id],fields:s.fields}));const provenance={},inherited={},alternatives={};
 const refs=(serial,field)=>(editions[serial]?.sources||[]).filter(s=>s.fields.some(f=>f===field||field.startsWith(f+".")||f.startsWith(field+"."))).map(s=>s.id);
 const fields=["developers","rating","players","release_date","media.cover_2d","media.cover_3d","media.background","media.logo","media.screenshots"];
 for(const f of fields){const v=f.startsWith("media.")?g.media[f.slice(6)]:g[f];const present=f==="rating"?v?.score!=null:f==="players"?v?.total_max!=null:Array.isArray(v)?v.length>0:!!v;provenance[f]={status:present?"recorded_candidate":"missing",serial:e.serial,source_ids:present?refs(e.serial,f):[]}}
 for(const [f,v] of Object.entries(t.defaults)){if(provenance[f].status==="missing"){if(f==="players")g[f]={...g[f],total_max:v.total_max};else g[f]=clone(v);const donors=t.donors[f];inherited[f]=donors;provenance[f]={status:"shared_title_candidate",serials:donors,source_ids:[...new Set(donors.flatMap(s=>refs(s,f)))]}}}
 for(const [f,urls] of Object.entries(e.media_alternatives||{})){alternatives[f]=urls.map(value=>({serial:e.serial,value,status:"same_serial_candidate",provider:"Luden02 OPL Art Database"}));if(!g.media[f]&&urls.length){g.media[f]=urls[0];provenance["media."+f]={status:"same_serial_candidate",serial:e.serial,provider:"Luden02 OPL Art Database"};inherited["media."+f]=[e.serial]}}
 for(const [f,choices] of Object.entries(t.media_fallbacks)){const opts=choices.filter(x=>x.serial!==e.serial&&JSON.stringify(x.value)!==JSON.stringify(g.media[f])).map(x=>({...x,status:"shared_title_candidate",source_ids:refs(x.serial,"media."+f)}));if(opts.length){(alternatives[f]||=[]).push(...opts);if(!g.media[f]||(Array.isArray(g.media[f])&&!g.media[f].length)){const x=opts[0];g.media[f]=clone(x.value);provenance["media."+f]={status:x.status,serial:x.serial,source_ids:x.source_ids};inherited["media."+f]=[x.serial]}}}
 const ids=new Set([...Object.values(provenance),...Object.values(alternatives).flat()].flatMap(p=>p.source_ids||[]));return {...g,title_id:e.title_id,related_editions:t.editions,provenance,inherited,media_alternatives:alternatives,source_registry:Object.fromEntries([...ids].filter(id=>registry[id]).map(id=>[id,registry[id]]))}}
 async function navigation(m,prefix){
  const meta=m.navigation?.[prefix];
  if(!BETA||!meta||!/^[A-Z0-9]{3,4}$/.test(prefix))return {};
  const r=await fetch("../references/"+prefix+".json",{cache:"no-store"});
  if(!r.ok)throw Error("HTTP "+r.status);
  const bytes=await r.arrayBuffer();
  if(await hash(bytes)!==meta.sha256)throw Error("Referencias de otra versión");
  const data=JSON.parse(encoder.decode(bytes));
  if(Object.keys(data).length!==meta.count)throw Error("Recuento de referencias incorrecto");
  return data;
 }
 return {load,resolve,navigation};
})();
