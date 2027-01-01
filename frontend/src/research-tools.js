// Paired outcomes, including attempts where the model left its answer untouched.
export function revision([kept, lost, fixed, missed]) {
  const counts = [kept, lost, fixed, missed];
  if (!counts.every(n=>Number.isSafeInteger(n) && n>=0 && n<=1e9)) return null;
  const total = kept + lost + fixed + missed;
  if (!total) return null;
  return {
    total, before:100*(kept+lost)/total, after:100*(kept+fixed)/total,
    delta:100*(fixed-lost)/total, net:fixed-lost,
    recovery:fixed+missed ? 100*fixed/(fixed+missed) : null,
    regression:kept+lost ? 100*lost/(kept+lost) : null,
  };
}

// Sequential stages only; preserve the precision of intermediate values.
export function latency([fixed, input, output, prefill, decode]) {
  if (![fixed,input,output].every(n=>Number.isFinite(n) && n>=0 && n<=1e9)
      || ![prefill,decode].every(n=>Number.isFinite(n) && n>=0.001 && n<=10000)) return null;
  const before = fixed + input + output;
  if (!before) return null;
  const after = fixed + input / prefill + output / decode;
  return {before, after, speed:before/after, saved:100*(before-after)/before};
}

export function selection([correct, missed, extra]) {
  if (![correct,missed,extra].every(n=>Number.isSafeInteger(n) && n>=0 && n<=1e9)
      || correct+missed+extra===0) return null;
  return {
    precision: correct+extra ? 100*correct/(correct+extra) : null,
    recall: correct+missed ? 100*correct/(correct+missed) : null,
    f1: 200*correct/(2*correct+missed+extra),
    exact: missed===0 && extra===0
  };
}
