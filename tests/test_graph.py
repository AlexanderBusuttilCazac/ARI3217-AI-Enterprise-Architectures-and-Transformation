from reg_copilot.graph import knowledge_graph, shacl_report


# The knowledge graph conforms to the six SHACL shapes; any violation message is shown if it does not.
def test_graph_conforms_to_shacl():
    conforms, violations = shacl_report(knowledge_graph())
    assert conforms, violations
