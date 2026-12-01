import random
import runpy
import sys
from pathlib import Path
import pandas as pd
import pytest
from gria import schema
from gria.main import main
from gria.parser import ParseError, check_duplicate_columns, load_raw_data


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "example.xlsx"

pytestmark = pytest.mark.filterwarnings("ignore::RuntimeWarning")

VARIANTS = ["Ген", "rsID", "Хромосома", "Аллели"]
FEATURES = ["Код признака", "Название", "Варианты", "Минимум входов"]
CONTRIBUTIONS = ["Код признака", "Ген", "rsID", "Генотип", "Вклад"]
THRESHOLDS = ["Код признака", "Нижняя граница", "Уровень", "Заключение"]
SAMPLE_HEAD = ["Образец", "Пол"]

STORE = {}


def frame(columns, rows):
    return pd.DataFrame(rows, columns=columns, dtype=object)


def save(path, tables):
    STORE[str(path)] = {name: table.copy() for name, table in tables.items()}


def invoke(monkeypatch, path):
    key = str(path)
    if key in STORE:
        monkeypatch.setattr(
            "gria.parser.pd.read_excel",
            lambda *args, **kwargs: {n: t.copy() for n, t in STORE[key].items()},
        )
        monkeypatch.setattr("gria.parser.Path.is_file", lambda self: True)
    monkeypatch.setattr(sys, "argv", ["gria", str(path)])
    return main()


@pytest.fixture(autouse=True)
def clear_store():
    STORE.clear()


def minimal_tables():
    return {
        "Варианты": frame(VARIANTS, [["SOD2", "rs4880", "6", "A/C"]]),
        "Признаки": frame(FEATURES, [["F001", "Признак", "rs4880", 1]]),
        "Вклады": frame(CONTRIBUTIONS, [["F001", "SOD2", "rs4880", "A/A", "0"]]),
        "Пороги": frame(THRESHOLDS, [["F001", "-1", "low", "низкий"]]),
        "Образцы": frame([*SAMPLE_HEAD, "SOD2 rs4880"], [["S01", "male", "A/A"]]),
    }


def test_smoke(monkeypatch, capsys):
    assert invoke(monkeypatch, EXAMPLE) == 0
    out, err = capsys.readouterr()
    assert "Образец" in out
    assert "S01" in out and "S05" in out
    assert "Оксидативный стресс" in out
    assert "Недостаточно данных" in out
    assert "ERROR:" in err
    assert "WARNING:" in err


def test_cli_module_success(monkeypatch, capsys):
    path = Path("ok.xlsx")
    save(path, minimal_tables())
    monkeypatch.setattr(
        "gria.parser.pd.read_excel",
        lambda *args, **kwargs: {n: t.copy() for n, t in STORE[str(path)].items()},
    )
    monkeypatch.setattr("gria.parser.Path.is_file", lambda self: True)
    monkeypatch.setattr(sys, "argv", ["gria", str(path)])
    with pytest.raises(SystemExit) as status:
        runpy.run_module("gria.main", run_name="__main__")
    assert status.value.code == 0
    assert "S01" in capsys.readouterr().out


def test_uppercase_extension(monkeypatch):
    path = Path("BOOK.XLSX")
    save(path, minimal_tables())
    assert invoke(monkeypatch, path) == 0


