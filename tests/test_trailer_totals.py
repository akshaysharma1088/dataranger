"""Control totals read from a delivery file's own trailer record (#86)."""
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from dataranger.cli import main
from dataranger.totals import TrailerFormat, compare_trailer_to_computed, control_totals_from_trailer, read_trailer


def test_read_trailer_delimited_last_line(tmp_path):
    f = tmp_path / "payments_20261101.csv"
    f.write_text("1,P001,10.00\n2,P002,25.50\nTRL,2,35.50\n")
    fmt = TrailerFormat(count_field=1, amount_field=2, record_type_field=0, record_type_value="TRL")
    assert read_trailer(str(f), fmt) == (2, 35.50)


@pytest.mark.parametrize("amount", ["NaN", "inf", "-Infinity", "1e999"])
def test_read_trailer_rejects_non_finite_amounts(tmp_path, amount):
    f = tmp_path / "payments.csv"
    f.write_text(f"2,{amount}\n")
    fmt = TrailerFormat(count_field=0, amount_field=1)
    with pytest.raises(ValueError, match="amount from field 1.*finite"):
        read_trailer(str(f), fmt)


def test_read_trailer_without_a_record_type_marker_uses_the_last_line(tmp_path):
    f = tmp_path / "payments.csv"
    f.write_text("1,P001,10.00\n2,P002,25.50\n2,35.50\n")
    fmt = TrailerFormat(count_field=0, amount_field=1)
    assert read_trailer(str(f), fmt) == (2, 35.50)


def test_read_trailer_fixed_width(tmp_path):
    # positions: record type (0:3), count (3:9), amount (9:20)
    f = tmp_path / "payments.fixed"
    f.write_text(
        "DET0000010.00     \n"
        "DET0000025.50     \n"
        "TRL000002000035.50\n"
    )
    fmt = TrailerFormat(count_field=(3, 9), amount_field=(9, 20), record_type_field=(0, 3), record_type_value="TRL")
    assert read_trailer(str(f), fmt) == (2, 35.50)


def test_read_trailer_sidecar_control_file(tmp_path):
    ctl = tmp_path / "payments_20261101.ctl"
    ctl.write_text("2,35.50\n")
    fmt = TrailerFormat(count_field=0, amount_field=1)
    assert read_trailer(str(ctl), fmt) == (2, 35.50)


def test_control_totals_from_trailer_builds_one_row(tmp_path):
    f = tmp_path / "payments.ctl"
    f.write_text("2,35.50\n")
    fmt = TrailerFormat(count_field=0, amount_field=1)
    totals = control_totals_from_trailer(str(f), fmt, "2026-11-01")
    assert totals.to_dict("records") == [{"txn_date": date(2026, 11, 1), "channel": "*", "n": 2, "amount": 35.50}]
    per_channel = control_totals_from_trailer(str(f), fmt, "2026-11-01", segment="card")
    assert per_channel.iloc[0]["channel"] == "card"


