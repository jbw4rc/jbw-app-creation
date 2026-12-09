# fema-flood-gap

For one state, pull the OpenFEMA record of what FEMA paid **homeowners who
flooded without flood insurance**, and set it next to what the **NFIP paid its
policyholders** in the same state and, where the dates line up, the same storm.

The question it answers: *here is what uninsured flooded owners in this state
actually received from federal disaster aid, and here is what an NFIP policy
was paying out over the same period.* The difference is the cost of going
uninsured — which matters more, not less, if IHP is curtailed.

Standard library only. No `pip install`, no API key, no database.

```
./fema-flood-gap LA
```

## What it produces

```
FEMA IHP -- OWNER, FLOOD DAMAGE, NO FLOOD INSURANCE
  Households (registrations)                   184,203
  Households awarded IHP                       141,880 (77.0%)
  Total IHP awarded                            $1,204,331,905
    of which Housing Assistance (HA)             $986,110,442
    of which Other Needs Assistance (ONA)        $218,221,463
  Average IHP per household                    $6,538
  Average IHP per awarded household            $8,488
  ...
THE GAP
  Average NFIP payout per paid claim           $64,905
  Average IHP award per cohort household       $6,538
  Difference per household                     $58,367
  Aggregate difference across cohort           $10,751,120,301
```

*(Shape of the output, not real figures — run it for your state.)*

Plus a per-declaration table: for every DR number, the household count, IHP /
HA / ONA totals and averages, the NFIP claims filed for that same storm, and
the per-household gap.

Output formats: `text` (default), `md`, `html` (a self-contained, printable
page for sharing), `csv` (a row per declaration, for a spreadsheet), `json`
(everything, including the schema bindings and rejection counts).

## Usage

```bash
./fema-flood-gap LA                                  # whole history, plain text
./fema-flood-gap Texas --since 2005 --adjust-to 2025 # constant dollars
./fema-flood-gap NC --flood-declarations-only --nfip-owner-occupied
./fema-flood-gap NJ --disaster 4086 --format md -o sandy.md
./fema-flood-gap FL --bundle out/fl                  # every format at once
./fema-flood-gap schema                              # how fields resolved
./fema-flood-gap values MS                           # what a column contains
./fema-flood-gap pa MS                               # what the PA data holds
./fema-flood-gap cache info                          # what has been downloaded
```

To install it as a command instead of running from the checkout:
`pip install -e .` then `fema-flood-gap LA`.

### Scope

| Flag | Effect |
| --- | --- |
| `--since` / `--until YEAR` | restrict to declarations in that year range |
| `--disaster N` | one disaster number (repeatable) |
| `--incident-type Flood` | restrict by declaration incident type (repeatable) |
| `--flood-declarations-only` | shorthand for the water-related incident types |

### Cohort definition

The default cohort is **owner-occupant, FEMA-verified flood damage, no flood
insurance**. Each part is adjustable, because each is a judgement call:

| Flag | Effect |
| --- | --- |
| `--include-renters` | drop the owner-occupant restriction |
| `--flood-basis damage\|water\|any` | flood-damage flag (default), a recorded water level, or either |
| `--unknown-insurance exclude\|uninsured\|insured` | how to treat registrations with no flood-insurance value (default: exclude) |
| `--primary-residence-only` | drop second homes and rentals-out |

`--unknown-insurance` is the one worth thinking about. Some registrations have
no flood-insurance value recorded at all. Excluding them (the default) gives a
clean but conservative cohort; counting them as uninsured gives an upper bound.
Running it both ways brackets the answer, and the report always shows how many
records sit in that bucket.

### NFIP claim selection