def test_pipeline(monkeypatch, capsys):
    genotype_columns = [
        "SOD2 rs4880",
        "GPX1 rs1050450",
        "FOO rs2000",
        "BAR rs3000",
        "QUX rs4000",
    ]
    tables = {
        "Варианты": frame(VARIANTS, [
            ["SOD2", "rs4880", "6", "A/C"],
            ["SOD2", "rs4880", "6", "A/C"],
            ["GPX1", "rs1050450", "3", "G/T"],
            ["FOO", "rs2000", "Y", "A/C"],
            ["BAR", "rs3000", "8", "C/G"],
            ["QUX", "rs4000", "2", "A/T"],
            ["BAZ", "rs5000", "1", "A/A"],
            ["bad", "rs6000", "1", "A/C"],
            ["SOD2", "nope", "1", "A/C"],
            ["SOD2", "rs7000", "Z", "A/C"],
            ["SOD2", "rs8000", "1", "AC"],
            ["SOD2", "rs9000", "1", None],
        ]),
        "Признаки": frame(FEATURES, [
            ["SCORE", "Счет", "rs4880, rs1050450", 2],
            ["PAL", "Палиндром", "rs3000", 1],
            ["IGREK", "Игрек", "rs2000", 1],
            ["HAP", "Гаплоид", "rs4000", 1],
            ["REP", "Повтор", "rs4880, rs4880", 1],
            ["MISS", "Нет варианта", "rs999999", 1],
            ["MANY", "Много", "rs4880", 3],
            ["EMPTY", "Пусто", " , ", 1],
            ["ITEM", "Мусор", "rs4880, zz", 1],
            ["ZERO", "Ноль", "rs4880", 0],
            ["NAN", "Буквы", "rs4880", "x"],
            ["SCORE", "Дубль", "rs4880", 1],
        ]),
        "Вклады": frame(CONTRIBUTIONS, [
            ["SCORE", "SOD2", "rs4880", "A/A", "0.01"],
            ["SCORE", "SOD2", "rs4880", "C/C", "-0.01"],
            ["SCORE", "GPX1", "rs1050450", "G/G", "0.02"],
            ["SCORE", "GPX1", "rs1050450", "T/T", "-0.02"],
            ["SCORE", "GPX1", "rs1050450", "G/T", "0"],
            ["SCORE", "SOD2", "rs4880", "A", "0.50"],
            ["SCORE", "GPX1", "rs4880", "A/A", "0.10"],
            ["SCORE", "BAR", "rs3000", "C/G", "0.10"],
            ["SCORE", "SOD2", "rs4880", "G/G", "0.10"],
            ["NOPE", "SOD2", "rs4880", "A/A", "0.10"],
            ["SCORE", "SOD2", "rs999", "A/A", "0.10"],
            ["SCORE", "SOD2", "rs4880", "A/A", "0.01"],
            ["SCORE", "SOD2", "rs4880", "A/C", "1.50"],
            ["PAL", "BAR", "rs3000", "C/G", "0.40"],
            ["PAL", "BAR", "rs3000", "C/G", "0.123"],
            ["PAL", "BAR", "rs3000", "C/C", "0.10"],
            ["PAL", "BAR", "rs3000", "G/G", "-1.50"],
            ["PAL", "BAR", "rs3000", "G/G", "0.10"],
            ["IGREK", "FOO", "rs2000", "A", "0"],
            ["IGREK", "FOO", "rs2000", "C", "-0.30"],
            ["IGREK", "FOO", "rs2000", "A/C", "0.10"],
            ["HAP", "QUX", "rs4000", "A/A", "0.10"],
            ["HAP", "QUX", "rs4000", "T/T", "-0.10"],
            ["HAP", "QUX", "rs4000", "A/T", "0"],
            ["HAP", "QUX", "rs4000", "A", "0.50"],
            ["REP", "SOD2", "rs4880", "A/A", "0.20"],
            ["REP", "SOD2", "rs4880", "C/C", "-0.20"],
            ["REP", "SOD2", "rs4880", "A/A", "abc"],
        ]),
        "Пороги": frame(THRESHOLDS, [
            ["SCORE", "-1", "low", "Низкий уровень"],
            ["SCORE", "0", "medium", "Средний уровень"],
            ["SCORE", "0.02", "high", "Высокий уровень"],
            ["PAL", "-1", "low", "пал-низ"],
            ["PAL", "0.15", "protective", "Защитный уровень"],
            ["IGREK", "-1", "low", "игрек-низ"],
            ["IGREK", "0", "medium", "игрек-сред"],
            ["HAP", "-1", "low", "гап-низ"],
            ["REP", "-1", "low", "повтор-низ"],
            ["NOPE", "0", "low", "чужой"],
            ["SCORE", "2", "low", "слишком-высоко"],
            ["SCORE", "-1.50", "low", "слишком-низко"],
            ["SCORE", "0.001", "low", "слишком-точно"],
            ["SCORE", "0.50", "extreme", "нет-уровня"],
            ["SCORE", "-1", "low", "дубль-порога"],
        ]),
        "Образцы": frame([*SAMPLE_HEAD, *genotype_columns], [
            ["S01", "male", "A/A", "G/G", "A", "C/G", "A/A"],
            ["S02", "male", "C/C", "T/T", "C", "C/C", "T/T"],
            ["S03", "female", "A/A", "G/T", "A", "C/G", "A/T"],
            ["S04", "male", None, "   ", "проверить", None, None],
            ["S05", "male", "G/G", "A/A", "A/C", "Z/Z", "A"],
            ["S06", "male", "A/C", "G/G", "A", "C/G", "A/A"],
            ["S01", "male", "A/A", "G/G", "A", "C/G", "A/A"],
            ["abc", "male", "A/A", "G/G", "A", "C/G", "A/A"],
            ["S07", "other", "A/A", "G/G", "A", "C/G", "A/A"],
        ]),
    }
    path = Path("pipeline.xlsx")
    save(path, tables)
    assert invoke(monkeypatch, path) == 0
    out, err = capsys.readouterr()

    assert "0.02" in out
    assert "-0.02" in out
    assert "Высокий уровень" in out
    assert "Низкий уровень" in out
    assert "Средний уровень" in out
    assert "Защитный уровень" in out
    assert "Недостаточно данных" in out

    for fragment in (
        "Duplicate is found",
        "must be different",
        "unknown or invalid",
        "is repeated",
        "has no valid variants",
        "requires 3 inputs",
        "Unknown feature",
        "Gene mismatch",
        "is not defined in feature",
        "is not matched on alleles",
        "is impossible on chromosome",
        "Empty genotype",
        "Strand orientation mismatch",
        "Wrong ploidy",
        "Wrong genotype",
        "ПРОВЕРИТЬ",
        "not heterozygous",
        "Contribution not found",
        "Not enough inputs",
        "Failed to convert",
        "Failed to validate",
        "greater than",
        "less than",
        "decimal places",
        "is not an allowed value",
        "does not match",
    ):
        assert fragment in err, fragment

    unknown = minimal_tables()
    unknown["Образцы"]["SOD2 rs999"] = ["A/A"]
    path = Path("unknown-column.xlsx")
    save(path, unknown)
    assert invoke(monkeypatch, path) == 0
    assert "Unknown genotype column" in capsys.readouterr().err


