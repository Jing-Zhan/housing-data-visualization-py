// Cross-page housing filters. Keep client-side dimensions separate from the Flask API contract.
import { houseNumber } from '../api/housing';

// Five equal-width classes with a rounded "nice" step (1, 2, 2.5, 5, 10 × 10^k).
// Bounds come from available rows; intervals are [lower, upper), last interval includes its end.
export const DISTRIBUTION_BUCKET_COUNT = 5;
function niceStep(minimum) {
  if (!(minimum > 0) || !Number.isFinite(minimum)) return 1;
  const power = Math.pow(10, Math.floor(Math.log10(minimum)));
  const scaled = minimum / power;
  const nice = [1, 2, 2.5, 5, 10].find(x => x >= scaled - 1e-10) || 10;
  return nice * power;
}
function cleanNumber(value) {
  return Number(Number(value.toFixed(8)).toString());
}
export function buildDistributionBins(rows, field, unit, count = DISTRIBUTION_BUCKET_COUNT) {
  const totalBins = Math.max(1, Math.floor(Number(count) || DISTRIBUTION_BUCKET_COUNT));
  const values = (rows || []).map(row => houseNumber(row[field])).filter(v => v !== null && Number.isFinite(v) && v >= 0);
  if (!values.length) return [];
  const min = Math.min(...values);
  const max = Math.max(...values);
  let step = niceStep((max - min) / totalBins || Math.max(max * 0.08, 1));
  let start = Math.max(0, Math.floor(min / step) * step);
  // Re-anchor and enlarge the step if rounding otherwise leaves the maximum outside the last bin.
  while (max >= start + totalBins * step - 1e-9 * Math.max(1, step)) {
    step = niceStep(step * 1.001);
    start = Math.max(0, Math.floor(min / step) * step);
  }
  return Array.from({length: totalBins}, (_, index) => {
    const lower = cleanNumber(start + index * step);
    const upper = cleanNumber(start + (index + 1) * step);
    const value = values.filter(v => v >= lower && (index === totalBins - 1 ? v <= upper : v < upper)).length;
    return {name: `${lower}–${upper}${unit}`, min: lower, max: upper, value};
  });
}
// Decode labels to ranges so dashboard selections work in both overview and listing,
// even when the list was loaded using a different page size.
export function matchesDistributionBin(value, selected, legacyBucket) {
  if (!selected) return true;
  const n = houseNumber(value);
  if (n === null) return false;
  const range=distributionSelectionRange(selected);
  if (range) return n >= range[0] && n < range[1];
  return typeof legacyBucket === 'function' && legacyBucket(value) === selected;
}

// The persisted UI label is only a transport format. Interaction state uses
// numeric [min, max) intervals; overflow intervals use Infinity as max.
export function distributionSelectionRange(label) {
  if (Array.isArray(label) && label.length===2 && Number.isFinite(Number(label[0])))
    return [Number(label[0]), label[1]===Infinity ? Infinity : Number(label[1])];
  if (typeof label !== 'string' || !label) return null;
  const overflow=label.match(/^(-?\d+(?:\.\d+)?)万以上$/);
  if(overflow)return [Number(overflow[1]), Infinity];
  const ordinary=label.match(/^(-?\d+(?:\.\d+)?)–(-?\d+(?:\.\d+)?)(?:㎡|万|年)$/);
  return ordinary ? [Number(ordinary[1]),Number(ordinary[2])] : null;
}
export function distributionRangesOverlap(first, second) {
  return !!first && !!second && first[0]<second[1] && second[0]<first[1];
}