def test_read_trailer_errors_are_readable(tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_text("\n\n")
    with pytest.raises(ValueError, match="has no lines"):
        read_trailer(str(empty), TrailerFormat(count_field=0, amount_field=1))

    f = tmp_path / "payments.csv"
    f.write_text("1,P001,10.00\n")
    with pytest.raises(ValueError, match="no line with field"):
        read_trailer(str(f), TrailerFormat(count_field=0, amount_field=1, record_type_field=0, record_type_value="TRL"))

    bad = tmp_path / "bad.csv"
    bad.write_text("not-a-number,35.50\n")
    with pytest.raises(ValueError, match="could not read the record count"):
        read_trailer(str(bad), TrailerFormat(count_field=0, amount_field=1))


def test_compare_trailer_to_computed_flags_disagreement():
    trailer = pd.DataFrame([{"txn_date": date(2026, 11, 1), "channel": "*", "n": 2, "amount": 35.50}])
    agree = pd.DataFrame([{"txn_date": date(2026, 11, 1), "channel": "*", "n": 2, "amount": 35.50}])
    assert compare_trailer_to_computed(trailer, agree).empty

    disagree = pd.DataFrame([{"txn_date": date(2026, 11, 1), "channel": "*", "n": 3, "amount": 35.50}])
    out = compare_trailer_to_computed(trailer, disagree)
    assert len(out) == 1
    assert out.iloc[0]["n_trailer"] == 2 and out.iloc[0]["n_computed"] == 3

    missing = pd.DataFrame([{"txn_date": date(2026, 11, 2), "channel": "*", "n": 1, "amount": 1.0}])
    assert len(compare_trailer_to_computed(trailer, missing)) == 2  # neither side's row has a match


def test_cli_totals_from_trailer_delimited(tmp_path):
    f = tmp_path / "payments_20261101.csv"
    f.write_text("1,P001,10.00\n2,P002,25.50\nTRL,2,35.50\n")
    out = tmp_path / "totals.csv"
    rc = main(["totals", "--from-trailer", str(f), "--trailer-date", "2026-11-01",
              "--trailer-count-field", "1", "--trailer-amount-field", "2",
              "--trailer-record-type-field", "0", "--trailer-record-type-value", "TRL",
              "--out", str(out)])
    assert rc == 0
    built = pd.read_csv(out)
    assert built.to_dict("records") == [{"txn_date": "2026-11-01", "channel": "*", "n": 2, "amount": 35.5}]


def test_cli_totals_from_trailer_fixed_width(tmp_path):
    f = tmp_path / "payments.fixed"
    f.write_text("TRL000002000035.50\n")
    out = tmp_path / "totals.csv"
    rc = main(["totals", "--from-trailer", str(f), "--trailer-date", "2026-11-01",
              "--trailer-count-field", "3:9", "--trailer-amount-field", "9:20",
              "--trailer-record-type-field", "0:3", "--trailer-record-type-value", "TRL",
              "--out", str(out)])
    assert rc == 0
    built = pd.read_csv(out)
    assert built.iloc[0]["n"] == 2 and built.iloc[0]["amount"] == 35.5


def test_cli_totals_from_trailer_needs_date(tmp_path, capsys):
    f = tmp_path / "payments.ctl"
    f.write_text("2,35.50\n")
    with pytest.raises(SystemExit) as e:
        main(["totals", "--from-trailer", str(f), "--out", str(tmp_path / "t.csv")])
    assert e.value.code == 2
    assert "--from-trailer needs --trailer-date" in capsys.readouterr().err


def test_cli_totals_from_trailer_is_its_own_source(tmp_path, capsys):
    f = tmp_path / "payments.ctl"
    f.write_text("2,35.50\n")
    with pytest.raises(SystemExit) as e:
        main(["totals", "--from-trailer", str(f), "--trailer-date", "2026-11-01",
              "--facts-file", str(f), "--out", str(tmp_path / "t.csv")])
    assert e.value.code == 2
    assert "its own source" in capsys.readouterr().err


def test_cli_totals_from_trailer_reports_disagreement_with_computed_totals(tmp_path):
    trailer_file = tmp_path / "payments.ctl"
    trailer_file.write_text("3,35.50\n")  # trailer says 3 rows; the raw table only has 2
    computed = tmp_path / "computed.csv"
    computed.write_text("txn_date,channel,n,amount\n2026-11-01,*,2,35.50\n")
    with pytest.raises(SystemExit) as e:
        main(["totals", "--from-trailer", str(trailer_file), "--trailer-date", "2026-11-01",
              "--compare-to", str(computed), "--out", str(tmp_path / "t.csv")])
    assert "disagrees with" in str(e.value)
    assert not (tmp_path / "t.csv").exists()


def test_cli_totals_from_trailer_matches_computed_totals(tmp_path):
    trailer_file = tmp_path / "payments.ctl"
    trailer_file.write_text("2,35.50\n")
    computed = tmp_path / "computed.csv"
    computed.write_text("txn_date,channel,n,amount\n2026-11-01,*,2,35.50\n")
    out = tmp_path / "t.csv"
    assert main(["totals", "--from-trailer", str(trailer_file), "--trailer-date", "2026-11-01",
                "--compare-to", str(computed), "--out", str(out)]) == 0
    assert out.exists()


def test_examples_trailers_delimited_fixture(tmp_path):
    f = Path(__file__).resolve().parent.parent / "examples" / "trailers" / "payments_20261101.csv"
    out = tmp_path / "totals.csv"
    rc = main(["totals", "--from-trailer", str(f), "--trailer-date", "2026-11-01",
              "--trailer-record-type-field", "0", "--trailer-record-type-value", "TRL",
              "--trailer-count-field", "1", "--trailer-amount-field", "2", "--out", str(out)])
    assert rc == 0
    built = pd.read_csv(out)
    assert built.to_dict("records") == [{"txn_date": "2026-11-01", "channel": "*", "n": 2, "amount": 35.5}]


def test_examples_trailers_fixed_width_fixture(tmp_path):
    f = Path(__file__).resolve().parent.parent / "examples" / "trailers" / "payments_fixed_20261101.txt"
    out = tmp_path / "totals.csv"
    rc = main(["totals", "--from-trailer", str(f), "--trailer-date", "2026-11-01",
              "--trailer-record-type-field", "0:3", "--trailer-record-type-value", "TRL",
              "--trailer-count-field", "3:9", "--trailer-amount-field", "9:20", "--out", str(out)])
    assert rc == 0
    built = pd.read_csv(out)
    assert built.iloc[0]["n"] == 2 and built.iloc[0]["amount"] == 35.5


# One control-total row per file: --from-trailer with a glob and --trailer-date-pattern (#106)

TRAILER_ARGS = ["--trailer-record-type-field", "0", "--trailer-record-type-value", "TRL",
                "--trailer-count-field", "1", "--trailer-amount-field", "2"]
PATTERN = "payments_{date:%Y%m%d}.csv"


def _daily_files(folder):
    for name, rows, amount in [("payments_20261101.csv", 2, "35.50"), ("payments_20261102.csv", 3, "25.25"),
                               ("payments_20261103.csv", 1, "40.00")]:
        (folder / name).write_text("DET,1,P001,1.00\n" + f"TRL,{rows},{amount}\n")


def test_date_from_filename_reads_the_date_in_the_name():
    from dataranger.totals import date_from_filename
    assert date_from_filename("landing/payments_20261102.csv", PATTERN) == date(2026, 11, 2)
    assert date_from_filename("p-2026-11-03.csv", "p-{date:%Y-%m-%d}.csv") == date(2026, 11, 3)
    assert date_from_filename("a_261104.csv", "a_{date:%y%m%d}.csv") == date(2026, 11, 4)


def test_date_from_filename_errors_name_the_problem():
    from dataranger.totals import date_from_filename
    with pytest.raises(ValueError, match="does not fit"):
        date_from_filename("orders_20261101.csv", PATTERN)
    with pytest.raises(ValueError, match="not a real date"):
        date_from_filename("payments_20261301.csv", PATTERN)
    with pytest.raises(ValueError, match="exactly one"):
        date_from_filename("payments.csv", "payments.csv")
    with pytest.raises(ValueError, match="not supported"):
        date_from_filename("p_1.csv", "p_{date:%j}.csv")


def test_control_totals_from_trailers_builds_one_row_per_file(tmp_path):
    from dataranger.totals import control_totals_from_trailers
    _daily_files(tmp_path)
    fmt = TrailerFormat(count_field=1, amount_field=2, record_type_field=0, record_type_value="TRL")
    totals = control_totals_from_trailers(str(tmp_path / "payments_*.csv"), fmt, date_pattern=PATTERN)
    assert totals.to_dict("records") == [
        {"txn_date": date(2026, 11, 1), "channel": "*", "n": 2, "amount": 35.50},
        {"txn_date": date(2026, 11, 2), "channel": "*", "n": 3, "amount": 25.25},
        {"txn_date": date(2026, 11, 3), "channel": "*", "n": 1, "amount": 40.00},
    ]


def test_a_single_path_without_a_pattern_still_reads_one_row(tmp_path):
    from dataranger.totals import control_totals_from_trailers
    f = tmp_path / "payments.ctl"
    f.write_text("2,35.50\n")
    fmt = TrailerFormat(count_field=0, amount_field=1)
    totals = control_totals_from_trailers(str(f), fmt, date="2026-11-01")
    assert totals.to_dict("records") == [{"txn_date": date(2026, 11, 1), "channel": "*", "n": 2, "amount": 35.50}]


def test_a_glob_that_matches_nothing_is_an_error(tmp_path):
    from dataranger.totals import control_totals_from_trailers
    with pytest.raises(ValueError, match="no file matches"):
        control_totals_from_trailers(str(tmp_path / "nothing_*.csv"), TrailerFormat(count_field=0, amount_field=1),
                                     date_pattern=PATTERN)


def test_two_files_for_the_same_date_and_segment_name_both(tmp_path):
    from dataranger.totals import control_totals_from_trailers
    for folder in ("landing_a", "landing_b"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "payments_20261101.csv").write_text("TRL,2,35.50\n")
    fmt = TrailerFormat(count_field=1, amount_field=2)
    with pytest.raises(ValueError, match=r"landing_a.payments_20261101\.csv and .*landing_b.payments_20261101\.csv.*2026-11-01"):
        control_totals_from_trailers(str(tmp_path / "landing_*" / "payments_*.csv"), fmt, date_pattern=PATTERN)


def test_cli_totals_from_trailer_glob_writes_one_row_per_file(tmp_path, capsys):
    _daily_files(tmp_path)
    out = tmp_path / "control_totals.csv"
    assert main(["totals", "--from-trailer", str(tmp_path / "payments_*.csv"), "--trailer-date-pattern", PATTERN,
                 *TRAILER_ARGS, "--out", str(out)]) == 0
    built = pd.read_csv(out)
    assert built["txn_date"].tolist() == ["2026-11-01", "2026-11-02", "2026-11-03"]
    assert built["n"].tolist() == [2, 3, 1]
    assert "3 control-total row(s) read from the trailers of" in capsys.readouterr().out


def test_cli_totals_from_trailer_glob_stops_on_a_file_without_a_trailer_and_writes_nothing(tmp_path):
    _daily_files(tmp_path)
    (tmp_path / "payments_20261102.csv").write_text("\n")
    out = tmp_path / "control_totals.csv"
    with pytest.raises(SystemExit) as e:
        main(["totals", "--from-trailer", str(tmp_path / "payments_*.csv"), "--trailer-date-pattern", PATTERN,
              *TRAILER_ARGS, "--out", str(out)])
    assert "payments_20261102.csv" in str(e.value)
    assert not out.exists()


def test_cli_totals_from_trailer_glob_needs_the_date_pattern(tmp_path, capsys):
    _daily_files(tmp_path)
    for extra in (["--trailer-date", "2026-11-01"], []):
        with pytest.raises(SystemExit) as e:
            main(["totals", "--from-trailer", str(tmp_path / "payments_*.csv"), *extra, *TRAILER_ARGS,
                  "--out", str(tmp_path / "t.csv")])
        assert e.value.code == 2
    err = capsys.readouterr().err
    assert "glob needs --trailer-date-pattern" in err
    assert "--from-trailer needs --trailer-date" in err


def test_cli_totals_from_trailer_date_and_pattern_are_exclusive(tmp_path, capsys):
    f = tmp_path / "payments_20261101.csv"
    f.write_text("TRL,2,35.50\n")
    with pytest.raises(SystemExit) as e:
        main(["totals", "--from-trailer", str(f), "--trailer-date", "2026-11-01", "--trailer-date-pattern", PATTERN,
              "--trailer-count-field", "1", "--trailer-amount-field", "2", "--out", str(tmp_path / "t.csv")])
    assert e.value.code == 2
    assert "not both" in capsys.readouterr().err


def test_examples_trailers_three_day_glob(tmp_path):
    out = tmp_path / "control_totals.csv"
    root = Path(__file__).resolve().parents[1] / "examples" / "trailers"
    assert main(["totals", "--from-trailer", str(root / "payments_*.csv"), "--trailer-date-pattern", PATTERN,
                 *TRAILER_ARGS, "--out", str(out)]) == 0
    built = pd.read_csv(out)
    assert built.to_dict("records") == [
        {"txn_date": "2026-11-01", "channel": "*", "n": 2, "amount": 35.5},
        {"txn_date": "2026-11-02", "channel": "*", "n": 3, "amount": 25.25},
        {"txn_date": "2026-11-03", "channel": "*", "n": 1, "amount": 40.0},
    ]


def test_compare_ignores_computed_segment_rows_when_the_trailer_counts_the_whole_day():
    """A whole-day trailer row already covers every segment of that day.

    `totals --facts-file` writes a whole-day row and one row per segment, so comparing a delivery's
    whole-day trailer against it flagged every segment row as a disagreement, even when the trailer
    was exactly right.
    """
    day = date(2026, 12, 18)
    trailer = pd.DataFrame([{"txn_date": day, "channel": "*", "n": 2, "amount": 0.30}])
    computed = pd.DataFrame([
        {"txn_date": day, "channel": "*", "n": 2, "amount": 0.30},
        {"txn_date": day, "channel": "web", "n": 2, "amount": 0.30},
    ])
    assert compare_trailer_to_computed(trailer, computed).empty


def test_compare_ignores_the_computed_whole_day_row_when_the_trailer_counts_segments():
    day = date(2026, 12, 18)
    trailer = pd.DataFrame([{"txn_date": day, "channel": "web", "n": 2, "amount": 0.30}])
    computed = pd.DataFrame([
        {"txn_date": day, "channel": "*", "n": 2, "amount": 0.30},
        {"txn_date": day, "channel": "web", "n": 2, "amount": 0.30},
    ])
    assert compare_trailer_to_computed(trailer, computed).empty


def test_compare_still_flags_a_computed_day_the_trailer_never_mentions():
    trailer = pd.DataFrame([{"txn_date": date(2026, 12, 18), "channel": "*", "n": 2, "amount": 0.30}])
    computed = pd.DataFrame([
        {"txn_date": date(2026, 12, 18), "channel": "*", "n": 2, "amount": 0.30},
        {"txn_date": date(2026, 12, 19), "channel": "*", "n": 1, "amount": 0.10},
    ])
    out = compare_trailer_to_computed(trailer, computed)
    assert len(out) == 1 and out.iloc[0]["txn_date"] == date(2026, 12, 19)


def test_compare_treats_float_noise_in_an_amount_as_agreement():
    """Two cents' worth of rows summed as doubles do not add up to the trailer's own total."""
    day = date(2026, 12, 18)
    trailer = pd.DataFrame([{"txn_date": day, "channel": "*", "n": 2, "amount": 0.30}])
    computed = pd.DataFrame([{"txn_date": day, "channel": "*", "n": 2, "amount": 0.10 + 0.20}])
    assert 0.10 + 0.20 != 0.30
    assert compare_trailer_to_computed(trailer, computed).empty


def test_compare_still_flags_an_amount_a_cent_apart():
    day = date(2026, 12, 18)
    trailer = pd.DataFrame([{"txn_date": day, "channel": "*", "n": 2, "amount": 0.30}])
    computed = pd.DataFrame([{"txn_date": day, "channel": "*", "n": 2, "amount": 0.31}])
    out = compare_trailer_to_computed(trailer, computed)
    assert len(out) == 1 and out.iloc[0]["amount_computed"] == 0.31


def test_cli_totals_compare_to_totals_built_from_a_facts_file(tmp_path):
    """The documented flow: totals built from the landed rows, checked against the delivery's trailer."""
    facts = tmp_path / "landed.csv"
    facts.write_text("id,txn_date,channel,amount\n1,2026-12-18,web,0.10\n2,2026-12-18,web,0.20\n")
    computed = tmp_path / "computed.csv"
    assert main(["totals", "--facts-file", str(facts), "--out", str(computed)]) == 0

    delivery = tmp_path / "delivery_20261218.csv"
    delivery.write_text("1,2026-12-18,web,0.10\n2,2026-12-18,web,0.20\n2,0.30\n")
    out = tmp_path / "t.csv"
    assert main(["totals", "--from-trailer", str(delivery), "--trailer-date", "2026-12-18",
                 "--compare-to", str(computed), "--out", str(out)]) == 0
    assert out.exists()