def test_missing_genotype_column(monkeypatch, capsys):
    tables = minimal_tables()
    tables["Варианты"] = frame(VARIANTS, [["SOD2", "rs4880", "6", "A/C"], ["GPX1", "rs1050450", "3", "G/T"]])
    tables["Признаки"] = frame(FEATURES, [["F001", "Признак", "rs4880, rs1050450", 1]])
    path = Path("no-column.xlsx")
    save(path, tables)
    assert invoke(monkeypatch, path) == 0
    out, err = capsys.readouterr()
    assert "Genotype column 'GPX1 rs1050450' is missing" in err
    assert "S01" in out and "0.00" in out


def test_no_results(monkeypatch, capsys):
    tables = minimal_tables()
    tables["Образцы"] = frame(
        [*SAMPLE_HEAD, "SOD2 rs4880"],
        [["S01", "other", "A/A"]],
    )
    path = Path("empty.xlsx")
    save(path, tables)
    assert invoke(monkeypatch, path) == 0
    out, err = capsys.readouterr()
    assert out == ""
    assert "No results" in err


def test_cli_usage_errors(monkeypatch, capsys):
    for argv in (["gria"], ["gria", "a.xlsx", "b.xlsx"]):
        monkeypatch.setattr(sys, "argv", argv)
        with pytest.raises(SystemExit) as status:
            main()
        assert status.value.code == 2
    assert "usage: gria" in capsys.readouterr().err


