
import pytest

from gria.genetics import (
    complement,
    expected_ploidy,
    is_heterozygous,
    is_palindromic,
    is_within_alleles,
    normalize_genotype,
    ploidy,
    possible_ploidies,
)


@pytest.mark.parametrize(
    ("genotype", "expected"),
    [
        ("A/T", "A/T"),
        ("T/A", "A/T"),
        ("G/C", "C/G"),
        ("C/G", "C/G"),
        ("a/t", "A/T"),
        (" A   /  T ", "A/T"),
        ("A", "A"),
        ("T", "T"),
        ("A/A", "A/A"),
    ],
)
def test_normalize_genotype(genotype, expected):
    assert normalize_genotype(genotype) == expected


@pytest.mark.parametrize(
    ("genotype", "expected"),
    [
        ("A/T", "A/T"),
        ("A/C", "G/T"),
        ("A/G", "C/T"),
        ("A/A", "T/T"),
        ("C/G", "C/G"),
        ("T/T", "A/A"),
        ("a/t", "A/T"),
        ("T/A", "A/T"),
        ("a/c", "G/T"),
        ("g/g", "C/C"),
        (" a / c ", "G/T"),
    ],
)
def test_complement(genotype, expected):
    assert complement(genotype) == expected


@pytest.mark.parametrize(
    ("genotype", "expected"),
    [
        ("A", 1),
        ("A/A", 2),
        ("A/T", 2),
        ("A/A/A", 3),
        ("A/T/G/C", 4),
    ],
)
def test_ploidy(genotype, expected):
    assert ploidy(genotype) == expected


@pytest.mark.parametrize(
    ("genotype", "expected"),
    [
        ("A/T", True),
        ("A/C", True),
        ("A/A", False),
        ("C/C", False),
        ("A", False),
        ("A/T/G", False),
    ],
)
def test_is_heterozygous(genotype, expected):
    assert is_heterozygous(genotype) is expected


@pytest.mark.parametrize(
    ("genotype", "alleles", "expected"),
    [
        ("A/T", "A/T", True),
        ("A/A", "A/T", True),
        ("A/C", "A/C/G/T", True),
        ("A/G", "A/T", False),
        ("C/C", "A/T", False),
        ("A", "A/T", True),
        ("A/T/G", "A/T", False),
    ],
)
def test_is_within_alleles(genotype, alleles, expected):
    assert is_within_alleles(genotype, alleles) is expected


@pytest.mark.parametrize(
    ("alleles", "expected"),
    [
        ("A/T", True),
        ("T/A", True),
        ("C/G", True),
        ("G/C", True),
        ("A/C", False),
        ("A/G", False),
        ("C/T", False),
        ("A/A", False),
        ("A/T/G", False),
    ],
)
def test_is_palindromic(alleles, expected):
    assert is_palindromic(alleles) is expected


@pytest.mark.parametrize(
    ("chromosome", "expected"),
    [
        ("X", {1, 2}),
        ("Y", {1}),
        ("1", {2}),
        ("2", {2}),
        ("MT", {2}),
        ("", {2}),
    ],
)
def test_possible_ploidies(chromosome, expected):
    assert possible_ploidies(chromosome) == expected


@pytest.mark.parametrize(
    ("sex", "chromosome", "expected"),
    [
        ("male", "X", 1),
        ("female", "X", 2),
        ("male", "Y", 1),
        ("female", "Y", 0),
        ("male", "1", 2),
        ("female", "1", 2),
        ("unknown", "X", 2),
        ("unknown", "Y", 0),
    ],
)
def test_expected_ploidy(sex, chromosome, expected):
    assert expected_ploidy(sex, chromosome) == expected