// A dimension's own selection is a brush; other dimensions are real filters.
export function withoutDimension(filters, key) {
  const f=cloneFilters(filters); f[key]=isMultiKey(key)?[]:'';
  if(key==='time') f.date='';
  return f;
}
export function rowsWithoutDimension(rows, filters, key) {
  const f=withoutDimension(filters,key);
  return (rows||[]).filter(row=>matchesHousing(row,f));
}
export function numericExtent(rows,field) {
  const values=(rows||[]).map(row=>houseNumber(row[field])).filter(n=>n!==null&&Number.isFinite(n)&&n>=0);
  return values.length ? {min:Math.min(...values),max:Math.max(...values),n:values.length} : null;
}
function quantile(sorted, q) {
  const at=(sorted.length-1)*q, i=Math.floor(at), t=at-i;
  return sorted[i]*(1-t)+sorted[Math.min(i+1,sorted.length-1)]*t;
}
function nice125Up(value) {
  if(!(value>0) || !Number.isFinite(value)) return 1;
  const scale=10**Math.floor(Math.log10(value));
  return ([1,2,5,10].find(x=>x*scale>=value*(1-1e-10))||10)*scale;
}
// Freedman–Diaconis on the P95 body, with a final >= threshold overflow bin.
// All bins preserve [lower,upper) semantics; n > 0 always creates 5..20 bins.
export function buildPriceBinsFD(rows, minimumBins=5, maximumBins=20) {
  const v=(rows||[]).map(r=>houseNumber(r.weight)).filter(n=>n!==null&&Number.isFinite(n)&&n>=0).sort((a,b)=>a-b);
  if(!v.length)return [];
  const n=v.length, min=v[0], max=v[n-1], p95=quantile(v,.95);
  const iqr=quantile(v,.75)-quantile(v,.25);
  const fallback=(max-min)/Math.sqrt(n);
  const raw=iqr>0 ? 2*iqr/Math.cbrt(n) : fallback;
  let step=nice125Up(raw>0?raw:Math.max(max*.04,1));
  const lo=Math.max(0,Math.floor(min/step)*step);
  // Reserve the final bin for >= P95. Adjust upward to keep at most 20 bins.
  let body=Math.max(minimumBins-1,Math.ceil((p95-lo)/step));
  while(body+1>maximumBins){step=nice125Up(step*1.000001);body=Math.max(minimumBins-1,Math.ceil((p95-lo)/step));}
  const fmt=n=>Number(n.toFixed(7));
  const result=Array.from({length:body},(_,i)=>{
    const start=fmt(lo+i*step), end=fmt(lo+(i+1)*step);
    return {name:`${start}–${end}万`,min:start,max:end,overflow:false};
  });
  const threshold=fmt(lo+body*step);
  result.push({name:`${threshold}万以上`,min:threshold,max:Infinity,overflow:true});
  return result.map(bin=>({...bin,value:v.filter(n=>n>=bin.min&&(bin.overflow||n<bin.max)).length}));
}
export function priceRangeDrift(oldExtent, nextExtent) {
  if(!oldExtent || !nextExtent)return Infinity;
  const span=Math.max(1,oldExtent.max-oldExtent.min);
  return Math.max(Math.abs(nextExtent.min-oldExtent.min),Math.abs(nextExtent.max-oldExtent.max))/span;
}

export function listingYear(row) {
  if (!row || typeof row !== 'object') return '';
  const explicit = row.listingYear ?? row.year ?? row.listing_year ?? row.listedYear;
  if (explicit !== null && explicit !== undefined && String(explicit).trim()) {
    const y=String(explicit).trim().match(/^((?:19|20)\d{2})$/);
    return y ? y[1] : '';
  }
  const text=String(row.time || '').trim();
  const match=text.match(/^((?:19|20)\d{2})[-./年](\d{1,2})(?:[-./月](\d{1,2}))?/);
  return match ? match[1] : '';
}
export function listingMonth(value){
  const text=String(value||'').trim();
  const full=text.match(/^(?:19|20)\d{2}[-./年](\d{1,2})(?:[-./月]|$)/);
  const simple=text.match(/^(\d{1,2})(?:[.\-/月]|$)/);
  const result=full||simple;
  return result && +result[1]>=1 && +result[1]<=12 ? `${+result[1]}月` : '';
}
export function listingDay(value){
  const text=String(value||'').trim();
  const full=text.match(/^(?:19|20)\d{2}[-./年]\d{1,2}[-./月](\d{1,2})(?:日|$)/);
  const simple=text.match(/^\d{1,2}[.\-/](\d{1,2})(?:日|$)/);
  const match=full||simple;
  return match && +match[1]>=1 && +match[1]<=31 ? `${+match[1]}日` : '';
}

export const AGE_LABELS=['0–4年','5–9年','10–19年','20年以上'];
export const AREA_LABELS=['60㎡以下','60–89㎡','90–119㎡','120–159㎡','160㎡以上'];
export const PRICE_LABELS=['200万以下','200–349万','350–499万','500–799万','800万以上'];
export const KEYWORDS=['近地铁','满五唯一','南北通透','精装修','电梯','采光好','学区','低楼层','高楼层','交通便利','近公园','随时看房'];
export const MULTI_FILTER_KEYS=['department','type','gender','year','time','keyword'];
export const isMultiKey=key=>MULTI_FILTER_KEYS.includes(key);
export const BLANK_FILTERS={department:[],type:[],gender:[],year:[],time:[],date:'',ageBucket:'',areaBucket:'',priceBucket:'',keyword:[]};
export function selectedValues(filters,key){
  const value=filters && filters[key];
  return Array.isArray(value)?value.filter(Boolean):(value?[String(value)]:[]);
}
export function hasSelection(filters,key){
  return isMultiKey(key)?selectedValues(filters,key).length>0:!!(filters&&filters[key]);
}
export function cloneFilters(filters){
  const f={...BLANK_FILTERS,...(filters||{})};
  MULTI_FILTER_KEYS.forEach(key=>{f[key]=selectedValues(f,key);});
  return f;
}
export function toggleSelection(filters,key,value){
  const next=cloneFilters(filters);
  if(!isMultiKey(key)){next[key]=next[key]===value?'':value;return next;}
  const values=selectedValues(next,key);
  next[key]=values.includes(value)?values.filter(v=>v!==value):values.concat(value);
  if(key==='time')next.date='';
  return next;
}
export function filterLabel(filters,key){
  const values=selectedValues(filters,key);
  if(isMultiKey(key))return values.length?values[0]+(key==='year'?'年':'')+(values.length>1?'等':''):'';
  return filters&&filters[key]||'';
}
export function serializeFilters(filters){
  const result={};
  Object.keys(BLANK_FILTERS).forEach(key=>{
    if(isMultiKey(key)){
      const values=selectedValues(filters,key);
      if(values.length)result[key]=JSON.stringify(values);
    }else if(filters&&filters[key])result[key]=String(filters[key]);
  });
  return result;
}
export function filtersEqual(a,b){
  return JSON.stringify(serializeFilters(a))===JSON.stringify(serializeFilters(b));
}

