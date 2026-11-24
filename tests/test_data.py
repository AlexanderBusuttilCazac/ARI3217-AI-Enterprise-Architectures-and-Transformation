from reg_copilot.data import load_tables


# Legislation carries no personal data, but check rather than assume.
def test_corpus_no_emails():
    provisions = load_tables().prov
    emails_found = int(provisions.text.str.contains(r"[\w.+-]+@[\w-]+\.[\w.]+", regex=True).sum())
    assert emails_found == 0, "personal contact data found in the corpus: pseudonymise before indexing"
