import io
import json
import os
import re
import sys
import urllib.parse
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fixtures
from fake_api import FakeClient

from fema_flood import (analysis, api as api_mod, catalog, cpi, datasets,
                        declarations, pipeline, report)


def make_client(**kwargs):
    kwargs.setdefault("field_types", fixtures.FIELD_TYPES)
    return FakeClient(fixtures.TABLES, **kwargs)


def _page_config(page):
    """The JSON the rendered page hands to its own script."""
    blob = re.search(r'id="figures">(.*?)</script>', page, re.S).group(1)
    return json.loads(blob.replace("<\\/", "</"))


def _vocabulary(client, schema, state="LA"):
    """The value sample the pipeline builds its filters from."""
    from fema_flood import probe
    sampled = probe.sample(
        client, datasets.IHP_DATASET, 2,
        [schema.name("ownRent"), schema.name("floodDamage"),
         schema.name("floodInsurance"), schema.name("homeOwnersInsurance")],
        filter=datasets.ihp_state_filter(schema, state))
    return {logical: sampled.get(schema.name(logical))
            for logical in ("ownRent", "floodDamage", "floodInsurance",
                            "homeOwnersInsurance")}


def make_options(state="LA", **overrides):
    cohort_kwargs = {k[7:]: overrides.pop(k) for k in list(overrides)
                     if k.startswith("cohort_")}
    nfip_kwargs = {k[5:]: overrides.pop(k) for k in list(overrides)
                   if k.startswith("nfip_")}
    deflator = overrides.pop("deflator", cpi.Deflator())
    return pipeline.RunOptions(
        state=state,
        cohort=analysis.CohortOptions(**cohort_kwargs),
        nfip=analysis.NfipOptions(**nfip_kwargs),
        deflator=deflator, **overrides)


class TestSchemaBinding(unittest.TestCase):
    def test_binds_from_published_field_metadata(self):
        client = make_client()
        resolved = datasets.ihp_schema(client, 2)
        self.assertEqual(resolved.source, "DataSetFields")
        self.assertEqual(resolved.name("floodInsurance"), "floodInsurance")
        self.assertEqual(resolved.name("state"), "damagedStateAbbreviation")

    def test_falls_back_to_probing_a_record(self):
        client = make_client(field_types={})
        resolved = datasets.nfip_schema(client, 2)
        self.assertEqual(resolved.source, "record probe")
        self.assertEqual(resolved.name("buildingPaid"), "amountPaidOnBuildingClaim")

    def test_binds_renamed_v2_payment_columns(self):
        renamed = [{k.replace("amountPaidOnBuildingClaim", "netBuildingPaymentAmount")
                    .replace("amountPaidOnContentsClaim", "netContentsPaymentAmount"): v
                    for k, v in row.items()} for row in fixtures.NFIP_RECORDS]
        tables = dict(fixtures.TABLES, NfipClaims=renamed)
        client = FakeClient(tables, field_types={})
        resolved = datasets.nfip_schema(client, 2)
        self.assertEqual(resolved.name("buildingPaid"), "netBuildingPaymentAmount")
        self.assertEqual(resolved.name("contentsPaid"), "netContentsPaymentAmount")


class TestDeclarations(unittest.TestCase):
    def test_collapses_county_rows_and_unions_the_window(self):
        client = make_client()
        schema = datasets.declaration_schema(client, 2)
        rows = client.records("DisasterDeclarationsSummaries", 2,
                              filter="state eq 'LA'")
        collapsed = declarations.collapse(rows, schema)
        self.assertEqual(set(collapsed), {4277, 1603, 4528})
        self.assertEqual(collapsed[4277].begin, "2016-08-11")
        self.assertEqual(collapsed[1603].end, "2005-10-01")
        self.assertEqual(collapsed[1603].year, 2005)

    def test_selection_by_year_and_incident_type(self):
        client = make_client()
        schema = datasets.declaration_schema(client, 2)
        collapsed = declarations.collapse(
            client.records("DisasterDeclarationsSummaries", 2, filter="state eq 'LA'"),
            schema)
        self.assertEqual(set(declarations.select(collapsed, min_year=2010)),
                         {4277, 4528})
        self.assertEqual(
            set(declarations.select(collapsed, incident_types=["Hurricane"])), {1603})
        self.assertEqual(set(declarations.select(collapsed, flood_only=True)),
                         {4277, 1603})            # COVID is not a flood incident


class TestReportNumbers(unittest.TestCase):
    """The headline figures, checked against hand-computed fixture totals."""

    @classmethod
    def setUpClass(cls):
        cls.client = make_client()
        cls.report = pipeline.build(cls.client, make_options())

    def test_cohort_membership(self):
        stats = self.report.ihp.statewide
        self.assertEqual(stats.households, 5)          # r01 r02 r07 r08 r09
        # The server-side $filter already excluded every non-member, so nothing
        # needed rejecting locally and only cohort rows were downloaded.
        self.assertEqual(self.report.ihp.records_seen, 5)
        self.assertEqual(self.report.ihp.rejections.total, 0)

    def test_ihp_totals_and_averages(self):
        stats = self.report.ihp.statewide
        self.assertEqual(stats.ihp.total, 19000.0)
        self.assertEqual(stats.ha.total, 15000.0)
        self.assertEqual(stats.ona.total, 4000.0)
        self.assertEqual(stats.ha.total + stats.ona.total, stats.ihp.total)
        self.assertEqual(stats.ihp.mean, 3800.0)       # over all 5 households
        self.assertEqual(stats.ihp.n_positive, 4)
        self.assertEqual(stats.ihp.mean_positive, 4750.0)
        self.assertEqual(stats.verified_real_property_loss, 32000.0)

    def test_per_disaster_split(self):
        buckets = self.report.ihp.by_disaster
        self.assertEqual(buckets[4277].households, 2)
        self.assertEqual(buckets[4277].ihp.total, 10000.0)
        self.assertEqual(buckets[1603].households, 2)
        self.assertEqual(buckets[1603].ihp.total, 8000.0)
        self.assertEqual(buckets[9999].households, 1)  # kept even with no declaration

    def test_statewide_nfip(self):
        nfip = self.report.nfip
        self.assertEqual(nfip.paid.n, 7)               # TX claim excluded
        self.assertEqual(nfip.paid.total, 280000.0)
        self.assertEqual(nfip.paid.n_positive, 6)
        self.assertAlmostEqual(nfip.paid.mean_positive, 280000.0 / 6)
        self.assertAlmostEqual(nfip.paid.mean, 40000.0)
        self.assertEqual(nfip.building.total, 255000.0)
        self.assertEqual(nfip.contents.total, 25000.0)

    def test_claims_matched_to_the_same_storm(self):
        matched = self.report.nfip.by_disaster
        self.assertEqual(matched[4277].n, 3)           # c01 c02 c07, not c03
        self.assertAlmostEqual(matched[4277].mean_positive, 170000.0 / 3)
        self.assertEqual(matched[1603].n, 2)           # c04 and the unpaid c05
        self.assertEqual(matched[1603].n_positive, 1)
        self.assertEqual(matched[1603].mean_positive, 75000.0)

    def test_gap_math(self):
        expected_gap = 280000.0 / 6 - 3800.0
        self.assertAlmostEqual(self.report.gap_per_household(), expected_gap)
        self.assertAlmostEqual(self.report.aggregate_gap(), expected_gap * 5)
        self.assertAlmostEqual(self.report.gap_per_household(paid_only=True),
                               280000.0 / 6 - 4750.0)

    def test_context_counts(self):
        context = self.report.context
        self.assertEqual(context["all_registrations"], 9)      # LA rows only
        self.assertEqual(context["owner_registrations"], 8)
        self.assertEqual(context["owner_flood_damaged"], 7)
        self.assertEqual(context["owner_flood_damaged_uninsured"], 5)
        self.assertEqual(context["owner_flood_damaged_insured"], 1)
        # r06 has no flood-insurance value; it belongs to neither side, and
        # deriving "insured" by subtraction would have wrongly swallowed it.
        self.assertEqual(context["owner_flood_damaged_insurance_unknown"], 1)

    def test_data_vintage_records_dataset_and_version(self):
        vintage = self.report.vintage["ihp"]
        self.assertIn("IndividualsAndHouseholdsProgramValidRegistrations v2", vintage)
        self.assertIn("26,000,000 records", vintage)


class TestOptions(unittest.TestCase):
    def test_year_filter_drops_out_of_scope_disasters(self):
        result = pipeline.build(make_client(), make_options(min_year=2010))
        self.assertEqual(set(result.ihp.by_disaster), {4277})
        self.assertEqual(result.ihp.statewide.households, 2)
        self.assertEqual(result.ihp.rejections.filtered_by_disaster, 3)

    def test_incident_type_filter(self):
        result = pipeline.build(make_client(), make_options(incident_types=["Hurricane"]))
        self.assertEqual(set(result.ihp.by_disaster), {1603})
        self.assertEqual(result.ihp.statewide.ihp.total, 8000.0)

    def test_unknown_insurance_counted_as_uninsured(self):
        result = pipeline.build(
            make_client(), make_options(cohort_unknown_insurance="uninsured"))
        self.assertEqual(result.ihp.statewide.households, 6)      # r06 joins
        self.assertEqual(result.ihp.statewide.ihp.total, 26000.0)

    def test_including_renters_widens_the_cohort(self):
        result = pipeline.build(make_client(), make_options(cohort_owner_only=False))
        self.assertEqual(result.ihp.statewide.households, 6)      # r04 joins
        self.assertEqual(result.ihp.statewide.ihp.total, 23000.0)

    def test_owner_occupied_nfip_filter_drops_commercial_claims(self):
        result = pipeline.build(
            make_client(), make_options(nfip_owner_occupied_only=True))
        self.assertEqual(result.nfip.paid.n, 6)
        self.assertEqual(result.nfip.paid.total, 180000.0)
        self.assertEqual(result.nfip.paid.mean_positive, 36000.0)

    def test_match_buffer_widens_the_event_window(self):
        result = pipeline.build(make_client(), make_options(match_buffer_days=10))
        self.assertEqual(result.nfip.by_disaster[4277].n, 4)       # c03 now inside

    def test_inflation_adjustment_scales_both_sides(self):
        deflator = cpi.Deflator(2024)
        result = pipeline.build(make_client(), make_options(deflator=deflator))
        katrina = 8000.0 * (cpi.CPI_U[2024] / cpi.CPI_U[2005])
        self.assertAlmostEqual(result.ihp.by_disaster[1603].ihp.total, katrina)
        # 2016 claims are lifted too, so the gap is computed like-for-like.
        self.assertGreater(result.nfip.paid.total, 280000.0)

    def test_skip_nfip(self):
        result = pipeline.build(make_client(), make_options(skip_nfip=True))
        self.assertIsNone(result.nfip)
        self.assertIsNone(result.gap_per_household())