export const filterDefinitions=[
  {key:'department',title:'区域',placeholder:'全部区域'},
  {key:'type',title:'户型',placeholder:'全部户型'},
  {key:'gender',title:'装修',placeholder:'全部装修'},
  {key:'year',title:'年份',placeholder:'全部年份'},
  {key:'time',title:'月份',placeholder:'全部月份'},
  {key:'date',title:'日期',placeholder:'全部日期'},
  {key:'ageBucket',title:'房龄段',placeholder:'全部房龄'},
  {key:'areaBucket',title:'面积段',placeholder:'全部面积'},
  {key:'priceBucket',title:'总价段',placeholder:'全部总价'},
  {key:'keyword',title:'卖点',placeholder:'全部卖点'}
];
export const UNDISCLOSED = '未披露';
export const renovationLabel = value => String(value || '').trim() || UNDISCLOSED;
export function recordMonth(row) {
  return row.firstSeen ? row.firstSeen.slice(0,7) : listingMonth(row.time);
}
export function monthBucket(value){return listingMonth(value);}
export function dayBucket(value){return listingDay(value);}
export function maxDays(month){
  const m=parseInt(month,10);
  // Source data lacks a year, so February allows 29 with a leap-year caveat.
  return m===2?29:([4,6,9,11].includes(m)?30:31);
}
export function ageBucket(value){const n=houseNumber(value);return n===null?'':n<5?AGE_LABELS[0]:n<10?AGE_LABELS[1]:n<20?AGE_LABELS[2]:AGE_LABELS[3];}
export function areaBucket(value){const n=houseNumber(value);return n===null?'':n<60?AREA_LABELS[0]:n<90?AREA_LABELS[1]:n<120?AREA_LABELS[2]:n<160?AREA_LABELS[3]:AREA_LABELS[4];}
export function priceBucket(value){const n=houseNumber(value);return n===null?'':n<200?PRICE_LABELS[0]:n<350?PRICE_LABELS[1]:n<500?PRICE_LABELS[2]:n<800?PRICE_LABELS[3]:PRICE_LABELS[4];}
export function matchesHousing(row,filters){
  const f=filters||{};
  const match=(key,value)=>!hasSelection(f,key)||selectedValues(f,key).includes(value);
  return match('department',String(row.department||''))
    &&match('type',String(row.type||''))
    &&match('gender',renovationLabel(row.gender))
    &&match('year',listingYear(row))
    &&match('time',recordMonth(row))
    &&(!f.date||dayBucket(row.time)===f.date)
    &&(f.ageBucket===UNDISCLOSED ? houseNumber(row.age)===null : matchesDistributionBin(row.age,f.ageBucket,ageBucket))
    &&matchesDistributionBin(row.height,f.areaBucket,areaBucket)
    &&matchesDistributionBin(row.weight,f.priceBucket,priceBucket)
    &&(!hasSelection(f,'keyword')||selectedValues(f,'keyword').some(word=>String(row.content||'').includes(word)));
}
export function optionsForHousing(key,rows,filters){
  const f=filters||{};
  if(key==='date'){const months=selectedValues(f,'time');return months.length===1?Array.from({length:maxDays(months[0])},(_,i)=>`${i+1}日`):[];}
  if(key==='year')return [...new Set(rows.map(listingYear).filter(Boolean))].sort();
  if(key==='time')return [...new Set(rows.map(recordMonth).filter(Boolean))]
    .sort((a,b)=>a.includes('-') || b.includes('-') ? a.localeCompare(b) : parseInt(a,10)-parseInt(b,10));
  if(key==='gender')return [...new Set(rows.map(row=>renovationLabel(row.gender)))].sort();
  if(key==='ageBucket')return [...new Set(buildDistributionBins(rows,'age','年').map(b=>b.name).concat(rows.some(row=>houseNumber(row.age)===null)?[UNDISCLOSED]:[],f.ageBucket?[f.ageBucket]:[]))];
  if(key==='areaBucket')return [...new Set(buildDistributionBins(rows,'height','㎡').map(b=>b.name).concat(f.areaBucket?[f.areaBucket]:[]))];
  if(key==='priceBucket')return [...new Set(buildPriceBinsFD(rows).map(b=>b.name).concat(f.priceBucket?[f.priceBucket]:[]))];
  if(key==='keyword')return KEYWORDS.filter(word=>rows.some(r=>String(r.content||'').includes(word)) || selectedValues(f,'keyword').includes(word));
  return [...new Set(rows.map(r=>String(r[key]||'').trim()).concat(selectedValues(f,key)).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'zh-CN'));
}
export function serverParams(filters){
  const f=filters||{}; const p={};
  ['department','type','gender'].forEach(key=>{
    const values=selectedValues(f,key);
    if(values.length===1 && values[0]!==UNDISCLOSED)p[key]=values[0];
  });
  const months=selectedValues(f,'time');
  if(months.length===1 && !months[0].includes('-')){
    const m=String(parseInt(months[0],10)).padStart(2,'0');
    p.time=f.date?`${m}.${String(parseInt(f.date,10)).padStart(2,'0')}`:m;
  }
  return p;
}
export function hasClientFilters(f){
  return selectedValues(f,'time').some(value=>value.includes('-')) || selectedValues(f,'gender').includes(UNDISCLOSED)
    || ['year','ageBucket','areaBucket','priceBucket','keyword'].some(key=>hasSelection(f,key))
    || ['department','type','gender','time'].some(key=>selectedValues(f,key).length>1);
}
export function normalizedQuery(query){
  const result=cloneFilters(BLANK_FILTERS);
  Object.keys(BLANK_FILTERS).forEach(key=>{
    const raw=query&&query[key];
    if(isMultiKey(key)){
      let values=[];
      if(Array.isArray(raw))values=raw;
      else if(typeof raw==='string'&&raw){
        try{const parsed=JSON.parse(raw);values=Array.isArray(parsed)?parsed:[raw];}
        catch(e){values=[raw];}
      }
      result[key]=[...new Set(values.filter(Boolean).map(String))];
    } else result[key]=typeof raw==='string'?raw:'';
  });
  // Older month queries used a two-digit prefix, optionally with a day.
  result.time=result.time.map(value=>{
    const m=value.match(/^(\d{1,2})(?:\.(\d{1,2}))?$/);
    if(m){if(m[2]&&!result.date)result.date=Number(m[2])+'日';return Number(m[1])+'月';}
    return value;
  });
  return result;
}


