import pytest

from search import load_companies, search

COMPANIES = load_companies()


def names(query, **filters):
    return [m.company["name"] for m in search(COMPANIES, query, **filters).matches]


@pytest.mark.parametrize("query", [
    "Kaveriya Trading",
    "kaveria tradng",        # missing letters
    "kaveriya tradign",      # swapped letters
    "KAVERIYA TRADING PVT. LTD.",
    "trading kaveriya",      # wrong order
    "kaveriyatrading",       # missing space
    "kaver trad",            # half typed
])
def test_misspelt_names(query):
    assert names(query)[0].startswith("Kaveriya Trading")


@pytest.mark.parametrize("ending", ["Pvt Limted", "Pirvate Limited", "Private Limtied"])
def test_typo_in_legal_ending(ending):
    assert names(f"Girnar Infra {ending}")[0].startswith("Girnar Infra")


def test_extra_space():
    assert names("blue peak")[0].startswith("Bluepeak")


def test_old_name():
    top = search(COMPANIES, "everline foods").matches[0]
    assert top.company["name"] == "Quillon Agro India Private Limited"
    assert top.matched_on == "old_name"


@pytest.mark.parametrize("query", [
    "U63241UP2023PTC100000",
    "u63241up2023ptc100000",
    "U63241 UP 2023 PTC 100000",
    "U63241UP2023PTC10000",   # one character missing
    "U63214UP2023PTC100000",  # two characters swapped
    "100000",                 # just the last part
])
def test_company_number(query):
    top = search(COMPANIES, query).matches[0]
    assert top.company["company_number"] == "U63241UP2023PTC100000"


def test_filters():
    result = search(COMPANIES, "kaveriya", state="Karnataka", status="Active")
    assert result.matches
    assert all(m.company["state"] == "Karnataka" for m in result.matches)
    assert all(m.company["status"] == "Active" for m in result.matches)
    assert result.hidden_by_filters == len(names("kaveriya")) - len(result.matches)


def test_empty_shows_everything_a_to_z():
    listed = names("   ")
    assert len(listed) == 600
    assert listed == sorted(listed)


@pytest.mark.parametrize("query, kind", [
    ("k", "too_short"),
    ("@#$%", "no_words"),
    ("Private Limited", "too_general"),
])
def test_unusable_input(query, kind):
    result = search(COMPANIES, query)
    assert result.kind == kind
    assert result.matches == []


@pytest.mark.parametrize("query", ["zzzzqqqq", "Reliance", "x" * 5000, "kaveriya " * 500])
def test_nonsense_and_very_long_input_do_not_crash(query):
    search(COMPANIES, query)


def test_no_match():
    assert names("zzzzqqqq") == []


@pytest.mark.parametrize("query", ["Manthan Logistics Pvt Ltd", "manthan logistics pvt. ltd."])
def test_short_form_of_exact_name_ranks_first(query):
    assert names(query)[0] == "Manthan Logistics Private Limited"


def test_exact_old_name_comes_before_partial_matches():
    """Current holders of the name come first, then the company that used to."""
    matches = search(COMPANIES, "Udayan Healthcare Limited").matches
    exact = [m for m in matches if m.score > 100]
    assert exact[-1].matched_on == "old_name"


@pytest.mark.parametrize("prefix", ["CIN ", "CIN: ", "cin-"])
def test_company_number_with_cin_label(prefix):
    top = search(COMPANIES, prefix + "U63241UP2023PTC100000").matches[0]
    assert top.company["company_number"] == "U63241UP2023PTC100000"


@pytest.mark.parametrize("piece", ["field", "eriya"])
def test_part_of_a_word(piece):
    matches = search(COMPANIES, piece).matches
    assert matches
    for m in matches:  # the current or the old name contains the piece
        assert piece in f"{m.company['name']} {m.company['old_name']}".lower()