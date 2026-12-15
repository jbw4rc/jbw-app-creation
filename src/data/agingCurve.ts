// AUTO-GENERATED talent-aware NBA aging curve (DARKO DPM career histories).
// Regenerate: node scripts/build-aging-curve.mjs
//
// Model: for each age we fit  Δdpm = alpha(age) + beta(age)*dpm  by weighted
// least squares over consecutive-season pairs. alpha = a typical player's
// yearly change at that age; beta = the talent slope (extra change per point
// of current DPM). Project a player forward by iterating the recursion with
// HIS OWN current DPM, so higher-talent young players develop more (and stars
// mean-revert) straight from the data — no hand-set tiers.
// CAVEAT: survivor-biased sample (current DARKO players' careers).
export interface AgingCoeff { age: number; alpha: number; beta: number; n: number; }
export interface AgingPoint { age: number; rel: number; n: number; }
export const AGING_PEAK_AGE = 27;
export const AGING_META = {"players":402,"playerSeasons":2277,"deltas":1802,"source":"darko.app career histories","survivorBias":true,"model":"per-age WLS delta = alpha + beta*dpm"};
export const AGING_COEFFS: AgingCoeff[] = [{"age":19,"alpha":1.026,"beta":-0.016,"n":8},{"age":20,"alpha":0.876,"beta":-0.028,"n":71},{"age":21,"alpha":0.745,"beta":-0.04,"n":142},{"age":22,"alpha":0.6,"beta":-0.049,"n":189},{"age":23,"alpha":0.462,"beta":-0.043,"n":199},{"age":24,"alpha":0.378,"beta":-0.038,"n":211},{"age":25,"alpha":0.316,"beta":-0.038,"n":182},{"age":26,"alpha":0.215,"beta":-0.034,"n":172},{"age":27,"alpha":0.127,"beta":-0.034,"n":150},{"age":28,"alpha":0.068,"beta":-0.032,"n":125},{"age":29,"alpha":-0.005,"beta":-0.036,"n":90},{"age":30,"alpha":-0.083,"beta":-0.035,"n":74},{"age":31,"alpha":-0.173,"beta":-0.027,"n":61},{"age":32,"alpha":-0.285,"beta":-0.029,"n":41},{"age":33,"alpha":-0.314,"beta":-0.03,"n":27},{"age":34,"alpha":-0.256,"beta":-0.019,"n":20},{"age":35,"alpha":-0.402,"beta":-0.006,"n":12},{"age":36,"alpha":-0.68,"beta":-0.006,"n":14},{"age":37,"alpha":-0.783,"beta":-0.006,"n":6},{"age":38,"alpha":-0.688,"beta":0.005,"n":5}];
// Reference talent-blind trajectory (dpm=0), for legends only.
export const AGING_CURVE: AgingPoint[] = [{"age":19,"rel":-3.867,"n":8},{"age":20,"rel":-2.841,"n":71},{"age":21,"rel":-1.994,"n":142},{"age":22,"rel":-1.324,"n":189},{"age":23,"rel":-0.848,"n":199},{"age":24,"rel":-0.516,"n":211},{"age":25,"rel":-0.266,"n":182},{"age":26,"rel":-0.086,"n":172},{"age":27,"rel":0,"n":150},{"age":28,"rel":-0.004,"n":125},{"age":29,"rel":-0.06,"n":90},{"age":30,"rel":-0.202,"n":74},{"age":31,"rel":-0.413,"n":61},{"age":32,"rel":-0.68,"n":41},{"age":33,"rel":-1.057,"n":27},{"age":34,"rel":-1.455,"n":20},{"age":35,"rel":-1.757,"n":12},{"age":36,"rel":-2.172,"n":14},{"age":37,"rel":-2.862,"n":6},{"age":38,"rel":-3.651,"n":5}];