export function housingFacetOptions(key, rows, filters) {
  const base = rowsWithoutDimension(rows, filters, key);
  const selected = selectedValues(filters, key);
  const numeric = {ageBucket:'age', areaBucket:'height', priceBucket:'weight'};
  const options = optionsForHousing(key, numeric[key] && base.length ? base : rows, filters);
  const values = [...new Set([...options, ...selected])];
  const getters = {year:listingYear, time:recordMonth, gender:row=>renovationLabel(row.gender), date:row=>listingDay(row.time)};
  const getter = getters[key] || (row=>String(row[key] || ''));
  const counts = new Map();
  if (!numeric[key] && key !== 'keyword') {
    base.forEach(row => {
      const value = getter(row);
      counts.set(value, (counts.get(value) || 0) + 1);
    });
  }
  return values.flatMap(value => {
    let count = counts.get(value) || 0;
    if (key==='ageBucket' && value===UNDISCLOSED) count = base.filter(row=>houseNumber(row.age)===null).length;
    else if (numeric[key]) count = base.filter(row=>matchesDistributionBin(row[numeric[key]],value,
      {ageBucket,areaBucket,priceBucket}[key])).length;
    if (key === 'keyword') count = base.filter(row=>String(row.content||'').includes(value)).length;
    if (!count && !selected.includes(value) && ['year','time','date','ageBucket'].includes(key)) return [];
    return [{value,count,disabled:!count&&!selected.includes(value)}];
  });
}


export function reconcileOnlineDepartments(filters, rows) {
  const available = new Set(rows.map(row=>String(row.department || '').trim()).filter(Boolean));
  const selected = selectedValues(filters,'department');
  if (!available.size || !selected.length) return {filters, removed:[]};
  const removed = selected.filter(name=>!available.has(name));
  if (!removed.length) return {filters, removed};
  return {filters:{...filters,department:selected.filter(name=>available.has(name))}, removed};
}