| Flag | Effect |
| --- | --- |
| `--nfip-owner-occupied` | single-family / owner-occupied dwellings only — the closest analogue to an IHP owner-occupant, and the more honest comparison |
| `--nfip-primary-residence` | primary residences only |
| `--nfip-since` / `--nfip-until` | loss-year range (defaults to the years the flood cohort's registrations cover, so the NFIP average is over the same period) |
| `--nfip-all-years` | average every claim on file instead, back to 1978 |
| `--match-buffer-days N` | widen each incident window when matching claims to a storm (default 3) |

### Speed

The slow part is the "how big is that cohort" block: five counts, each of
which makes OpenFEMA scan the whole 26-million-row registration table.
`--skip-context` drops them and the rest of the report is unaffected. Every
response is cached, so only the first run for a state pays for them.

### The uninsured-homeowner cohort

A second cohort runs alongside the flood one: **owner-occupants carrying no
homeowners insurance at all**, whether or not the damage was flood. It is
reported split in two, because a homeowners policy excludes flood:

- **Other perils** -- wind, hail, fire, a fallen tree. A homeowners policy
  would ordinarily have paid; IHP stepped in where private cover was absent.
  This is the half that supports "insurance should have covered this".
- **Flood damage** -- a homeowners policy would *not* have paid. That loss
  needed an NFIP policy, and belongs with the flood comparison instead.

Presenting the blended total as an insurance gap overstates it, which is why
the tool never shows one without both halves beside it.

The non-flood half is where the state's exposure shows up a second time. On
the HTML page it sits beside the flood cohort as a row in the first two
tables rather than in a section of its own, and because it is disjoint from
the flood cohort (flood damage is 0 here and 1 there), the two current-law
shares are added into one figure: the state's liability across both pots.
That sum leads the opening paragraph and appears in the JSON as
`combined_state_share_both_pots`. The cohort lands in
its own CSV (`uninsured-homeowners.csv`) rather than as extra columns on the
flood file, since the two overlap and must not be summed.

| Flag | Effect |
| --- | --- |
| `--skip-home-insurance` | omit the cohort entirely |
| `--home-insurance-unknown uninsured` | count registrations with no homeowners-insurance value as uninsured |

### Beyond IHP: Public Assistance sheltering

IHP is not the only line on which a state pays for uninsured homes. Hotel
sheltering (Transitional Sheltering Assistance), mass-care shelters, and the
STEP / PREPS shelter-in-home repair programs run through **Public
Assistance** under Stafford Act sec. 403, Category B, with a non-federal
share. The tool pulls `PublicAssistanceFundedProjectsDetails` for the state,
keeps projects whose **applicant is the state or a state agency** (applicant
IDs lead with the county code, and `000` means statewide; the applicants
table supplies names as a second check), and reports two tiers:

- **Keyword floor** -- Category B projects whose title names sheltering,
  hotel sheltering, or a shelter-in-home program. Titles are free text, so
  this undercounts.
- **Category ceiling** -- every Category B project with a state applicant,
  which bounds the same costs from above.

The non-federal share is derived as **`projectAmount` minus
`federalShareObligated`**, so it reflects any adjustment to 90% or 100%
federal rather than assuming the statutory 25%.

`projectAmount` is the whole project cost. **`totalObligated` is not** --
against 19,114 live Mississippi projects the federal share is a median 0.990
of it, with 4,529 of 4,746 between 0.95 and 1.00, which is a federal-side
figure (federal share plus management costs). Against `projectAmount` the same
ratio is bimodal at 0.75 and 1.00, the two statutory federal shares, which is
what a true total-cost column looks like. `--pa-non-federal-basis` switches
the column, `fema-flood-gap pa <state>` reports which reading a state's data
supports, and choosing the federal-side column raises a warning on the run
rather than quietly reporting management costs as the state's share. Every matched project is written to `pa-sheltering-projects.csv` with its
applicant, title, and both the **nominal** amounts (which tie out against
FEMA's own CSV download) and the **inflation-adjusted** ones the report
totals -- so a figure that looks wrong can be traced to either the derivation
or the CPI adjustment. On the HTML page the block sits inside section
2 and follows the year slider and the dollar toggle.

| Flag | Effect |
| --- | --- |
| `--skip-pa` | omit the block |
| `--pa-keyword REGEX` | replace the title patterns (repeatable) |
| `--pa-category A` | a different damage category |
| `--pa-all-applicants` | include local applicants too |

Across states this ranges from the largest number on the page to nothing at
all: it is large where a state ran STEP or TSA itself (New York and New
Jersey after Sandy, Texas after Harvey), and empty where sheltering went
through local applicants or was never used. **An empty result is dropped
from the HTML page**, which exists to make an argument, but kept in the text,
Markdown and JSON outputs, where knowing a state has none is a result worth
recording. Where there are projects, the summary states the non-federal share
as a percentage of the IHP paid above, so materiality is visible at a glance
when comparing states.

Biological (COVID-19) declarations are excluded by default. They dominate
Category B in every state -- medical staffing, PPE, vaccination -- and some of
their titles do match sheltering keywords, so counting them would report
pandemic response as housing liability. `--pa-include-covid` opts back in.

To tune the keywords for a state, run `./fema-flood-gap pa <state>`: it prints
what is actually there: the resolved fields, the category codes present, the
applicant-id prefixes, which applicants classify as the state, and the
largest project titles with their keyword hits marked. The report itself also
says which of the three filters emptied the block rather than showing a
silent zero.

### State cost share

Under the Stafford Act the state already funds **25% of Other Needs
Assistance** (sec. 408(g), 42 U.S.C. 5174(g)); Housing Assistance under
sec. 408(c) is **100% federal**. The report shows what that quarter came to
for this cohort, per declaration and statewide, alongside what the same
historical caseload would have cost the state under other terms -- a higher
ONA share, cost sharing extended to HA, or IHP withdrawn entirely. Those are
illustrations, not forecasts, and none is an enacted proposal.

Scope matters and the report says so on every surface: this is the
non-federal share of ONA paid to *this cohort*, not the state's whole IHP
caseload.

| Flag | Effect |
| --- | --- |
| `--ona-state-share 0.5` | model a different non-federal ONA share |
| `--ha-state-share 0.25` | model cost sharing extended to Housing Assistance |
| `--no-scenarios` | show only the current split |

### Dollars

`--adjust-to 2025` restates every amount in one year's dollars using a built-in
CPI-U table, so a 2005 Katrina award and a 2021 claim are comparable. Without
it everything is nominal — fine for a single event, misleading across decades.
`--cpi-file table.json` substitutes your own deflator.

The HTML page is written as an argument for a state audience, in five
sections: who the state is paying for -- both pots in one table, the flood
cohort and the non-flood no-homeowners pot, which do not overlap and so add;
what the state already funds on both and what a changed split would cost,
one table with a column per pot and a combined column; the flood cohort's
aid next to the NFIP claim, as a two-bar chart; the difference as the single
hero figure, scoped to flood because NFIP claims are the one public record of
an insurance payout; and the per-declaration evidence. A titled closing
section says what the numbers do and do not show. The opening paragraph
leads with the state's combined share across both pots. The sentence about
the federal cost-share review is deliberately general; `--review-note "..."`
substitutes your own citation.

The page carries **both** bases and a button switches between them, so a
reader can check whether a figure survives inflation adjustment without
asking you to re-run anything. It also carries a **year slider**: one very
large old disaster (Katrina in the Gulf states) can dominate a state's whole
history, and dragging the start year forward shows whether the finding holds
without it. Everything recomputes in the page -- cards, both tables, the
summary sentence -- from per-declaration and per-year figures embedded in the
file. Only additive quantities are embedded, so a filtered view can never
show a median or percentile the data cannot support. The badge under the headline always names the
basis currently shown, and an unadjusted view is styled as a warning. The
second basis is computed from the same cached responses, so it costs no extra
requests; `--no-toggle` omits it.

## How it works

Three OpenFEMA datasets:

| Purpose | Dataset |
| --- | --- |
| Household awards | `IndividualsAndHouseholdsProgramValidRegistrations` |
| Insurance payouts | `NfipClaims` (v3; replaced the retired `FimaNfipClaims` v2) |
| Disaster names, types, incident dates | `DisasterDeclarationsSummaries` |
| Sheltering / shelter-in-home projects | `PublicAssistanceFundedProjectsDetails`, `PublicAssistanceApplicants` |

**Versions are not hard-coded.** OpenFEMA republishes a table under a new
version number and retires the old one, and the version sits in the URL path,
so a baked-in guess becomes a 404. On every run the tool reads OpenFEMA's own
dataset catalog and binds to the current, non-deprecated version of each
table. `./fema-flood-gap datasets` lists what is published; `--ihp-version 1`
pins a specific one, and `--ihp-dataset NAME` points at a different table
entirely. If a dataset name is not in the catalog, the error names the real
datasets that look like it rather than failing blankly.

The cohort is pushed into the API's `$filter` so a state pull is tens of
thousands of rows rather than millions, then **re-checked locally** on every
record — a filter the API interprets differently than expected can't silently
widen the cohort, and the JSON output reports exactly how many records were
rejected and why.

Paging uses a keyset cursor (`$orderby=<key>` plus `<key> gt <last value>`)
rather than `$skip`, which degrades and can repeat or drop rows deep into a
large table. The key is **discovered**, not assumed: it comes from the
dataset's published primary key, falling back to `id` where one exists. The
Public Assistance tables have no `id` at all, and a dataset without a key
pages on `$skip` instead.
Records are aggregated as they stream, so memory stays flat regardless of
state size. Every response is cached under `~/.cache/fema-flood-gap`, so
re-running with a different cohort definition or output format downloads
nothing; `--refresh` re-fetches, `cache clear` empties it.

Field **values** are sampled before the filter is written. OpenFEMA encodes
tenure as `"O"`/`"R"`, not `"Owner"`/`"Renter"`, and a column the schema calls
boolean can carry `1`/`0`. A filter in the wrong vocabulary returns zero rows,
which reads like a real answer -- a state where nobody flooded uninsured --
rather than a bug. So the tool samples the column, builds the filter from the
values actually present, and prints what it found. `./fema-flood-gap values MS`
shows the same sample on its own. If a cohort filter still matches nothing,
the run widens to the whole state and applies the cohort locally rather than
reporting an empty cohort as a finding.

Field names are **resolved at run time** against the published schema, from a
list of candidates per logical field (NFIP v1's `amountPaidOnBuildingClaim`
and v2's `netBuildingPaymentAmount` both bind). When OpenFEMA renames or
re-types a column the tool either binds the new name or fails loudly naming
the field it could not find — it does not quietly produce a wrong number.
`./fema-flood-gap schema` prints the bindings.

## Reading the numbers honestly

The comparison is worth making, and it is not apples to apples. What the
report states, and you should too:

- **IHP = HA + ONA.** They are not three separate awards; the report shows IHP
  as the total and HA/ONA as its components.
- **Registrations, not people.** FEMA treats a registration as a household. A
  household that flooded in two disasters appears once per disaster, so the
  per-declaration rows are events, and the statewide total counts
  household-events.
- **Two denominators, both shown.** Averaging IHP over the whole cohort
  includes households awarded nothing, which understates what a recipient got.
  Averaging over funded households only overstates how much of the affected
  population was helped. The report gives both, plus medians and a 90th
  percentile, because IHP awards are heavily right-skewed and the mean sits
  well above the typical award.
- **NFIP claims closed without payment are counted separately** so the average
  payout is not quietly inflated by omitting them, or deflated by including
  them unlabelled.
- **The programs are different instruments.** IHP is capped disaster aid for
  essential needs — a floor, not indemnity, and statutorily capped per
  household per disaster. NFIP is an indemnity policy paying up to the limit
  purchased. The gap is the scale of what insurance covers and aid does not.
  It is not a forecast of what any particular household would have received:
  an NFIP payout depends on coverage bought, and the claimants in the data
  chose to insure, which is not a random draw from the uninsured population.
- **Same-storm matching is the fairer comparison.** The per-declaration NFIP
  column matches claims by date of loss falling inside that declaration's
  incident window, so an uninsured owner's award is compared against insured
  neighbours in the same storm rather than a state-lifetime average.
- **Claims in overlapping windows are counted under each declaration**, so
  per-event claim counts can sum to more than the statewide total. The report
  warns when this happens.

## Tests

```bash
python3 -m unittest discover -s tests
```

If `node` is present the suite also executes the shipped page script against
the shipped payload under a small DOM shim, and checks that the slider and
toggle produce the same figures the pipeline does -- filtering to a year in
the page must equal a fresh run with `--since` on that year. Otherwise the
page could drift from the CSV and JSON with nothing to catch it.

The suite runs the real client, filter construction, paging, schema
resolution, aggregation, and every renderer against an in-memory fake of the
API with hand-computed expected totals — including keyset vs. offset paging
agreement, the fallback when the API rejects a compound filter, and CPI
adjustment. It needs no network.
