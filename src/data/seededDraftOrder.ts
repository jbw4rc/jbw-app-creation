// AUTO-GENERATED projected draft order from Tankathon.
// Regenerate: node scripts/build-draftorder.mjs
//
// order: origin-team abbreviation -> projected first-round board slot (1-30)
// for the upcoming draft. Tankathon orders by projected standings and updates
// live during the season. When fewer than 25 teams parse, order is left empty
// and the draft-value engine falls back to a DARKO team-strength ranking.

export interface DraftOrderSeed {
  season: string;
  asOf: string;
  source: string;
  order: Record<string, number>;
}

export const SEEDED_DRAFT_ORDER: DraftOrderSeed = {
  "season": "2027",
  "asOf": "2026-11-29T20:01:09.282Z",
  "source": "Tankathon (projected)",
  "order": {
    "SAC": 1,
    "MIL": 2,
    "CHA": 3,
    "BKN": 5,
    "UTA": 6,
    "IND": 7,
    "WAS": 9,
    "PHX": 10,
    "CHI": 11,
    "TOR": 12,
    "OKC": 13,
    "GSW": 14,
    "ORL": 15,
    "DAL": 16,
    "CLE": 17,
    "MIA": 18,
    "BOS": 19,
    "DEN": 21,
    "DET": 22,
    "POR": 24,
    "MIN": 25,
    "MEM": 26,
    "PHI": 28,
    "LAL": 29,
    "SAS": 30
  }
};
