COMPLEMENT_MAP = str.maketrans("ACGT", "TGCA")


def normalize_genotype(genotype: str) -> str:
    return "/".join(sorted(allele.strip() for allele in genotype.upper().split("/")))


def complement(genotype: str) -> str:
    return normalize_genotype(genotype.upper().translate(COMPLEMENT_MAP))


def ploidy(genotype: str) -> int:
    return len(genotype.split("/"))


def is_heterozygous(genotype: str) -> bool:
    alleles = genotype.split("/")
    return len(alleles) == 2 and alleles[0] != alleles[1]


def is_within_alleles(genotype: str, alleles: str) -> bool:
    return set(genotype.split("/")) <= set(alleles.split("/"))


def is_palindromic(alleles: str) -> bool:
    return set(alleles.split("/")) in ({"A", "T"}, {"C", "G"})


def possible_ploidies(chromosome: str) -> set[int]:
    return {"X": {1, 2}, "Y": {1}}.get(chromosome, {2})


def expected_ploidy(sex: str, chromosome: str) -> int:
    if chromosome == "X":
        return 1 if sex == "male" else 2
    if chromosome == "Y":
        return 1 if sex == "male" else 0
    return 2