class TestClientBehaviour(unittest.TestCase):
    def test_keyset_paging_returns_every_record_exactly_once(self):
        client = make_client(page_size=2)
        rows = list(client.records("NfipClaims", 3, filter="state eq 'LA'"))
        self.assertEqual(len(rows), 7)
        self.assertEqual(len({row["id"] for row in rows}), 7)
        self.assertTrue(any("id+gt" in url or "id%20gt" in url for url in client.urls))

    def test_skip_paging_agrees_with_keyset_paging(self):
        keyset = make_client(page_size=2)
        offset = make_client(page_size=2, paging="skip")
        self.assertEqual(
            sorted(r["id"] for r in keyset.records("NfipClaims", 3)),
            sorted(r["id"] for r in offset.records("NfipClaims", 3)))

    def test_falls_back_when_compound_filters_are_rejected(self):
        client = make_client(reject_compound_filters=True)
        result = pipeline.build(client, make_options())
        # The cohort is re-applied locally, so the answer is unchanged...
        self.assertEqual(result.ihp.statewide.households, 5)
        self.assertEqual(result.ihp.statewide.ihp.total, 19000.0)
        # ...but more rows had to be downloaded and rejected locally, which is
        # where the client-side re-check of every cohort predicate earns its keep.
        self.assertEqual(result.ihp.records_seen, 9)
        rejected = result.ihp.rejections
        self.assertEqual(rejected.insured, 1)             # r03
        self.assertEqual(rejected.not_owner, 1)           # r04
        self.assertEqual(rejected.no_flood_damage, 1)     # r05
        self.assertEqual(rejected.unknown_insurance, 1)   # r06
        self.assertTrue(any("rejected the compound cohort filter" in w
                            for w in result.warnings))

    def test_cache_round_trip(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            client = make_client(cache_dir=tmp, use_cache=True)
            first = list(client.records("NfipClaims", 3, filter="state eq 'LA'"))
            requests_after_first = client.requests_made
            second = list(client.records("NfipClaims", 3, filter="state eq 'LA'"))
            self.assertEqual(first, second)
            self.assertEqual(client.requests_made, requests_after_first)
            self.assertGreater(client.cache_hits, 0)


class TestRenderers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = pipeline.build(make_client(), make_options())

    def test_every_format_renders(self):
        for fmt in ("text", "md", "html", "csv", "json"):
            output = report.render(self.report, fmt)
            self.assertTrue(output.strip(), fmt)

    def test_text_report_states_the_headline_numbers(self):
        text = report.render(self.report, "text")
        self.assertIn("Louisiana", text)
        self.assertIn("$19,000", text)      # total IHP
        self.assertIn("$3,800", text)       # average per household
        self.assertIn("IHP is the sum of HA and ONA", text)

    def test_csv_has_a_row_per_disaster_plus_a_total(self):
        rows = report.render(self.report, "csv").strip().splitlines()
        self.assertEqual(len(rows), 1 + 3 + 1)
        self.assertIn("TOTAL", rows[-1])
        self.assertIn("19000.0", rows[-1])

    def test_json_is_machine_readable_and_complete(self):
        payload = json.loads(report.render(self.report, "json"))
        self.assertEqual(payload["state"], "LA")
        self.assertEqual(payload["comparison"]["cohort_households"], 5)
        self.assertEqual(payload["ihp"]["statewide"]["ihp"]["total"], 19000.0)
        self.assertEqual(payload["nfip"]["claims"], 7)
        self.assertEqual(len(payload["disasters"]), 3)
        self.assertIn("cohort_definition", payload)

    def test_html_is_self_contained(self):
        page = report.render(self.report, "html")
        self.assertTrue(page.startswith("<!doctype html>"))
        self.assertIn("Louisiana", page)
        # Inline only: no external scripts, styles, images or fonts, so the
        # file works offline and as an email attachment.
        self.assertNotIn("<script src", page)
        self.assertNotIn("http://", page)
        self.assertNotIn("https://", page)
        self.assertNotIn("<link", page)


class TestCli(unittest.TestCase):
    def test_state_argument_without_subcommand(self):
        from fema_flood import cli
        args = cli.build_parser().parse_args(["report", "LA", "--format", "json"])
        self.assertEqual(args.state, "LA")
        self.assertEqual(args.format, "json")

    def test_unknown_state_exits_with_usage_error(self):
        from fema_flood import cli
        import io
        import contextlib
        args = cli.build_parser().parse_args(["report", "Atlantis"])
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(cli.cmd_report(args), 2)
        self.assertIn("unrecognized state", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()


class TestPagingSafety(unittest.TestCase):
    """Keyset paging must never duplicate or drop rows, even on a bad server."""

    def test_switches_to_offset_paging_when_cursor_predicate_is_ignored(self):
        class IgnoresCursor(FakeClient):
            """A server that accepts `id gt ...` and then does not apply it."""

            def _request(self, url):
                parts = urllib.parse.urlparse(url)
                params = urllib.parse.parse_qs(parts.query)
                if "$filter" in params:
                    stripped = re.sub(r"\s*and\s*\(id gt '[^']*'\)", "",
                                      params["$filter"][0])
                    assert stripped != params["$filter"][0] or "id gt" not in \
                        params["$filter"][0], "cursor term was not recognised"
                    params["$filter"] = [stripped]
                query = urllib.parse.urlencode(
                    [(k, v[0]) for k, v in params.items()],
                    quote_via=urllib.parse.quote)
                return super()._request(parts._replace(query=query).geturl())

        messages = []
        client = IgnoresCursor(fixtures.TABLES, field_types=fixtures.FIELD_TYPES,
                               page_size=3, progress=messages.append)
        rows = list(client.records("NfipClaims", 3, filter="state eq 'LA'"))
        ids = [row["id"] for row in rows]
        self.assertEqual(len(ids), len(set(ids)), "rows were duplicated")
        self.assertEqual(set(ids), {c["id"] for c in fixtures.NFIP_RECORDS
                                    if c["state"] == "LA"})
        self.assertTrue(any("not honoured" in m for m in messages),
                        "the fallback path was never taken")

    def test_percentiles_are_stable_after_more_values_arrive(self):
        acc = analysis.Accumulator()
        for value in (10.0, 20.0, 30.0):
            acc.add(value)
        self.assertEqual(acc.percentile(50), 20.0)
        acc.add(1000.0)
        self.assertEqual(acc.percentile(50), 25.0)


class TestCatalogResolution(unittest.TestCase):
    """Dataset versions come from OpenFEMA's catalog, not a hard-coded guess."""

    def test_picks_the_current_version_over_a_deprecated_one(self):
        client = make_client()
        version, entry, note = catalog.resolve(
            client, datasets.IHP_DATASET)
        self.assertEqual(version, 2)
        self.assertIsNone(note)
        self.assertEqual(entry["recordCount"], 26_000_000)

    def test_report_queries_the_resolved_version(self):
        client = make_client()
        options = make_options()
        pipeline.build(client, options)
        self.assertEqual(options.ihp_version, 2)
        self.assertTrue(any("/v2/IndividualsAndHouseholds" in url
                            for url in client.urls))
        self.assertFalse(any("/v1/IndividualsAndHouseholds" in url
                             for url in client.urls))

    def test_explicit_pin_is_honoured_but_flagged_as_deprecated(self):
        version, entry, note = catalog.resolve(
            make_client(), datasets.IHP_DATASET, requested=1)
        self.assertEqual(version, 1)
        self.assertIn("deprecated", note)

    def test_pin_absent_from_the_catalog_is_reported(self):
        version, entry, note = catalog.resolve(
            make_client(), datasets.IHP_DATASET, requested=7)
        self.assertEqual(version, 7)
        self.assertIn("not in the catalog", note)
        self.assertIn("v2", note)

    def test_unknown_dataset_name_suggests_real_ones(self):
        with self.assertRaises(catalog.CatalogError) as caught:
            catalog.resolve(make_client(), "IndividualsAndHouseholdsProgramTypo",
                            hint="Individuals")
        message = str(caught.exception)
        self.assertIn("no dataset named", message)
        self.assertIn("IndividualsAndHouseholdsProgramValidRegistrations (v2)", message)

    def test_falls_back_to_a_built_in_version_when_the_catalog_is_missing(self):
        tables = dict(fixtures.TABLES)
        del tables["DataSets"]
        client = FakeClient(tables, field_types=fixtures.FIELD_TYPES)
        options = make_options()
        result = pipeline.build(client, options)
        self.assertEqual(options.ihp_version, datasets.FALLBACK_VERSIONS[datasets.IHP_DATASET])
        self.assertTrue(any("Falling back to v" in w for w in result.warnings))
        # The run still produces the right answer against the fallback version.
        self.assertEqual(result.ihp.statewide.ihp.total, 19000.0)


class TestErrorBodies(unittest.TestCase):
    def test_gzipped_html_error_page_is_made_readable(self):
        import gzip
        import io
        import urllib.error
        from fema_flood.api import _error_body

        class Headers(dict):
            def get(self, key, default=None):
                return dict.get(self, key, default)

        page = (b"<html><head><title>404</title></head><body><h1>Not Found</h1>"
                b"<p>The requested resource was not found.</p></body></html>")
        exc = urllib.error.HTTPError(
            "u", 404, "nf", Headers({"Content-Encoding": "gzip"}),
            io.BytesIO(gzip.compress(page)))
        text = _error_body(exc)
        self.assertIn("Not Found", text)
        self.assertNotIn("<", text)

    def test_plain_error_body_survives(self):
        import io
        import urllib.error
        from fema_flood.api import _error_body

        exc = urllib.error.HTTPError("u", 400, "bad", {}, io.BytesIO(b"bad filter"))
        self.assertEqual(_error_body(exc), "bad filter")


class TestErrorDiagnosis(unittest.TestCase):
    """A 400 that is not about the filter must not be misreported as one."""

    def test_malformed_parameter_is_not_treated_as_a_filter_rejection(self):
        class BadParameter(FakeClient):
            def _request(self, url):
                if "inlinecount" in url:
                    raise api_mod.HttpError(
                        400, url,
                        '{"error":"Bad Request","message":"Unexpected querystring '
                        'parameter","code":"INVALID_QUERY_PARAMETER"}')
                return super()._request(url)

        client = BadParameter(fixtures.TABLES, field_types=fixtures.FIELD_TYPES)
        result = pipeline.build(client, make_options())

        # Counting is optional, so the report still lands with real figures...
        self.assertEqual(result.ihp.statewide.ihp.total, 19000.0)
        # ...and the warning names the actual cause rather than blaming the
        # filter and silently widening the query.
        warnings = " ".join(result.warnings)
        self.assertIn("querystring", warnings)
        self.assertNotIn("compound cohort filter", warnings)

    def test_filter_complaint_still_triggers_the_widening_fallback(self):
        client = make_client(reject_compound_filters=True)
        result = pipeline.build(client, make_options())
        self.assertEqual(result.ihp.statewide.households, 5)
        self.assertTrue(any("compound cohort filter" in w for w in result.warnings))

    def test_classification_of_error_bodies(self):
        cases = [
            ('{"message":"Unexpected querystring parameter: \'$inlinecount\'"}', False),
            ('{"message":"Invalid operator in $filter"}', True),
            ('{"message":"Unknown column floodDamage"}', True),
            ("", True),
        ]
        for body, expected in cases:
            error = api_mod.HttpError(400, "u", body)
            self.assertIs(api_mod.looks_like_filter_rejection(error), expected, body)

    def test_count_uses_the_odata_spelling(self):
        client = make_client()
        client.count("NfipClaims", 3, "state eq 'LA'")
        self.assertTrue(any("allpages" in url for url in client.urls))
        self.assertFalse(any("inlinecount=all&" in url for url in client.urls))


class TestContextCounts(unittest.TestCase):
    def test_cohort_count_is_not_queried_twice(self):
        client = make_client()
        pipeline.build(client, make_options())
        schema = datasets.ihp_schema(client, 2)
        vocabulary = _vocabulary(client, schema)
        cohort = datasets.ihp_cohort_filter(
            schema, "LA", owner_only=True, flood_damage=True,
            insurance="uninsured", vocabulary=vocabulary)
        self.assertIn("ownRent", cohort)      # the filter really is narrowed
        counting = [u for u in client.urls
                    if "inlinecount" in u and urllib.parse.quote(cohort) in u]
        self.assertEqual(len(counting), 1, "the cohort was counted more than once")

    def test_each_count_is_reported_as_it_lands(self):
        messages = []
        client = make_client(progress=messages.append)
        pipeline.build(client, make_options())
        progress = [m for m in messages if "[" in m and "/5]" in m]
        self.assertEqual(len(progress), 5)
        self.assertTrue(any("already counted" in m for m in progress))

    def test_a_failed_pre_count_does_not_abort_the_report(self):
        """The pre-count only sizes a progress bar; losing it is not fatal."""
        class PreCountFails(FakeClient):
            def _request(self, url):
                if "inlinecount" in url and "floodInsurance" in url:
                    raise api_mod.HttpError(503, url, "service unavailable")
                return super()._request(url)

        client = PreCountFails(fixtures.TABLES, field_types=fixtures.FIELD_TYPES,
                               max_retries=1)
        result = pipeline.build(client, make_options())
        self.assertEqual(result.ihp.statewide.ihp.total, 19000.0)
        self.assertEqual(result.ihp.statewide.households, 5)
        self.assertTrue(any("pre-count failed" in w for w in result.warnings))

    def test_a_failed_context_count_does_not_abort_the_report(self):
        class CountsFail(FakeClient):
            """Fails the owner-registrations context count only."""

            def _request(self, url):
                if "inlinecount" in url and "ownRent" in url \
                        and "floodDamage" not in url:
                    raise api_mod.HttpError(500, url, "boom")
                return super()._request(url)

        client = CountsFail(fixtures.TABLES, field_types=fixtures.FIELD_TYPES,
                            max_retries=1)
        result = pipeline.build(client, make_options())
        self.assertEqual(result.ihp.statewide.ihp.total, 19000.0)
        self.assertIsNone(result.context["owner_registrations"])


class TestVocabulary(unittest.TestCase):
    """Filters must be written in the encoding the data actually uses.

    OpenFEMA stores tenure as "O"/"R". Asking for 'Owner' returns zero rows,
    which is indistinguishable in the output from a state with no owners --
    the failure mode this whole path exists to prevent.
    """

    def test_filter_uses_the_sampled_letter_code(self):
        client = make_client()
        schema = datasets.ihp_schema(client, 2)
        cohort = datasets.ihp_cohort_filter(
            schema, "LA", vocabulary=_vocabulary(client, schema))
        self.assertIn("ownRent eq 'O'", cohort)
        self.assertNotIn("'Owner'", cohort)

    def test_same_code_handles_a_spelled_out_encoding(self):
        spelled = [dict(row, ownRent={"O": "Owner", "R": "Renter"}[row["ownRent"]])
                   for row in fixtures.IHP_RECORDS]
        tables = dict(fixtures.TABLES,
                      IndividualsAndHouseholdsProgramValidRegistrations=spelled)
        client = FakeClient(tables, field_types=fixtures.FIELD_TYPES)
        schema = datasets.ihp_schema(client, 2)
        cohort = datasets.ihp_cohort_filter(
            schema, "LA", vocabulary=_vocabulary(client, schema))
        self.assertIn("ownRent eq 'Owner'", cohort)

        result = pipeline.build(client, make_options())
        self.assertEqual(result.ihp.statewide.households, 5)
        self.assertEqual(result.ihp.statewide.ihp.total, 19000.0)

    def test_boolean_flags_use_the_sampled_type(self):
        as_booleans = [dict(row,
                            floodDamage=bool(row["floodDamage"]),
                            floodInsurance=None if row["floodInsurance"] is None
                            else bool(row["floodInsurance"]))
                       for row in fixtures.IHP_RECORDS]
        tables = dict(fixtures.TABLES,
                      IndividualsAndHouseholdsProgramValidRegistrations=as_booleans)
        client = FakeClient(tables, field_types=fixtures.FIELD_TYPES)
        schema = datasets.ihp_schema(client, 2)
        cohort = datasets.ihp_cohort_filter(
            schema, "LA", insurance="uninsured",
            vocabulary=_vocabulary(client, schema))
        self.assertIn("floodDamage eq true", cohort)
        self.assertIn("floodInsurance eq false", cohort)

        result = pipeline.build(client, make_options())
        self.assertEqual(result.ihp.statewide.ihp.total, 19000.0)

    def test_empty_cohort_widens_instead_of_reporting_zero(self):
        class UnsampleableColumn(FakeClient):
            """Sampling comes back empty, so no cohort predicate can be built."""

            def _request(self, url):
                payload = super()._request(url)
                # Only the registration sample; the catalog also asks for
                # $top=1000 and must still read as published.
                if "%24top=1000" in url and "IndividualsAndHouseholds" in url:
                    for key in payload:
                        if key != "metadata":
                            payload[key] = []
                return payload

        client = UnsampleableColumn(fixtures.TABLES,
                                    field_types=fixtures.FIELD_TYPES)
        result = pipeline.build(client, make_options())
        # Widened to the whole state, then filtered locally: same answer.
        self.assertEqual(result.ihp.statewide.households, 5)
        self.assertEqual(result.ihp.statewide.ihp.total, 19000.0)
        self.assertEqual(result.ihp.rejections.not_owner, 1)

    def test_sampled_values_are_recorded_in_the_report(self):
        result = pipeline.build(make_client(), make_options())
        values = result.schema_notes["ihp_values"]
        self.assertEqual(set(values["ownRent"]), {"O", "R"})


class TestRareFlagValues(unittest.TestCase):
    """A flag absent from the sample must not drop the predicate."""

    def test_all_false_sample_still_filters_for_true(self):
        from collections import Counter
        client = make_client()
        schema = datasets.ihp_schema(client, 2)
        # What Mississippi actually returned: 1,000 rows, every one False.
        vocabulary = {"ownRent": Counter({"O": 75, "R": 925}),
                      "floodDamage": Counter({False: 1000}),
                      "floodInsurance": Counter({False: 957, True: 43})}
        cohort = datasets.ihp_cohort_filter(
            schema, "MS", insurance="uninsured", vocabulary=vocabulary)
        self.assertIn("floodDamage eq true", cohort)
        self.assertIn("floodInsurance eq false", cohort)
        self.assertIn("ownRent eq 'O'", cohort)

    def test_integer_flags_infer_the_integer_literal(self):
        from collections import Counter
        client = make_client()
        schema = datasets.ihp_schema(client, 2)
        cohort = datasets.ihp_cohort_filter(
            schema, "MS", insurance="uninsured",
            vocabulary={"ownRent": Counter({"O": 10}),
                        "floodDamage": Counter({0: 1000}),
                        "floodInsurance": Counter({0: 990, 1: 10})})
        self.assertIn("floodDamage eq 1", cohort)
        self.assertIn("floodInsurance eq 0", cohort)

    def test_unknown_string_vocabulary_drops_the_predicate_rather_than_guessing(self):
        from collections import Counter
        client = make_client()
        schema = datasets.ihp_schema(client, 2)
        cohort = datasets.ihp_cohort_filter(
            schema, "MS", vocabulary={"floodDamage": Counter({"No": 1000})})
        self.assertNotIn("floodDamage", cohort)


class TestNumericIdPaging(unittest.TestCase):
    """`id` is numeric in some datasets; quoting it is rejected outright."""

    def _numeric_tables(self):
        claims = [dict(row, id=1000 + index)
                  for index, row in enumerate(fixtures.NFIP_RECORDS)]
        return dict(fixtures.TABLES, NfipClaims=claims)

    def test_numeric_ids_page_unquoted(self):
        class StrictNumericId(FakeClient):
            def _request(self, url):
                if "id%20gt%20%27" in url:      # id gt '...'
                    raise api_mod.HttpError(
                        400, url,
                        '{"error":[{"code":"OF_OQP_002","message":"Invalid data '
                        'type of: String for id"}]}')
                return super()._request(url)

        client = StrictNumericId(self._numeric_tables(),
                                 field_types=fixtures.FIELD_TYPES, page_size=2)
        rows = list(client.records("NfipClaims", 3, filter="state eq 'LA'"))
        self.assertEqual(len(rows), 7)
        self.assertEqual(len({r["id"] for r in rows}), 7)

    def test_quoted_retry_when_the_column_is_really_text(self):
        """JSON can hand back a number for a column the API treats as text."""

        class StrictTextId(FakeClient):
            def _request(self, url):
                if "id%20gt%20" in url and "id%20gt%20%27" not in url:
                    raise api_mod.HttpError(
                        400, url, '{"message":"Invalid data type of: Number for id"}')
                return super()._request(url)

        messages = []
        client = StrictTextId(self._numeric_tables(),
                              field_types=fixtures.FIELD_TYPES, page_size=2,
                              progress=messages.append)
        rows = list(client.records("NfipClaims", 3, filter="state eq 'LA'"))
        self.assertEqual(len(rows), 7)
        self.assertEqual(len({r["id"] for r in rows}), 7)
        self.assertTrue(any("quoted literal" in m for m in messages))


class TestPowerQueryParity(unittest.TestCase):
    """Parity with the reference Power Query filter the user validated against:

        Table.SelectRows(source, each
            [damagedStateAbbreviation] = "MS" and [ownRent] = "O"
            and [floodDamage] = 1 and [floodInsurance] = 0)

    In M, comparing null to a value yields null, and SelectRows keeps only
    rows that evaluate to true -- so nulls are dropped on every clause. The
    tool's default cohort must select exactly the same rows.
    """

    @staticmethod
    def power_query_predicate(row, state):
        def equals(value, expected):
            if value is None:                     # null = x  ->  null, not true
                return False
            if isinstance(value, bool):           # the API sends bools for 1/0
                return value == bool(expected)
            return value == expected

        return (equals(row.get("damagedStateAbbreviation"), state)
                and equals(row.get("ownRent"), "O")
                and equals(row.get("floodDamage"), 1)
                and equals(row.get("floodInsurance"), 0))

    def _reference_ids(self, rows, state):
        return {row["id"] for row in rows
                if self.power_query_predicate(row, state)}

    def test_same_rows_as_the_power_query_filter(self):
        client = make_client()
        result = pipeline.build(client, make_options())
        expected = self._reference_ids(fixtures.IHP_RECORDS, "LA")
        self.assertEqual(result.ihp.statewide.households, len(expected))
        self.assertEqual(
            sum(bucket.households for bucket in result.ihp.by_disaster.values()),
            len(expected))

    def test_parity_holds_when_flags_arrive_as_booleans(self):
        as_booleans = [dict(row,
                            floodDamage=bool(row["floodDamage"]),
                            floodInsurance=None if row["floodInsurance"] is None
                            else bool(row["floodInsurance"]))
                       for row in fixtures.IHP_RECORDS]
        tables = dict(fixtures.TABLES,
                      IndividualsAndHouseholdsProgramValidRegistrations=as_booleans)
        result = pipeline.build(
            FakeClient(tables, field_types=fixtures.FIELD_TYPES), make_options())
        self.assertEqual(result.ihp.statewide.households,
                         len(self._reference_ids(as_booleans, "LA")))

    def test_null_insurance_is_excluded_by_default_as_in_power_query(self):
        null_rows = [r["id"] for r in fixtures.IHP_RECORDS
                     if r["floodInsurance"] is None]
        self.assertEqual(null_rows, ["r06"], "fixture must have one null-insurance row")

        # Widen the query so the record actually reaches the client-side check,
        # rather than being filtered out by the API before we can see it.
        result = pipeline.build(make_client(reject_compound_filters=True),
                                make_options())
        self.assertEqual(result.ihp.rejections.unknown_insurance, 1)
        self.assertEqual(result.ihp.statewide.households,
                         len(self._reference_ids(fixtures.IHP_RECORDS, "LA")))

    def test_counting_unknown_insurance_as_uninsured_deviates_deliberately(self):
        strict = pipeline.build(make_client(), make_options())
        loose = pipeline.build(
            make_client(), make_options(cohort_unknown_insurance="uninsured"))
        self.assertEqual(strict.ihp.statewide.households, 5)
        self.assertEqual(loose.ihp.statewide.households, 6)


class TestTransientNetworkFailures(unittest.TestCase):
    """A cut-off response is transient and must be retried, not fatal."""

    def test_incomplete_read_is_retried(self):
        import http.client

        state = {"failures": 2}

        class Flaky(FakeClient):
            def _request(self, url):
                if "NfipClaims" in url and state["failures"]:
                    state["failures"] -= 1
                    raise http.client.IncompleteRead(b"partial")
                return super()._request(url)

        messages = []
        client = Flaky(fixtures.TABLES, field_types=fixtures.FIELD_TYPES,
                       page_size=3, max_retries=4, progress=messages.append)
        client.timeout = 0
        with unittest.mock.patch("time.sleep"):
            rows = list(client.records("NfipClaims", 3, filter="state eq 'LA'"))
        self.assertEqual(len(rows), 7)
        self.assertTrue(any("retry" in m for m in messages))

    def test_incomplete_read_names_the_cause(self):
        import http.client

        class AlwaysTruncates(FakeClient):
            def _request(self, url):
                raise http.client.IncompleteRead(b"partial")

        client = AlwaysTruncates(fixtures.TABLES, field_types=fixtures.FIELD_TYPES,
                                 max_retries=1)
        with self.assertRaises(api_mod.OpenFemaError) as caught:
            client.get("https://example.invalid/x")
        self.assertIn("IncompleteRead", str(caught.exception))

    def test_page_size_shrinks_when_a_page_keeps_failing(self):
        import http.client

        class TooBig(FakeClient):
            """Fails any request asking for more than 500 rows."""

            def _request(self, url):
                match = re.search(r"%24top=(\d+)", url)
                if match and int(match.group(1)) > 500:
                    raise http.client.IncompleteRead(b"partial")
                return super()._request(url)

        messages = []
        client = TooBig(fixtures.TABLES, field_types=fixtures.FIELD_TYPES,
                        page_size=4000, max_retries=2, progress=messages.append)
        with unittest.mock.patch("time.sleep"):
            rows = list(client.records("NfipClaims", 3, filter="state eq 'LA'"))
        self.assertEqual(len(rows), 7)
        self.assertTrue(any("rows per request" in m for m in messages))

    def test_cached_pages_let_an_interrupted_pull_resume(self):
        import http.client
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            class DiesOnThirdPage(FakeClient):
                def __init__(self, *args, **kwargs):
                    super().__init__(*args, **kwargs)
                    self.pages = 0

                def _request(self, url):
                    if "%24top=2" in url:
                        self.pages += 1
                        if self.pages > 2:
                            raise http.client.IncompleteRead(b"partial")
                    return super()._request(url)

            first = DiesOnThirdPage(fixtures.TABLES, field_types=fixtures.FIELD_TYPES,
                                    page_size=2, max_retries=1, cache_dir=tmp,
                                    use_cache=True)
            with unittest.mock.patch("time.sleep"):
                with self.assertRaises(api_mod.OpenFemaError):
                    list(first.records("NfipClaims", 3, filter="state eq 'LA'"))

            # A fresh run replays the completed pages from cache and only asks
            # the server for what it never received.
            second = FakeClient(fixtures.TABLES, field_types=fixtures.FIELD_TYPES,
                                page_size=2, cache_dir=tmp, use_cache=True)
            rows = list(second.records("NfipClaims", 3, filter="state eq 'LA'"))
            self.assertEqual(len(rows), 7)
            self.assertGreaterEqual(second.cache_hits, 2)


class TestDollarBasisIsStated(unittest.TestCase):
    """A shared page must say, unmissably, which dollars it is quoting."""

    def _html(self, **overrides):
        return report.render(
            pipeline.build(make_client(), make_options(**overrides)), "html")

    def test_adjusted_page_names_the_base_year(self):
        page = self._html(deflator=cpi.Deflator(2024))
        self.assertIn('class="basis real"', page)
        self.assertIn("Constant 2024 dollars", page)
        self.assertNotIn("NOT adjusted", page)

    def test_unadjusted_page_says_so_prominently(self):
        page = self._html()
        self.assertIn('class="basis nominal"', page)
        self.assertIn("NOT adjusted for inflation", page)

    def test_provisional_index_is_flagged(self):
        self.assertIn("provisional", self._html(deflator=cpi.Deflator(2025)))

    def test_declaration_table_repeats_the_basis(self):
        page = self._html(deflator=cpi.Deflator(2024))
        config = _page_config(page)
        self.assertEqual(config["payloads"]["primary"]["basis"],
                         "Constant 2024 dollars (CPI-U)")

    def test_basis_appears_in_every_text_format(self):
        for fmt, needle in (("text", "constant 2024 dollars"),
                            ("md", "Constant 2024 dollars")):
            built = pipeline.build(make_client(),
                                   make_options(deflator=cpi.Deflator(2024)))
            self.assertIn(needle, report.render(built, fmt), fmt)


class TestStateCostShare(unittest.TestCase):
    """ONA carries a 25% non-federal share; HA is fully federal."""

    def setUp(self):
        self.report = pipeline.build(make_client(), make_options())

    def test_baseline_is_a_quarter_of_ona_and_none_of_ha(self):
        stats = self.report.ihp.statewide
        self.assertEqual(stats.ona.total, 4000.0)
        self.assertEqual(stats.ha.total, 15000.0)
        self.assertAlmostEqual(self.report.state_cost_share(), 1000.0)

    def test_scenarios_scale_from_the_baseline(self):
        rows = {row["key"]: row for row in self.report.cost_share_table()}
        self.assertAlmostEqual(rows["today"]["state_cost"], 1000.0)
        self.assertAlmostEqual(rows["ona_50"]["state_cost"], 2000.0)
        self.assertAlmostEqual(rows["ona_50"]["multiple_of_today"], 2.0)
        # HA matched at 25% adds a quarter of the much larger HA total.
        self.assertAlmostEqual(rows["ha_matched"]["state_cost"], 1000.0 + 3750.0)
        # Withdrawal puts the entire IHP award on the state.
        self.assertAlmostEqual(rows["no_ihp"]["state_cost"], 19000.0)

    def test_per_disaster_share_sums_to_the_statewide_share(self):
        rows = self.report.disaster_rows()
        self.assertAlmostEqual(sum(r["ona_state_share"] for r in rows),
                               self.report.state_cost_share())

    def test_custom_share_is_marked_non_statutory(self):
        from fema_flood.costshare import CostShare
        custom = CostShare(ona_state_share=0.4)
        self.assertFalse(custom.is_statutory)
        self.assertIn("non-statutory", custom.describe())
        report_ = pipeline.build(make_client(),
                                 make_options(cost_share=custom))
        self.assertAlmostEqual(report_.state_cost_share(), 1600.0)

    def test_scenarios_can_be_suppressed(self):
        from fema_flood.costshare import CostShare
        built = pipeline.build(
            make_client(),
            make_options(cost_share=CostShare(include_scenarios=False)))
        self.assertEqual([r["key"] for r in built.cost_share_table()], ["today"])

    def test_every_format_states_the_share_and_its_scope(self):
        for fmt in ("text", "md", "html"):
            # Text output wraps, so compare on collapsed whitespace.
            output = " ".join(report.render(self.report, fmt)
                              .replace("&#x27;", "'").split())
            self.assertIn("42 U.S.C. 5174(g)", output, fmt)
            self.assertIn("not the state's whole IHP caseload", output, fmt)

    def test_csv_columns_stay_aligned(self):
        import csv as csv_module
        rows = list(csv_module.reader(io.StringIO(report.render(self.report, "csv"))))
        self.assertTrue(all(len(row) == len(rows[0]) for row in rows))
        total = dict(zip(rows[0], rows[-1]))
        self.assertEqual(float(total["ona_state_share"]), 1000.0)

    def test_json_records_the_basis(self):
        payload = json.loads(report.render(self.report, "json"))
        share = payload["state_cost_share"]
        self.assertAlmostEqual(share["today"], 1000.0)
        self.assertIn("5174(g)", share["basis"])
        self.assertEqual(len(share["scenarios"]), 4)


class TestDollarBasisToggle(unittest.TestCase):
    """The page carries both bases so a reader can switch without a re-run."""

    def setUp(self):
        client = make_client()
        self.real = pipeline.build(client, make_options(deflator=cpi.Deflator(2024)))
        self.nominal = pipeline.build(client, make_options())

    def test_no_toggle_when_only_one_basis_is_supplied(self):
        page = report.render(self.real, "html")
        self.assertNotIn('id="toggle"', page)
        self.assertIn('"hasAlternate": false', page)

    def test_both_bases_are_embedded(self):
        page = report.render(self.real, "html", alternate=self.nominal)
        config = _page_config(page)
        self.assertTrue(config["hasAlternate"])
        self.assertEqual(config["primaryShortBasis"], "2024 dollars")
        self.assertEqual(config["altShortBasis"], "nominal dollars")
        primary = {d["dr"]: d["ihpTotal"]
                   for d in config["payloads"]["primary"]["disasters"]}
        alt = {d["dr"]: d["ihpTotal"]
               for d in config["payloads"]["alt"]["disasters"]}
        self.assertEqual(alt[1603], 8000.0)              # nominal
        self.assertGreater(primary[1603], alt[1603])     # lifted to 2024 dollars

    def test_payload_carries_only_additive_quantities(self):
        """Medians cannot be re-derived from sums, so they must not be shipped."""
        config = _page_config(report.render(self.real, "html"))
        for disaster in config["payloads"]["primary"]["disasters"]:
            self.assertNotIn("median", " ".join(disaster).lower())

    def test_year_slider_is_offered_only_with_more_than_one_year(self):
        page = report.render(self.real, "html")
        self.assertIn('id="since"', page)
        self.assertEqual(_page_config(page)["years"], [2005, 2016])

        single = pipeline.build(make_client(), make_options(min_year=2016))
        self.assertNotIn('id="since"', report.render(single, "html"))

    def test_undated_declarations_are_counted_for_the_all_years_case(self):
        config = _page_config(report.render(self.real, "html"))
        self.assertEqual(config["undated"], 1)           # DR 9999

    def test_alternate_basis_chosen_for_a_nominal_report_is_a_final_cpi_year(self):
        from fema_flood.cli import _other_basis
        other = _other_basis(cpi.Deflator())
        self.assertTrue(other.active)
        self.assertNotIn(other.base_year, cpi.PROVISIONAL_YEARS)
        self.assertIsNone(_other_basis(cpi.Deflator(2024)).base_year)

    def test_second_pass_costs_no_extra_requests(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            client = make_client(cache_dir=tmp, use_cache=True)
            pipeline.build(client, make_options(deflator=cpi.Deflator(2024)))
            after_first = client.requests_made
            pipeline.build(client, make_options())
            self.assertEqual(client.requests_made, after_first)


class TestPageScriptArithmetic(unittest.TestCase):
    """Run the real page script and check it agrees with the Python.

    The slider and toggle recompute totals in the browser, so the page could
    drift from the CSV and JSON without anyone noticing. This executes the
    shipped script against the shipped payload and compares the figures it
    produces to the ones the pipeline computed.
    """

    HARNESS = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "run_page_script.cjs")

    @classmethod
    def setUpClass(cls):
        import shutil
        if not shutil.which("node"):
            raise unittest.SkipTest("node is not available")
        client = make_client()
        cls.real = pipeline.build(client, make_options(deflator=cpi.Deflator(2024)))
        cls.nominal = pipeline.build(client, make_options())
        cls.page = report.render(cls.real, "html", alternate=cls.nominal)

    def run_page(self, *args):
        import subprocess
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as fh:
            fh.write(self.page)
            path = fh.name
        try:
            result = subprocess.run(["node", self.HARNESS, path, *args],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        finally:
            os.unlink(path)

    def test_default_view_matches_the_server_side_figures(self):
        page = self.run_page()
        self.assertEqual(page["cell:flood.households"], report.count(
            self.real.ihp.statewide.households))
        self.assertEqual(page["cell:flood.ihpTotal"], report.money(
            self.real.ihp.statewide.ihp.total))
        self.assertEqual(page["ihpMean"], report.money(self.real.ihp_mean()))
        self.assertEqual(page["nfipMean"], report.money(self.real.nfip_mean()))
        self.assertEqual(page["heroGap"], report.money(self.real.gap_per_household()))
        self.assertEqual(page["aggregateGap"], report.money(self.real.aggregate_gap()))
        self.assertEqual(page["stateShare"], report.money(
            self.real.state_cost_share()))

    def test_toggling_reproduces_the_nominal_report(self):
        page = self.run_page("", "toggle")
        self.assertEqual(page["cell:flood.ihpTotal"], report.money(
            self.nominal.ihp.statewide.ihp.total))
        self.assertEqual(page["heroGap"], report.money(self.nominal.gap_per_household()))
        self.assertIn("Nominal dollars", page["basis"])

    def test_year_filter_matches_a_pipeline_run_with_the_same_cutoff(self):
        """The slider must agree with `--since`, not merely look plausible."""
        page = self.run_page("2016")
        equivalent = pipeline.build(
            make_client(), make_options(deflator=cpi.Deflator(2024), min_year=2016))
        self.assertEqual(page["cell:flood.households"],
                         report.count(equivalent.ihp.statewide.households))
        self.assertEqual(page["cell:flood.ihpTotal"],
                         report.money(equivalent.ihp.statewide.ihp.total))
        self.assertEqual(page["ihpMean"], report.money(equivalent.ihp_mean()))
        self.assertEqual(page["stateShare"],
                         report.money(equivalent.state_cost_share()))
        # The NFIP side must move with the slider too, or the gap is computed
        # from a full claim history against a truncated aid history.
        self.assertEqual(page["nfipMean"], report.money(equivalent.nfip_mean()))
        self.assertEqual(page["heroGap"],
                         report.money(equivalent.gap_per_household()))
        self.assertEqual(page["aggregateGap"],
                         report.money(equivalent.aggregate_gap()))
        self.assertNotEqual(page["nfipMean"],
                            report.money(self.real.nfip_mean()))
        self.assertEqual(page["tableRows"], 1)
        self.assertEqual(page["sinceLabel"], "2016")

    def test_filtered_caption_says_what_is_shown(self):
        self.assertIn("declarations beginning 2016 or later",
                      self.run_page("2016")["caption"])
        self.assertIn("no declaration date", self.run_page()["caption"])

    def test_cost_share_rows_survive_filtering(self):
        self.assertEqual(self.run_page("2016")["shareRows"], 4)

    def test_non_flood_pot_rows_match_the_pipeline(self):
        page = self.run_page()
        other = self.real.home_insurance.other_peril.statewide
        self.assertEqual(page["cell:other.households"], report.count(other.households))
        self.assertEqual(page["cell:other.ihpTotal"], report.money(other.ihp.total))
        self.assertEqual(page["cell:other.onaTotal"], report.money(other.ona.total))
        self.assertEqual(page["cell:other.awarded"], "100%")     # r05 was paid
        self.assertEqual(page["cell:both.awarded"], "83%")       # 5 of 6
        flood = self.real.ihp.statewide
        self.assertEqual(page["cell:both.households"],
                         report.count(flood.households + other.households))
        self.assertEqual(page["cell:both.ihpTotal"],
                         report.money(flood.ihp.total + other.ihp.total))
        # Section 2 carries the flood, non-flood and combined shares per row.
        self.assertIn(report.money(self.real.non_flood_state_share()), page["shareHtml"])
        self.assertIn(report.money(self.real.combined_state_share()), page["shareHtml"])
        self.assertIn(report.money(self.real.combined_state_share()), page["shareintro"])

    def test_non_flood_pot_follows_the_slider(self):
        equivalent = pipeline.build(
            make_client(), make_options(deflator=cpi.Deflator(2024), min_year=2016))
        page = self.run_page("2016")
        other = equivalent.home_insurance.other_peril.statewide
        self.assertEqual(page["cell:other.ihpTotal"], report.money(other.ihp.total))
        self.assertIn(report.money(equivalent.combined_state_share()), page["shareintro"])

    def test_non_flood_pot_switches_dollar_basis(self):
        nominal = self.run_page("", "toggle")
        other = self.nominal.home_insurance.other_peril.statewide
        self.assertEqual(nominal["cell:other.ihpTotal"], report.money(other.ihp.total))

    def test_nfip_note_names_the_date_field_it_filtered_on(self):
        filtered = self.run_page("2016")
        self.assertIn("date of loss from 2016 onward", filtered["note:nfipMean"])
        # Unfiltered, it names the period it was aligned to rather than
        # implying every claim on file.
        self.assertIn("date of loss 2005\u20132016, the years the registrations cover",
                      self.run_page()["note:nfipMean"])


class TestYearRangeAppliesToBothSides(unittest.TestCase):
    """A year range must narrow claims as well as registrations."""

    def test_library_callers_get_the_same_defaulting_as_the_cli(self):
        options = make_options(min_year=2016, max_year=2020)
        self.assertEqual(options.nfip.min_year, 2016)
        self.assertEqual(options.nfip.max_year, 2020)

    def test_an_explicit_claim_range_is_not_overridden(self):
        options = make_options(min_year=2016, nfip_min_year=1990)
        self.assertEqual(options.nfip.min_year, 1990)

    def test_filtering_moves_both_sides(self):
        everything = pipeline.build(make_client(), make_options())
        recent = pipeline.build(make_client(), make_options(min_year=2016))
        self.assertNotEqual(everything.nfip.paid.n, recent.nfip.paid.n)
        self.assertNotEqual(everything.nfip_mean(), recent.nfip_mean())
        # The 2005 claims are gone from the later view.
        self.assertNotIn(2005, recent.nfip.by_year)
        self.assertIn(2005, everything.nfip.by_year)


class TestUninsuredHomeowners(unittest.TestCase):
    """Owner-occupants with no homeowners policy, split by whether HO applies."""

    @classmethod
    def setUpClass(cls):
        cls.report = pipeline.build(make_client(), make_options())

    def test_cohort_is_not_conditioned_on_flood_damage(self):
        client = make_client()
        schema = datasets.ihp_schema(client, 2)
        query = datasets.uninsured_owner_filter(
            schema, "LA", vocabulary=_vocabulary(client, schema))
        self.assertIn("homeOwnersInsurance eq 0", query)
        self.assertIn("ownRent eq 'O'", query)
        self.assertNotIn("floodDamage", query)

    def test_membership_and_totals(self):
        home = self.report.home_insurance
        # r01 r03 r05 r07 r09 -- r02/r08 are insured, r06 unknown, r04 a renter.
        self.assertEqual(home.all.statewide.households, 5)
        self.assertEqual(home.all.statewide.ihp.total, 41900.0)
        self.assertEqual(home.all.statewide.ha.total, 39000.0)
        self.assertEqual(home.all.statewide.ona.total, 2900.0)

    def test_split_by_peril(self):
        home = self.report.home_insurance
        self.assertEqual(home.flood_damaged.statewide.households, 4)
        self.assertEqual(home.flood_damaged.statewide.ihp.total, 41000.0)
        self.assertEqual(home.other_peril.statewide.households, 1)
        self.assertEqual(home.other_peril.statewide.ihp.total, 900.0)
        self.assertEqual(
            home.flood_damaged.statewide.ihp.total
            + home.other_peril.statewide.ihp.total,
            home.all.statewide.ihp.total)

    def test_it_is_a_different_population_from_the_flood_cohort(self):
        """The two cohorts overlap but are not the same rows; never sum them."""
        self.assertEqual(self.report.ihp.statewide.households, 5)
        self.assertEqual(self.report.ihp.statewide.ihp.total, 19000.0)
        self.assertNotEqual(self.report.home_insurance.all.statewide.ihp.total,
                            self.report.ihp.statewide.ihp.total)

    def test_unknown_home_insurance_is_excluded_by_default(self):
        self.assertEqual(self.report.home_insurance.rejections.unknown_insurance, 0)
        widened = pipeline.build(make_client(reject_compound_filters=True),
                                 make_options())
        self.assertEqual(widened.home_insurance.rejections.unknown_insurance, 1)
        self.assertEqual(widened.home_insurance.all.statewide.ihp.total, 41900.0)

    def test_counting_unknown_as_uninsured_widens_it(self):
        from fema_flood.analysis import HomeInsuranceOptions
        widened = pipeline.build(
            make_client(),
            make_options(home_insurance=HomeInsuranceOptions(
                unknown_insurance="uninsured")))
        self.assertEqual(widened.home_insurance.all.statewide.households, 6)

    def test_can_be_skipped(self):
        from fema_flood.analysis import HomeInsuranceOptions
        built = pipeline.build(
            make_client(),
            make_options(home_insurance=HomeInsuranceOptions(enabled=False)))
        self.assertIsNone(built.home_insurance)

    def test_missing_field_is_reported_not_silently_zero(self):
        trimmed = [{k: v for k, v in row.items() if k != "homeOwnersInsurance"}
                   for row in fixtures.IHP_RECORDS]
        types = dict(fixtures.FIELD_TYPES)
        types[datasets.IHP_DATASET] = {
            k: v for k, v in fixtures.IHP_FIELDS.items()
            if k != "homeOwnersInsurance"}
        tables = dict(fixtures.TABLES,
                      IndividualsAndHouseholdsProgramValidRegistrations=trimmed)
        built = pipeline.build(FakeClient(tables, field_types=types), make_options())
        self.assertIsNone(built.home_insurance)
        self.assertTrue(any("no homeowners-insurance field" in w
                            for w in built.warnings))

    def test_every_format_states_the_flood_exclusion(self):
        # The exclusion has to be stated wherever the figure appears, or the
        # blended number reads as "insurance would have covered all of it".
        for fmt in ("text", "md", "html"):
            output = " ".join(report.render(self.report, fmt)
                              .replace("&#x27;", "'").split()).lower()
            self.assertIn("homeowners policy excludes flood", output, fmt)
            self.assertIn("no homeowners insurance", output, fmt)

    def test_text_and_markdown_carry_both_halves(self):
        # The HTML page fills its figures in from the embedded payload, so its
        # numbers are checked by the page-script tests, not the static markup.
        for fmt in ("text", "md"):
            output = report.render(self.report, fmt)
            self.assertIn("$900", output, fmt)        # non-flood half
            self.assertIn("$41,000", output, fmt)     # flood half
            self.assertIn("$41,900", output, fmt)     # the cohort total

    def test_dedicated_csv_keeps_the_cohorts_apart(self):
        import csv as csv_module
        rows = list(csv_module.reader(
            io.StringIO(report.render(self.report, "home-insurance-csv"))))
        self.assertTrue(all(len(r) == len(rows[0]) for r in rows))
        total = dict(zip(rows[0], rows[-1]))
        self.assertEqual(float(total["ihp_total"]), 41900.0)
        self.assertEqual(float(total["other_peril_ihp_total"]), 900.0)
        self.assertEqual(float(total["ona_state_share"]), 725.0)
        # The flood CSV is untouched by the second cohort.
        flood = list(csv_module.reader(io.StringIO(report.render(self.report, "csv"))))
        self.assertEqual(float(dict(zip(flood[0], flood[-1]))["ihp_total"]), 19000.0)

    def test_non_flood_pot_state_share_and_the_disjoint_sum(self):
        # r05 is the only non-flood member: HA 0, ONA 900 -> 25% is 225.
        self.assertAlmostEqual(self.report.non_flood_state_share(), 225.0)
        # Flood cohort share is 1,000; the pots are disjoint, so they add.
        self.assertAlmostEqual(self.report.combined_state_share(), 1225.0)
        rows = {r["key"]: r for r in self.report.non_flood_cost_share_table()}
        self.assertAlmostEqual(rows["today"]["state_cost"], 225.0)
        self.assertAlmostEqual(rows["no_ihp"]["state_cost"], 900.0)

    def test_disjointness_holds_on_the_data(self):
        """No registration can be in both the flood cohort and the non-flood pot."""
        flood_cohort = {r["id"] for r in fixtures.IHP_RECORDS
                        if r["ownRent"] == "O" and r["floodDamage"] == 1
                        and r["floodInsurance"] == 0 and r["damagedStateAbbreviation"] == "LA"}
        non_flood_pot = {r["id"] for r in fixtures.IHP_RECORDS
                         if r["ownRent"] == "O" and r["floodDamage"] == 0
                         and r["homeOwnersInsurance"] == 0}
        self.assertFalse(flood_cohort & non_flood_pot)
        self.assertEqual(len(non_flood_pot), 1)

    def test_every_format_states_the_non_flood_state_share(self):
        share = report.money(self.report.non_flood_state_share())
        combined = report.money(self.report.combined_state_share())
        for fmt in ("text", "md"):
            output = report.render(self.report, fmt)
            self.assertIn(share, output, fmt)
            self.assertIn(combined, output, fmt)
        payload = json.loads(report.render(self.report, "json"))
        self.assertEqual(payload["uninsured_homeowners"]["other_peril_state_share"], 225.0)
        self.assertEqual(payload["uninsured_homeowners"]["combined_state_share_both_pots"], 1225.0)
        import csv as csv_module
        rows = list(csv_module.reader(
            io.StringIO(report.render(self.report, "home-insurance-csv"))))
        self.assertTrue(all(len(r) == len(rows[0]) for r in rows))
        self.assertEqual(float(dict(zip(rows[0], rows[-1]))["other_peril_state_share"]), 225.0)

    def test_json_reports_both_cohorts(self):
        payload = json.loads(report.render(self.report, "json"))
        self.assertEqual(payload["ihp"]["statewide"]["ihp"]["total"], 19000.0)
        home = payload["uninsured_homeowners"]
        self.assertEqual(home["statewide"]["ihp"]["total"], 41900.0)
        self.assertEqual(home["other_peril"]["ihp"]["total"], 900.0)

    def test_page_payload_carries_the_cohort_split(self):
        config = _page_config(report.render(self.report, "html"))
        rows = config["payloads"]["primary"]["homeInsurance"]
        self.assertEqual(sum(r["ihpTotal"] for r in rows), 41900.0)
        self.assertEqual(sum(r["otherIhpTotal"] for r in rows), 900.0)
        self.assertEqual(sum(r["floodIhpTotal"] for r in rows), 41000.0)


class TestStoryStructure(unittest.TestCase):
    """The page must argue, not just report: order, hero, comparison, limits."""

    @classmethod
    def setUpClass(cls):
        client = make_client()
        cls.real = pipeline.build(client, make_options(deflator=cpi.Deflator(2024)))
        cls.nominal = pipeline.build(client, make_options())
        cls.page = report.render(cls.real, "html", alternate=cls.nominal)

    def test_sections_run_in_story_order(self):
        steps = re.findall(r'<p class="step">([^<]*)</p>', self.page)
        self.assertEqual([s.split(" ")[0] for s in steps], ["1", "2", "3", "4", "5"])
        # State-first, both pots in the first two sections, then the flood
        # comparison, then the evidence. No separate section for the non-flood pot.
        self.assertIn("Who the state is paying for", steps[0])
        self.assertIn("The state is already paying", steps[1])
        self.assertIn("Aid versus insurance", steps[2])
        self.assertIn("The gap", steps[3])
        self.assertIn("Evidence", steps[4])
        self.assertNotIn("The bigger picture", self.page)

    def test_both_pots_sit_in_sections_one_and_two(self):
        self.assertIn('data-cell="other.ihpTotal"', self.page)
        self.assertIn('data-cell="both.ihpTotal"', self.page)
        self.assertIn('<th class="n">Non-flood pot</th>', self.page)
        self.assertIn('<th class="n">Both</th>', self.page)

    def test_gap_section_says_why_it_is_flood_only(self):
        self.assertIn("Flood cohort only. NFIP claims are public data", self.page)
        self.assertIn("No equivalent public record exists for homeowners-insurance",
                      self.page)

    def test_framing_says_ihp_is_one_program_and_a_floor(self):
        for fmt in ("text", "md", "html"):
            output = " ".join(report.render(self.real, fmt).split())
            self.assertIn("one of several ways a state ends up paying", output, fmt)
            self.assertIn("a floor for that cost", output, fmt)

    def test_review_note_is_general_by_default_and_replaceable(self):
        config = _page_config(self.page)
        self.assertIn("FEMA Review Council", config["payloads"]["primary"]["reviewNote"])
        custom = pipeline.build(make_client(), make_options(
            review_note="Per the Council's final report, section 3."))
        page = report.render(custom, "html")
        self.assertIn("Per the Council", _page_config(page)["payloads"]["primary"]["reviewNote"])

    def test_exactly_one_hero_figure_and_it_is_the_gap(self):
        self.assertEqual(self.page.count('class="hero"'), 1)
        self.assertIn('id="heroGap"', self.page)

    def test_comparison_chart_has_legend_and_both_series(self):
        self.assertIn('class="legend"', self.page)
        self.assertEqual(self.page.count('class="sw s1"'), 1)
        self.assertEqual(self.page.count('class="sw s2"'), 1)
        self.assertIn('id="barIhp"', self.page)
        self.assertIn('id="barNfip"', self.page)
        # Validated categorical pair, both modes, never the page's green.
        self.assertIn("--series-1:#2a78d6;--series-2:#eb6834", self.page)
        self.assertIn("--series-1:#3987e5;--series-2:#d95926", self.page)

    def test_limits_are_a_titled_section_not_a_footer(self):
        self.assertIn("What this shows, and what it does not", self.page)
        self.assertIn('class="limits"', self.page)
        self.assertIn("not a random draw", self.page)

    def test_headline_is_a_claim_with_the_ratio(self):
        text = report.headline(self.real)
        # State first, both pots, then the flood comparison.
        self.assertTrue(text.startswith("Louisiana already pays for uninsured homes"))
        self.assertIn(report.money(self.real.combined_state_share()), text)
        self.assertIn("non-flood damage", text)
        self.assertIn("times as much", text)
        self.assertIn(report.money(self.real.gap_per_household()), text)
        # The same sentence leads the text and Markdown outputs.
        self.assertIn("times as much", report.render(self.real, "text"))
        self.assertIn("times as much", report.render(self.real, "md"))

    def test_headline_without_nfip_makes_no_comparison(self):
        built = pipeline.build(make_client(), make_options(skip_nfip=True))
        self.assertNotIn("times as much", report.headline(built))


class TestStoryArithmetic(TestPageScriptArithmetic):
    """The in-page story elements agree with the pipeline as the state changes."""

    def test_hero_is_the_flood_gap_from_the_pipeline(self):
        page = self.run_page()
        self.assertEqual(page["heroGap"], report.money(self.real.gap_per_household()))
        self.assertIn("Across 5 households", page["heroSub"])

    def test_bars_are_proportional_and_labelled(self):
        page = self.run_page()
        ihp = float(page["barIhpWidth"].rstrip("%"))
        nfip = float(page["barNfipWidth"].rstrip("%"))
        self.assertEqual(nfip, 78.0)                      # the longer bar caps the track
        self.assertAlmostEqual(ihp / nfip,
                               self.real.ihp_mean() / self.real.nfip_mean(), places=4)
        self.assertEqual(page["barIhpVal"], report.money(self.real.ihp_mean()))
        self.assertEqual(page["barNfipVal"], report.money(self.real.nfip_mean()))
        self.assertIn("FEMA IHP", page["barIhpAria"])
        self.assertIn("including those paid nothing", page["barIhpTip"])

    def test_caption_states_the_ratio(self):
        ratio = self.real.nfip_mean() / self.real.ihp_mean()
        self.assertIn("%.0f times" % ratio, self.run_page()["comparecaption"])

    def test_story_text_follows_the_slider(self):
        page = self.run_page("2016")
        self.assertIn("since 2016", page["comparecaption"])
        self.assertIn("Across both pots since 2016", page["shareintro"])
        self.assertIn("does not pay for what insurance covers", page["shareintro"])
        # Section 2 advances from the lede's figure instead of repeating it.
        self.assertNotIn("already pays for uninsured homes", page["shareintro"])
        self.assertIn("since 2016", page["lede"])
        self.assertTrue(page["lede"].startswith("Louisiana already pays"))
        self.assertIn("since 2016", page["reading"])
        equivalent = pipeline.build(
            make_client(), make_options(deflator=cpi.Deflator(2024), min_year=2016))
        self.assertEqual(page["heroGap"], report.money(equivalent.gap_per_household()))

    def test_story_text_follows_the_dollar_basis(self):
        page = self.run_page("", "toggle")
        self.assertEqual(page["heroGap"], report.money(self.nominal.gap_per_household()))
        self.assertIn("Nominal", page["basis"])

    def test_non_numeric_year_reads_as_all_years(self):
        page = self.run_page("garbage")
        self.assertEqual(page["heroGap"], report.money(self.real.gap_per_household()))
        self.assertEqual(page["sinceLabel"], "all years")




class TestPublicAssistanceSheltering(unittest.TestCase):
    """PA sheltering / shelter-in-home projects with a state applicant."""

    @classmethod
    def setUpClass(cls):
        cls.report = pipeline.build(make_client(), make_options())

    def test_state_applicants_are_identified_by_id_prefix_or_name(self):
        from fema_flood.pa import is_state_applicant
        self.assertTrue(is_state_applicant("000-U0001-00", None))
        self.assertTrue(is_state_applicant("045-U0009-00", "Louisiana Department of Health"))
        self.assertFalse(is_state_applicant("033-U0003-00", "East Baton Rouge Parish"))
        self.assertFalse(is_state_applicant("033-U0003-00", "City of Baker"))
        self.assertFalse(is_state_applicant("033-U0003-00", None))

    def test_keywords_respect_word_boundaries(self):
        from fema_flood.pa import PaOptions
        opts = PaOptions()
        self.assertTrue(opts.matches("STEP - Sheltering and Temporary Essential Power"))
        self.assertTrue(opts.matches("Transitional Sheltering Assistance (TSA)"))
        self.assertTrue(opts.matches("Non-congregate sheltering"))
        self.assertFalse(opts.matches("Bridge approach steps and railing repair"))
        self.assertFalse(opts.matches("EOC Operations and Staffing"))

    def test_keyword_floor_totals(self):
        pa = self.report.pa
        self.assertEqual(pa.matched.projects, 4)                  # p1 p2 p6 p7
        # Whole cost from projectAmount; the non-federal share is the real
        # remainder, not the sliver totalObligated would have given.
        self.assertEqual(pa.matched.total, 6_500_000.0)
        self.assertEqual(pa.matched.federal, 5_685_000.0)
        self.assertEqual(pa.matched.non_federal, 815_000.0)

    def test_category_ceiling_totals(self):
        pa = self.report.pa
        self.assertEqual(pa.category.projects, 6)                 # + p5, p8
        self.assertEqual(pa.category.total, 6_850_000.0)
        self.assertEqual(pa.category.non_federal, 902_500.0)

    def test_local_applicant_and_wrong_category_are_excluded(self):
        pa = self.report.pa
        self.assertEqual(pa.skipped_other_applicant, 1)          # p3
        self.assertEqual(pa.skipped_other_category, 1)           # p4
        titles = [p["title"] for p in pa.projects]
        self.assertNotIn("Shelter Operations", titles)
        self.assertNotIn("Debris Removal - State Highways", titles)

    def test_observed_cost_share_not_the_statutory_default(self):
        """STEP after Katrina was funded at 90%; the data says so, and so must we."""
        pa = self.report.pa
        katrina = pa.by_disaster[1603].matched
        self.assertAlmostEqual(katrina.non_federal_share, 0.10)
        self.assertAlmostEqual(pa.by_disaster[4277].matched.non_federal_share,
                               315_000.0 / 1_500_000.0)

    def test_audit_list_carries_every_matched_project_with_its_applicant(self):
        projects = self.report.pa.projects
        self.assertEqual(len(projects), 4)
        by_title = {p["title"]: p for p in projects}
        self.assertEqual(by_title["Transitional Sheltering Assistance (TSA)"]["applicant"],
                         "State of Louisiana - GOHSEP")
        self.assertEqual(by_title["Non-congregate sheltering - medical needs"]
                         ["non_federal_adjusted"], 25_000.0)

    def test_year_filter_applies(self):
        recent = pipeline.build(make_client(), make_options(min_year=2016))
        self.assertEqual(recent.pa.matched.total, 1_500_000.0)
        self.assertEqual(recent.pa.matched.non_federal, 315_000.0)

    def test_inflation_adjusts_pa_dollars_by_declaration_year(self):
        adjusted = pipeline.build(make_client(),
                                  make_options(deflator=cpi.Deflator(2024)))
        katrina = adjusted.pa.by_disaster[1603].matched.total
        self.assertAlmostEqual(katrina, 5_000_000.0 * cpi.CPI_U[2024] / cpi.CPI_U[2005])

    def test_all_applicants_option_admits_the_parish(self):
        from fema_flood.pa import PaOptions
        wide = pipeline.build(make_client(),
                              make_options(pa=PaOptions(state_applicants_only=False)))
        self.assertEqual(wide.pa.matched.projects, 5)
        self.assertEqual(wide.pa.matched.total, 6_700_000.0)

    def test_can_be_skipped(self):
        from fema_flood.pa import PaOptions
        built = pipeline.build(make_client(), make_options(pa=PaOptions(enabled=False)))
        self.assertIsNone(built.pa)

    def test_missing_dataset_warns_instead_of_failing(self):
        tables = {k: v for k, v in fixtures.TABLES.items()
                  if not k.startswith("PublicAssistance")}
        built = pipeline.build(FakeClient(tables, field_types=fixtures.FIELD_TYPES),
                               make_options())
        self.assertIsNone(built.pa)
        self.assertEqual(built.ihp.statewide.ihp.total, 19000.0)
        self.assertTrue(any("Public Assistance" in w for w in built.warnings))

    def test_json_reports_both_tiers(self):
        payload = json.loads(report.render(self.report, "json"))
        block = payload["public_assistance_sheltering"]
        self.assertEqual(block["keyword_floor"]["non_federal_obligated"], 815_000.0)
        self.assertEqual(block["all_category_b_state_applicants"]["projects"], 6)


    def test_audit_csv_lists_matched_projects_only(self):
        import csv as csv_module
        rows = list(csv_module.reader(io.StringIO(report.render(self.report, "pa-csv"))))
        self.assertEqual(len(rows), 1 + 4)
        self.assertTrue(all(len(r) == len(rows[0]) for r in rows))
        titles = {dict(zip(rows[0], r))["title"] for r in rows[1:]}
        self.assertIn("STEP - Sheltering and Temporary Essential Power", titles)
        self.assertNotIn("Shelter Operations", titles)             # parish, excluded
        first = dict(zip(rows[0], rows[1]))                          # largest first
        self.assertEqual(first["title"],
                         "STEP - Sheltering and Temporary Essential Power")
        # Katrina-era STEP was funded at 90% federal, and the data says so.
        self.assertEqual(first["observed_federal_ratio"], "0.9")
        # Nominal columns tie out against FEMA's own CSV; adjusted ones are
        # what the report totals, so both must be present and different.
        self.assertEqual(float(first["whole_nominal"]), 5_000_000.0)
        self.assertEqual(float(first["non_federal_nominal"]), 500_000.0)
        self.assertEqual(first["non_federal_basis_field"], "projectAmount")
        self.assertIn("nominal", first["dollars"])

    def test_text_and_markdown_carry_both_tiers(self):
        for fmt in ("text", "md"):
            output = " ".join(report.render(self.report, fmt).split())
            self.assertIn("$815,000", output, fmt)       # keyword floor, non-federal
            self.assertIn("$902,500", output, fmt)       # category ceiling
            self.assertIn("floor", output.lower(), fmt)


class TestPublicAssistanceOnThePage(TestPageScriptArithmetic):
    """The section-2 PA block follows the slider and the dollar basis."""

    def test_default_view_matches_the_pipeline(self):
        page = self.run_page()
        pa = self.real.pa
        self.assertEqual(page["cell:pa.m.projects"], "4")
        self.assertEqual(page["cell:pa.m.total"], report.money(pa.matched.total))
        self.assertEqual(page["cell:pa.m.nonFederal"], report.money(pa.matched.non_federal))
        self.assertEqual(page["cell:pa.c.total"], report.money(pa.category.total))
        self.assertEqual(page["cell:pa.c.share"], report.pct(pa.category.non_federal_share))
        self.assertIn(report.money(pa.matched.non_federal), page["paintro"])
        self.assertIn("floor", page["paintro"])

    def test_follows_the_slider(self):
        equivalent = pipeline.build(
            make_client(), make_options(deflator=cpi.Deflator(2024), min_year=2016))
        page = self.run_page("2016")
        self.assertEqual(page["cell:pa.m.projects"], "3")
        self.assertEqual(page["cell:pa.m.total"], report.money(equivalent.pa.matched.total))
        self.assertIn("since 2016", page["paintro"])

    def test_switches_dollar_basis(self):
        page = self.run_page("", "toggle")
        self.assertEqual(page["cell:pa.m.total"], report.money(self.nominal.pa.matched.total))
        self.assertEqual(page["cell:pa.m.total"], "$6,500,000")

    def test_block_absent_when_pa_skipped(self):
        from fema_flood.pa import PaOptions
        built = pipeline.build(make_client(), make_options(pa=PaOptions(enabled=False)))
        page = report.render(built, "html")
        self.assertNotIn('id="pabody"', page)
        self.assertIn('"hasPa": false', page)



class TestCliEndToEnd(unittest.TestCase):
    """Run the command the user actually types, against the fake API.

    Every other test calls pipeline.build directly with hand-built options,
    so nothing exercised argument parsing, cli.build_options, the renderers'
    dispatch, or the bundle writer. A missing import in build_options
    therefore crashed every real run while the suite stayed green.
    """

    def setUp(self):
        from fema_flood import cli
        self.cli = cli
        self._make_client = cli.make_client
        cli.make_client = lambda args: make_client()
        self.addCleanup(setattr, cli, "make_client", self._make_client)

    def run_cli(self, *argv):
        import contextlib
        import io as io_mod
        out, err = io_mod.StringIO(), io_mod.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.cli.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_default_report_runs(self):
        code, out, _ = self.run_cli("LA", "--quiet")
        self.assertEqual(code, 0)
        self.assertIn("LOUISIANA", out)
        self.assertIn("BEYOND IHP", out)

    def test_bundle_writes_every_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "la")
            code, _, _ = self.run_cli("LA", "--quiet", "--bundle", target)
            self.assertEqual(code, 0)
            for name, _fmt in self.cli.BUNDLE_FORMATS:
                path = os.path.join(target, name)
                self.assertTrue(os.path.exists(path), name)
                self.assertTrue(os.path.getsize(path) > 0, name)

    def test_the_documented_flags_all_build(self):
        """Every flag in the README's example command, in one run."""
        code, out, err = self.run_cli(
            "LA", "--quiet", "--adjust-to", "2024", "--nfip-owner-occupied",
            "--since", "2005", "--flood-declarations-only",
            "--unknown-insurance", "uninsured", "--home-insurance-unknown", "uninsured",
            "--ona-state-share", "0.5", "--pa-category", "B",
            "--pa-keyword", "shelter\\w*", "--review-note", "Per the Council.",
            "--format", "json")
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["state"], "LA")
        self.assertIn("Per the Council.", json.dumps(payload["parameters"]))

    def test_skip_flags_build(self):
        for flag in ("--skip-pa", "--skip-nfip", "--skip-home-insurance",
                     "--skip-context", "--no-toggle", "--no-scenarios",
                     "--no-percentiles"):
            code, _, err = self.run_cli("LA", "--quiet", flag, "--format", "json")
            self.assertEqual(code, 0, "%s: %s" % (flag, err))

    def test_build_options_binds_every_name_it_uses(self):
        args = self.cli.build_parser().parse_args(["report", "LA"])
        options = self.cli.build_options(args, "LA")
        self.assertTrue(options.pa.enabled)
        self.assertTrue(options.home_insurance.enabled)
        self.assertEqual(options.cost_share.ona_state_share, 0.25)

    def test_schema_and_values_commands_run(self):
        for argv in (["schema"], ["values", "LA"], ["datasets", "Nfip"],
                     ["pa", "LA"]):
            code, _, err = self.run_cli(*argv)
            self.assertEqual(code, 0, "%s: %s" % (argv, err))


    def test_pa_diagnostic_reports_the_shape_of_the_data(self):
        code, out, err = self.run_cli("pa", "LA")
        self.assertEqual(code, 0, err)
        self.assertIn("category codes present", out)
        self.assertIn("applicant-id prefixes", out)
        self.assertIn("classified as state / state-agency applicants", out)
        self.assertIn("MATCH", out)                       # a keyword hit is shown
        self.assertIn("East Baton Rouge Parish", out)     # and a non-state applicant


class TestEmptyPaBlockExplainsItself(unittest.TestCase):
    """A zero is a result a reader acts on, so it must say which filter caused it."""

    def test_warning_names_the_counts_behind_the_zero(self):
        projects = [dict(row, applicantId="033-U0003-00")
                    for row in fixtures.PA_PROJECTS]
        tables = dict(fixtures.TABLES,
                      PublicAssistanceFundedProjectsDetails=projects)
        built = pipeline.build(FakeClient(tables, field_types=fixtures.FIELD_TYPES),
                               make_options())
        self.assertEqual(built.pa.matched.projects, 0)
        warning = next(w for w in built.warnings if "No Public Assistance" in w)
        self.assertIn("had a state or state-agency applicant", warning)
        self.assertIn("Categories present:", warning)
        self.assertIn("fema-flood-gap pa LA", warning)

    def test_no_warning_when_projects_do_match(self):
        built = pipeline.build(make_client(), make_options())
        self.assertGreater(built.pa.matched.projects, 0)
        self.assertFalse(any("No Public Assistance" in w for w in built.warnings))


class TestDatasetsWithoutAnIdField(unittest.TestCase):
    """Not every OpenFEMA dataset has an `id`; the Public Assistance ones don't.

    Assuming one broke three things at once on a live run -- the row count's
    `$select`, the record `$select`, and the keyset cursor -- each returning
    OF_OQP_003. The fake now rejects a `$select` or `$orderby` naming a column
    the table lacks, so that assumption cannot come back unnoticed.
    """

    def test_key_is_discovered_not_assumed(self):
        client = make_client()
        pa_schema = datasets.pa_schema(client, 1)
        self.assertIsNone(pa_schema.key_field())
        ihp_schema = datasets.ihp_schema(client, 2)
        self.assertEqual(ihp_schema.key_field(), "id")

    def test_a_keyless_dataset_pages_and_aggregates(self):
        built = pipeline.build(make_client(), make_options())
        self.assertEqual(built.pa.matched.projects, 4)
        self.assertEqual(built.pa.matched.total, 6_500_000.0)

    def test_no_select_or_orderby_names_a_missing_column(self):
        client = make_client()
        pipeline.build(client, make_options())
        pa_urls = [u for u in client.urls if "PublicAssistance" in u]
        self.assertTrue(pa_urls)
        for url in pa_urls:
            self.assertNotIn("orderby=id", url)
            self.assertNotIn("%2Cid%2C", url)      # id inside a $select list

    def test_count_sends_no_select_at_all(self):
        client = make_client()
        client.count("NfipClaims", 3, "state eq 'LA'")
        counting = [u for u in client.urls if "inlinecount" in u]
        self.assertTrue(counting)
        for url in counting:
            self.assertNotIn("select", url)

    def test_primary_key_from_metadata_wins_over_a_bare_id(self):
        from fema_flood.schema import Schema
        keyed = Schema("X", 1, ["rowKey", "id", "name"], primary_key="rowKey")
        self.assertEqual(keyed.key_field(), "rowKey")
        # A primary key the table does not actually carry is ignored.
        stale = Schema("X", 1, ["id", "name"], primary_key="goneAway")
        self.assertEqual(stale.key_field(), "id")
        self.assertIsNone(Schema("X", 1, ["name"]).key_field())



class TestCovidIsNotAHousingCost(unittest.TestCase):
    """Biological declarations dominate Category B and are not housing.

    A live Mississippi run showed the largest state-applicant Category B
    projects were COVID-19 medical staffing, PPE and vaccination under
    DR-4528. Counting those as a cost of uninsured homes would be plainly
    wrong -- and one of them even matches the sheltering keywords.
    """

    def test_covid_projects_are_excluded_by_default(self):
        built = pipeline.build(make_client(), make_options())
        self.assertEqual(built.pa.skipped_non_housing, 1)
        self.assertNotIn(4528, built.pa.by_disaster)
        self.assertEqual(built.pa.matched.total, 6_500_000.0)
        titles = [p["title"] for p in built.pa.projects]
        self.assertFalse(any("COVID" in t for t in titles))

    def test_a_covid_title_would_otherwise_have_matched(self):
        from fema_flood.pa import PaOptions
        self.assertTrue(PaOptions().matches(
            "Non-congregate sheltering - COVID-19 medical staffing"))

    def test_including_covid_is_possible_but_opt_in(self):
        from fema_flood.pa import PaOptions
        built = pipeline.build(
            make_client(),
            make_options(pa=PaOptions(exclude_non_housing=False)))
        self.assertIn(4528, built.pa.by_disaster)
        self.assertEqual(built.pa.matched.total, 96_500_000.0)

    def test_the_exclusion_is_stated_in_the_definition(self):
        built = pipeline.build(make_client(), make_options())
        self.assertIn("excluding biological", built.pa.options.describe())
        payload = json.loads(report.render(built, "json"))
        self.assertIn("excluding biological",
                      payload["public_assistance_sheltering"]["definition"])

    def test_declarations_module_identifies_them(self):
        from fema_flood import declarations as decl_mod
        client = make_client()
        schema = datasets.declaration_schema(client, 2)
        collapsed = decl_mod.collapse(client.records(
            "DisasterDeclarationsSummaries", 2, filter="state eq 'LA'",
            key=schema.key_field()), schema)
        self.assertEqual(decl_mod.non_housing(collapsed), {4528})



class TestPaAcrossStates(unittest.TestCase):
    """Kept as a research tool: nothing found must read as clearly as something."""

    def _no_sheltering(self):
        """A state whose Category B has a state applicant but no sheltering."""
        projects = [row for row in fixtures.PA_PROJECTS
                    if "shelter" not in row["applicationTitle"].lower()
                    and "TSA" not in row["applicationTitle"]
                    and "STEP" not in row["applicationTitle"]]
        tables = dict(fixtures.TABLES,
                      PublicAssistanceFundedProjectsDetails=projects)
        return pipeline.build(FakeClient(tables, field_types=fixtures.FIELD_TYPES),
                              make_options())

    def test_a_state_with_none_says_what_it_searched(self):
        built = self._no_sheltering()
        self.assertEqual(built.pa.matched.projects, 0)
        summary = report.pa_summary(built)
        self.assertIn("No sheltering", summary)
        self.assertIn("had a state or state-agency applicant", summary)
        self.assertIn("may have run through local applicants", summary)
        self.assertIn("fema-flood-gap pa LA", summary)

    def test_an_empty_result_leaves_the_pitch_page_alone(self):
        """The HTML makes an argument; an empty block is noise on it."""
        built = self._no_sheltering()
        page = report.render(built, "html")
        self.assertNotIn('data-cell="pa.m.total"', page)     # no skeleton table
        self.assertNotIn('id="pabody"', page)
        self.assertNotIn("Beyond IHP", page)
        # The block is absent, so the page never advertises the search.
        self.assertNotIn("shelter-in-home repairs the state co-funded", page)

    def test_but_the_research_outputs_keep_the_finding(self):
        """Knowing a state has none is a result worth recording."""
        built = self._no_sheltering()
        for fmt in ("text", "md"):
            output = report.render(built, fmt)
            self.assertIn("No sheltering", output, fmt)
            self.assertIn("had a state or state-agency applicant", output, fmt)
        payload = json.loads(report.render(built, "json"))
        block = payload["public_assistance_sheltering"]
        self.assertEqual(block["keyword_floor"]["projects"], 0)
        self.assertGreater(block["state_applicant_rows"], 0)
        self.assertIn("categories_seen", block)

    def test_a_state_with_results_still_shows_the_block(self):
        page = report.render(pipeline.build(make_client(), make_options()), "html")
        self.assertIn("Beyond IHP", page)
        self.assertIn('data-cell="pa.m.total"', page)

    def test_a_state_with_some_reports_its_size_against_ihp(self):
        built = pipeline.build(make_client(), make_options())
        summary = report.pa_summary(built)
        self.assertIn("4 sheltering", summary)
        self.assertIn(report.money(built.pa.matched.non_federal), summary)
        self.assertIn("of the IHP paid above", summary)
        share = built.pa_share_of_ihp()
        self.assertAlmostEqual(
            share, 6_500_000.0 / (19_000.0 + 900.0))

    def test_share_is_none_without_a_pa_pull(self):
        from fema_flood.pa import PaOptions
        built = pipeline.build(make_client(),
                               make_options(pa=PaOptions(enabled=False)))
        self.assertIsNone(built.pa_share_of_ihp())
        self.assertIsNone(report.pa_summary(built))


class TestNonFederalBasisIsAnAssumption(unittest.TestCase):
    """`whole minus federal` is only the state's share if `whole` is the whole.

    OpenFEMA's totalObligated may be a federal-side figure (federal share plus
    management costs) rather than the total project cost. If it is, this
    subtraction yields management costs and the reported state share is
    meaningless. The assumption is therefore named, switchable, and checked
    against the data rather than left implicit.
    """

    def test_the_basis_is_switchable_and_changes_the_answer(self):
        from fema_flood.pa import PaOptions
        # projectAmount equals totalObligated in the fixtures, so the totals
        # match; what must differ is the field the report says it used.
        for basis, field in (("project-amount", "projectAmount"),
                             ("total-obligated", "totalObligated")):
            built = pipeline.build(
                make_client(), make_options(pa=PaOptions(non_federal_basis=basis)))
            self.assertEqual(built.pa.options.total_field, field)
            self.assertIn(field, report.pa_basis_caveat(built))

    def test_an_unknown_basis_is_refused(self):
        from fema_flood.pa import PaOptions
        with self.assertRaises(ValueError):
            PaOptions(non_federal_basis="whatever")

    def test_the_ratio_profile_reads_a_federal_side_column(self):
        from fema_flood.pa import federal_ratio_profile
        federal_side = federal_ratio_profile([1.0, 0.99, 1.0, 0.97, 1.0])
        self.assertIn("federal-side", federal_side["reading"])
        whole_cost = federal_ratio_profile([0.75, 0.75, 0.9, 0.75, 0.9])
        self.assertIn("whole-cost", whole_cost["reading"])
        self.assertIsNone(federal_ratio_profile([]))

    def test_the_caveat_travels_with_the_figure(self):
        built = pipeline.build(make_client(), make_options())
        caveat = report.pa_basis_caveat(built)
        self.assertIn("projectAmount minus federalShareObligated", caveat)
        self.assertIn("75% and 100%", caveat)
        self.assertIn("--pa-non-federal-basis", caveat)
        for fmt in ("text", "md", "html"):
            output = " ".join(report.render(built, fmt).split())
            self.assertIn("minus federalShareObligated", output, fmt)

    def test_json_records_the_basis_and_the_profile(self):
        built = pipeline.build(make_client(), make_options())
        block = json.loads(report.render(built, "json"))["public_assistance_sheltering"]
        self.assertEqual(block["non_federal_basis"], "project-amount")
        self.assertIn("whole project cost", block["basis_caveat"])
        profile = block["federal_ratio_profile"]
        # Every category-B state-applicant project feeds the check, not only
        # the keyword matches: a bigger sample reads the column more reliably.
        self.assertEqual(profile["projects"], 6)
        self.assertIn("reading", profile)


    def test_the_wrong_basis_is_flagged_at_run_time(self):
        """Choosing the federal-side column must not fail silently."""
        from fema_flood.pa import PaOptions
        built = pipeline.build(
            make_client(),
            make_options(pa=PaOptions(non_federal_basis="total-obligated")))
        warning = next(w for w in built.warnings if "non-federal share was derived" in w)
        self.assertIn("reads as a federal-side figure", warning)
        self.assertIn("--pa-non-federal-basis project-amount", warning)
        # And the figure it produced is the giveaway: a sliver, not a share.
        self.assertLess(built.pa.matched.non_federal, built.pa.matched.total * 0.05)

    def test_the_default_basis_produces_no_such_warning(self):
        built = pipeline.build(make_client(), make_options())
        self.assertFalse(any("federal-side figure" in w for w in built.warnings))
        self.assertAlmostEqual(built.pa.matched.non_federal / built.pa.matched.total,
                               0.1254, places=3)



class TestNfipDatasetSuccession(unittest.TestCase):
    """FEMA retired FimaNfipClaims for NfipClaims; the tool must follow.

    A live Georgia run in December 2026 failed with FEMA's HTML 404 page
    ("FEMA.gov may be experiencing technical difficulties"): the catalog no
    longer listed FimaNfipClaims, so the tool fell back to a built-in v2 of a
    dataset that no longer existed.
    """

    def _with_catalog(self, catalog_rows, extra_tables=None):
        tables = dict(fixtures.TABLES, DataSets=catalog_rows, **(extra_tables or {}))
        types = dict(fixtures.FIELD_TYPES)
        types["FimaNfipClaims"] = fixtures.NFIP_FIELDS
        return FakeClient(tables, field_types=types)

    def test_the_live_name_is_used(self):
        client = make_client()
        options = make_options()
        built = pipeline.build(client, options)
        self.assertEqual(options.nfip_dataset, "NfipClaims")
        self.assertEqual(options.nfip_version, 3)
        self.assertTrue(any("/v3/NfipClaims" in u for u in client.urls))
        self.assertFalse(any("FimaNfipClaims" in u for u in client.urls))
        self.assertEqual(built.nfip.paid.total, 280000.0)

    def test_the_legacy_name_is_used_where_it_is_the_one_listed(self):
        legacy = [dict(r, name="FimaNfipClaims", version=2, id="legacy")
                  if r["name"] == "NfipClaims" else r for r in fixtures.CATALOG]
        client = self._with_catalog(legacy, {"FimaNfipClaims": fixtures.NFIP_RECORDS})
        options = make_options()
        built = pipeline.build(client, options)
        self.assertEqual(options.nfip_dataset, "FimaNfipClaims")
        self.assertEqual(built.nfip.paid.total, 280000.0)

    def test_an_explicit_dataset_name_is_honoured(self):
        legacy_too = list(fixtures.CATALOG) + [
            dict(fixtures.CATALOG[0], name="FimaNfipClaims", version=2, id="legacy")]
        client = self._with_catalog(legacy_too, {"FimaNfipClaims": fixtures.NFIP_RECORDS})
        options = make_options()
        # make_options routes nfip_* to NfipOptions, so set the run option directly.
        options.nfip_dataset = options.nfip_dataset_requested = "FimaNfipClaims"
        pipeline.build(client, options)
        self.assertEqual(options.nfip_dataset, "FimaNfipClaims")

    def test_no_version_is_guessed_for_a_dataset_the_catalog_omits(self):
        """A readable catalog without the dataset must fail clearly, not 404."""
        no_nfip = [r for r in fixtures.CATALOG if "Nfip" not in r["name"]]
        client = self._with_catalog(no_nfip)
        with self.assertRaises(catalog.NotPublished) as caught:
            pipeline.build(client, make_options())
        self.assertIn("no dataset named 'NfipClaims'", str(caught.exception))
        self.assertFalse(any("/v3/NfipClaims?" in u and "inlinecount" in u
                             for u in client.urls))

    def test_an_unlisted_pa_dataset_drops_the_block_not_the_report(self):
        no_pa = [r for r in fixtures.CATALOG if "PublicAssistance" not in r["name"]]
        built = pipeline.build(self._with_catalog(no_pa), make_options())
        self.assertIsNone(built.pa)
        self.assertEqual(built.ihp.statewide.ihp.total, 19000.0)
        self.assertTrue(any("Public Assistance sheltering was skipped" in w
                            for w in built.warnings))

    def test_an_unreadable_catalog_still_falls_back_to_built_in_versions(self):
        tables = {k: v for k, v in fixtures.TABLES.items() if k != "DataSets"}
        options = make_options()
        built = pipeline.build(FakeClient(tables, field_types=fixtures.FIELD_TYPES),
                               options)
        self.assertEqual(options.nfip_dataset, "NfipClaims")
        self.assertEqual(options.nfip_version, 3)
        self.assertEqual(options.ihp_version, 2)
        self.assertEqual(built.nfip.paid.total, 280000.0)



class TestReviewOfTheFirstLiveGeorgiaRun(unittest.TestCase):
    """Three defects found reviewing a live Georgia report, December 2026."""

    def _claims_with(self, *extra):
        tables = dict(fixtures.TABLES,
                      NfipClaims=list(fixtures.NFIP_RECORDS) + list(extra))
        return FakeClient(tables, field_types=fixtures.FIELD_TYPES)

    # -- 1. "over the same period" must be true ------------------------------
    def test_nfip_defaults_to_the_years_the_registrations_cover(self):
        old = fixtures._claim("c90", "1985-05-01", 2000.0, 0.0)
        options = make_options()
        built = pipeline.build(self._claims_with(old), options)
        self.assertEqual((options.nfip.min_year, options.nfip.max_year), (2005, 2016))
        self.assertNotIn(1985, built.nfip.by_year)
        self.assertEqual(built.nfip.paid.total, 280000.0)        # unchanged by c90
        self.assertIn("the years the registrations cover", options.nfip.describe())

    def test_all_years_remains_available_on_request(self):
        old = fixtures._claim("c90", "1985-05-01", 2000.0, 0.0)
        options = make_options(nfip_align_to_cohort=False)
        built = pipeline.build(self._claims_with(old), options)
        self.assertIn(1985, built.nfip.by_year)
        self.assertEqual(built.nfip.paid.total, 282000.0)

    def test_an_explicit_range_is_respected_and_only_open_ends_are_filled(self):
        options = make_options(nfip_min_year=2010)
        pipeline.build(make_client(), options)
        self.assertEqual((options.nfip.min_year, options.nfip.max_year), (2010, 2016))

    def test_the_cli_flag_turns_alignment_off(self):
        from fema_flood import cli
        args = cli.build_parser().parse_args(["report", "LA", "--nfip-all-years"])
        self.assertFalse(cli.build_options(args, "LA").nfip.align_to_cohort)

    # -- 2. an unfunded PA project is not a state share ----------------------
    def test_a_project_with_no_federal_obligation_is_left_out(self):
        unfunded = fixtures._pa("p20", 4277, "000-U0001-00",
                                "(PW# 8) SHELTER - RENT, FURNITURE, & UTILITY",
                                "B", 3_852_000.0, 0.0)
        tables = dict(fixtures.TABLES,
                      PublicAssistanceFundedProjectsDetails=
                      list(fixtures.PA_PROJECTS) + [unfunded])
        built = pipeline.build(FakeClient(tables, field_types=fixtures.FIELD_TYPES),
                               make_options())
        self.assertEqual(built.pa.matched.total, 6_500_000.0)    # unchanged
        self.assertEqual(built.pa.matched.non_federal, 815_000.0)
        self.assertEqual(len(built.pa.not_fully_obligated), 1)
        warning = next(w for w in built.warnings if "never fully funded" in w)
        self.assertIn("$3,852,000", warning)
        block = json.loads(report.render(built, "json"))["public_assistance_sheltering"]
        self.assertEqual(block["excluded_not_fully_obligated"][0]["title"],
                         "(PW# 8) SHELTER - RENT, FURNITURE, & UTILITY")

    def test_partially_funded_below_the_statutory_minimum_is_left_out_too(self):
        partial = fixtures._pa("p21", 4277, "000-U0001-00", "Shelter operations",
                               "B", 1_000_000.0, 400_000.0)      # 40% federal
        tables = dict(fixtures.TABLES,
                      PublicAssistanceFundedProjectsDetails=
                      list(fixtures.PA_PROJECTS) + [partial])
        built = pipeline.build(FakeClient(tables, field_types=fixtures.FIELD_TYPES),
                               make_options())
        self.assertEqual(built.pa.matched.non_federal, 815_000.0)

    # -- 3. a COVID window must not claim flood losses -----------------------
    def test_claims_during_a_covid_declaration_are_not_matched_to_it(self):
        during = fixtures._claim("c91", "2021-08-30", 10000.0, 0.0)
        options = make_options(nfip_align_to_cohort=False)
        built = pipeline.build(self._claims_with(during), options)
        self.assertNotIn(4528, built.nfip.by_disaster)
        self.assertEqual(built.nfip.claims_multi_matched, 0)

    # -- 4. CPI reaches back to the start of the claims history --------------
    def test_cpi_covers_1978_onward(self):
        for year in range(1978, 2025):
            self.assertIn(year, cpi.CPI_U, year)


    # -- 5. an emergency declaration duplicating a storm is not ambiguity ----
    def test_an_em_declaration_sharing_a_storm_window_is_not_double_matched(self):
        em = dict(fixtures.DECLARATIONS[0], id="em1", disasterNumber=3999,
                  declarationTitle="Severe Storms and Flooding (emergency)")
        tables = dict(fixtures.TABLES,
                      DisasterDeclarationsSummaries=list(fixtures.DECLARATIONS) + [em])
        built = pipeline.build(FakeClient(tables, field_types=fixtures.FIELD_TYPES),
                               make_options())
        self.assertEqual(built.nfip.claims_multi_matched, 0)
        self.assertNotIn(3999, built.nfip.by_disaster)
        self.assertEqual(built.nfip.by_disaster[4277].n, 3)       # unchanged
