from jobsearch.models import Job


def test_make_id_deterministic():
    a = Job.make_id("linkedin", "Acme", "Engineer", "https://x/1")
    b = Job.make_id("linkedin", "Acme", "Engineer", "https://x/1")
    c = Job.make_id("linkedin", "Acme", "Engineer", "https://x/2")
    assert a == b
    assert a != c


def test_make_id_case_insensitive_company():
    a = Job.make_id("linkedin", "Acme", "Engineer", "https://x/1")
    b = Job.make_id("linkedin", "ACME", "engineer", "https://x/1")
    assert a == b
