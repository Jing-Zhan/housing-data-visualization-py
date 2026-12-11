// Calendar alignment keeps uncovered months empty instead of turning them into zero observations.
export function alignMonthlyMarketTrend(history, observations, registrations = [], year = new Date().getFullYear()) {
  const historical = new Map(history.map(item=>[item.period,item.count]));
  const observed = new Map(observations.map(item=>[item.period,item.count]));
  const signed = new Map(registrations.map(item=>[item.period,item.count]));
  const periods = [...new Set([...historical.keys(),...observed.keys(),...signed.keys(),`${year}-01`,`${year}-12`])].sort();
  if (!periods.length) return [];
  const monthIndex = period => Number(period.slice(0,4))*12+Number(period.slice(5,7))-1;
  const start = monthIndex(periods[0]);
  const end = monthIndex(periods[periods.length-1]);
  return Array.from({length:end-start+1},(_,index)=>{
    const value=start+index;
    const period=`${Math.floor(value/12)}-${String(value%12+1).padStart(2,'0')}`;
    return {period, count:historical.get(period) ?? null, observed:observed.get(period) ?? null, registered:signed.get(period) ?? null};
  });
}
