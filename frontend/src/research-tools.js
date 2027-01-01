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