def test_cli_file_errors_return_code(monkeypatch, capsys):
    assert main(["missing.xlsx"]) == 1
    assert "File not found" in capsys.readouterr().err

    monkeypatch.setattr("gria.parser.Path.is_file", lambda self: True)
    assert main(["table.csv"]) == 1
    assert "Wrong file extension" in capsys.readouterr().err

    monkeypatch.setattr("gria.parser.pd.read_excel", lambda *a, **k: (_ for _ in ()).throw(ValueError("boom")))
    assert main(["broken.xlsx"]) == 1
    assert "Failed to read" in capsys.readouterr().err


def test_schema_problems_return_code(monkeypatch, capsys):
    for drop, fragment in (("Признаки", "Признаки"), ("Аллели", "Аллели")):
        tables = minimal_tables()
        if drop == "Признаки":
            del tables["Признаки"]
        else:
            tables["Варианты"] = tables["Варианты"].drop(columns=["Аллели"])
        path = Path(f"{drop}.xlsx")
        save(path, tables)
        assert invoke(monkeypatch, path) == 1
        assert fragment in capsys.readouterr().err

    no_genotypes = minimal_tables()
    no_genotypes["Образцы"] = no_genotypes["Образцы"][SAMPLE_HEAD]
    path = Path("no-genotypes.xlsx")
    save(path, no_genotypes)
    assert invoke(monkeypatch, path) == 1
    assert "dynamic columns" in capsys.readouterr().err


def test_bad_workbooks(monkeypatch):
    with pytest.raises(FileNotFoundError):
        load_raw_data(Path("missing.xlsx"))

    monkeypatch.setattr("gria.parser.Path.is_file", lambda self: True)
    with pytest.raises(ParseError, match="Wrong file extension"):
        load_raw_data(Path("table.csv"))

    monkeypatch.setattr("gria.parser.pd.read_excel", lambda *a, **k: (_ for _ in ()).throw(ValueError("boom")))
    with pytest.raises(ParseError, match="Failed to read"):
        load_raw_data(Path("broken.xlsx"))

    monkeypatch.undo()


def test_duplicate_columns():
    raw = {"Варианты": pd.DataFrame([[1, 2]], columns=["A", "A"])}
    with pytest.raises(ParseError, match="Duplicate columns"):
        check_duplicate_columns(raw)


def test_missing_threshold(monkeypatch, capsys):
    tables = minimal_tables()
    tables["Пороги"] = frame(THRESHOLDS, [["F001", "0.50", "high", "только верх"]])
    path = Path("gap.xlsx")
    save(path, tables)
    assert invoke(monkeypatch, path) == 0
    out, err = capsys.readouterr()
    assert "no threshold with lower bound -1" in err
    assert "No results" in err


@pytest.mark.parametrize(
    ("function", "args", "invalid_schema"),
    [
        (schema.get_extension, (), {}),
        (schema.get_table_schemas, (), {}),
        (schema.get_table_schema, ("variants",), {"tables": {}}),
        (schema.get_table_caption, ("variants",), {"tables": {"variants": {}}}),
        (schema.get_table_name, ("Unknown",), {"tables": {"variants": {"caption": "Other"}}}),
        (schema.get_table_column_schemas, ("variants",), {"tables": {"variants": {}}}),
        (schema.get_column_schema, ("variants", "unknown"), {"tables": {"variants": {"columns": {}}}}),
        (schema.get_column_caption, ("variants", "unknown"), {"tables": {"variants": {"columns": {}}}}),
        (schema.get_dynamic_column_schema, ("variants", "unknown"), {"tables": {"variants": {"dynamic_columns": {}}}}),
        (schema.get_dynamic_column_caption_regex, ("variants", "unknown"), {"tables": {"variants": {"dynamic_columns": {}}}}),
        (schema.get_dynamic_column_caption2name, ("variants", "unknown"), {"tables": {"variants": {"dynamic_columns": {}}}}),
        (schema.get_column_type, ("variants", "unknown"), {"tables": {"variants": {"columns": {}}}}),
        (schema.get_unique_key, ("variants",), {"tables": {"variants": {}}}),
    ],
)
def test_schema_error(monkeypatch, function, args, invalid_schema):
    monkeypatch.setattr(schema, "SCHEMA", invalid_schema)
    with pytest.raises(schema.SchemaError):
        function(*args)


