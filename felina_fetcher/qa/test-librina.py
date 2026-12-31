"""Run the installed Libralina engine's authoritative current offline QA.

The older duplicated Librina adapter fixtures predated the repository catalogue
repair; the engine now owns its current provider tests.
"""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from engine_test_support import load_engine
load_engine("libralina")

if __name__=="__main__":
    suite=unittest.TestLoader().loadTestsFromName("felina_fetcher.engines.libralina.qa.test_core")
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
