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
export const AGING_META = {"players":402,"playerSeasons":2225,"deltas":1753,"source":"darko.app career histories","survivorBias":true,"model":"per-age WLS delta = alpha + beta*dpm"};
export const AGING_COEFFS: AgingCoeff[] = [{"age":19,"alpha":1.03,"beta":-0.017,"n":8},{"age":20,"alpha":0.874,"beta":-0.028,"n":71},{"age":21,"alpha":0.749,"beta":-0.04,"n":139},{"age":22,"alpha":0.608,"beta":-0.05,"n":182},{"age":23,"alpha":0.467,"beta":-0.043,"n":198},{"age":24,"alpha":0.382,"beta":-0.039,"n":206},{"age":25,"alpha":0.323,"beta":-0.039,"n":178},{"age":26,"alpha":0.224,"beta":-0.035,"n":164},{"age":27,"alpha":0.136,"beta":-0.035,"n":144},{"age":28,"alpha":0.077,"beta":-0.033,"n":121},{"age":29,"alpha":0.002,"beta":-0.036,"n":87},{"age":30,"alpha":-0.074,"beta":-0.035,"n":72},{"age":31,"alpha":-0.161,"beta":-0.028,"n":58},{"age":32,"alpha":-0.282,"beta":-0.029,"n":39},{"age":33,"alpha":-0.305,"beta":-0.031,"n":27},{"age":34,"alpha":-0.227,"beta":-0.022,"n":21},{"age":35,"alpha":-0.39,"beta":-0.005,"n":12},{"age":36,"alpha":-0.713,"beta":-0.001,"n":13},{"age":37,"alpha":-0.817,"beta":-0.003,"n":6},{"age":38,"alpha":-0.712,"beta":0.002,"n":4}];
// Reference talent-blind trajectory (dpm=0), for legends only.
export const AGING_CURVE: AgingPoint[] = [{"age":19,"rel":-3.89,"n":8},{"age":20,"rel":-2.86,"n":71},{"age":21,"rel":-2.015,"n":139},{"age":22,"rel":-1.341,"n":182},{"age":23,"rel":-0.86,"n":198},{"age":24,"rel":-0.524,"n":206},{"age":25,"rel":-0.273,"n":178},{"age":26,"rel":-0.091,"n":164},{"age":27,"rel":0,"n":144},{"age":28,"rel":0,"n":121},{"age":29,"rel":-0.052,"n":87},{"age":30,"rel":-0.188,"n":72},{"age":31,"rel":-0.391,"n":58},{"age":32,"rel":-0.65,"n":39},{"age":33,"rel":-1.026,"n":27},{"age":34,"rel":-1.42,"n":21},{"age":35,"rel":-1.701,"n":12},{"age":36,"rel":-2.102,"n":13},{"age":37,"rel":-2.817,"n":6},{"age":38,"rel":-3.637,"n":4}];
