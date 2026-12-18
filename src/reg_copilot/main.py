import logging
import sys

import reg_copilot.logger  # side effect: configures logging; must come before config
import reg_copilot.seed  # noqa: F401  side effect: seeds random and numpy (imports config)
from reg_copilot.data import DATA_DIR, load_tables
from reg_copilot.graph import knowledge_graph, shacl_report
from reg_copilot.retrieval import get_index


logger = logging.getLogger(__name__)

def main() -> int | None:
    try:
        logger.info("Data folder: %s", DATA_DIR)
        tables = load_tables()
        logger.info("Loaded %d provisions from %d acts", len(tables.prov), len(tables.acts))

        get_index()
        logger.info("Search index built")

        graph = knowledge_graph()
        conforms, violations = shacl_report(graph)
        logger.info("Knowledge graph built: %d triples, SHACL conforms: %s", len(graph), conforms)
        if not conforms:
            raise ValueError(f"SHACL violations: {violations}")

    except Exception:
        logger.exception("Pipeline failed")
        return 1


if __name__ == "__main__":
	sys.exit(main()) # I like this style better.
