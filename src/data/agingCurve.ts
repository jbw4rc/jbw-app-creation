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
export const AGING_META = {"players":402,"playerSeasons":2270,"deltas":1796,"source":"darko.app career histories","survivorBias":true,"model":"per-age WLS delta = alpha + beta*dpm"};
export const AGING_COEFFS: AgingCoeff[] = [{"age":19,"alpha":1.034,"beta":-0.016,"n":8},{"age":20,"alpha":0.876,"beta":-0.028,"n":71},{"age":21,"alpha":0.747,"beta":-0.04,"n":142},{"age":22,"alpha":0.603,"beta":-0.05,"n":187},{"age":23,"alpha":0.462,"beta":-0.043,"n":199},{"age":24,"alpha":0.378,"beta":-0.039,"n":210},{"age":25,"alpha":0.321,"beta":-0.039,"n":183},{"age":26,"alpha":0.22,"beta":-0.035,"n":167},{"age":27,"alpha":0.129,"beta":-0.034,"n":150},{"age":28,"alpha":0.071,"beta":-0.032,"n":124},{"age":29,"alpha":-0.001,"beta":-0.035,"n":90},{"age":30,"alpha":-0.078,"beta":-0.035,"n":74},{"age":31,"alpha":-0.165,"beta":-0.028,"n":61},{"age":32,"alpha":-0.283,"beta":-0.029,"n":41},{"age":33,"alpha":-0.308,"beta":-0.031,"n":28},{"age":34,"alpha":-0.231,"beta":-0.022,"n":21},{"age":35,"alpha":-0.386,"beta":-0.007,"n":12},{"age":36,"alpha":-0.687,"beta":-0.005,"n":14},{"age":37,"alpha":-0.785,"beta":-0.006,"n":6},{"age":38,"alpha":-0.683,"beta":0.005,"n":5}];
// Reference talent-blind trajectory (dpm=0), for legends only.
export const AGING_CURVE: AgingPoint[] = [{"age":19,"rel":-3.875,"n":8},{"age":20,"rel":-2.841,"n":71},{"age":21,"rel":-1.994,"n":142},{"age":22,"rel":-1.322,"n":187},{"age":23,"rel":-0.847,"n":199},{"age":24,"rel":-0.515,"n":210},{"age":25,"rel":-0.268,"n":183},{"age":26,"rel":-0.087,"n":167},{"age":27,"rel":0,"n":150},{"age":28,"rel":-0.003,"n":124},{"age":29,"rel":-0.056,"n":90},{"age":30,"rel":-0.19,"n":74},{"age":31,"rel":-0.397,"n":61},{"age":32,"rel":-0.66,"n":41},{"age":33,"rel":-1.036,"n":28},{"age":34,"rel":-1.432,"n":21},{"age":35,"rel":-1.717,"n":12},{"age":36,"rel":-2.118,"n":14},{"age":37,"rel":-2.814,"n":6},{"age":38,"rel":-3.605,"n":5}];
