from reg_copilot.config import config
from reg_copilot.monitoring import drift_timeline, psi, stale_texts


def test_psi():
    assert psi(0.3, 0.3, 100) == 0
    assert psi(0.1, 0.5, 100) > config["monitoring"]["psi_alert"]


# The stale index is right on every date until the Omnibus applies, and wrong from that month on, when its own
#   answer mix has not moved: the drift statistic cannot see a change in the law.
def test_stale_index():
    table = drift_timeline()
    before = table[table.text_in_force == "as_published"]
    after = table[table.text_in_force == "consolidated"]
    assert (before.applies_yet_accuracy == 1).all()
    assert after.applies_yet_accuracy.iloc[0] < 1
    assert after.psi.iloc[0] == 0


# The re-index signal from the graph fires on the snapshot date for the Cyber Resilience Act.
def test_stale_texts():
    assert "Cyber Resilience Act" in set(stale_texts().act)
