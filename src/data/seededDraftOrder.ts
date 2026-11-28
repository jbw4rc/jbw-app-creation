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
  "asOf": "2026-11-28T19:38:42.827Z",
  "source": "Tankathon (projected)",
  "order": {
    "MIL": 1,
    "SAC": 2,
    "LAC": 3,
    "CHA": 5,
    "UTA": 6,
    "NOP": 7,
    "IND": 8,
    "CHI": 9,
    "PHX": 10,
    "WAS": 11,
    "TOR": 12,
    "OKC": 13,
    "ORL": 15,
    "DAL": 16,
    "CLE": 17,
    "MIA": 18,
    "BOS": 19,
    "DEN": 21,
    "DET": 22,
    "POR": 24,
    "MIN": 25,
    "HOU": 26,
    "MEM": 27,
    "LAL": 28,
    "SAS": 29
  }
};
