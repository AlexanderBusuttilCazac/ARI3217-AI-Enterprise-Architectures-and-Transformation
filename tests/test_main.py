from reg_copilot.main import main


# Integration test: the whole pipeline (tables, index, graph, SHACL) runs end to end and reports no 
#   failure.
def test_main_runs():
    assert not main()
