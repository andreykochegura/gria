import random
import runpy
import sys
from fractions import Fraction
from math import ceil
from pathlib import Path
import pandas as pd
import pytest
from gria import schema
from gria.main import main
from gria.parser import ParseError, check_duplicate_columns, load_raw_data
from gria import analyzer, parser, validator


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


ORACLE_CHECK = "ПРОВЕРИТЬ"
ORACLE_COMPLEMENT = str.maketrans("ACGT", "TGCA")


def oracle_genotypes(alleles, chromosome):
    a, b = alleles.split("/")
    diploid = [f"{a}/{a}", f"{a}/{b}", f"{b}/{b}"]
    return {"X": [a, b, *diploid], "Y": [a, b]}.get(chromosome, diploid)


def oracle_case(rng):
    variants = [{"gene": f"G{i}", "rsid": f"rs{1000 + i}", "chromosome": rng.choice(["1", "X", "Y"]),
                 "alleles": rng.choice(["A/C", "A/G", "A/T", "C/G", "C/T", "G/T"])}
                for i in range(rng.randint(1, 4))]
    features, contributions, thresholds = [], {}, []
    for n in range(rng.randint(1, 3)):
        code = f"F{n}"
        chosen = rng.sample(variants, rng.randint(1, len(variants)))
        features.append({"code": code, "variants": chosen, "min_inputs": rng.randint(1, len(chosen))})
        for v in chosen:
            for g in oracle_genotypes(v["alleles"], v["chromosome"]):
                contributions[(code, v["rsid"], g)] = Fraction(rng.randint(-100, 100), 100)
        for j, bound in enumerate([-1, *sorted(rng.sample([-0.5, 0, 0.5], rng.randint(0, 3)))]):
            thresholds.append((code, Fraction(str(bound)), rng.choice(["low", "medium", "high"]), f"{code}-{j}"))
    samples = []
    for n in range(rng.randint(1, 4)):
        row = {"id": f"S{n}", "sex": rng.choice(["male", "female"])}
        for v in variants:
            pool = oracle_genotypes(v["alleles"], v["chromosome"])
            pool = pool + [g.translate(ORACLE_COMPLEMENT) for g in pool] + ["", ORACLE_CHECK, "Z/Z", "A/A/A"]
            row[f"{v['gene']} {v['rsid']}"] = rng.choice(pool)
        samples.append(row)
    return variants, features, contributions, thresholds, samples


def oracle_tables(case, extra_column=False):
    variants, features, contributions, thresholds, samples = case
    gene_of = {v["rsid"]: v["gene"] for v in variants}
    columns = [*SAMPLE_HEAD, *(f"{v['gene']} {v['rsid']}" for v in variants)]
    rows = [[s["id"], s["sex"], *(s[c] for c in columns[2:])] for s in samples]
    if extra_column:
        columns.append("FOO rs999999")
        rows = [[*r, "A/A"] for r in rows]
    return {
        "Варианты": frame(VARIANTS, [[v["gene"], v["rsid"], v["chromosome"], v["alleles"]] for v in variants]),
        "Признаки": frame(FEATURES, [[f["code"], f["code"], ", ".join(v["rsid"] for v in f["variants"]),
                                      f["min_inputs"]] for f in features]),
        "Вклады": frame(CONTRIBUTIONS, [[c, gene_of[r], r, g, f"{x:.2f}"] for (c, r, g), x in contributions.items()]),
        "Пороги": frame(THRESHOLDS, [[c, str(float(b)), lvl, text] for c, b, lvl, text in thresholds]),
        "Образцы": frame(columns, rows),
    }


def oracle_run(monkeypatch, tables):
    monkeypatch.setattr("gria.parser.pd.read_excel", lambda *a, **k: {n: t.copy() for n, t in tables.items()})
    monkeypatch.setattr("gria.parser.Path.is_file", lambda self: True)
    dataset = parser.parse("fuzz.xlsx")
    validator.validate(dataset)
    results = analyzer.analyze(dataset)
    return {(r.sample_id, r.feature_code): None if pd.isna(r.score) else (round(r.score, 9), r.level)
            for r in results.itertuples()}


def oracle_expected(feature, contributions, thresholds, sample):
    total, used = Fraction(0), 0
    for v in feature["variants"]:
        raw = sample[f"{v['gene']} {v['rsid']}"]
        if raw == "":
            continue
        if raw == ORACLE_CHECK:
            return None
        alleles, genotype = set(v["alleles"].split("/")), sorted(raw.split("/"))
        if not set(genotype) <= alleles:
            genotype = sorted(a.translate(ORACLE_COMPLEMENT) for a in genotype)
            if not set(genotype) <= alleles:
                continue
        ploidy = {"X": 1 if sample["sex"] == "male" else 2, "Y": 1 if sample["sex"] == "male" else 0}.get(v["chromosome"], 2)
        if len(genotype) != ploidy:
            continue
        if v["alleles"] in ("A/T", "C/G") and len(set(genotype)) == 1:
            continue
        total += contributions[(feature["code"], v["rsid"], "/".join(genotype))]
        used += 1
    if used < feature["min_inputs"]:
        return None
    score = total / used
    score = Fraction(ceil(abs(score) * 100), 100) * (-1 if score < 0 else 1)
    level = [t for t in sorted(thresholds, key=lambda t: t[1]) if t[0] == feature["code"] and t[1] <= score][-1][2]
    return round(float(score), 9), level


@pytest.mark.parametrize("seed", range(20))
def test_fuzz_oracle(monkeypatch, seed):
    case = oracle_case(random.Random(seed))
    actual = oracle_run(monkeypatch, oracle_tables(case))
    _, features, contributions, thresholds, samples = case
    for sample in samples:
        for feature in features:
            expected = oracle_expected(feature, contributions, thresholds, sample)
            assert actual[(sample["id"], feature["code"])] == expected, f"seed={seed} {sample['id']}/{feature['code']}"


@pytest.mark.parametrize("seed", range(10))
def test_fuzz_unknown_column_is_ignored(monkeypatch, seed):
    case = oracle_case(random.Random(seed))
    assert oracle_run(monkeypatch, oracle_tables(case)) == oracle_run(monkeypatch, oracle_tables(case, extra_column=True)), f"seed={seed}"