# fuzz-regress

REGRESS_SEEDS = (
    733720491,
    1256563107,
    3289352894
)


def _norm(genotype):
    return "/".join(sorted(part.strip() for part in str(genotype).upper().split("/")))


def _genotypes(alleles, chromosome):
    left, right = alleles.split("/")
    pairs = [_norm(f"{left}/{left}"), _norm(f"{left}/{right}"), _norm(f"{right}/{right}")]
    haploids = [left, right]
    if chromosome == "Y":
        return haploids
    if chromosome == "X":
        return haploids + pairs
    return pairs


def run_fuzz(seed, monkeypatch):
    rng = random.Random(seed)
    count = rng.randint(1, 3)
    chromosomes = ["1", "2", "6", "X", "Y"]
    allele_pairs = ["A/C", "A/G", "A/T", "C/G", "C/T", "G/T"]
    genes = ["SOD2", "GPX1", "CAT", "G6PD", "VDR"]
    variants = []
    for index in range(count):
        variants.append({
            "gene": genes[index],
            "rsid": f"rs{1000 + index}",
            "chromosome": rng.choice(chromosomes),
            "alleles": rng.choice(allele_pairs),
        })

    code = "F001"
    variant_rows = [
        [item["gene"], item["rsid"], item["chromosome"], item["alleles"]]
        for item in variants
    ]
    if rng.random() < 0.5:
        variant_rows.append(["bad", "rs", "99", "AA"])

    feature_rows = [[
        code,
        "Fuzz",
        ", ".join(item["rsid"] for item in variants),
        1,
    ]]
    contribution_rows = []
    for item in variants:
        for genotype in _genotypes(item["alleles"], item["chromosome"]):
            hundredths = rng.randint(-100, 100)
            contribution_rows.append([
                code,
                item["gene"],
                item["rsid"],
                genotype,
                f"{hundredths / 100:.2f}",
            ])
    contribution_rows.append([code, variants[0]["gene"], variants[0]["rsid"], "A/A", "abc"])

    threshold_rows = [[code, "-1", "low", "низкий"], [code, "0", "medium", "средний"]]
    if rng.random() < 0.5:
        threshold_rows.append([code, "0.10", "extreme", "нет"])

    sample_columns = [*SAMPLE_HEAD, *[f"{item['gene']} {item['rsid']}" for item in variants]]
    sample_rows = []
    for index in range(rng.randint(1, 3)):
        row = [f"S{index + 1}", rng.choice(["male", "female"])]
        for item in variants:
            pool = _genotypes(item["alleles"], item["chromosome"]) + ["", "ПРОВЕРИТЬ", "Z/Z"]
            row.append(rng.choice(pool))
        sample_rows.append(row)

    path = Path(f"fuzz-{seed}.xlsx")
    save(path, {
        "Варианты": frame(VARIANTS, variant_rows),
        "Признаки": frame(FEATURES, feature_rows),
        "Вклады": frame(CONTRIBUTIONS, contribution_rows),
        "Пороги": frame(THRESHOLDS, threshold_rows),
        "Образцы": frame(sample_columns, sample_rows),
    })
    try:
        assert invoke(monkeypatch, path) == 0
    except Exception as exc:
        raise AssertionError(f"seed {seed}: {exc.__class__.__name__}: {exc}") from exc


def test_fuzz_regress(monkeypatch):
    for seed in REGRESS_SEEDS:
        run_fuzz(seed, monkeypatch)


# fuzz


def test_fuzz(monkeypatch):
    run_fuzz(random.randrange(2**31), monkeypatch)
