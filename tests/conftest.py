import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
# fault_injection.py points LIFELINE_SRC at a deliberately broken copy of src/
sys.path.insert(0, os.environ.get("LIFELINE_SRC", os.path.join(HERE, "..", "src")))
sys.path.insert(0, HERE)


@pytest.fixture(scope="session")
def cases():
    from lifeline import loader
    return loader.load(os.path.join(HERE, "..", "data", "master"))
