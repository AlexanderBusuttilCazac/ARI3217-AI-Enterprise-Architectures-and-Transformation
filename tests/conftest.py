import pandas as pd
import pytest


# A tiny hand-written set of provisions with the columns obligation_table reads, so those tests need no real data.
#   p1: two actors are the subject of "shall" (deployer, provider); p2: one (importer), and the provider is not the subject;
#   p3: a recital that only says "should", so it has no obligation.
@pytest.fixture
def sample_provisions():
    return pd.DataFrame({
        "provision_id": ["p1", "p2", "p3"],
        "text_version": ["as_published", "as_published", "as_published"],
        "provision_type": ["article", "article", "recital"],
        "provision_number": ["26", "23", "91"],
        "heading": ["Obligations of deployers", "Obligations of importers", ""],
        "chapter": ["III", "III", ""],
        "section": ["3", "3", ""],
        "text": [
            "Deployers shall use the system in accordance with the instructions. The provider shall inform the deployer.",
            "Importers shall verify that the provider has drawn up the technical documentation.",
            "Deployers should take care when they use the system.",
        ],
    })
